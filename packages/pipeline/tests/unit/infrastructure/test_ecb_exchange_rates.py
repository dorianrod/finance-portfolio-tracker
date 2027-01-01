"""Fiat rates must be traceable and never look ahead."""

from datetime import date

import pytest

from src.infrastructure import ecb_exchange_rates as rates


def test_last_available_rate_is_saved_once(monkeypatch):
    def download(url):
        assert "D.USD.EUR.SP00.A" in url
        assert "endPeriod=2024-01-07" in url
        return (
            "TIME_PERIOD,CURRENCY,CURRENCY_DENOM,OBS_STATUS,OBS_VALUE\n"
            "2024-01-05,USD,EUR,A,1.1234\n"
            "2024-01-04,USD,EUR,A,1.2345\n"
        )

    monkeypatch.setattr(rates, "download", download)
    fill = dict(currency="USD", currency_per_eur="", fx_source="")
    rates.fill_exchange_rate(fill, date(2024, 1, 7))
    assert fill["currency_per_eur"] == "1.1234"
    assert fill["fx_source"].startswith("ECB 2024-01-05 https://")
    monkeypatch.setattr(rates, "download", lambda url: pytest.fail(url))
    rates.fill_exchange_rate(fill, date(2024, 1, 7))
    eur = dict(currency="EUR", currency_per_eur="", fx_source="")
    rates.fill_exchange_rate(eur, date(2024, 1, 7))
    assert eur["currency_per_eur"] == "1"


@pytest.mark.parametrize(
    "row",
    [
        "",
        "2024-01-08,USD,EUR,A,1.1234",
        "2024-01-05,USD,EUR,A,0",
        "2024-01-05,GBP,EUR,A,1.2",
    ],
)
def test_bad_publication_does_not_invent_rate(monkeypatch, row):
    monkeypatch.setattr(
        rates,
        "download",
        lambda url: (
            "TIME_PERIOD,CURRENCY,CURRENCY_DENOM,OBS_STATUS,OBS_VALUE\n" + row
        ),
    )
    fill = dict(currency="USD", currency_per_eur="", fx_source="")
    with pytest.raises(ValueError):
        rates.fill_exchange_rate(fill, date(2024, 1, 7))
    assert fill["currency_per_eur"] == ""
