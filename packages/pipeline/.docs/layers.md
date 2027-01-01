# Layers and calculations

[Pipeline architecture](../ARCHITECTURE.md)

## Choose the owner

The [architecture test](../tests/unit/test_architecture.py) checks imports
of `src.*` modules in the three inner layers.

| Layer | Allowed internal imports | Put here |
| --- | --- | --- |
| [domain](../src/domain/) | domain | Pydantic models, trade replay, cash flows, returns and validation |
| [ports](../src/ports/) | domain, ports | Typed protocols for loaders, repositories, market data and output |
| [application](../src/application/) | domain, ports, application | Use cases coordinating those protocols and constructing reports |

Implement concrete protocols in [infrastructure](../src/infrastructure/).
Wire dependencies, CLI arguments and interactive decisions in
[the entry point](../src/ingest_portfolio.py). For example,
`FetchPricesUseCase` receives a `MarketDataClient` and a callback for
price jumps. Its tests can supply fixed responses without a network or prompt.
Keep new file access and vendor SDK calls behind these boundaries.

## Keep interfaces explicit

Use the [package configuration](../pyproject.toml) for Python 3.12, Ruff
and Pyright. Annotate input and return types on new public functions.
When extending a port, update its concrete implementations and test doubles.
Convert untrusted file values into domain types at the adapter boundary.
Include the source and the field or trade that failed in validation errors
so a user can correct the input without reading a traceback.

## Preserve the financial meaning

- Use [Operation and Position](../src/domain/models.py) for events and
  snapshots. Forward the same `as_of` date to readers and calculations.
  [month_end_dates](../src/domain/utils.py) caps the final period at that
  date, including an explicit month-end close run early.
- Sort trades chronologically within an account and asset. Use
  [annotate_realized_gains and replay_holdings](../src/domain/parsing/replay.py)
  for buys and sales. A partial sale releases the corresponding share of
  cost basis. The annotation step mutates sell operations.
- Keep contributions separate from performance. A valuation account supplies
  both `value` and cumulative `invested`. For a monthly change of €120 with
  €100 of net contributions, [saving capacity](../src/domain/reporting/saving_capacity.py)
  reports €20 of performance. Reinvestment can change cost basis without a
  new contribution.
- [PortfolioSnapshotBuilder](../src/application/portfolio_snapshot_builder.py)
  adds positive uninvested cash for brokerage accounts with an unlabelled
  deposit or withdrawal. Check for an existing named balance before adding
  a cash flow. A balance must appear exactly once.
