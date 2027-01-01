# Pipeline architecture

The pipeline turns broker evidence, prices and dated allocation workbooks
into a reproducible portfolio history. Start with the guide for the change
and read the [verification guide](.docs/verification.md) before running a close.

| Change | Practice | Details |
| --- | --- | --- |
| Calculation, service or CLI | Keep financial rules in the domain and inject external dependencies through ports. | [Layers and calculations](.docs/layers.md) |
| Account, broker or transaction format | Discover accounts from inputs. Reuse one parser for price collection and position replay. | [Broker imports](.docs/broker-imports.md) |
| Price, FX, allocation or fund composition | Preserve the source, effective date and account scope. Surface missing evidence. | [Prices and allocations](.docs/prices-and-allocations.md) |
| Skill, report or CSV schema | Keep reusable transformations in Python. Check downstream readers before changing outputs. | [Skills and outputs](.docs/skills-and-outputs.md) |
| Tests, corrections or migrations | Use synthetic fixtures, isolate writes and reconcile every affected total. | [Verification](.docs/verification.md) |

## Runtime

[The CLI](src/ingest_portfolio.py) assembles the adapters and runs two passes.
[Price collection](src/application/fetch_prices.py) reads operations to identify
assets. [Ingestion](src/application/ingest_portfolio.py) loads priced positions,
builds snapshots, checks data quality and writes CSVs. A separate
[fund refresh](src/fetch_fund_holdings.py) enriches the result. A failed
refresh can leave previous holdings in place, so check their dates and coverage.

See the [README](README.md) for installation, input formats and commands.
