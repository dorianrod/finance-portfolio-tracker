"""Direct commodity accounts share a format across providers."""

from datetime import date
from unittest.mock import Mock

import pandas as pd
import pytest

from src.application.fetch_prices import FetchPricesUseCase
from src.application.portfolio_error_detector import PortfolioErrorDetector
from src.domain.reporting.cash import cash_snapshot
from src.infrastructure.csv_asset_price_repository import (
    CsvAssetPriceRepository,
)
from src.infrastructure.csv_broker_operations_reader import (
    CsvBrokerOperationsReader,
)
from src.infrastructure.file_broker_loader_source import FileBrokerLoaderSource

JAN = date(2024, 1, 31)
FEB = date(2024, 2, 29)
HEADER = (
    "date,ticker,side,units,price,traded,fee,total,currency,"
    "currency_per_eur,fx_source"
)


def read(data, cutoff=FEB):
    return CsvBrokerOperationsReader(data / "input", cutoff).read_all()


@pytest.fixture
def data(tmp_path):
    metals = tmp_path / "input/brokers/commodities/vault"
    metals.mkdir(parents=True)
    (metals / "account-statement.csv").write_text(
        "Type,Completed Date,Amount,Fee,Currency,State,Balance\n"
        "Exchange,2024-01-15 12:00:00,0.101,0.001,DEMO1,COMPLETED,0.100\n"
        "Exchange,2024-01-17 11:00:00,1,0,DEMO1,REVERTED,0.100\n"
    )
    (metals / "confirmations.csv").write_text(
        "date,ticker,side,units,price,traded,fee,total,currency,"
        "currency_per_eur,fx_source\n"
        "2024-01-15 12:00:00,DEMO1,BUY,0.100,2000,200,2,202,USD,1.01,demo\n"
    )
    return tmp_path


def test_import_matches_net_units_and_charges_fee_once(data):
    inputs = data / "input"
    prices = inputs / "asset_prices"
    others = prices / "others"
    others.mkdir(parents=True)
    (others / "demo.csv").write_text(
        "name,ticker,isin,price,currency,date_from,date_to,account\n"
        "Demo metal,DEMO1,,1900,EUR,2024-01-31,2024-01-31,vault_commodities\n"
    )
    repo = CsvAssetPriceRepository(
        prices / "generated", others, prices / "map", prices / "errors"
    )
    assert repo.load_manual_price_keys() == set()
    quotes = repo.load_all()
    assert quotes.iloc[0]["isin"] is None
    cutoff = date(2024, 2, 29)
    (loader,) = FileBrokerLoaderSource(inputs, cutoff).discover()
    ops, positions = loader.load({}, quotes)
    assert ops == CsvBrokerOperationsReader(inputs, cutoff).read_all()
    assert all(op.name == "DEMO1" for op in ops)
    assert [op.total_amount for op in ops] == [200, -200]
    assert cash_snapshot(ops, as_of=cutoff)["cumulative_cash"].eq(0).all()
    jan, feb = positions
    assert (jan.quantity, jan.total_value, jan.unrealized_gain) == (
        0.1,
        190,
        -10,
    )
    assert feb.last_price == jan.last_price
    issues = (
        PortfolioErrorDetector(repo, frozenset({"vault_commodities"}))
        .detect(quotes, positions, [])
        .to_df()
    )
    assert issues["type"].tolist() == ["missing_price"]
    assert issues.iloc[0]["date"] == "2024-02"
    assert issues.iloc[0]["ticker"] == "DEMO1"


def test_reconcile_sale_and_reject_overlap(data):
    path = data / "input/brokers/commodities/vault"
    sale = path / "account-statement-next.csv"
    sale.write_text(
        "Type,Completed Date,Amount,Fee,Currency,State,Balance\n"
        "Exchange,2024-02-03 10:00:00,-0.05,0,DEMO1,COMPLETED,0.05\n"
    )
    with pytest.raises(ValueError, match="unmatched trades"):
        read(data)
    with (path / "confirmations.csv").open("a") as f:
        f.write(
            "2024-02-03 10:00:00,DEMO1,SELL,0.05,2400,120,1,119,EUR,1,demo\n"
        )
    assert len(read(data, JAN)) == 2
    ops = read(data)
    assert [r.total_amount for r in ops[-2:]] == [119, -119]
    (loader,) = FileBrokerLoaderSource(data / "input", FEB).discover()
    assert loader.load({}, pd.DataFrame())[1][-1].quantity == 0.05
    (path / "account-statement-again.csv").write_text(sale.read_text())
    with pytest.raises(ValueError, match="Duplicate trade"):
        read(data)
    assert not (data / "input/brokers/direct").exists()


def test_multiple_providers_and_nonmetal_without_statement(data):
    second = data / "input/brokers/commodities/other"
    second.mkdir()
    fills = second / "confirmations.csv"
    fills.write_text(
        HEADER + ",name\n"
        "2024-01-18,DEMO1,BUY,1,1900,1900,0,1900,EUR,,,Custom metal\n"
        "2024-01-19,CU,BUY,4,8,32,1,33,EUR,,,Copper\n"
    )
    ops = read(data, JAN)
    saved = fills.read_bytes()
    assert b",1,EUR,Copper" in saved
    assert ops == read(data, JAN)
    assert fills.read_bytes() == saved
    accounts = frozenset(op.account for op in ops)
    assert accounts == {"other_commodities", "vault_commodities"}
    fetch = FetchPricesUseCase(
        Mock(),
        Mock(),
        Mock(),
        Mock(),
        Mock(),
        Mock(),
        Mock(),
        broker_priced_accounts=accounts,
    )
    assert fetch._collect_assets(ops) == {}
    quotes = pd.DataFrame(
        [
            dict(
                ticker=ticker,
                price=price,
                account=account,
                currency="EUR",
                date=JAN,
                source=source,
                isin=None,
            )
            for ticker, price, account, source in [
                ("DEMO1", 100, "", "generated"),
                ("DEMO1", 1900, "vault_commodities", "manual"),
                ("DEMO1", 2100, "other_commodities", "manual"),
                ("CU", 10, "other_commodities", "manual"),
            ]
        ]
    )
    loaders = FileBrokerLoaderSource(data / "input", JAN).discover()
    # The workbook provides a default name. Explicit trade names win.
    ticker_map = {"DEMO1": {"name": "Demo metal"}}
    positions = [
        p for loader in loaders for p in loader.load(ticker_map, quotes)[1]
    ]
    assert {(p.account, p.name): p.total_value for p in positions} == {
        ("vault_commodities", "Demo metal"): 190,
        ("other_commodities", "Custom metal"): 2100,
        ("other_commodities", "Copper"): 40,
    }
    repo = Mock()
    repo.load_ticker_map_errors.return_value = pd.DataFrame()
    detector = PortfolioErrorDetector(repo, accounts)
    assert detector.detect(quotes, positions, []).to_df().empty
    missing = quotes[quotes["account"] != "vault_commodities"]
    errors = detector.detect(missing, positions, []).to_df()
    assert errors["account"].tolist() == ["vault_commodities"]
    assert errors["type"].tolist() == ["missing_price"]
    vault = next(
        loader for loader in loaders if loader.label.endswith("/vault")
    )
    assert vault.load({}, missing)[1][0].total_value == 200


def test_prevent_duplicate_legacy_ledger(data):
    folder = data / "input/brokers/direct"
    folder.mkdir()
    (folder / "vault_commodities.csv").touch()
    with pytest.raises(ValueError, match="Duplicate account"):
        read(data)


@pytest.mark.parametrize(
    "old,new",
    [
        ("BUY,0.100", "SELL,0.100"),
        ("BUY,0.100", "BUY,0.101"),
        (",2,202,", ",2,203,"),
        (",1.01,demo", ",,demo"),
    ],
)
def test_bad_trade_is_rejected_without_writing(data, old, new):
    fills = data / "input/brokers/commodities/vault/confirmations.csv"
    invalid = fills.read_text().replace(old, new)
    fills.write_text(invalid)
    with pytest.raises(ValueError):
        read(data)
    assert fills.read_text() == invalid


def test_future_valuation_is_not_used_or_counted(data):
    cutoff = date(2024, 1, 25)
    (loader,) = FileBrokerLoaderSource(data / "input", cutoff).discover()
    quotes = pd.DataFrame(
        [
            dict(
                ticker="DEMO1",
                price=3200,
                account="vault_commodities",
                currency="EUR",
                date=JAN,
                source="manual",
                isin=None,
            ),
        ]
    )
    _, positions = loader.load({}, quotes)
    assert positions[0].total_value == 200
    repo = Mock()
    repo.load_ticker_map_errors.return_value = pd.DataFrame()
    detector = PortfolioErrorDetector(repo, frozenset({"vault_commodities"}))
    assert detector.detect(quotes, positions, []).to_df()["type"].tolist() == [
        "missing_price"
    ]


def test_sell_all_leaves_no_position_or_cash(data):
    account = data / "input/brokers/commodities/vault"
    with (account / "confirmations.csv").open("a") as f:
        f.write("2024-02-02,DEMO1,SELL,0.1,2200,220,1,219,EUR,,\n")
    with (account / "account-statement.csv").open("a") as f:
        f.write("Exchange,2024-02-02,-0.1,0,DEMO1,COMPLETED,0\n")
    (loader,) = FileBrokerLoaderSource(data / "input", FEB).discover()
    ops, positions = loader.load({}, pd.DataFrame())
    assert [p.snapshot_date for p in positions] == [JAN]
    assert cash_snapshot(ops, as_of=FEB)["cumulative_cash"].eq(0).all()
