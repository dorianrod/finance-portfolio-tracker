# Skills and outputs

[Pipeline architecture](../ARCHITECTURE.md)

## Keep the workflow portable

Edit the bundled [skills](../src/skills/) in the package. Repository links
resolve to the same files. [finance-init](../src/init_data_dir.py) copies
them into external working directories. Resolve templates and scripts
relative to the installed skill. Avoid paths that require a source checkout.
Check the [launcher packaging guide](../../launcher/.docs/packaging.md)
when adding a bundled helper and document any runtime it needs.

- [Monthly update](../src/skills/monthly-update/SKILL.md) discovers the
  user's accounts, asks for missing facts, runs the pipeline and checks
  the results. Keep instructions independent of the current broker,
  holdings, filenames and reporting month. Document stable input contracts
  in linked references. Put parsing, reconciliation, FX and reusable
  calculations in the pipeline so a normal CLI run reproduces the import.
- [Allocation update](../src/skills/allocation-update/SKILL.md) prepares
  dated workbook inputs. Keep its header and weight conventions compatible
  with [the workbook reader](../src/infrastructure/xlsx_allocation_repository.py).
- [Fund source research](../src/skills/fund-source-research/SKILL.md)
  investigates coverage gaps. Keep durable provider adapters in the
  package. Preserve dates, citations and validation for manual snapshots.

## Change a CSV or report

Trace any schema change from [ingestion](../src/application/ingest_portfolio.py)
through the [writer protocol](../src/ports/output_writer.py) and
[CSV writer](../src/infrastructure/csv_output_writer.py) to consumers.
Check column names, units, row keys, date formats and empty-file headers.
Review the [dashboard data contracts](../../dashboard/.docs/portfolio-data.md)
for schema validation, caching and account filters.
The [dashboard API](../../dashboard/finance_dashboard/cli.py) also calls
pipeline code for account-filtered history and asset IRR. Exercise those
paths when changing `operations.csv` or `positions.csv`.

For each completed monthly update, including corrections, use the
[report builder](../src/skills/monthly-update/scripts/build_report.py)
and [shared HTML template](../src/skills/monthly-update/assets/report.html)
after the final successful run. Run the builder with Python 3.10 or later
from the skill directory or by absolute path. Pass the same data directory
and cutoff used for ingestion.

Keep the template in English. The skill chooses the language of the
request unless the user specifies another language. Mark translatable
template copy with `[[English text]]` and use `lang.text` for generated
messages. Update the [French catalog](../src/skills/monthly-update/assets/report.fr.json)
when English copy changes. Preserve the named placeholders and check
both languages with the same synthetic figures.

Keep context notes factual, retain unresolved warnings, and verify
`output/updates/YYYY-MM-DD.html` against the generated totals. Only that
date's report should change. Cover rendering, escaping and cutoff errors
in [the report tests](../tests/unit/test_monthly_report.py).
