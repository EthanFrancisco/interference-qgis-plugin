# Interference Toolkit

A QGIS plugin for interference teams: interference wedges, group search and site circles in one toolbox. It is built so more tools can be added.

<a href="docs/images/week.gif#gh-light-mode-only"><img alt="The week in six pictures: 1 run the file, 2 see what changed, 3 find a source, 4 plan the days, 5 drive, 6 check if it helped" src="docs/images/week.gif"></a><a href="docs/images/week-dark.gif#gh-dark-mode-only"><img alt="The week in six pictures: 1 run the file, 2 see what changed, 3 find a source, 4 plan the days, 5 drive, 6 check if it helped" src="docs/images/week-dark.gif"></a>

**[Open the website](https://ethanfrancisco.github.io/interference-qgis-plugin/)** to see what it does and try the six tools in a made-up town. Every detail is in the **[wiki](https://github.com/EthanFrancisco/interference-qgis-plugin/wiki)**.

- <img alt="" src="interference_toolkit/icons/site_circles.svg" width="20"> **[Site Circles](https://github.com/EthanFrancisco/interference-qgis-plugin/wiki/Tools#site-circles-ctrlaltd)** (Ctrl+Alt+D): draws circles around sites, selects the sources inside them and plans the weekly drive tests
- <img alt="" src="interference_toolkit/icons/search_group.svg" width="20"> **[Search Group](https://github.com/EthanFrancisco/interference-qgis-plugin/wiki/Tools#search-group-ctrlaltf)** (Ctrl+Alt+F): searches inside one layer group, for one term or a list
- <img alt="" src="interference_toolkit/icons/cells_interfered_wedge.svg" width="20"> **[Cells Interfered Wedge](https://github.com/EthanFrancisco/interference-qgis-plugin/wiki/Tools#cells-interfered-wedge-ctrlaltw)** (Ctrl+Alt+W): builds interference wedges from the weekly assessment and masterlist (Excel or CSV), with an animated block diagram
- <img alt="" src="interference_toolkit/icons/week_memory.svg" width="20"> **[Week Memory](https://github.com/EthanFrancisco/interference-qgis-plugin/wiki/Tools#week-memory-ctrlaltk)** (Ctrl+Alt+K): shows what is new, still interfered, cleared or back since last week, and whether a visit helped
- <img alt="" src="interference_toolkit/icons/week_plan.svg" width="20"> **[Plan My Week](https://github.com/EthanFrancisco/interference-qgis-plugin/wiki/Tools#plan-my-week-ctrlaltb)** (Ctrl+Alt+B): fills a week with the best circles on a board, drag to adjust
- <img alt="" src="interference_toolkit/icons/source_finder.svg" width="20"> **[Source Finder](https://github.com/EthanFrancisco/interference-qgis-plugin/wiki/Tools#source-finder-ctrlaltl)** (Ctrl+Alt+L): shows where the interference probably comes from, as a rated list and points on the map

All tools share one side panel and pass work to each other. For example, pick the worst sites from a wedge run and plan them as drive-test circles in one click.

<a href="docs/images/route.gif#gh-light-mode-only"><img alt="Play route: the visits of a day, drawn along the roads" src="docs/images/route.gif"></a><a href="docs/images/route-dark.gif#gh-dark-mode-only"><img alt="Play route: the visits of a day, drawn along the roads" src="docs/images/route-dark.gif"></a>

Sites and sources in the pictures are made up. Roads © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors.

### Install

Needs QGIS 3.22 or later, or QGIS 4.

1. If you load any of these tools from `startup.py`, remove that code first.
2. Download the ZIP **with roads** from the [latest release](https://github.com/EthanFrancisco/interference-qgis-plugin/releases/latest). It is about 10 MB and needs no other step. To update later, the small ZIP is enough: your roads stay. Older versions are also in [`releases/`](releases).
3. In QGIS, open **Plugins > Manage and Install Plugins > Install from ZIP**, choose the ZIP and click **Install Plugin**.
4. If the separate plugins are still on, click **Turn them off** in the message that appears.

The tools are also on the **Interference Toolkit** toolbar and under **Plugins > Interference Toolkit**. What to do next is in [Getting started](https://github.com/EthanFrancisco/interference-qgis-plugin/wiki/Getting-started#2-set-it-up-once).

### Documentation

- [Getting started](https://github.com/EthanFrancisco/interference-qgis-plugin/wiki/Getting-started): install, set up, first run
- [The week, step by step](https://github.com/EthanFrancisco/interference-qgis-plugin/wiki/The-week)
- [How to use each tool](https://github.com/EthanFrancisco/interference-qgis-plugin/wiki/Tools)
- [Files and data](https://github.com/EthanFrancisco/interference-qgis-plugin/wiki/Files-and-data): columns it needs, what it saves where
- [Problems and fixes](https://github.com/EthanFrancisco/interference-qgis-plugin/wiki/Problems-and-fixes)
- [Words and the map](https://github.com/EthanFrancisco/interference-qgis-plugin/wiki/Words-and-the-map)
- [Needs and ideas](docs/needs.md): what was asked for, what is done, what is open
- [Changelog](https://github.com/EthanFrancisco/interference-qgis-plugin/wiki/Changelog)
- [Development](docs/development.md): layout, adding a tool, testing, releasing

### Take part

[Contributing](.github/CONTRIBUTING.md) · [Code of conduct](.github/CODE_OF_CONDUCT.md) · [Security](.github/SECURITY.md) · [Accessibility](.github/ACCESSIBILITY.md)

### Data

Keep real site data, cell names and exports out of this repository, and out of problem reports. Everybody can read them.

### License

Interference Toolkit is by ethan and Claude.

Copyright © 2026-2027 ethan

GNU General Public License, version 3 or later. See [LICENSE](LICENSE). Everybody may use, change and share the plugin. Who shares it, changed or not, must share its code under the same license. There is no warranty.

The road file in the ZIP with roads is not under that license. It holds roads of [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, published by the Overture Maps Foundation, under the [Open Database License](https://opendatacommons.org/licenses/odbl/1-0/).
