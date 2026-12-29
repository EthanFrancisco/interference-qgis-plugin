# Development

## Layout

| Path | What it holds |
|---|---|
| `interference_toolkit/plugin.py` | Loads the tools; toolbar, menu, shortcuts, old-plugin check |
| `interference_toolkit/registry.py` | List of tools |
| `interference_toolkit/docks.py` | Placement of the side panels |
| `interference_toolkit/ui/` | Shared design: colours, header, progress |
| `interference_toolkit/tools/` | One folder for each tool |

## Add a tool

1. Make `interference_toolkit/tools/<your_tool>/__init__.py` with a class that has `name`, `load()` and `unload()`, and set `TOOL` to it.
2. Add the folder name to `TOOLS` in `registry.py`.
3. For a side panel, use `ui.widgets.PanelShell` and `host.docks.add(panel)`, so it gets the shared design and tab placement.

A tool that fails to start is reported in QGIS and does not stop the others.

## Test

`tests/run.sh` (or `tests/run.sh dark`) installs the ZIP into a throwaway QGIS profile, uses every tool on made-up data, then reloads and unloads the plugin. It needs `qgis` and `xvfb-run`.

## Release

1. Change `version` and `changelog` in `metadata.txt`, and `CHANGELOG.md`.
2. Run the tests in light and dark.
3. Run `python3 scripts/build_zip.py` and commit the ZIP in `releases/`.
