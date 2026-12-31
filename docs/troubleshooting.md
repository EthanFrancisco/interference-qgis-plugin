# Problems and fixes

![The four most common problems. A site is missing: press All. The wedges are not on the screen: More, Zoom to wedges. A circle is gone: Edit, Bring back circles. The wrong file was run: go to that week on Weeks and press Remove](images/problems.png)

## Something else?

Open the group that fits, and look for the message or for what you see.

<details>
<summary><b>Installing</b></summary>

| What you see | What to do |
|---|---|
| *Old copies still on* | Click **Turn them off**. The separate plugins and the toolkit use the same shortcuts |
| The plugin is not in the list after installing | Install the ZIP as it is, not unpacked. Your QGIS must be 3.22 or later |
| *Could not start: ...* | Restart QGIS. If it stays, look under **View > Panels > Log Messages > Interference Toolkit** and report it |
| The side panel is gone | Press **Ctrl+Alt+D** |

</details>

<details>
<summary><b>Running the wedges</b></summary>

| What you see | What to do |
|---|---|
| *... is an Excel workbook* | Open it in Excel and save it as CSV |
| *The two files are swapped* | Choose the weekly file under **Weekly** and the masterlist under **Masterlist** |
| *... has no column ...* | It is the wrong file, or the column was renamed. The message lists the columns it found. Compare them with [Files and data](files.md#files-you-need) |
| *... is in use or locked* | Close the file in Excel and run again |
| *No files can be saved in ...* | Choose another output folder |
| *Done: no wedges ...* | Latitude and longitude in the masterlist are empty, swapped or in meters, or the azimuth is missing |
| Many cells are *unmatched* | Their names are not in the masterlist. Check that the masterlist is a recent one. The **Unmatched** tab lists them |
| The wedges are not on the screen | The map does not move after a run. Use **More > Zoom to wedges** |
| *This computer has not enough free memory* | Close other programs and run again |

</details>

<details>
<summary><b>Empty lists</b></summary>

| What you see | What to do |
|---|---|
| Sites are missing on Wedges, Locate or Weeks | Look at the territory, province and town above the pages. **All** shows everything |
| The province list is empty | Run the wedges once. If it stays empty, the files have no `TERR.PROV.TOWN` |
| Locate finds no likely source | This is often right: the cells do not point to one place. The text on the page says why |
| Locate says that no daily dBm levels were found | The file has only the number of days. The search still works, but finds fewer sources |
| Weeks has nothing to compare | Only one week is saved. Use **Add older weeks...** |
| An older week is left out | Its headers have no dates, so its week is not known |
| There is no *Impact* column | The weekly file has no Health Index for the same days |
| Proof of fix is empty | No circle is marked **Visited** yet, or no later week is saved |
| An indoor site is missing | Only outdoor cells count, for now |

</details>

<details>
<summary><b>Circles and the schedule</b></summary>

| What you see | What to do |
|---|---|
| *Save your QGIS project first* | Save the project, then add the circle again |
| *This site has no name in the SITE NAME column* | Fill that column in the Sites layer, or choose the right layer under **Setup** |
| *... has no usable latitude and longitude* | Correct the place of that site in the Sites layer |
| A site was not added again | It has a circle already. Adding it moves that circle to the new date |
| A button says that circles differ from the safety copy | QGIS stopped before the project was saved. Click it and tick what to bring back |
| A circle was deleted by mistake | **Sites > Schedule > Edit > Bring back circles...** |
| QGIS asks about unavailable layers | Either answer is fine. Then use **Edit > Bring back circles...** |
| The route goes in straight lines | The roads are not there. Install the ZIP with roads, or choose the road file with **Route > Add roads...** |
| Google Maps shows only part of the day | It takes 11 places on a computer and 5 in the browser of a phone |

</details>

<details>
<summary><b>Saved weeks</b></summary>

| What you see | What to do |
|---|---|
| A week was run with the wrong file | On **Weeks**, move the slider to it and click **Remove...** |
| *The saved weeks were damaged, so a new file was begun* | Read the weekly files again with **Add older weeks...**. The damaged file is kept beside the new one |

</details>

<details>
<summary><b>It feels slow</b></summary>

- Wait until the bar in the side panel is done. Reading a weekly file and searching for sources go on in the background.
- Turn off **Plugins > Interference Toolkit > Animations**.
- Remove wedge layers of old weeks from the project. They stay in the output folder.

</details>

## Report a problem

Open an [issue](https://github.com/EthanFrancisco/interference-qgis-plugin/issues/new), or tell the person who gave you the plugin. Write down:

1. The version, from **Plugins > Interference Toolkit > About Interference Toolkit**, and your QGIS version.
2. What you clicked, and what happened.
3. The text under **View > Panels > Log Messages > Interference Toolkit**.

Leave out site names, cell names, coordinates and files.
