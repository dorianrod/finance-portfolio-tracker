"""Exercise the monthly report command with synthetic data."""

import ast
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = (
    Path(__file__).parents[2]
    / "src/skills/monthly-update/scripts/build_report.py"
)
DAY = "2024-01-31"
PREV = "2023-12-31"


@pytest.fixture
def portfolio(tmp_path):
    out = tmp_path / "output"
    out.mkdir()
    (out / "portfolio_snapshot.csv").write_text(
        f"snapshot_date,total_value,unrealized_gain,tri\n{DAY},210,-10,0\n"
    )
    (out / "portfolio_history.csv").write_text(
        "snapshot_date,total_value,cash_delta,net_cash_injected\n"
        f"{PREV},200,200,200\n{DAY},210,20,220\n"
    )
    (out / "positions.csv").write_text(
        "snapshot_date,account,name,isin,ticker,quantity,last_price,"
        "total_value\n"
        f"{PREV},A,Example & Co,,TEST,10,10,100\n"
        f"{DAY},A,Example & Co,,TEST,10,9,90\n"
        f"{PREV},B,New units,,BUY,10,10,100\n"
        f"{DAY},B,New units,,BUY,12,10,120\n"
    )
    (out / "operations.csv").write_text(
        "date,account,isin,ticker,operation_type,total_amount,currency\n"
        f"{DAY},B,,BUY,BUY,-20,EUR\n{DAY},B,,BUY,DEPOSIT,20,EUR\n"
    )
    (out / "saving_capacity_by_account.csv").write_text(
        "snapshot_date,account,savings_delta,perf_delta\n"
        f"{DAY},A,0,-10\n{DAY},B,20,0\n"
    )
    (out / "errors.csv").write_text(
        "level,type,date,account,isin,ticker,message\n"
    )
    return out


def render(
    out, cutoff=DAY, note="", language: str | None = "fr", translations=None
):
    return subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--data-dir",
            str(out.parent),
            "--as-of",
            cutoff,
            *(["--language", language] if language else []),
            *(["--translations", str(translations)] if translations else []),
            "--note",
            note,
        ],
        capture_output=True,
        text=True,
        check=True,
    )


def test_change_excludes_deposits_and_traded_lines(portfolio):
    result = render(portfolio, note="<script>alert(1)</script>")
    dest = portfolio / "updates" / f"{DAY}.html"
    assert Path(result.stdout.strip()) == dest
    html = dest.read_text()
    assert "+10,00 €" in html and "+20,00 €" in html
    assert "−10,00 €" in html and "−5,00 %" in html
    assert "Example &amp; Co" in html and "New units" not in html
    assert "&lt;script&gt;" in html and "<script>" not in html
    assert "1ᵉʳ sur 1" in html
    assert '<html lang="fr">' in html
    assert "Janvier 2024" in html and "31/01/2024" in html
    assert 'aria-label="Gains et pertes par mois en euros"' in html
    assert 'data-label="Principales contributions hors apports"' in html
    assert "Net contributions" not in html and "[[" not in html


def test_corrections_and_cutoff_protection(portfolio):
    render(portfolio, note="original")
    dest = portfolio / "updates" / f"{DAY}.html"
    older = dest.with_name(f"{PREV}.html")
    older.write_text("unchanged")
    render(portfolio, note="correction")
    content = dest.read_text()
    assert "correction" in content and "original" not in content
    assert older.read_text() == "unchanged"
    history = portfolio / "portfolio_history.csv"
    history.write_text(history.read_text().replace(DAY, "2024-01-30"))
    with pytest.raises(subprocess.CalledProcessError):
        render(portfolio)
    assert dest.read_text() == content


def test_no_prior_snapshot_and_warning(portfolio):
    history = portfolio / "portfolio_history.csv"
    header, _, last = history.read_text().splitlines()
    history.write_text(f"{header}\n{last}\n")
    with (portfolio / "errors.csv").open("a") as f:
        f.write(f"warning,missing_price,{DAY},B,,BUY,<unknown>\n")
    render(portfolio)
    html = (portfolio / "updates" / f"{DAY}.html").read_text()
    assert "Historique insuffisant" in html
    assert "&lt;unknown&gt;" in html and "À vérifier" in html
    assert "+210,00 €" not in html and "−5,00 %" not in html


ASSETS = SCRIPT.parents[1] / "assets"


def test_english_template_and_default_output(portfolio):
    template = (ASSETS / "report.html").read_text()
    assert '<html lang="en">' in template and "Monthly report" in template
    assert "Patrimoine" not in template
    render(portfolio, language=None, note="Example decision")
    html = (portfolio / "updates" / f"{DAY}.html").read_text()
    assert '<html lang="en">' in html
    assert "January 2024" in html and "31 Jan 2024" in html
    assert "Example decision" in html and "Net contributions" in html
    assert "−€10.00" in html and "+€20.00" in html and "−5.00%" in html
    assert "Needs review" in html and "No allocation workbook" in html
    assert "À vérifier" not in html and "[[" not in html
    assert "Example &amp; Co" in html


def test_catalog_covers_template_and_all_generated_messages():
    messages = json.loads((ASSETS / "report.fr.json").read_text())["messages"]
    labels = set(
        re.findall(r"\[\[(.*?)\]\]", (ASSETS / "report.html").read_text())
    )
    for node in ast.walk(ast.parse(SCRIPT.read_text())):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "text"
            and isinstance(node.args[0], ast.Constant)
        ):
            labels.add(ast.literal_eval(node.args[0]))
    assert labels == set(messages)
    for label, translated in messages.items():
        assert sorted(re.findall(r"{\w+}", label)) == sorted(
            re.findall(r"{\w+}", translated)
        )


def test_local_catalog_and_invalid_translations_preserve_report(portfolio):
    custom = portfolio.parent / "custom.json"
    catalog = json.loads((ASSETS / "report.fr.json").read_text())
    catalog["language"] = "fr-CA"
    catalog["messages"]["Monthly report"] = "Bilan <mensuel> $total"
    custom.write_text(json.dumps(catalog))
    render(portfolio, language="fr-CA", translations=custom)
    dest = portfolio / "updates" / f"{DAY}.html"
    content = dest.read_text()
    assert '<html lang="fr-CA">' in content
    assert "Bilan &lt;mensuel&gt; $total" in content
    catalog["messages"]["Monthly report"] = "Bilan {unknown}"
    custom.write_text(json.dumps(catalog))
    with pytest.raises(subprocess.CalledProcessError):
        render(portfolio, language="fr-CA", translations=custom)
    assert dest.read_text() == content
