# Launcher architecture

[`cli.py`](cli.py) is the PyInstaller entry point for the standalone
`finance-tool` binary. It selects a command and passes the remaining
arguments to its owner. Keep the launcher small so installed commands and
the bundled application use the same implementation.

| Change | Practice | Details |
| --- | --- | --- |
| New command or flag | Dispatch by command, preserve the remaining arguments and let the owner parse them. | [Dispatch and verification](.docs/dispatch.md) |
| Allocation helper | Resolve the script relative to the installed package and restore `sys.argv` after execution. | [Bundled helpers](.docs/dispatch.md#choose-the-owner) |
| Resources or platform builds | Preserve installed paths in both PyInstaller builds. Test the binary outside the source checkout. | [Standalone builds](.docs/packaging.md) |

For broker imports, calculations, initialization or finance skills read the
[pipeline guide](../pipeline/ARCHITECTURE.md). For HTTP routes or frontend
assets read the [dashboard guide](../dashboard/ARCHITECTURE.md).

Keep the [user commands](../../README.md#technical-details), help text and
[release workflow](../../.github/workflows/release.yml) aligned. Verify the
source routes first, then check a freshly built executable for packaging changes.
