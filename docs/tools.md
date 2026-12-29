# How to use each tool

The tools share one side panel. Switch between them with **Sites**, **Search** and **Wedges** at the top, or with the shortcuts.

## From interference to a drive-test plan

1. Press **Ctrl+Alt+W**, choose the files and press **Run**.
2. In the side panel, open **Wedges**. The worst sites are at the top.
3. Set the date on the **Sites** page, then select the sites you want on the **Wedges** page and click **Plan selected sites**.
4. The **Schedule** tab opens with the new circles. Select a day and use **Play route** to see the visiting order on the map.

Sites are matched by BCF Name, so choose your sites layer under **Sites > Setup** first. Sites that already have a circle keep their date.

## Site Circles (Ctrl+Alt+D)

Save the QGIS project first. Circles are stored in `site_circles.gpkg` beside it.

1. Open **Setup** and choose the **Sites** layer or group, the **Sources** layer or group and, if you have one, the **Interference** layer.
2. Pick a date and radius (1500 m by default), click **Add circle**, then click a site on the map. The circle goes into *DT Scheduling > week > day*.
3. Click **Select inside**, then a site that has a circle, to list its sites and sources.
4. The **Schedule** tab groups circles by week and day, with route order, daily limits, interference priority and a visit log (Planned, Ongoing, Visited). **Play route** is on its toolbar and in the right-click menu. The line it draws is straight, not a road route.

After a wedge run, the new wedges become the interference layer by themselves. The interference layer can also be the *Interfered Cells* table or the *Interfered Cells (Outdoor)* wedge layer from Cells Interfered Wedge, or any layer with a BCF Name column and a days column. Cells with 4 days or more count as interfered.

Column names, limits and priority levels are settings at the top of `interference_toolkit/tools/site_circles/site_circles.py`. The daily limits and the High and Medium levels are first guesses.

## Search Group (Ctrl+Alt+F)

1. Choose a layer group and, if you like, one field.
2. Type or paste terms separated by commas or new lines, or load them from a CSV or TXT file under **More actions**.
3. Press **Search** or Ctrl+Enter. Click a result to zoom to it, or right-click it for more.
4. **Show only matches** hides everything else in the group. The project file always keeps your original styles.

## Cells Interfered Wedge (Ctrl+Alt+W)

1. Choose the **Weekly** CSV, the **Masterlist** CSV and an **Output** folder.
2. Set **Min days interfered** (4 by default) and press **Run**.
3. The table and the wedge layer are added to the project, and the results open from the bar at the bottom.

It keeps cells interfered for at least the minimum days and matches them through four lookup columns: Transceiver Name, Cell Name, Valid Cell Name and U2000 Cell Name w/o 4RFS. Outdoor cells become wedges with a radius of 0.00065 degrees (about 72 m) and a width of 60, 35 (L/R) or 20 (LC/RC) degrees.

To use your own style, put `wedge_style.qml` in `interference_toolkit/tools/cells_interfered_wedge/`.
