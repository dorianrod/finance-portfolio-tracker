# Dashboard architecture

Read this guide before editing the dashboard. Follow the links for the parts
of the change you own. Commands in these guides start at the repository root.

The dashboard reads portfolio snapshots and lets people explore them by
account and period. The [pipeline](../pipeline/ARCHITECTURE.md) imports
statements, values holdings and calculates IRR. React owns the selection,
display models and interactions. The [local Python server](finance_dashboard/cli.py)
connects the two for calculations that depend on the selection.

| When changing                                | Start with                                                       | Practice to preserve                                                        |
| -------------------------------------------- | ---------------------------------------------------------------- | --------------------------------------------------------------------------- |
| A tab, filter or query                       | [React ownership and state](.docs/frontend.md)                   | Put behavior with its consumers. Keep server data and UI state separate.    |
| A chart, table, label or primitive           | [Presentation and accessibility](.docs/frontend.md#presentation) | Prepare data before rendering. Reuse shared controls and locale formatters. |
| A CSV, account category or asset class       | [Data contracts and allocation](.docs/portfolio-data.md)         | Trace values from the pipeline through schemas and account filters.         |
| A local API, packaged app or static demo     | [Runtime boundaries](.docs/runtime.md)                           | Delegate financial calculations and keep public builds synthetic.           |
| Tests, fixtures, CI or an architecture audit | [Verification](.docs/verification.md)                            | Verify the affected behavior and review fixture ownership.                  |

For a cross-package change read the other package's architecture guide too.
For setup see the [README](README.md). Frontend rules and their enforcement
live in [generic-react-best-practices](../../.agents/skills/generic-react-best-practices/SKILL.md).
Keep the relevant guide current when changing a contract or moving an owner.
