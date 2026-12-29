"""The list of tools in the toolkit.

To add a tool:
  1. Make a folder  tools/<your_tool>/  with an __init__.py.
  2. In that __init__.py write a class with
         name = "My Tool"
         def __init__(self, host): ...
         def load(self): ...      # build the page or window, call self.host.add_action(...)
         def unload(self): ...    # close and delete what load() made
     and point TOOL at it:  TOOL = MyTool
  3. Add the folder name to TOOLS below. The order here is the order on the toolbar.

The toolbar, the menu, the shortcut and the clean-up of the buttons are done by the toolkit.
For a page in the side panel, build it with ui.widgets.PanelShell and call
self.host.panel.add_page(...). To work with another tool, use self.host.tool("<folder>").
"""

TOOLS = [
    "site_circles",
    "search_group",
    "cells_interfered_wedge",
    "source_finder",
    "week_memory",
    "week_plan",
]

# separate plugins that this toolkit replaces (folder names)
OLD_PLUGINS = {
    "site_circles": "Site Circles",
    "site_circles_tool": "Site Circles (first version)",
    "search_group": "Search Group",
    "cells_interfered_wedge": "Cells Interfered Wedge",
    "rfi_wedges": "RFI Wedges",
}
