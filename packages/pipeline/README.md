# finance-pipeline

Reads broker/account exports under a `data/input/` folder, fetches missing
month-end asset prices, and writes normalised CSVs to `data/output/` for
the dashboard.

## Install

No git clone needed — pipx builds straight from the source tree:

```bash
pipx install .
# once this repo is on GitHub:
pipx install "git+https://github.com/dorianrod/finance-portfolio-tracker.git#subdirectory=packages/pipeline"
```

## Usage

```bash
cd ~/Finance               # any folder holding your data/ directory
finance-init                # first time only: scaffold input/ with an example
finance-pipeline
```

The data directory is resolved as, in order of precedence: `--data-dir`,
the `FINANCE_DATA_DIR` environment variable, or `./data` in the current
directory.

```bash
finance-pipeline --data-dir /path/to/data
FINANCE_DATA_DIR=/path/to/data finance-pipeline
```

To close a month using exports loaded before its last day, set the reporting
date explicitly. This includes valuations dated on that last day and keeps
the dashboard snapshot at month-end, independently of the run date:

```bash
finance-pipeline --as-of YYYY-MM-DD --update-current-month no
```

Transactions retain their actual dates; transactions and valuations after
the reporting date are excluded. Repeated operations across broker exports
(Boursorama, Revolut, direct entries or valuations) block the import before
outputs are written. The error identifies the files and operations involved:
remove a superseded export, or correct the overlapping rows, then retry.
Multiple identical trades within a single export are preserved.

Expected layout:

```
data/
  input/
    account_groups.csv
    salaries.csv        -- optional annual net income history
    brokers/
      commodities/    -- one folder per direct commodity account
      direct/         -- pre-formatted CSVs (cash accounts, stocks/ETFs...)
      valuations/      -- periodic value/invested snapshots (PE, insurance...)
      boursorama/      -- raw Boursorama PEA/CTO exports
      revolut/         -- raw Revolut statement export
    asset_prices/
    allocations/       -- optional *.xlsx for geo/secteur/currency/classe breakdowns
  output/        (generated)
```

## Direct commodity accounts

Create `input/brokers/commodities/<key>/confirmations.csv` per account.
Use a distinct lowercase key for each account, even at the same provider.
Register `<key>_commodities` in `input/account_groups.csv` with category
`commodities` and map the holding to its asset class in the workbook.
Listed funds continue to use their normal broker imports.

```csv
date,ticker,side,units,price,traded,fee,total,currency,currency_per_eur,fx_source,name
2024-01-15 12:00:00,CU,BUY,4,8,32,1,33,EUR,,,Copper
```

- Supply the complete history with a unique execution timestamp per
  ticker. Use positive quantities and amounts. The total is the debit
  including fees for BUY or the proceeds after fees for SELL. For the
  display name the loader uses the confirmation's optional `name`, then
  the allocation workbook's name for that ticker, then the ticker itself.
- Supply both the execution FX rate (currency units per EUR) and source,
  or leave both blank. The pipeline records 1 for EUR or the latest ECB
  reference on or before the execution date within seven calendar days.
  It saves the rate and source in the confirmations file for later runs.
- The confirmations alone suffice. Additional CSVs in this folder are
  exchange statements with `Type,Completed Date,Amount,Fee,Currency,State,Balance`.
  Completed exchanges must match confirmations by timestamp and ticker.
  Signed amount minus fee and running balance are checked in commodity
  units. Keep unsupported exports in an archive subfolder.
- Each buy is fully funded and each sale withdraws its proceeds. The
  pipeline builds these paired operations in memory. When migrating,
  verify equivalent operations and archive any old direct ledger outside
  `brokers/direct/`. No conversion command is required.

For each month supply a dated unit price from that account in
`input/asset_prices/others/*.csv`. For example, for folder `vault` use

```csv
name,ticker,isin,price,currency,date_from,date_to,account
Copper,CU,,9,EUR,2024-01-31,2024-01-31,vault_commodities
```

The account and ticker identify the observation. Public quotes are skipped.
A missing monthly valuation raises a warning and the position temporarily
uses the previous observation or, if none exists, its acquisition cost.

## Fund look-through data

Every `finance-pipeline` run also refreshes composite-position constituents.
There is no account or wrapper exclusion: ETFs, UCITS funds, FCPEs and other
PEE/PEI/PERCO or insurance/private vehicles are candidates whenever they can
be identified. Official issuer files are preferred, exact-index physical
proxies are allowed for synthetic ETFs, and Yahoo is only a partial fallback.
Successful downloads are cached for 30 days and kept if a later request fails.

The generated files are:

- `fund_holdings.csv`: normalized underlying securities and issuers;
- `fund_holdings_history.csv`: append-only dated compositions used by the
  monthly look-through concentration trend;
- `fund_holdings_status.csv`: source tier (A-D), date, coverage, residual and
  validation issues for every fund;
- `fund_holdings_coverage.csv`: portfolio-level coverage and feasibility
  gates consumed by the dashboard;
- `fund_holdings_attempts.csv`: every selected or rejected source attempt;
- `fund_unresolved.csv`: traceable residual branches and monetary impact,
  ordered for deterministic or agent-assisted research;
- `fund_snapshot_manifest.csv`: validation, age, checksum and provenance for
  every manual/agent snapshot.

Which provider feeds which fund is configured per portfolio in
`input/fund_sources.csv` (private, never in code): one row per fund ISIN with
`parent_isin, provider, adapter, url, quality_tier, index_name,
replication_method, proxy_name, proxy_isin`, with optional `priority`,
`source_role` and `enabled`. Supported adapters are `amundi_api`, `dws_api`,
`ishares_csv`, `globalx_csv` and `globalx_hk_html`. Amundi/Lyxor and
DWS/Xtrackers sources are also discovered from the issuer name and ISIN.

When no repeatable source exists, the `fund-source-research` skill can create
a cited snapshot under
`input/fund_holdings/snapshots/YYYY-MM-DD/<fund-key>/`. Snapshots are tier C,
remain a visible Data quality warning, become stale after 90 days, and stop
being used after 180 days. Nested funds are expanded recursively (five levels,
with cycle detection); every unexplained amount remains in
`fund_unresolved.csv` instead of silently disappearing.

Run an explicit provider check, ignoring the monthly cache, with:

```bash
finance-fund-holdings --data-dir /path/to/data --force
```

Backfill every supported iShares composition from the first applicable
investment snapshot with:

```bash
finance-fund-holdings --data-dir /path/to/data --backfill-history
```

The backfill requests only months during which each fund was held and never
uses a composition dated after the portfolio snapshot. Providers without a
historical endpoint begin accumulating history from the first normal refresh;
their earlier unexplained value remains visible as reduced dashboard coverage.

The complete underlying-assets view is enabled after at least 85% of the
fund sleeve is covered by A/B sources, the seven largest funds each reach
98%, proxies are exact-index matches, and two successful refreshes have been
observed. Partial and unavailable funds remain visible in Data quality with
their monetary impact.

## finance-init

```bash
finance-init [--data-dir DATA_DIR] [--force]
```

Scaffolds `<data-dir>/input/` with a fully synthetic portfolio covering every
supported broker format and all six account categories — brokerage, checking,
employee savings, retirement, savings and private equity. It includes
Boursorama (PEA + CTO), Revolut, `direct/`, `valuations/`, and an
`allocations/*.xlsx` with a geo/sector/currency/asset-class breakdown.
Five public Yahoo-Finance-tracked assets exercise automatic price fetching;
all account names, amounts and valuations are fictional. Longer PEE and
private-equity histories exercise trailing three-year IRR, while newer
products exercise the available-period fallback. Also writes `input/README.md`
explaining what each subfolder is for and when to use `direct/` vs
`valuations/`.

Refuses to run if `input/` already exists, unless `--force` is passed —
useful to try the pipeline/dashboard end-to-end before plugging in your
own broker exports.

Also installs (and re-syncs on every run, regardless of `--force`) the
bundled Claude Code skills into `.claude/skills/` in the current working
directory — the folder you ran `finance-init` from. `allocation-update`
lets Claude research an asset's geo/sector/currency/asset-class
allocation and write it into `allocations/*.xlsx`; `monthly-update`
guides a full periodic refresh; and `fund-source-research` resolves the
largest unexplained fund exposures using deterministic sources or validated
dated snapshots.
See `.claude/skills/*/SKILL.md` once they're installed.

In this source repository, the bundled finance skills live only in
`src/skills/`. Their root `.agents/skills/` entries are relative symlinks,
and `.claude/skills` links to `.agents/skills/`. Edit either path to update
the same source; `finance-init` preserves these links. Outside this repository,
initialization copies the skills bundled with the installed version.
