# Standalone builds

[Launcher architecture](../ARCHITECTURE.md)

The [release workflow](../../../.github/workflows/release.yml) builds each
platform separately. Keep the Linux and Windows PyInstaller commands in sync.
The current Ubuntu 22.04 runner sets the Linux glibc compatibility baseline.

## Follow a resource into the binary

1. Build the dashboard before installing the Python packages. The
   [dashboard build hook](../../dashboard/hatch_build.py) reuses an existing
   `dist/`, so rebuild it after frontend edits.
2. Check both installed wheels. The [dashboard wheel](../../dashboard/pyproject.toml)
   includes `finance_dashboard/dist/`. The [pipeline wheel](../../pipeline/pyproject.toml)
   includes `src/skills/`, with its scripts, references and templates.
3. Keep the installed layout in both `--add-data` mappings. The workflow
   uses `:` on Linux and `;` on Windows. The [launcher](../cli.py) resolves
   allocation helpers relative to `src.__file__`, and the
   [server](../../dashboard/finance_dashboard/cli.py) finds assets next to its
   module. Keep these paths independent of the user's working directory.
4. Check imports used only by bundled scripts. PyInstaller can miss dynamic
   imports and dependencies of scripts copied as data. The workflow already
   collects `yfinance` explicitly.

## Check a local build

Run the [dispatch checks](dispatch.md) first. Then run the fresh binary by
absolute path from an empty temporary directory outside the checkout with
`PYTHONPATH` unset. Check each subcommand's help, initialize synthetic data
there, and run `allocation-read --list-all` against it. Verify the installed
skills include their referenced files. For frontend changes, use
`dashboard --no-browser`, verify the page and its assets load, and stop the
server. The `--api-only` mode skips the bundled frontend.

A tag push matching `v*` and a manual dispatch both lead to publication.
Use local build steps for verification and reserve the workflow for releases.
