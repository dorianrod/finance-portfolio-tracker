# Verification

[Pipeline architecture](../ARCHITECTURE.md)

## Run the package checks

From the repository root with the package's Python 3.12 environment and
[development dependencies](../pyproject.toml) installed, run the
[CI checks](../../../.github/workflows/ci.yml).

```bash
(
  cd packages/pipeline &&
  .venv/bin/python -m ruff check src tests &&
  .venv/bin/python -m pyright &&
  .venv/bin/python -m pytest tests/unit tests/integration -m "not golden"
)
```

Mirror the source layer in `tests/unit/`. Use synthetic inputs, `tmp_path`,
a fixed cutoff and a [fake market client](../tests/integration/test_fetch_prices_market_data.py).
Test [early and late closes](../tests/integration/test_monthly_close.py)
when changing date handling. Never commit personal exports, keys,
generated reports or snapshots.

## Recalculate safely

The [golden test fixture](../tests/golden/conftest.py) reruns the pipeline
against the repository's `data/`, which may link to personal data. Keep
that suite for intentional local regression runs. A normal pipeline run
also writes generated prices and can persist exchange rates in the inputs.

For an isolated end-to-end check, run this from the repository root. It
creates synthetic data and installs skills in a fresh temporary working
directory. The pipeline can contact external market and fund services.

```bash
(
  set -e
  pipeline="$PWD/packages/pipeline"
  scratch="$(mktemp -d)"
  cd "$scratch"
  "$pipeline/.venv/bin/python" "$pipeline/src/init_data_dir.py" --data-dir "$scratch/data"
  "$pipeline/.venv/bin/python" "$pipeline/src/ingest_portfolio.py" --data-dir "$scratch/data"
  printf 'Inspect %s\n' "$scratch/data/output"
)
```

For a historical comparison, use an isolated copy of the relevant inputs
with an explicit `--as-of YYYY-MM-DD` on ingestion. Compare like-for-like
prices and dates. Review `errors.csv` even after a successful exit. Check
operation counts, net units, residual cash, cost basis, changes in value
versus flows, allocation totals and the portfolio snapshot. Rerun with
the same evidence to catch duplicate postings. Correct the source and
regenerate affected outputs together.
