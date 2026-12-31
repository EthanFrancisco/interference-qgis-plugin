# Interference Toolkit

One QGIS plugin with the interference team's tools. QGIS 3.22 or later, or QGIS 4.

| Tool | What it does | Shortcut |
|---|---|---|
| Site Circles | Circles around sites, sources inside them, weekly drive-test schedule | Ctrl+Alt+D |
| Search Group | Search inside one layer group, by one term or a list | Ctrl+Alt+F |
| Cells Interfered Wedge | Wedges from the weekly assessment and masterlist (Excel or CSV) | Ctrl+Alt+W |

The tools share one side panel. They are also on the **Interference Toolkit** toolbar and under **Plugins > Interference Toolkit**.

## Install

1. If you load any of these tools from `startup.py`, remove that code first.
2. In QGIS, open **Plugins > Manage and Install Plugins > Install from ZIP** and choose the ZIP.
3. If the separate plugins are still on, the toolkit shows a message with a **Turn them off** button.

Saved choices, circles, visit logs and search history from the separate plugins are kept.

## Settings

Column names, radius, daily limits and priority levels are at the top of `tools/site_circles/site_circles.py`.
The placement of the side panel (tab, float or dock) is at the top of `docks.py`.
To use your own wedge style, put `wedge_style.qml` in `tools/cells_interfered_wedge/`.

## Add a tool

Make a folder in `tools/` and add its name to `registry.py`. The steps are written at the top of that file.
The side panel and its design are in `ui/`.

## License

GNU General Public License, version 3 or later. See [LICENSE](LICENSE).
