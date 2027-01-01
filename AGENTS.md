# Working on Finance Portfolio Tracker

**Before changing code, read the `ARCHITECTURE.md` of every affected package.**
Follow its links into `.docs/` for the practice relevant to the change. If a
task expands to another package, read its guide before editing it. For changes
to root scripts, workflows or skills, start with the packages they affect.

| Read first | When the change involves |
| --- | --- |
| [Pipeline](packages/pipeline/ARCHITECTURE.md) | Broker imports, prices, calculations, allocations, output files or bundled finance skills |
| [Dashboard](packages/dashboard/ARCHITECTURE.md) | Local API, CSV consumption, React features, charts, translations or static demo |
| [Launcher](packages/launcher/ARCHITECTURE.md) | Standalone commands, argument forwarding, bundled resources or release builds |

## Required confidentiality check before every commit

**This repository is public. Stop before committing or pushing if any
confidentiality finding remains unresolved.** A request to review changes
alone leaves the index and commit history untouched.

1. Run `git status --short --untracked-files=all`, `git diff` and
   `git diff --cached`. Inspect new files in full, including filenames,
   symlink targets, fixtures, documentation, reports and binary metadata.
   Keep private data, account identifiers, real transactions, credentials,
   local paths and generated portfolio reports out of the repository.
2. Run the [personal-data scanner](.githooks/scan_personal_data.py) locally
   on the proposed additions, including untracked files. Use the pipeline
   environment so the scanner can read allocation workbooks. It checks
   known portfolio identifiers and local paths. Review amounts, secrets
   and identifying combinations separately. If local data is unavailable,
   disclose the reduced coverage. Never upload private inputs for review.
3. Before an authorized commit, recheck the exact staged diff and proposed
   message with the [pre-commit](.githooks/pre-commit) and
   [commit-msg](.githooks/commit-msg) hooks. Keep the
   [pre-push](.githooks/pre-push) check enabled. Never bypass these checks.
   Resolve alerts with synthetic examples or remove private material, then
   rerun the checks. Report unresolved findings by file and line without
   repeating sensitive values.

## Decide where the change belongs

- **Finance rules live in the pipeline.** Put broker-specific formats in parsers
  and reuse common calculations across providers. A skill can collect missing
  facts, run the pipeline, check its outputs and render a report. A normal
  import must also work from the CLI without an AI session or an extra
  conversion script.
- **Trace changes across the file boundary.** For a new asset class, follow an
  example from import through allocation and generated CSVs to dashboard
  validation, filtering and display. Check both the class totals and the
  portfolio total. An account category and the asset mix inside it answer
  different questions.
- **Keep the launcher thin.** Forward arguments to the owning package. Check
  source and packaged paths when changing commands, helpers or assets.
- **Keep private data local.** `data/` may point outside this checkout. Use
  synthetic examples in documentation, shared tests, screenshots and commits.
  Use an isolated data directory for experiments. Run `init` in a temporary
  working directory too, since it installs skills there. Exclude the local
  golden suite from routine checks because it runs the pipeline against the
  checkout’s own data.

## Repository skills

Read the matching `SKILL.md` when a task calls for it. Edit the canonical
files linked here. In this checkout, `.claude/skills` points to
`.agents/skills`, whose finance entries link to the pipeline sources.

| Bundled finance skill | Use it for |
| --- | --- |
| [monthly-update](packages/pipeline/src/skills/monthly-update/SKILL.md) | A dated close, from collecting exports and valuations through checking errors and writing the HTML report |
| [allocation-update](packages/pipeline/src/skills/allocation-update/SKILL.md) | Researching exposure by asset class, sector, currency and geography, or building a dated allocation workbook |
| [fund-source-research](packages/pipeline/src/skills/fund-source-research/SKILL.md) | Finding sources for unresolved fund holdings and validating dated snapshots of underlying assets |

| Development skill | Use it for |
| --- | --- |
| [generic-react-best-practices](.agents/skills/generic-react-best-practices/SKILL.md) | Writing, reviewing and auditing dashboard React and TypeScript, including ESLint rules |
| [tailwind-design-system](.agents/skills/tailwind-design-system/SKILL.md) | Shared UI components, design tokens and variants in `packages/dashboard/src/shared/ui/` |
| [release-version](.agents/skills/release-version/SKILL.md) | An explicitly requested release, including synchronized versions, tags and workflow checks |

## Verify and document

Check the working tree before editing and preserve unrelated changes.
Run the checks for each affected package from its guide. At the repository
root, [`make check`](Makefile) runs pipeline and dashboard lint and type
checks. Run tests separately. [CI](.github/workflows/ci.yml) lists the
automated checks. Use `make setup-hooks` to enable the repository's
[personal-data checks](.githooks/scan_personal_data.py) in a local checkout.

When a convention changes, update the detailed practice in the owning
package's `.docs/` and keep its `ARCHITECTURE.md` index current. Keep this
file as the shared entry point. `CLAUDE.md` is a relative symlink to it.
