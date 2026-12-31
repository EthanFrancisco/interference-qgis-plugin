# Interference Toolkit

A QGIS plugin for interference teams: interference wedges, group search and site circles in one toolbox. It is built so more tools can be added.

[![The week in six pictures: 1 run the file, 2 see what changed, 3 find a source, 4 plan the days, 5 drive, 6 check if it helped](docs/images/week.png)](docs/README.md)

**[Open the documentation](docs/README.md)**: it shows each step in pictures.

| Tool | What it does | Shortcut |
|---|---|---|
| **Site Circles** | Draws circles around sites, selects the sources inside them and plans the weekly drive tests | Ctrl+Alt+D |
| **Search Group** | Searches inside one layer group, for one term or a list | Ctrl+Alt+F |
| **Cells Interfered Wedge** | Builds interference wedges from the weekly assessment and masterlist (Excel or CSV), with an animated block diagram | Ctrl+Alt+W |
| **Week Memory** | Shows what is new, still interfered, cleared or back since last week, and whether a visit helped | Ctrl+Alt+K |
| **Plan My Week** | Fills a week with the best circles on a board, drag to adjust | Ctrl+Alt+B |
| **Source Finder** | Shows where the interference probably comes from, as a rated list and points on the map | Ctrl+Alt+L |

All tools share one side panel and pass work to each other. For example, pick the worst sites from a wedge run and plan them as drive-test circles in one click.

![Play route: the visits of a day, drawn along the roads](docs/images/route.gif)

Sites and sources in the pictures are made up. Roads © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors.

## Install

Needs QGIS 3.22 or later, or QGIS 4.

1. If you load any of these tools from `startup.py`, remove that code first.
2. Download the ZIP **with roads** from the [latest release](https://github.com/EthanFrancisco/interference-qgis-plugin/releases/latest). It is about 10 MB and needs no other step. To update later, the small ZIP is enough: your roads stay. Older versions are also in [`releases/`](releases).
3. In QGIS, open **Plugins > Manage and Install Plugins > Install from ZIP**, choose the ZIP and click **Install Plugin**.
4. If the separate plugins are still on, click **Turn them off** in the message that appears.

The tools are also on the **Interference Toolkit** toolbar and under **Plugins > Interference Toolkit**. What to do next is in [Getting started](docs/getting-started.md#2-set-it-up-once).

## Documentation

- [Getting started](docs/getting-started.md): install, set up, first run
- [The week, step by step](docs/weekly-routine.md)
- [How to use each tool](docs/tools.md)
- [Files and data](docs/files.md): columns it needs, what it saves where
- [Problems and fixes](docs/troubleshooting.md)
- [Words and the map](docs/words.md)
- [Needs and ideas](docs/needs.md): what was asked for, what is done, what is open
- [Changelog](CHANGELOG.md)
- [Development](docs/development.md): layout, adding a tool, testing, releasing

## Data

Keep real site data, cell names and exports out of this repository.

## License

GNU General Public License, version 3 or later. See [LICENSE](LICENSE).
