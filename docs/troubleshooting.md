# Problems and fixes

<img alt="The four most common problems. A site is missing: press All. The wedges are not on the screen: More, Zoom to wedges. A circle is gone: Edit, Bring back circles. The wrong file was run: go to that week on Weeks and press Remove" src="images/problems.png#gh-light-mode-only"><img alt="The four most common problems. A site is missing: press All. The wedges are not on the screen: More, Zoom to wedges. A circle is gone: Edit, Bring back circles. The wrong file was run: go to that week on Weeks and press Remove" src="images/problems-dark.png#gh-dark-mode-only">

### Something else?

Open the group that fits, then click the message or what you see.

<details>
<summary><b>Installing</b></summary>

<details>
<summary><i>Old copies still on</i></summary>

Click **Turn them off**. The separate plugins and the toolkit use the same shortcuts

</details>

<details>
<summary>The plugin is not in the list after installing</summary>

Install the ZIP as it is, not unpacked. Your QGIS must be 3.22 or later

</details>

<details>
<summary><i>Could not start: ...</i></summary>

Restart QGIS. If it stays, look under **View > Panels > Log Messages > Interference Toolkit** and report it

</details>

<details>
<summary>The side panel is gone</summary>

Press **Ctrl+Alt+D**

</details>


</details>

<details>
<summary><b>Running the wedges</b></summary>

<details>
<summary><i>... is damaged or was not copied completely</i></summary>

Copy or download the file again. Or open it in Excel and save it again

</details>

<details>
<summary><i>... is in the old Excel format (.xls)</i>, or <i>... is an Excel Binary Workbook (.xlsb)</i></summary>

Open it in Excel and use **Save As** with the type Excel Workbook (`.xlsx`)

</details>

<details>
<summary><i>... is protected with a password or a label</i></summary>

Open it in Excel and save a copy without the protection. If your company does not allow that, ask who made the file

</details>

<details>
<summary><i>No sheet of ... has the columns ...</i></summary>

It is the wrong file, or a column was renamed. The message lists the sheets it found. Compare the columns with [Files and data](files.md#files-you-need)

</details>

<details>
<summary><i>... has formulas without results</i></summary>

Open the file in Excel, save it and try again

</details>

<details>
<summary><i>The two files are swapped</i></summary>

Choose the weekly file under **Weekly** and the masterlist under **Masterlist**

</details>

<details>
<summary><i>... has no column ...</i></summary>

It is the wrong file, or the column was renamed. The message lists the columns it found. Compare them with [Files and data](files.md#files-you-need)

</details>

<details>
<summary><i>... is in use or locked</i></summary>

Close the file in Excel and run again

</details>

<details>
<summary><i>No files can be saved in ...</i></summary>

Choose another output folder

</details>

<details>
<summary><i>Done: no wedges ...</i></summary>

Latitude and longitude in the masterlist are empty, swapped or in meters, or the azimuth is missing

</details>

<details>
<summary>Many cells are <i>unmatched</i></summary>

Their names are not in the masterlist. Check that the masterlist is a recent one. The **Unmatched** tab lists them

</details>

<details>
<summary>The wedges are not on the screen</summary>

The map does not move after a run. Use **More > Zoom to wedges**

</details>

<details>
<summary><i>This computer has not enough free memory</i></summary>

Close other programs and run again

</details>


</details>

<details>
<summary><b>Empty lists</b></summary>

<details>
<summary>Sites are missing on Wedges, Locate or Weeks</summary>

Look at the territory, province and town above the pages. **All** shows everything

</details>

<details>
<summary>The province list is empty</summary>

Run the wedges once. If it stays empty, the files have no `TERR.PROV.TOWN`

</details>

<details>
<summary>Locate finds no likely source</summary>

This is often right: the cells do not point to one place. The text on the page says why

</details>

<details>
<summary>Locate says that no daily dBm levels were found</summary>

The file has only the number of days. The search still works, but finds fewer sources

</details>

<details>
<summary>Weeks has nothing to compare</summary>

Only one week is saved. Use **Add older weeks...**

</details>

<details>
<summary>An older week is left out</summary>

Its headers have no dates, so its week is not known

</details>

<details>
<summary><i>another sheet has more cells of ...</i></summary>

The workbook has the same week on two sheets. The fuller one was read, so there is nothing to do

</details>

<details>
<summary>There is no <i>Impact</i> column</summary>

The weekly file has no Health Index for the same days

</details>

<details>
<summary>Proof of fix is empty</summary>

No circle is marked **Visited** yet, or no later week is saved

</details>

<details>
<summary>An indoor site is missing</summary>

Only outdoor cells count, for now

</details>


</details>

<details>
<summary><b>Circles and the schedule</b></summary>

<details>
<summary><i>Save your QGIS project first</i></summary>

Save the project, then add the circle again

</details>

<details>
<summary><i>This site has no name in the SITE NAME column</i></summary>

Fill that column in the Sites layer, or choose the right layer under **Setup**

</details>

<details>
<summary><i>... has no usable latitude and longitude</i></summary>

Correct the place of that site in the Sites layer

</details>

<details>
<summary>A site was not added again</summary>

It has a circle already. Adding it moves that circle to the new date

</details>

<details>
<summary>A button says that circles differ from the safety copy</summary>

QGIS stopped before the project was saved. Click it and tick what to bring back

</details>

<details>
<summary>A day is full, or red on the plan board</summary>

A full day is 5 trackings or 7 verifications, or a mix. Take the next day that the plugin offers, or move a stop to another day

</details>

<details>
<summary>Nothing can be planned on a day, or it says "day off"</summary>

It is a holiday, or marked as a day off. Press **Days off** on the plan board and untick it to work on that day

</details>

<details>
<summary>A new Appsheet could not be used</summary>

It needs a column with the latitude and one with the longitude. The weekly file and the masterlist have their own buttons in the block diagram

</details>

<details>
<summary>A circle was deleted by mistake</summary>

**Sites > Schedule > Edit > Bring back circles...**

</details>

<details>
<summary>QGIS asks about unavailable layers</summary>

Either answer is fine. Then use **Edit > Bring back circles...**

</details>

<details>
<summary>The route goes in straight lines</summary>

The roads are not there. Install the ZIP with roads, or choose the road file with **Route > Add roads...**

</details>

<details>
<summary>Google Maps shows only part of the day</summary>

It takes 11 places on a computer and 5 in the browser of a phone

</details>


</details>

<details>
<summary><b>Saved weeks</b></summary>

<details>
<summary>A week was run with the wrong file</summary>

On **Weeks**, move the slider to it and click **Remove...**

</details>

<details>
<summary><i>The saved weeks were damaged, so a new file was begun</i></summary>

Read the weekly files again with **Add older weeks...**. The damaged file is kept beside the new one

</details>


</details>

<details>
<summary><b>It feels slow</b></summary>

- Wait until the bar in the side panel is done. Reading a weekly file and searching for sources go on in the background.
- Turn off **Plugins > Interference Toolkit > Animations**.
- Remove wedge layers of old weeks from the project. They stay in the output folder.

</details>

### Report a problem

Open an [issue](https://github.com/EthanFrancisco/interference-qgis-plugin/issues/new), or tell the person who gave you the plugin. Write down:

1. The versions: choose **About** in the help, press **Copy the details** and paste them. They hold no site data.
2. What you clicked, and what happened.
3. The text under **View > Panels > Log Messages > Interference Toolkit**.

Leave out site names, cell names, coordinates and files.

<br>

<div align="center">

← [Files and data](files.md) &nbsp;&nbsp; · &nbsp;&nbsp; [All pages](README.md) &nbsp;&nbsp; · &nbsp;&nbsp; [Words and the map](words.md) →

</div>
