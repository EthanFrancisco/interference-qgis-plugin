# Files and data

<a href="images/files.gif#gh-light-mode-only"><img alt="What goes in: the weekly file, the masterlist, the Sites layer and, if you have one, the Sources layer. What is saved: results in your output folder, circles and visits beside your project, saved weeks, roads and choices on this computer" src="images/files.gif"></a><a href="images/files-dark.gif#gh-dark-mode-only"><img alt="What goes in: the weekly file, the masterlist, the Sites layer and, if you have one, the Sources layer. What is saved: results in your output folder, circles and visits beside your project, saved weeks, roads and choices on this computer" src="images/files-dark.gif"></a>

### Files you need

<a href="images/columns.png#gh-light-mode-only"><img alt="The columns of the weekly file and the masterlist, with the ones that must be there in green and the ones that make it better in yellow" src="images/columns.png"></a><a href="images/columns-dark.png#gh-dark-mode-only"><img alt="The columns of the weekly file and the masterlist, with the ones that must be there in green and the ones that make it better in yellow" src="images/columns-dark.png"></a>

Both files can be Excel workbooks (`.xlsx`, `.xlsm`), CSV or TXT. You can mix them. In a workbook, the sheet is found by its columns, whatever its name. If more than one sheet fits, you are asked which one.

<details>
<summary><b>All columns, and what each is for</b></summary>

#### Weekly assessment

An Excel workbook, CSV or TXT file. Lines above the column names are skipped.

| Column | Needed | For |
|---|---|---|
| `CellName_NORFS` | Yes | Matching with the masterlist |
| `Days >-105` | Yes | How many days a cell was interfered |
| `BCF Name` | For most lists | Putting cells together as a site |
| Uplink interference in dBm, one column for each day with the date in its name | For Locate and Weeks | Levels day by day, and which week the file is from |
| Health Index, one column for each of the same days | No | The *Impact* column |
| `Territory` | For T1 to T5 | The territory choice |
| `TERR.PROV.TOWN`, `Town` | No | The province and town choice |
| `Remarks` | No | Copied to the results |

#### Masterlist

An Excel workbook, CSV or TXT file.

| Column | Needed | For |
|---|---|---|
| `Transceiver Name`, `Cell Name`, `Valid Cell Name`, `U2000 Cell Name w/o 4RFS` | At least one | Matching with the weekly file, in this order |
| `Azimuth`, `Latitude`, `Longitude` | Yes | Drawing the wedge. Latitude and longitude in degrees |
| `Coverage Type` | Yes | Only outdoor cells get a wedge |
| `LTE Band` | For Locate | The search looks at each band by itself |

#### Layers in the project

| Layer | Needed | Columns |
|---|---|---|
| Sites, points | For circles. Without it, the places come from the masterlist of the last runs | `SITE NAME` and `BCF Name` |
| Sources, points | No | Such as `Source Number`, `Source Name`, `Activity`, `Status`. Found by itself when it is named `Appsheet` |

</details>

### Put in a newer file

All three files have a button in the block diagram (**Ctrl+Alt+W**). Choose the newer file there.

<a href="images/newfile.png#gh-light-mode-only"><img alt="The three file buttons of the block diagram. 1 Weekly: a week is added, then press Run. 2 Masterlist: takes the place of the old one, then press Run. 3 Appsheet: takes the place of the old one, nothing more to do" src="images/newfile.png"></a><a href="images/newfile-dark.png#gh-dark-mode-only"><img alt="The three file buttons of the block diagram. 1 Weekly: a week is added, then press Run. 2 Masterlist: takes the place of the old one, then press Run. 3 Appsheet: takes the place of the old one, nothing more to do" src="images/newfile-dark.png"></a>

<details>
<summary><b>What the plugin says about the new file</b></summary>

- **Weekly**: as which week it was saved, or that it replaces a week that was saved before. An older week does not take the place of the newest one in the lists.
- **Masterlist**: how many sites are new, and which sites have another place now (more than about 200 m). Look at the circles of those.
- **Appsheet**: how many sources are new, how many are not in it any more, and their names. **Put the old one back** undoes it.

The Appsheet can be a CSV or Excel file, or a map file such as GeoPackage, KML, GeoJSON or Shapefile. The columns with the latitude and longitude are found by their names, else by what is in them. When that is not clear, the plugin asks once. It is copied to a file beside the project, so the original can be moved or deleted. The layer keeps its name, style and place in the *Layers* panel. The same button is under **Visits > Setup** as **New file...**.

When you add a newer Appsheet with QGIS itself, a message offers to use it instead of the old one.

</details>

### Where it is saved

<details>
<summary><b>All files, with their names</b></summary>

| What | Where |
|---|---|
| Results of a run: `cells_interfered_wedge_*.gpkg`, `attribute_table_*.csv` (only with *Export table* ticked), `still_unmatched_*.csv`, `likely_sources_*.gpkg` | The output folder that you chose |
| Circles, with their dates, visits and notes | `circles.gpkg` beside the project, and the project file. Circles from before 1.9.1 are in `site_circles.gpkg` |
| The Appsheet that you put in | `appsheet_<date>.gpkg` beside the project. Older ones stay there, and may be deleted |
| Safety copy of the schedule | `<project>_schedule_copy.json` beside the project |
| Pictures for the DTE | `day plan pictures` beside the project |
| Saved weeks | `interference_toolkit/history.sqlite` in the QGIS profile folder |
| Roads | `interference_toolkit/philippines.roads` in the QGIS profile folder |
| Territory, days off, file names and other choices | The QGIS settings of this computer |

</details>

<details>
<summary><b>Find the profile folder, move to another computer, or copy a project</b></summary>

To find the profile folder, choose **Settings > User Profiles > Open Active Profile Folder** in QGIS.

**Moving to another computer.** Copy the folder of the project with everything in it. The saved weeks do not go along: copy `history.sqlite` while QGIS is closed on both computers, or read the weekly files again with **Weeks > Add older weeks...**.

**A second project in the same folder.** After *Save as* in the same folder, both projects use the same circles file, so moving a circle in one moves it in the other. Use another folder for a copy.

</details>

### Keep it private

- All of these files hold real site data. Keep them <!-- github only -->out of this repository, its issues and its screenshots, and <!-- end -->inside the team.
- The plugin works offline. Only **Open route in Google Maps** sends something: the coordinates of the circles, without names, and only when you click it. **Copy the Google Maps link** puts the same coordinates in a link, so think about who you send it to. **Copy the day plan** also has the names of the sites and sources, for your own group only.

<!-- github only -->
<br>

<div align="center">

← [How to use each tool](tools.md) &nbsp;&nbsp; · &nbsp;&nbsp; [All pages](README.md) &nbsp;&nbsp; · &nbsp;&nbsp; [Problems and fixes](troubleshooting.md) →

</div>
<!-- end -->
