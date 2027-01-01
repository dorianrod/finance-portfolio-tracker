"""ECB reference rates for converting fiat amounts to euros."""

import csv
import re
from datetime import date, timedelta
from decimal import Decimal
from urllib.request import urlopen


def download(url: str) -> str:
    with urlopen(url, timeout=15) as response:
        return response.read().decode("utf-8-sig")


def positive(value: str) -> Decimal:
    result = Decimal(value)
    if not result.is_finite() or result <= 0:
        raise ValueError(f"Invalid reference value: {value}")
    return result


def ecb(
    currency: str, start: date, end: date
) -> tuple[dict[date, Decimal], str]:
    if not re.fullmatch("[A-Z]{3}", currency):
        raise ValueError(f"Invalid currency: {currency}")
    url = (
        "https://data-api.ecb.europa.eu/service/data/EXR/"
        f"D.{currency}.EUR.SP00.A?startPeriod={start}&endPeriod={end}"
        "&format=csvdata"
    )
    rates = {}
    for row in csv.DictReader(download(url).splitlines()):
        day = date.fromisoformat(row["TIME_PERIOD"])
        if (
            row["CURRENCY"] != currency
            or row["CURRENCY_DENOM"] != "EUR"
            or row["OBS_STATUS"] != "A"
            or day in rates
            or not start <= day <= end
        ):
            raise ValueError(f"Unexpected ECB observation for {currency}")
        rates[day] = positive(row["OBS_VALUE"])
    return rates, url


def fill_exchange_rate(fill: dict[str, str], day: date) -> None:
    if fill["currency_per_eur"] or fill["fx_source"]:
        if not (fill["currency_per_eur"] and fill["fx_source"]):
            raise ValueError("Incomplete exchange rate or source")
        return
    currency = fill["currency"]
    if currency == "EUR":
        fill.update(currency_per_eur="1", fx_source="EUR")
        return
    rates, url = ecb(currency, day - timedelta(days=6), day)
    if not rates:
        raise ValueError(f"No recent ECB rate for {currency} on {day}")
    stamp = max(rates)
    fill.update(
        currency_per_eur=str(rates[stamp]), fx_source=f"ECB {stamp} {url}"
    )
    print(f"ECB {stamp} for {day}: 1 EUR = {rates[stamp]} {currency}")
