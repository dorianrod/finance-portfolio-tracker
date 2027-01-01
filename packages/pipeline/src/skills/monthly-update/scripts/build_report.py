"""Generate a localized HTML report from a completed pipeline run."""

import argparse
import csv
import json
import re
from collections import Counter, defaultdict
from datetime import date, timedelta
from decimal import Decimal
from html import escape
from itertools import pairwise
from pathlib import Path
from string import Formatter, Template
from tempfile import NamedTemporaryFile

ENGLISH_MONTHS = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]
ZERO = Decimal(0)
CENT = Decimal("0.01")
TEMPLATE = Path(__file__).resolve().parents[1] / "assets" / "report.html"


def read(path, optional=False):
    if optional and not path.exists():
        return []
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def number(value):
    n = Decimal(value)
    if not n.is_finite():
        raise ValueError(f"Invalid amount {value!r}")
    return n


class ReportLanguage:
    """Translate only report copy. Portfolio data remains literal."""

    def __init__(self, language="en", catalog=None):
        if not re.fullmatch(r"[a-z]{2,3}(?:-[a-zA-Z0-9]+)*", language):
            raise ValueError(f"Invalid language tag: {language}")
        self.code = language
        if language != "en" and catalog is None:
            catalog = TEMPLATE.with_name(f"report.{language}.json")
        self.config = (
            json.loads(catalog.read_text(encoding="utf-8")) if catalog else {}
        )
        if catalog and self.config["language"] != language:
            raise ValueError("The translation language does not match")
        self.months = self.config.get("months", ENGLISH_MONTHS)
        self.short = self.config.get(
            "short_months", [m[:3] for m in self.months]
        )
        if len(self.months) != 12 or len(self.short) != 12:
            raise ValueError("Expected 12 month names and abbreviations")
        # These formats are interpolated into both text and attributes.
        if catalog:
            for key in (
                "decimal",
                "thousands",
                "date_format",
                "percent",
                "euro",
            ):
                value = self.config[key]
                if value != escape(value):
                    raise ValueError(f"Unsafe format: {key}")
            for key, symbol in (("percent", "%"), ("euro", "€")):
                if (
                    self.config[key].replace("{value}", "").strip() != symbol
                    or self.config[key].count("{value}") != 1
                ):
                    raise ValueError(f"Invalid format: {key}")
        self.messages = self.config["messages"] if catalog else None

    def text(self, source, **values):
        if self.messages is None:
            return source.format(**values)
        translated = self.messages[source]
        fields = {
            field
            for _, field, _, _ in Formatter().parse(translated)
            if field is not None
        }
        if not translated.strip() or fields != values.keys():
            raise ValueError(f"Invalid translation for {source!r}")
        return translated.format(**values)

    def template(self):
        source = TEMPLATE.read_text(encoding="utf-8")
        source = source.replace('lang="en"', f'lang="{self.code}"')
        # Escape translated copy before substituting the calculated values.
        return Template(
            re.sub(
                r"\[\[(.*?)\]\]",
                lambda m: escape(self.text(m[1])).replace("$", "$$"),
                source,
            )
        )

    def day(self, day):
        if "date_format" in self.config:
            return day.strftime(self.config["date_format"])
        return f"{day.day:02d} {ENGLISH_MONTHS[day.month - 1][:3]} {day.year}"

    def fmt(self, value, signed=False, digits=2):
        if value is None:
            return "—"
        sign = "+" if signed and value > 0 else ""
        text = f"{value:,.{digits}f}".translate(
            str.maketrans(
                {
                    ",": self.config.get("thousands", ","),
                    ".": self.config.get("decimal", "."),
                    "-": "−",
                }
            )
        )
        return sign + text

    def euro(self, value, signed=False, digits=2):
        if value is None:
            return "—"
        text = self.fmt(value, signed, digits)
        if "euro" in self.config:
            return self.config["euro"].format(value=text)
        sign = text[:1] if text.startswith(("+", "−")) else ""
        return sign + "€" + text[len(sign) :]

    def percent(self, value, signed=False):
        return self.config.get("percent", "{value}%").format(
            value=self.fmt(value, signed)
        )

    def pct(self, value, base):
        if value is None or not base or base <= 0:
            return "—"
        return self.percent(100 * value / base, True)


def tone(value):
    if not value:
        return ""
    return "positive" if value > 0 else "negative"


def unique(rows, key):
    result = {}
    for row in rows:
        k = row[key]
        if k in result:
            raise ValueError(f"Duplicate in {key} ({k})")
        result[k] = row
    return result


def annual_chart(lang, history, target):
    series = []
    for before, after in pairwise(history):
        if after.year != target.year:
            continue
        if before != after.replace(day=1) - timedelta(days=1):
            continue
        row = history[after]
        gain = (
            number(row["total_value"])
            - number(history[before]["total_value"])
            - number(row["cash_delta"])
        )
        series.append((after, gain))
    if not series or series[-1][0] != target:
        return escape(lang.text("Not enough history to rank this month.")), ""
    peak = max(abs(g) for _, g in series) or 1
    current = series[-1][1]
    rank = 1 + sum(g > current for _, g in series)
    label = str(rank)
    if lang.code == "fr":
        label += "ᵉʳ" if rank == 1 else "ᵉ"
    bars = []
    for day, gain in series:
        height = float(abs(gain) / peak) * 46
        active = "current" if day == target else ""
        bars.append(
            f'<li class="{tone(gain)} {active}" '
            f'title="{lang.day(day)} · {lang.euro(gain, True)}">'
            f'<span><i style="height:{height:.2f}%"></i></span>'
            f"<b>{escape(lang.short[day.month - 1])}</b>"
            f"<small>{lang.fmt(gain, True, 0)}</small></li>"
        )
    ranked = escape(
        lang.text(
            "{month} ranks {rank} of {count} in {year} by gain in euros. "
            "Figures are rounded to the nearest euro.",
            month=lang.months[target.month - 1],
            rank=label,
            count=len(series),
            year=target.year,
        )
    )
    return ranked, "".join(bars)


def accounts(
    lang, output, target, previous, positions, labels, totals, warnings
):
    balances = defaultdict(Decimal)
    for row in positions:
        balances[row["account"], row["snapshot_date"]] += number(
            row["total_value"]
        )
    flows = unique(
        [
            r
            for r in read(
                output / "saving_capacity_by_account.csv",
                optional=not previous,
            )
            if r["snapshot_date"] == target
        ],
        "account",
    )
    keys = {k for k, _ in balances} | flows.keys()
    rows = []
    for key in sorted(keys, key=lambda k: (-balances[k, target], k)):
        new = balances[key, target]
        old = balances[key, previous] if previous else None
        flow = gain = change = None
        if old is not None:
            change = new - old
            if key in flows:
                flow = number(flows[key]["savings_delta"])
                gain = number(flows[key]["perf_delta"])
                if abs(flow + gain - change) > CENT:
                    warnings.append(
                        lang.text(
                            "Check the discrepancy for {account}.", account=key
                        )
                    )
            else:
                warnings.append(
                    lang.text("Missing cash flows for {account}.", account=key)
                )
        if not any((old, new, flow, gain)):
            continue
        name = escape(labels.get(key) or key)
        cells = "".join(
            f'<td class="{tone(x) if i > 1 else ""}">'
            f"{lang.euro(x, i > 1)}</td>"
            for i, x in enumerate([old, new, change, flow, gain])
        )
        rows.append(f'<tr><th scope="row">{name}</th>{cells}</tr>')
    if previous:
        for field, expected in zip(
            ("savings_delta", "perf_delta"), totals[-2:], strict=True
        ):
            actual = sum(number(r[field]) for r in flows.values())
            if abs(actual - expected) > CENT:
                warnings.append(
                    lang.text(
                        "Account details differ from the total by "
                        "{amount} ({field}).",
                        amount=lang.euro(actual - expected, True),
                        field=field,
                    )
                )
    footer = "".join(
        f"<td>{lang.euro(x, i > 1)}</td>" for i, x in enumerate(totals)
    )
    leaders = sorted(
        (
            (number(r["perf_delta"]), labels.get(k) or k)
            for k, r in flows.items()
            if previous and number(r["perf_delta"])
        ),
        key=lambda pair: abs(pair[0]),
        reverse=True,
    )[:3]
    highlights = " · ".join(
        f"{escape(k)} {lang.euro(g, True)}" for g, k in leaders
    )
    return "".join(rows), footer, highlights


def securities(lang, positions, operations, today, previous, labels):
    def key(r):
        return r["account"], r["isin"] or r["ticker"]

    def quotes(day):
        return {
            key(r): r
            for r in positions
            if r["snapshot_date"] == day
            and key(r)[1]
            and number(r["quantity"]) != 0
        }

    before, after = quotes(previous), quotes(today)
    traded = {
        key(r)
        for r in operations
        if key(r)[1] and r["operation_type"] in ("BUY", "SELL")
    }
    drivers, alerts = [], []
    for k in sorted(before.keys() & after.keys()):
        old, new = before[k], after[k]
        account = labels.get(k[0]) or k[0]
        name = new["name"] or k[1]
        if new["ticker"] and new["ticker"] not in name.split():
            name += " · " + new["ticker"]
        start, end = [
            number(r["last_price"]) if r["last_price"] else None
            for r in (old, new)
        ]
        if not start or not end:
            continue
        rate = lang.pct(end - start, start)
        if abs(end - start) > start / 10:
            alerts.append(
                f"{name} ({account}) · {lang.fmt(start, digits=4)}"
                f" → {lang.euro(end, digits=4)} ({rate})"
            )
        if (
            k in traded
            or (k[0], new["ticker"]) in traded
            or number(old["quantity"]) != number(new["quantity"])
        ):
            continue
        impact = number(new["total_value"]) - number(old["total_value"])
        drivers.append((impact, name, account, rate))
    drivers.sort(reverse=True)
    top = [d for d in drivers if d[0] > 0][:6]
    bottom = [d for d in reversed(drivers) if d[0] < 0][:4]
    scale = max((abs(d[0]) for d in drivers), default=0) or 1
    lines = []
    for amount, name, account, rate in top + bottom:
        width = abs(amount) * 100 / scale
        lines.append(
            f'<tr class="{tone(amount)}"><th scope="row">{escape(name)}'
            f"<small>{escape(account)}</small></th><td>{rate}</td>"
            f'<td class="meter"><i style="width:{width:.2f}%"></i></td>'
            f"<td>{lang.euro(amount, True)}</td></tr>"
        )
    if not lines:
        empty = escape(lang.text("No comparable holdings."))
        lines.append(f'<tr><td colspan="4">{empty}</td></tr>')
    caption = escape(
        lang.text(
            "Comparable positions at period end: {same} of {total}. "
            "Opened: {opened}. Closed: {closed}.",
            same=len(drivers),
            total=len(after),
            opened=len(after.keys() - before.keys()),
            closed=len(before.keys() - after.keys()),
        )
        if previous
        else lang.text("First available observation.")
    )
    return "".join(lines), caption, alerts, after


def items(lines):
    return "".join(f"<li>{escape(text)}</li>" for text in lines)


def checks(lang, data, target, holdings, warnings):
    output = data / "output"
    errors = read(output / "errors.csv")
    for row in errors:
        warnings.append(
            " · ".join(
                filter(
                    None,
                    (
                        row["level"],
                        row["type"],
                        row["date"],
                        row["account"],
                        row["isin"] or row["ticker"],
                        row["message"],
                    ),
                )
            )
        )
    lines = [
        lang.text("Calculation log · alerts: {count}.", count=len(errors))
        if errors
        else lang.text("Calculation log · no errors or warnings.")
    ]
    month = target.isoformat()[:7]
    prices = read(
        data / f"input/asset_prices/generated/{month}.csv", optional=True
    )
    manual = read(output / "manual_price_overrides.csv", optional=True)
    dates = Counter()
    manual_count = 0
    for r in holdings.values():
        scoped = r.get("account_category") == "commodities"
        hits = [
            p
            for p in prices
            if not scoped
            and p["price_eur"]
            and (
                (r["isin"] and p["isin"] == r["isin"])
                or (r["ticker"] and p["ticker"] == r["ticker"])
            )
        ]
        if not hits and r["ticker"]:
            overrides = [
                p
                for p in manual
                if p["ticker"] == r["ticker"]
                and p.get("account", "") == (r["account"] if scoped else "")
                and p["currency"] == "EUR"
                and p["date_from"][:7] <= month
                and (not p["date_to"] or p["date_to"][:7] >= month)
            ]
            if (
                len(overrides) == 1
                and r["last_price"]
                and abs(
                    number(overrides[0]["price"]) - number(r["last_price"])
                )
                < CENT
            ):
                manual_count += 1
                price = overrides[0]
                stamp = date.fromisoformat(price["date_from"])
                lines.append(
                    f"{r['name']} ({r['ticker']}) · "
                    + lang.text(
                        "{quantity} units · {amount}. Manual price "
                        "dated {date}.",
                        quantity=lang.fmt(number(r["quantity"]), digits=6),
                        amount=lang.euro(number(r["total_value"])),
                        date=lang.day(stamp),
                    )
                )
                if price["date_from"] > target.isoformat():
                    warnings.append(
                        lang.text(
                            "Price after the cutoff for {name}.",
                            name=r["name"],
                        )
                    )
                continue
        if len(hits) == 1 and hits[0]["date"]:
            stamp = date.fromisoformat(hits[0]["date"])
            dates[stamp] += 1
            if stamp > target or stamp.isoformat()[:7] != month:
                warnings.append(
                    lang.text(
                        "Price outside the reporting period for {name}.",
                        name=r["name"],
                    )
                )
    for stamp, count in sorted(dates.items()):
        lines.append(
            lang.text("One holding priced on {date}.", date=lang.day(stamp))
            if count == 1
            else lang.text(
                "{count} holdings priced on {date}.",
                count=count,
                date=lang.day(stamp),
            )
        )
    missing = len(holdings) - sum(dates.values()) - manual_count
    if missing:
        warnings.append(
            lang.text(
                "Holdings without a known price date: {count}.", count=missing
            )
        )
    coverage = read(output / "fund_holdings_coverage.csv", optional=True)
    current = [r for r in coverage if r["as_of_date"] == target.isoformat()]
    if current and current[-1]["fund_coverage_pct"]:
        lines.append(
            lang.text(
                "Fund holdings · tier A or B sources cover {share} "
                "of fund value.",
                share=lang.percent(number(current[-1]["fund_coverage_pct"])),
            )
        )
    else:
        lines.append(lang.text("Fund coverage unavailable for this date."))
    book = max(
        (data / "input/allocations").glob(f"{month}-*.xlsx"), default=None
    )
    if book:
        lines.append(lang.text("Monthly workbook · {file}", file=book.name))
    else:
        warnings.append(lang.text("No allocation workbook for this month."))
    return items(lines)


def build(data, target, notes, lang):
    output = data / "output"
    (snapshot,) = read(output / "portfolio_snapshot.csv")
    history = dict(
        sorted(
            (date.fromisoformat(k), v)
            for k, v in unique(
                read(output / "portfolio_history.csv"), "snapshot_date"
            ).items()
        )
    )
    today = target.isoformat()
    if snapshot["snapshot_date"] != today or max(history) != target:
        raise ValueError("Snapshot or history date does not match cutoff")
    total = number(snapshot["total_value"])
    if total != number(history[target]["total_value"]):
        raise ValueError("Snapshot and history totals differ")
    prior = target.replace(day=1) - timedelta(days=1)
    previous = prior.isoformat() if prior in history else None
    old = change = flow = gain = None
    warnings = []
    if previous:
        old = number(history[prior]["total_value"])
        change = total - old
        flow = number(history[target]["cash_delta"])
        gain = change - flow
        injected = number(history[target]["net_cash_injected"]) - number(
            history[prior]["net_cash_injected"]
        )
        if abs(injected - flow) > CENT:
            warnings.append(
                lang.text(
                    "Cash flows differ from cumulative net contributions."
                )
            )
    else:
        warnings.append(
            lang.text(
                "No prior month-end snapshot. Monthly change is unavailable."
            )
        )
    positions = [
        r
        for r in read(output / "positions.csv")
        if r["snapshot_date"] in (previous, today)
    ]
    for day, expected in ((previous, old), (today, total)):
        if day and expected is not None:
            actual = sum(
                number(r["total_value"])
                for r in positions
                if r["snapshot_date"] == day
            )
            if abs(actual - expected) > CENT:
                warnings.append(
                    lang.text(
                        "Positions differ from the snapshot by {amount} "
                        "on {date}.",
                        amount=lang.euro(actual - expected, True),
                        date=lang.day(date.fromisoformat(day)),
                    )
                )
    labels = {
        r["account"]: r["label"]
        for r in read(data / "input/account_groups.csv", optional=True)
    }
    totals = (old, total, change, flow, gain)
    rows, footer, highlights = accounts(
        lang, output, today, previous, positions, labels, totals, warnings
    )
    operations = [
        r
        for r in read(output / "operations.csv")
        if prior.isoformat() < r["date"][:10] <= today
    ]
    lines, caption, alerts, holdings = securities(
        lang, positions, operations, today, previous, labels
    )
    controls = checks(lang, data, target, holdings, warnings)
    rank, chart = annual_chart(lang, history, target)
    income = sum(
        (
            number(r["total_amount"])
            for r in operations
            if r["operation_type"] in ("DIVIDEND", "INTEREST")
            and r["currency"] == "EUR"
        ),
        ZERO,
    )
    tri = snapshot["tri"]
    return lang.template().substitute(
        month=escape(lang.months[target.month - 1]),
        year=target.year,
        date=lang.day(target),
        prior=lang.day(prior),
        total=lang.euro(total),
        old=lang.euro(old),
        delta=lang.euro(change, True),
        change=lang.pct(change, old),
        flow=lang.euro(flow, True),
        gain=lang.euro(gain, True),
        ratio=lang.pct(gain, old),
        latent=lang.euro(number(snapshot["unrealized_gain"]), True),
        tri=lang.percent(number(tri)) if tri else "—",
        income=lang.euro(income),
        accounts=rows,
        highlights=highlights,
        footer=footer,
        rank=rank,
        chart=chart,
        drivers=lines,
        caption=caption,
        checks=controls,
        alerts=items(
            alerts
            or [lang.text("No comparable price changed by more than 10%.")]
        ),
        notes=items(notes or [lang.text("No additional notes.")]),
        warnings=items(warnings),
        status=escape(
            lang.text("Needs review")
            if warnings
            else lang.text("Totals reconciled")
        ),
        state="review" if warnings else "ok",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--as-of", type=date.fromisoformat, required=True)
    parser.add_argument("--note", action="append", default=[])
    parser.add_argument("--language", default="en", help="Report language tag")
    parser.add_argument("--translations", type=Path, help="Local JSON catalog")
    args = parser.parse_args()
    lang = ReportLanguage(args.language, args.translations)
    html = build(args.data_dir, args.as_of, args.note, lang)
    dest = args.data_dir / "output/updates" / f"{args.as_of}.html"
    dest.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=dest.parent, delete=False) as tmp:
        tmp.write(html.encode("utf-8"))
    Path(tmp.name).replace(dest)
    print(dest.resolve())


if __name__ == "__main__":
    main()
