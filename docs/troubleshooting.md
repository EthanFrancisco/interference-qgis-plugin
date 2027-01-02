# Problems and fixes

<a href="images/problems.png#gh-light-mode-only"><img alt="The four most common problems. A site is missing: press All. The wedges are not on the screen: More, Zoom to wedges. A circle is gone: Edit, Bring back circles. The wrong file was run: go to that week on Weeks and press Remove" src="images/problems.png"></a><a href="images/problems-dark.png#gh-dark-mode-only"><img alt="The four most common problems. A site is missing: press All. The wedges are not on the screen: More, Zoom to wedges. A circle is gone: Edit, Bring back circles. The wrong file was run: go to that week on Weeks and press Remove" src="images/problems-dark.png"></a>

### Something else?

Choose what it is about, then click what you see.

<p align="center">
<a href="#installing"><img alt="Installing" src="images/fix-install.png" width="32%"></a>
<a href="#running-the-wedges"><img alt="Running the wedges" src="images/fix-run.png" width="32%"></a>
<a href="#empty-lists"><img alt="Empty lists" src="images/fix-empty.png" width="32%"></a>
<a href="#circles-and-the-schedule"><img alt="Circles and the schedule" src="images/fix-circles.png" width="32%"></a>
<a href="#saved-weeks"><img alt="Saved weeks" src="images/fix-weeks.png" width="32%"></a>
<a href="#it-feels-slow"><img alt="It feels slow" src="images/fix-slow.png" width="32%"></a>
</p>

### Installing

<details>
<summary><b>“Old copies still on”</b></summary>

**Fix:** click **Turn them off**.

The old separate plugins use the same shortcuts as the toolkit.

</details>

<details>
<summary><b>The plugin is not in the list after installing</b></summary>

**Fix:** install the ZIP as it is, not unpacked.

QGIS must be version 3.22 or later.

</details>

<details>
<summary><b>“Could not start”</b></summary>

**Fix:** restart QGIS.

If the message stays, open **View > Panels > Log Messages > Interference Toolkit** and [report it](#report-a-problem).

</details>

<details>
<summary><b>The side panel is gone</b></summary>

**Fix:** press **Ctrl+Alt+D**.

</details>

### Running the wedges

<details>
<summary><b>“The two files are swapped”</b></summary>

**Fix:** choose the weekly file under **Weekly** and the masterlist under **Masterlist**.

</details>

<details>
<summary><b>“No sheet has the columns” or “has no column”</b></summary>

**Fix:** check that it is the right file, and that no column was renamed.

The message lists what it found. Compare it with [Files and data](files.md#files-you-need).

</details>

<details>
<summary><b>“is in use or locked”</b></summary>

**Fix:** close the file in Excel and run again.

</details>

<details>
<summary><b>“is damaged or was not copied completely”</b></summary>

**Fix:** copy or download the file again. Or open it in Excel and save it again.

</details>

<details>
<summary><b>“is in the old Excel format” or “is an Excel Binary Workbook”</b></summary>

**Fix:** open it in Excel and use **Save As** with the type Excel Workbook (`.xlsx`).

</details>

<details>
<summary><b>“is protected with a password or a label”</b></summary>

**Fix:** open it in Excel and save a copy without the protection.

If your company does not allow that, ask who made the file.

</details>

<details>
<summary><b>“has formulas without results”</b></summary>

**Fix:** open the file in Excel, save it and run again.

</details>

<details>
<summary><b>“No files can be saved”</b></summary>

**Fix:** choose another output folder.

</details>

<details>
<summary><b>“Done: no wedges”</b></summary>

**Fix:** check the latitude, longitude and azimuth in the masterlist.

They are empty, swapped or in meters.

</details>

<details>
<summary><b>Many cells are unmatched</b></summary>

**Fix:** use a recent masterlist.

The names of these cells are not in it. The **Unmatched** tab lists them.

</details>

<details>
<summary><b>The wedges are not on the screen</b></summary>

**Fix:** choose **More > Zoom to wedges**.

The map does not move after a run.

</details>

<details>
<summary><b>“This computer has not enough free memory”</b></summary>

**Fix:** close other programs and run again.

</details>

### Empty lists

<details>
<summary><b>Sites are missing on Wedges, Locate or Weeks</b></summary>

**Fix:** press **All** above the pages.

The lists follow the territory, province and town that you chose.

</details>

<details>
<summary><b>An indoor site is missing</b></summary>

Nothing to fix. Only outdoor cells count, for now.

</details>

<details>
<summary><b>The province list is empty</b></summary>

**Fix:** run the wedges once.

If it stays empty, the files have no `TERR.PROV.TOWN`.

</details>

<details>
<summary><b>Locate finds no likely source</b></summary>

This is often right: the cells do not point to one place. The text on the page says why.

</details>

<details>
<summary><b>Locate finds no daily dBm levels</b></summary>

**Fix:** use a weekly file with a column for each day.

With only the number of days, the search works but finds fewer sources.

</details>

<details>
<summary><b>Weeks has nothing to compare</b></summary>

**Fix:** press **Add older weeks...**.

Only one week is saved.

</details>

<details>
<summary><b>An older week is left out</b></summary>

The headers of that file have no dates, so its week is not known.

“Another sheet has more cells” means that the workbook has the same week twice. The fuller sheet was read, so there is nothing to fix.

</details>

<details>
<summary><b>There is no Impact column</b></summary>

The weekly file has no Health Index for the same days.

</details>

<details>
<summary><b>Proof of fix is empty</b></summary>

**Fix:** mark the circle as **Visited**, and run the file of a later week.

</details>

### Circles and the schedule

<details>
<summary><b>A circle was deleted by mistake</b></summary>

**Fix:** choose **Visits > Schedule > Edit > Bring back circles...**.

</details>

<details>
<summary><b>“Save your QGIS project first”</b></summary>

**Fix:** save the project, then add the circle again.

</details>

<details>
<summary><b>“This site has no name” or “no usable latitude and longitude”</b></summary>

**Fix:** correct that site in the Sites layer.

Or choose the right layer under **Setup**.

</details>

<details>
<summary><b>A site was not added again</b></summary>

It has a circle already. Adding it moves that circle to the new date.

</details>

<details>
<summary><b>A day is full, or red on the plan board</b></summary>

**Fix:** take the next day that the plugin offers, or move a stop to another day.

A full day is 5 trackings or 7 verifications, or a mix.

</details>

<details>
<summary><b>Nothing can be planned on a day, or it says “day off”</b></summary>

**Fix:** press **Days off** on the plan board and untick the day.

It is a holiday, or marked as a day off.

</details>

<details>
<summary><b>A new Appsheet could not be used</b></summary>

**Fix:** choose a file with a column for the latitude and one for the longitude.

The weekly file and the masterlist have their own buttons in the block diagram.

</details>

<details>
<summary><b>Circles differ from the safety copy</b></summary>

**Fix:** click that button and tick what to bring back.

QGIS stopped before the project was saved.

</details>

<details>
<summary><b>QGIS asks about unavailable layers</b></summary>

**Fix:** give either answer, then choose **Edit > Bring back circles...**.

</details>

<details>
<summary><b>The route goes in straight lines</b></summary>

**Fix:** install the ZIP **with roads**, or choose the road file with **Route > Add roads...**.

</details>

<details>
<summary><b>Google Maps shows only part of the day</b></summary>

Google Maps takes 11 places on a computer, and 5 in the browser of a phone.

</details>

### Saved weeks

<details>
<summary><b>A week was run with the wrong file</b></summary>

**Fix:** on **Weeks**, move the slider to that week and press **Remove...**.

</details>

<details>
<summary><b>“The saved weeks were damaged”</b></summary>

**Fix:** read the weekly files again with **Add older weeks...**.

The damaged file is kept beside the new one.

</details>

### It feels slow

<details>
<summary><b>Right after a run</b></summary>

**Fix:** wait until the bar in the side panel is done.

The plugin still reads the file and searches for sources.

</details>

<details>
<summary><b>Moving the map</b></summary>

**Fix:** remove the wedge layers of old weeks from the project.

The files stay in the output folder.

</details>

<details>
<summary><b>Opening pages and lists</b></summary>

**Fix:** turn off **Animations** at the top of **Plugins > Interference Toolkit > About Interference Toolkit**. The pictures in the help and the guide stand still then too.

</details>

### Report a problem

Tell the person who gave you the plugin<!-- github only -->, or open an [issue](https://github.com/EthanFrancisco/interference-qgis-plugin/issues/new/choose), which everybody on the internet can read<!-- end -->. Write down:

1. The versions: choose **About** in the help, press **Copy the details** and paste them. They hold no site data.
2. What you clicked, and what happened.
3. The text under **View > Panels > Log Messages > Interference Toolkit**.

Leave out site names, cell names, coordinates and files.

<!-- github only -->
<br>

<div align="center">

← [Files and data](files.md) &nbsp;&nbsp; · &nbsp;&nbsp; [All pages](README.md) &nbsp;&nbsp; · &nbsp;&nbsp; [Words and the map](words.md) →

</div>
<!-- end -->
