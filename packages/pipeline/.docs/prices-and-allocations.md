# Prices and allocations

[Pipeline architecture](../ARCHITECTURE.md)

## Choose a price source

- For publicly traded assets, use the [allocation workbook reader](../src/infrastructure/xlsx_allocation_repository.py)
  for identifiers, quote symbols and currencies. Keep ticker-only assets
  explicit when an ISIN is unavailable. Route large price discrepancies
  through [the existing resolution callback](../src/application/fetch_prices.py).
- For direct commodities, use the dated observation from the account
  provider. Record the EUR unit price with `account`, ticker and matching
  observation dates in `input/asset_prices/others/`. If only a total is
  known, verify the quantity and unit on the same date before dividing.
  Preserve the provider and evidence. Ask for missing information.
- When adding another account with private quotes, follow the
  [CLI wiring](../src/ingest_portfolio.py) for `broker_priced_accounts`
  and the loader's `price_account`. Exclude those trades from public price
  discovery. One account's quote must never price a second account or
  suppress its missing-price warning.
- For commodity purchases and sales, retain documented execution FX and
  its source. With both fields blank, [the ECB adapter](../src/infrastructure/ecb_exchange_rates.py)
  uses 1 for EUR or the latest available reference within the seven days
  ending on the trade date. The parser persists both fields for replay.
  Keep reference rates distinguishable from actual execution rates.

The [price lookup](../src/domain/parsing/price_lookup.py) supports prior
months. A commodity position can fall back to its last observation or
acquisition cost. Keep the [missing-price warning](../src/application/portfolio_error_detector.py)
visible and disclose the fallback. Never write it back as a new observation.

## Reconcile asset classes and look-through

Account category controls account behavior. The workbook supplies the
asset-class weights. For a direct commodity, check both the account
category and a 100% commodity allocation. Verify the amount in
`positions_classe.csv` and the per-asset rows in `positions_classe_by_isin.csv`.
Follow the [dashboard checks](../../dashboard/.docs/portfolio-data.md#diagnose-a-missing-slice)
if the total is correct but the asset class is absent from a chart.

[Allocation reports](../src/application/positions_allocation_report.py)
use the latest applicable workbook. Dates before the first workbook use
its allocation as a historical fallback. Fund constituents follow a
different rule. Use only compositions dated on or before the snapshot.
Keep provider configuration in private `input/fund_sources.csv`, preserve
the evidence for dated snapshots, and expose residuals in
`fund_unresolved.csv`. See [fund coverage rules](../README.md#fund-look-through-data).
