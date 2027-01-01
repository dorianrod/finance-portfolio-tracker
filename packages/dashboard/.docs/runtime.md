# Runtime boundaries

[Dashboard architecture](../ARCHITECTURE.md)

## Choose a runtime

| Mode                | Data and API                                                                                                                                                                                                                                |
| ------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Local development   | [make dashboard](../../../Makefile) starts Vite and the Python API on loopback. [Vite](../vite.config.ts) serves `/data` from the output directory and proxies `/api` to port 8788. Running Vite alone leaves that API dependency external. |
| Installed dashboard | [finance_dashboard/cli.py](../finance_dashboard/cli.py) serves the bundled app, data and API on loopback, by default on port 8787. The CLI resolves `--data-dir`, then `FINANCE_DATA_DIR`, then `./data`.                                   |
| Static demo         | [build-demo.sh](../../../scripts/build-demo.sh) creates an isolated example portfolio. [Static mode](../vite.config.ts) disables local data middleware so preview cannot shadow the sample with local holdings.                             |
| Component catalog   | [Storybook's Vite config](../src/shared/ui/storybook/vite.config.ts) excludes the public directory and the application's data middleware and proxy. Use fictional examples.                                                                 |

For local development with an existing synthetic dataset, set both data
paths to the same absolute directory containing `output/`. The Make variable
selects Python's data directory and the environment variable selects Vite's.
From the repository root, replace the example path before running.

```sh
FINANCE_DATA_DIR=/absolute/path/to/sample make dashboard DATA_DIR=/absolute/path/to/sample
```

## Change an API

- Keep transport checks, request normalization, status codes and local file
  serving in the [Python handler](../finance_dashboard/cli.py). Keep financial
  calculations with the pipeline. Preserve optional imports so static
  charts still work without the finance runtime.
- `POST /api/portfolio-history` accepts an account list and delegates to
  [filtered portfolio history](../../pipeline/src/application/filtered_portfolio_history.py).
  The cache uses sorted unique accounts and invalidates on the modification
  time or size of `positions.csv` and `operations.csv`. Revisit the signature
  if introducing another source.
- `POST /api/asset-irr` also accepts account types and date bounds. Pair the
  [pipeline calculation](../../pipeline/src/application/asset_irr.py) with
  the [query hook](../src/domains/portfolio/features/performance/apis/queries/useGetAssetIrrQuery/useGetAssetIrrQuery.ts)
  and its request and response schemas. A missing runtime or missing source
  file yields HTTP 503. Invalid request data yields 400.
- Preserve explicit unavailable states. The [static history request](../src/domains/portfolio/shared/apis/queries/useGetFilteredPortfolioHistoryQuery/requestFilteredPortfolioHistory.ts)
  accepts only the precomputed account selection. Static asset IRR returns
  an unavailable summary. Test these paths separately from the local API.

## Package and preview safely

Keep personal CSVs, reports and statements out of `public/`, `dist/`, stories
and fixtures. To exercise a demo subpath use `make dashboard-demo-build DEMO_BASE=/example/`
from the repository root with `FINANCE_DATA_DIR` unset. This runs the
pipeline on example data and replaces the dashboard build output.

The [wheel hook](../hatch_build.py) reuses an existing build. Rebuild the
regular app after previewing the demo before packaging a local release.
For changes to the combined executable, read the
[launcher guide](../../launcher/ARCHITECTURE.md).
