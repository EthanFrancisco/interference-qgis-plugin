# Development

## Layout

| Path | What it holds |
|---|---|
| `interference_toolkit/plugin.py` | Loads the tools; toolbar, menu, shortcuts, old-plugin check |
| `interference_toolkit/registry.py` | List of tools |
| `interference_toolkit/docks.py` | Placement of the side panel |
| `interference_toolkit/ui/` | The side panel, shared design and animations |
| `interference_toolkit/tools/` | One folder for each tool |

## Add a tool

1. Make `interference_toolkit/tools/<your_tool>/__init__.py` with a class that has `name`, `load()` and `unload()`, and set `TOOL` to it.
2. Add the folder name to `TOOLS` in `registry.py`.
3. For a page in the side panel, build it with `ui.widgets.PanelShell` and call `host.panel.add_page(...)`.
4. To work with another tool, use `host.tool("<folder>")` and check for `None`.
5. For a map animation, use `ui.motion.play(...)`. Keep coordinates in effects, never layers or features.

A tool that fails to start is reported in QGIS and does not stop the others.

## Test

`tests/run.sh` (or `tests/run.sh dark`) installs the ZIP into a throwaway QGIS profile over version 1.1.0 without a restart, uses every tool on made-up data, then reloads and unloads the plugin. It needs `qgis` and `xvfb-run`.

`python3 tests/source_finder_check.py SEED SCENARIO` checks the source finder on invented networks (needs only NumPy). Run it after any change to its scoring.

`history.py` and `tools/week_plan/planner.py` do not need QGIS, so they can be tried in plain Python.

To move a layer between groups, add it to the new group first and remove the old node after that. QGIS deletes a layer that leaves the layer tree.

## Release

1. Change `version` and `changelog` in `metadata.txt`, and `CHANGELOG.md`.
2. Run the tests in light and dark.
3. Run `python3 scripts/build_zip.py` and commit the ZIP in `releases/`.
