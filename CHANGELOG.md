# Changelog

## 1.0.0 (2026-12-29)

First release. Combines three separate plugins: Site Circles 1.0.0, Search Group 1.0.0 and Cells Interfered Wedge 1.1.

### Added
- One toolbar and one menu for every tool, and a registry for adding more.
- Site Circles and Search Group use the Cells Interfered Wedge design: header with a live count, animated line while working, and light or dark colours that follow QGIS.
- Site Circles accepts the wedge layer as its interference layer. Before, it only recognised the table.
- A message with a **Turn them off** button when the separate plugins are still on.

### Changed
- Site Circles starts hidden, like Search Group. QGIS reopens it if it was open last time.
- The Site Circles button brings the panel to the front when it is behind another tab.
- The tab, float or dock setting is now one setting for both side panels, in `docks.py`.
- The menu items "Tab with other side panels" and "Float panel" are gone. Panels join the tabs by themselves, and any panel can be dragged out.
- The wedge style is looked up in the current user's own folder instead of one fixed Windows account.

### Kept
- Shortcuts, saved choices, circles, visit logs and search history.
