"""PortfolioErrorDetector: consolidates every data-quality check into one
ErrorCollector.
"""

from dataclasses import dataclass
from datetime import date

import pandas as pd

from src.application.broker_data_collector import ParseFailure
from src.domain.errors import ErrorCollector
from src.domain.models import Position
from src.ports.asset_prices import AssetPriceRepository


@dataclass
class PortfolioErrorDetector:
    """Runs every known data-quality check: broker files that failed to
    parse, unresolved tickers, missing monthly prices, and missing EUR/CCY
    exchange rates.
    """

    asset_price_repo: AssetPriceRepository
    broker_priced_accounts: frozenset[str] = frozenset()

    def detect(
        self,
        asset_prices: pd.DataFrame,
        positions: list[Position],
        parse_failures: list[ParseFailure],
    ) -> ErrorCollector:
        errors = ErrorCollector()
        self._add_parse_failures(errors, parse_failures)
        self._add_ticker_map_errors(errors)
        self._add_missing_price_warnings(errors, asset_prices, positions)
        self._add_missing_currency_warnings(errors, asset_prices)
        self._add_missing_fx_warnings(errors, asset_prices)
        self._add_manual_override_conflict_errors(errors, asset_prices)
        return errors

    def _add_parse_failures(
        self, errors: ErrorCollector, parse_failures: list[ParseFailure]
    ) -> None:
        for failure in parse_failures:
            errors.add(
                source="main",
                level="error",
                type="parsing_error",
                name=failure.label,
                message=failure.message,
            )

    def _add_ticker_map_errors(self, errors: ErrorCollector) -> None:
        # Unresolved ticker (from fetch_prices ticker_map_error.csv)
        for (
            _,
            row,
        ) in self.asset_price_repo.load_ticker_map_errors().iterrows():
            errors.add(
                source="fetch_prices",
                level="error",
                type="unresolved_ticker",
                isin=row.get("isin", ""),
                ticker=row.get("ticker", "") or row.get("key", ""),
                name=row.get("name", ""),
                message=(
                    f"Yahoo Finance symbol not found for"
                    f" '{row.get('key', '')}' — add a yahoo_symbol/ticker"
                    " row for it in the allocations xlsx (see"
                    " allocation-update skill)"
                ),
            )

    def _add_missing_price_warnings(
        self,
        errors: ErrorCollector,
        asset_prices: pd.DataFrame,
        positions: list[Position],
    ) -> None:
        # Holdings without an ISIN (e.g. spot metals) use their ticker.
        # Index both columns because price rows can have both keys.
        months: dict[tuple[str, str], set[tuple[int, int]]] = {}
        cutoff = max(
            (p.snapshot_date for p in positions), default=date.today()
        )
        if "date" in asset_prices.columns:
            dates = pd.to_datetime(asset_prices["date"], errors="coerce")
            accounts = asset_prices.get(
                "account", pd.Series("", index=asset_prices.index)
            ).fillna("")
            for column in ("isin", "ticker"):
                if column not in asset_prices.columns:
                    continue
                for stamp, raw, account in zip(
                    dates, asset_prices[column], accounts, strict=True
                ):
                    if pd.isna(stamp) or pd.isna(raw):
                        continue
                    if account and stamp.date() > cutoff:
                        continue
                    asset = str(raw).strip()
                    if asset:
                        months.setdefault((asset, account), set()).add(
                            (stamp.year, stamp.month)
                        )

        seen_missing: set[tuple[str, str, int, int]] = set()
        for pos in positions:
            symbol = pos.isin or pos.ticker
            if not symbol:
                continue
            target = (pos.snapshot_date.year, pos.snapshot_date.month)
            scope = (
                pos.account
                if pos.account in self.broker_priced_accounts
                else ""
            )
            key = (symbol, scope, *target)
            if key in seen_missing:
                continue
            available = months.get((symbol, scope), set())
            if target not in available:
                seen_missing.add(key)
                prior_months = sorted(ym for ym in available if ym < target)
                fallback_msg = (
                    f"last_price = last known price from"
                    f" {prior_months[-1][0]}-{prior_months[-1][1]:02d} used"
                    if prior_months
                    else "last_price = avg_buy_price used"
                )
                errors.add(
                    source="main",
                    level="warning",
                    type="missing_price",
                    date=f"{pos.snapshot_date.year}-{pos.snapshot_date.month:02d}",
                    account=pos.account,
                    isin=pos.isin or "",
                    ticker=pos.ticker or "",
                    name=pos.name or "",
                    message=(
                        f"No price for {symbol}"
                        f" ({pos.name or pos.ticker or '?'})"
                        f" in {pos.snapshot_date.year}"
                        f"-{pos.snapshot_date.month:02d}"
                        f" — {fallback_msg}"
                    ),
                )

    def _add_missing_currency_warnings(
        self, errors: ErrorCollector, asset_prices: pd.DataFrame
    ) -> None:
        if asset_prices.empty or "currency" not in asset_prices.columns:
            return

        missing_currency = asset_prices[
            asset_prices["isin"].notna()
            & (asset_prices["isin"] != "")
            & (
                asset_prices["currency"].isna()
                | (asset_prices["currency"].astype(str).str.strip() == "")
                | (
                    asset_prices["currency"]
                    .astype(str)
                    .str.strip()
                    .str.lower()
                    == "nan"
                )
            )
        ]

        seen_currency: set[tuple[str, int, int]] = set()
        for _, _row in missing_currency.iterrows():
            _d = pd.to_datetime(str(_row.get("date", "")), errors="coerce")
            if pd.isna(_d):
                continue
            key_currency = (
                str(_row["isin"]),
                int(_d.year),
                int(_d.month),
            )
            if key_currency in seen_currency:
                continue
            seen_currency.add(key_currency)
            errors.add(
                source="main",
                level="warning",
                type="missing_currency",
                date=f"{_d.year}-{_d.month:02d}",
                isin=str(_row["isin"]),
                ticker=str(_row.get("ticker", "") or ""),
                name=str(_row.get("name", "") or ""),
                message=(
                    "Currency missing for"
                    f" {_row.get('name', _row['isin'])}"
                    f" in {_d.year}-{_d.month:02d}"
                    " — price_eur cannot be trusted; add currency in the"
                    " allocation row or generated price file"
                ),
            )

    def _add_manual_override_conflict_errors(
        self, errors: ErrorCollector, asset_prices: pd.DataFrame
    ) -> None:
        # A manual override in others/ and a fetched price in generated/
        # covering the same (key, month): PriceLookup resolves this by
        # last-row-wins (see get_row/get_row_or_latest), so the manual
        # override silently shadows the real fetched price with no visible
        # sign of it — an asset can then stay frozen at its override price
        # for months after Yahoo starts returning real quotes for it.
        required_columns = {"date", "isin", "source"}
        if asset_prices.empty or not required_columns <= set(
            asset_prices.columns
        ):
            return

        if "account" in asset_prices:
            asset_prices = asset_prices[
                asset_prices["account"].fillna("") == ""
            ]
        ticker_source = (
            asset_prices["ticker"]
            if "ticker" in asset_prices.columns
            else pd.Series(index=asset_prices.index, dtype=str)
        )
        df = asset_prices[
            asset_prices["isin"].notna() | ticker_source.notna()
        ].copy()
        isin = df["isin"].astype(str).str.strip()
        ticker = df.get("ticker", pd.Series(index=df.index, dtype=str))
        ticker = ticker.astype(str).str.strip()
        df["_key"] = isin.where(isin.ne("") & isin.ne("nan"), ticker)
        df = df[df["_key"].ne("") & df["_key"].ne("nan")]

        dates = pd.to_datetime(df["date"], errors="coerce")
        df = df[dates.notna()]
        dates = dates.loc[df.index]

        seen: set[tuple[str, int, int]] = set()
        for (key, yr, mo), grp in df.groupby(
            [df["_key"], dates.dt.year, dates.dt.month]
        ):
            if not {"generated", "manual"} <= set(grp["source"]):
                continue
            year = int(str(yr))
            month = int(str(mo))
            key_tuple = (str(key), year, month)
            if key_tuple in seen:
                continue
            seen.add(key_tuple)
            row = grp.iloc[-1]
            errors.add(
                source="main",
                level="error",
                type="manual_price_override_conflict",
                date=f"{year}-{month:02d}",
                isin=str(row.get("isin", "") or ""),
                ticker=str(row.get("ticker", "") or ""),
                name=str(row.get("name", "") or ""),
                message=(
                    "Manual price override in asset_prices/others/ silently"
                    f" shadows a fetched price for {row.get('name', key)}"
                    f" in {year}-{month:02d} — remove the override row"
                    " or set its date_to so the fetched price is used"
                ),
            )

    def _add_missing_fx_warnings(
        self, errors: ErrorCollector, asset_prices: pd.DataFrame
    ) -> None:
        # Missing EUR price (no exchange rate available to convert)
        if not asset_prices.empty and "price_eur" in asset_prices.columns:
            missing_eur = asset_prices[
                asset_prices["price_eur"].isna()
                & asset_prices["isin"].notna()
                & (asset_prices["isin"] != "")
                & asset_prices["currency"].notna()
                & (asset_prices["currency"].astype(str).str.strip() != "")
                & (
                    asset_prices["currency"]
                    .astype(str)
                    .str.strip()
                    .str.lower()
                    != "nan"
                )
            ]
            seen_eur: set[tuple[str, int, int]] = set()
            for _, _row in missing_eur.iterrows():
                _d = pd.to_datetime(str(_row.get("date", "")), errors="coerce")
                if pd.isna(_d):
                    continue
                key_eur = (str(_row["isin"]), int(_d.year), int(_d.month))
                if key_eur in seen_eur:
                    continue
                seen_eur.add(key_eur)
                errors.add(
                    source="main",
                    level="warning",
                    type="missing_fx_rate",
                    date=f"{_d.year}-{_d.month:02d}",
                    isin=str(_row["isin"]),
                    ticker=str(_row.get("ticker", "") or ""),
                    name=str(_row.get("name", "") or ""),
                    message=(
                        "EUR/"
                        f"{_row.get('currency', '?')} exchange rate not found"
                        f" for {_row.get('name', _row['isin'])}"
                        f" in {_d.year}-{_d.month:02d}"
                        f" — price_eur not computed"
                    ),
                )
