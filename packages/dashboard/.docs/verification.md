# Dashboard verification

[Dashboard architecture](../ARCHITECTURE.md)

Run these commands from the repository root. See [package.json](../package.json)
for the script definitions and [CI](../../../.github/workflows/ci.yml) for
the checks run on pull requests.

## Pick checks for a change

| Change                      | Evidence                                                                                                                                                                             |
| --------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Transformer or component    | Colocate a Vitest test with the owner. For interaction tests use jsdom, Testing Library and observable behavior. Exercise missing and zero values separately.                        |
| UI primitive                | Update the [catalog](../src/shared/ui/storybook/), exercise both themes and run `npm --prefix packages/dashboard run build-storybook`.                                               |
| Role, import or ownership   | Run `npm --prefix packages/dashboard run audit:architecture` and `npm --prefix packages/dashboard run audit:cycles`. Inspect the actual runtime dependency paths.                    |
| Python server               | Run the [CLI tests](../tests/test_cli.py) below. Add cases for validation, unavailable dependencies and cache invalidation when relevant. The TypeScript CI job does not run pytest. |
| Contract shared with Python | Check both ends using synthetic data and follow the [pipeline checks](../../pipeline/ARCHITECTURE.md).                                                                               |

After installing dashboard dependencies and the pipeline development
environment, use these commands for a focused check.

```sh
npm --prefix packages/dashboard exec -- vitest run --root packages/dashboard groupAllocationTail
npm --prefix packages/dashboard run typecheck
PYTHONPATH=packages/dashboard packages/pipeline/.venv/bin/python -m pytest -q packages/dashboard/tests/test_cli.py
```

## Run the dashboard CI checks

Use `npm --prefix packages/dashboard ci` in a fresh checkout or after
changing the [local React tooling](../../../.agents/skills/generic-react-best-practices/).
[install-links](../.npmrc) installs a packed copy, so edits to its source
need a reinstall. The commands below assume dependencies are installed.

```sh
npm --prefix packages/dashboard run format:check
npm --prefix packages/dashboard run audit:i18n
npm --prefix packages/dashboard run audit:fixtures:check
npm --prefix packages/dashboard test
npm --prefix packages/dashboard run build
```

- `format:check` runs Prettier and the shared ESLint preset. The separate
  translation audit uses the English catalog and quiet lint. Keep the
  ordinary lint gate to check warnings.
- `test` runs the application and packaged rule suites. The
  [dashboard integration tests](../tests/eslint/) exercise the installed
  preset against real project paths. The build runs TypeScript and Vite.
- [Fixture ownership review](../tests/fixtures/ownership-review.json)
  fingerprints analyzed source files and tooling inputs. Even a change
  outside a fixture can trigger review. Inspect candidates with
  `npm --prefix packages/dashboard run --silent audit:fixtures`. Check their
  consumers, move repeated domain defaults into owning mocks, and distinguish
  raw inputs, explicit scenarios and expected results. Update the reviewed
  entries and fingerprints only after inspection.
- For a formal audit, capture the colocation baseline before editing. Follow
  the [audit instructions](../README.md#rule-to-tool-bindings) and
  [rule bindings](../../../.agents/skills/generic-react-best-practices/references/project-enforcement.md)
  to choose the evidence. A passing inventory alone cannot establish
  semantic ownership.
