# Dispatch and verification

[Launcher architecture](../ARCHITECTURE.md)

## Choose the owner

[`main(argv)`](../cli.py) consumes the first argument. Preserve the order and
spelling of all other arguments, including paths with spaces.

| Command | Target |
| --- | --- |
| `init` | [Pipeline initializer](../../pipeline/src/init_data_dir.py) |
| `pipeline` | [Portfolio ingestion](../../pipeline/src/ingest_portfolio.py) |
| `dashboard` | [Dashboard server](../../dashboard/finance_dashboard/cli.py) |
| `allocation-read` | [Workbook reader](../../pipeline/src/skills/allocation-update/scripts/read_allocation.py) |
| `allocation-build` | [Workbook builder](../../pipeline/src/skills/allocation-update/scripts/build_allocation_xlsx.py) |

- Add flags to the target parser. For a new command, update the usage
  docstring, `_COMMANDS` and dispatch together. The final `else` currently
  invokes `allocation-build`. An unhandled command added to the allowlist
  would reach that writer.
- Import the target inside its branch and pass `rest` to `main`. Let its
  exit status propagate. For bundled scripts, reuse `_run_bundled_skill_script`
  with a fixed filename. It runs the file as `__main__` and restores
  `sys.argv` in `finally`, including on `SystemExit`.
- Leave path resolution to the command. The [pipeline resolver](../../pipeline/src/data_dir.py)
  and dashboard use `--data-dir`, then `FINANCE_DATA_DIR`, then `./data`.
  The allocation helpers also recognize the working directory when it
  contains `input/` and neither override is set.

## Check the routes

Run from the repository root in a POSIX shell with the pipeline virtual
environment installed. This checks exit codes and imports without starting
a server, fetching prices or initializing data.

```sh
PYTHONPATH=packages/pipeline:packages/dashboard packages/pipeline/.venv/bin/python -B - <<'PY'
from subprocess import run
from sys import executable

commands = ("init", "pipeline", "dashboard", "allocation-read", "allocation-build")
cases = [([], 1), (["unknown"], 1), (["--help"], 0)]
cases.extend(([name, "--help"], 0) for name in commands)
for args, expected in cases:
    result = run([executable, "-B", "packages/launcher/cli.py", *args],
                 capture_output=True, text=True)
    assert result.returncode == expected, (args, result.stderr)
    assert result.stdout, args
PY
```

For a real `init` smoke test, use a temporary working directory **and** an
explicit data directory inside it. The initializer refreshes
`.claude/skills/` under the working directory before checking whether
`input/` exists. Passing `--data-dir` alone leaves that side effect in place.
