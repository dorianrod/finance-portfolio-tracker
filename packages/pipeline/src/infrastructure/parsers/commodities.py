"""Fully funded, direct commodity trades, one folder per account.

Normalized fills can stand alone. For exchange statements reporting units
and fees in the commodity, reconcile them against the fiat confirmations.
"""

import csv
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from tempfile import NamedTemporaryFile

import pandas as pd

from src.domain.errors import DuplicateBrokerOperationsError
from src.domain.models import Operation, OperationType, Position
from src.domain.utils import month_end_dates
from src.infrastructure.broker_file_discovery import BrokerFileGroup
from src.infrastructure.ecb_exchange_rates import fill_exchange_rate
from src.infrastructure.parsers.direct import compute_positions
from src.ports.parsers import BrokerLoader

_Row = dict[str, str]
_TradeKey = tuple[datetime, str]
_CENT = Decimal("0.01")
_EXCHANGE_COLUMNS = {
    "Type",
    "Completed Date",
    "Amount",
    "Fee",
    "Currency",
    "State",
    "Balance",
}
_FILL_COLUMNS = {
    "date",
    "ticker",
    "side",
    "units",
    "price",
    "traded",
    "fee",
    "total",
    "currency",
    "currency_per_eur",
    "fx_source",
}


def _amount(text: str) -> Decimal:
    try:
        value = Decimal(text)
    except (InvalidOperation, TypeError) as exc:
        raise ValueError(f"Invalid amount: {text}") from exc
    if not value.is_finite():
        raise ValueError(f"Invalid amount: {text}")
    return value


def _read(path: Path, columns: set[str]) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        missing = columns.difference(reader.fieldnames or [])
        if missing:
            raise ValueError(f"{path}: missing columns {sorted(missing)}")
        rows = list(reader)
        if any(None in r or None in r.values() for r in rows):
            raise ValueError(f"{path}: malformed CSV")
        return rows


def _index(
    rows: Iterable[_Row], cutoff: date | None, *, statement: bool = False
) -> dict[_TradeKey, _Row]:
    result = {}
    for row in rows:
        if statement:
            if row["State"] != "COMPLETED":
                continue
            stamp, ticker = row["Completed Date"], row["Currency"]
            if row["Type"] != "Exchange":
                raise ValueError(f"Unsupported exchange: {row['Type']}")
        else:
            stamp, ticker = row["date"], row["ticker"]
        dt = datetime.fromisoformat(stamp)
        if cutoff and dt.date() > cutoff:
            continue
        key = dt, ticker
        if key in result:
            raise DuplicateBrokerOperationsError(f"Duplicate trade: {key}")
        if not ticker.strip():
            raise ValueError(f"Missing commodity ticker at {stamp}")
        result[key] = row
    return result


def _reconcile(
    row: _Row, delta: Decimal, balance: Decimal, key: _TradeKey
) -> None:
    # Signed movement and fee in units. The confirmation already includes
    # the fee in its fiat total, so it must not be charged a second time.
    fee = _amount(row["Fee"])
    if (
        fee < 0
        or _amount(row["Amount"]) - fee != delta
        or _amount(row["Balance"]) != balance
    ):
        raise ValueError(f"Check commodity units, fee and balance: {key}")


def _trade_pair(
    account: str,
    key: _TradeKey,
    fill: _Row,
    units: Decimal,
    buy: bool,
    name: str,
) -> tuple[Operation, Operation]:
    stamp, ticker = key
    price = _amount(fill["price"])
    traded, fee = _amount(fill["traded"]), _amount(fill["fee"])
    paid = _amount(fill["total"])
    if (
        min(paid, traded, price) <= 0
        or fee < 0
        or not fill["currency"]
        or abs(units * price - traded) > _CENT
        or traded + (fee if buy else -fee) != paid
    ):
        raise ValueError(f"Check trade price, fee and total: {key}")
    fill_exchange_rate(fill, stamp.date())
    rate = _amount(fill["currency_per_eur"])
    if rate <= 0 or (fill["currency"] == "EUR" and rate != 1):
        raise ValueError(f"Invalid FX: {key}")
    eur = (paid / rate).quantize(_CENT, rounding=ROUND_HALF_UP)
    cash = Operation(
        date=stamp,
        account=account,
        ticker=ticker,
        name=name,
        operation_type=OperationType.DEPOSIT
        if buy
        else OperationType.WITHDRAWAL,
        total_amount=float(eur if buy else -eur),
    )
    trade = Operation(
        date=stamp,
        account=account,
        ticker=ticker,
        name=name,
        operation_type=OperationType(fill["side"]),
        quantity=float(units),
        price_per_unit=float(eur / units),
        total_amount=float(-eur if buy else eur),
    )
    return (cash, trade) if buy else (trade, cash)


def parse_operations(
    group: BrokerFileGroup,
    as_of: date | None = None,
    *,
    ticker_map: dict[str, dict] | None = None,
) -> list[Operation]:
    confirmations = group.files[0].parent / "confirmations.csv"
    if confirmations not in group.files:
        raise ValueError(f"{group.label}: missing confirmations.csv")
    as_of = as_of or date.today()
    rows = _read(confirmations, _FILL_COLUMNS)
    fills = _index(rows, as_of)
    files = [p for p in group.files if p != confirmations]
    statements = _index(
        (row for path in files for row in _read(path, _EXCHANGE_COLUMNS)),
        as_of,
        statement=True,
    )
    if files and statements.keys() != fills.keys():
        missing = statements.keys() ^ fills.keys()
        raise ValueError(f"{group.label}: unmatched trades {missing}")
    balances = defaultdict(Decimal)
    result = []
    updated = False
    for key, fill in sorted(fills.items()):
        ticker = key[1]
        units = _amount(fill["units"])
        if units <= 0 or fill["side"] not in ("BUY", "SELL"):
            raise ValueError(f"Invalid trade: {key}")
        buy = fill["side"] == "BUY"
        delta = units if buy else -units
        balances[ticker] += delta
        if balances[ticker] < 0:
            raise ValueError(f"Insufficient units: {key}")
        if files:
            _reconcile(statements[key], delta, balances[ticker], key)
        updated |= not fill["currency_per_eur"]
        metadata = (ticker_map or {}).get(ticker, {})
        name = fill.get("name", "").strip() or metadata.get("name") or ticker
        result.extend(_trade_pair(group.account, key, fill, units, buy, name))
    if updated:
        # Keep the source and effective date for deterministic subsequent runs.
        with NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            dir=confirmations.parent,
            delete=False,
        ) as tmp:
            writer = csv.DictWriter(
                tmp, fieldnames=rows[0].keys(), lineterminator="\n"
            )
            writer.writeheader()
            writer.writerows(rows)
        Path(tmp.name).replace(confirmations)
    return result


@dataclass
class CommodityLoader(BrokerLoader):
    group: BrokerFileGroup
    as_of: date | None = None

    @property
    def label(self) -> str:
        return self.group.label

    @property
    def price_account(self) -> str:
        return self.group.account

    def load(
        self, ticker_map: dict[str, dict], asset_prices: pd.DataFrame
    ) -> tuple[list[Operation], list[Position]]:
        ops = parse_operations(self.group, self.as_of, ticker_map=ticker_map)
        quotes = asset_prices.iloc[:0]
        if {"account", "ticker"} <= set(asset_prices):
            quotes = asset_prices[
                asset_prices["account"] == self.price_account
            ]
            quotes = quotes[quotes["ticker"].isin({op.ticker for op in ops})]
            if "source" in quotes:
                quotes = quotes[quotes["source"] == "manual"]
            dates = pd.to_datetime(quotes["date"])
            quotes = quotes[dates.dt.date <= (self.as_of or date.today())]
            if not quotes.empty:
                if (
                    not quotes["currency"].eq("EUR").all()
                    or not (
                        pd.to_numeric(quotes["price"], errors="coerce") > 0
                    ).all()
                ):
                    raise ValueError(f"{self.label}: invalid EUR quote")
                months = pd.to_datetime(quotes["date"]).dt.to_period("M")
                if (
                    quotes.assign(month=months)
                    .duplicated(["ticker", "month"])
                    .any()
                ):
                    raise ValueError(f"{self.label}: overlapping quotes")
        return ops, compute_positions(
            ops,
            asset_prices=quotes,
            snapshot_dates=month_end_dates(ops, as_of=self.as_of),
        )
