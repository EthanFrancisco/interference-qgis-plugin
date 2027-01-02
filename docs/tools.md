# How to use each tool

One picture for each tool. Open **All details** below it when you want to know more. New here? Begin with [Getting started](getting-started.md).

<a href="images/window.png#gh-light-mode-only"><img alt="The QGIS window with the side panel. 1 the tools on the toolbar, 2 the green line that says what to do next, 3 the territory, 4 a site in the list" src="images/window.png"></a><a href="images/window-dark.png#gh-dark-mode-only"><img alt="The QGIS window with the side panel. 1 the tools on the toolbar, 2 the green line that says what to do next, 3 the territory, 4 a site in the list" src="images/window-dark.png"></a>

<details>
<summary><b>Names and shortcuts</b></summary>

The tools share one side panel. Switch between them with the tabs at the top, or with the shortcuts. A tab has a short name and the menu has the full name. The picture is the same everywhere.

| | In the menu | On the tab | Shortcut |
|---|---|---|---|
| <img alt="" src="../interference_toolkit/icons/site_circles.svg" width="24"> | Site Circles | **Visits** | Ctrl+Alt+D |
| <img alt="" src="../interference_toolkit/icons/search_group.svg" width="24"> | Search Group | **Search** | Ctrl+Alt+F |
| <img alt="" src="../interference_toolkit/icons/cells_interfered_wedge.svg" width="24"> | Cells Interfered Wedge | **Wedges** | Ctrl+Alt+W |
| <img alt="" src="../interference_toolkit/icons/source_finder.svg" width="24"> | Source Finder | **Locate** | Ctrl+Alt+L |
| <img alt="" src="../interference_toolkit/icons/week_memory.svg" width="24"> | Week Memory | **Weeks** | Ctrl+Alt+K |
| <img alt="" src="../interference_toolkit/icons/week_plan.svg" width="24"> | Plan My Week | a window of its own | Ctrl+Alt+B |

</details>

### Help

<a href="images/help.gif#gh-light-mode-only"><img alt="The help in the side panel. 1 press Help on any page, 2 search the help, 3 click a green word to see that button" src="images/help.gif"></a><a href="images/help-dark.gif#gh-dark-mode-only"><img alt="The help in the side panel. 1 press Help on any page, 2 search the help, 3 click a green word to see that button" src="images/help-dark.gif"></a>

<details>
<summary><b>All details</b></summary>

**Help** at the top of the side panel opens short steps for the page you are on. Click a green word to see where that button is: the plugin goes there and puts an orange ring around it. Press **Help** again to read on. The block diagram and the plan board have a **?** button, and the menu has *Help and guide*. Choose **Something is wrong** when something does not work, or type a word in the search.

**Full guide**, beside *Back*, opens these pages in a window of their own, with their pictures and a search. It works without internet. The search of the help also finds what is in the full guide.

After a first install, a message says which files you need and shows the first three steps. **About**, the last topic of the help, has the version, what is new and *Copy the details*, to send with a screenshot when something goes wrong. The details hold no site data.<!-- github only --> The text of the help is in `interference_toolkit/ui/help_text.py`, with the name of the person to ask in `CONTACT`.<!-- end -->

</details>

### What comes next

The green line under the page buttons names the next step. **Click it to go there.**

<details>
<summary><b>All details</b></summary>

The green line under the page buttons says the next step of the week. Click it to go there. It takes the first of these that is true:

1. No week is saved yet: run the wedges.
2. There are stops today: open the schedule.
3. Circles of the last four weeks passed their date and are not marked Visited: mark them or plan them again.
4. Last week is not saved yet: run the wedges when you have its file. After a run this step is done until next Monday, also when the file was of an older week.
5. Nothing is planned this week (when no working day is left, next week): open the plan board.
6. Else the next stops, or Proof of fix when everything is visited.

Point at the line to see all of it at once. **Next-step hints** under **Interference Toolkit > About Interference Toolkit** switches it off.

QGIS tells you when there is a newer version of the plugin. It looks a little after the start and every few hours while QGIS is open. **Check for updates** under **Interference Toolkit > About Interference Toolkit** looks at once. When there is a newer version, the same button downloads it. To hear of pre-releases too, the versions to try before a release, tick **Pre-releases** in the same place. It is off at first.

</details>

### Territory, province and town

Press your territory once. Every list follows it, and this computer remembers it.

<details>
<summary><b>All details</b></summary>

The buttons **All** and **T1** to **T5** above the pages choose whose sites you see. The choice stays on this computer until you change it, so each colleague sets it once. **Province** and **town** below it narrow this down. The provinces are those of the chosen territory, and the towns those of the chosen province.

- Filtered: the lists of **Wedges**, **Locate** and **Weeks**, the suggestions in **Plan my week**, the results in the wedge window, and the layers *Interfered Cells*, *Interfered Cells (Outdoor)*, *Likely sources* and *Weeks* on the map.
- The points of *Likely sources* and *Weeks* are on the map but not in the Layers panel. Use **Show on map** on **Locate** and **Weeks**.
- Not filtered: circles and the schedule, Proof of fix, Search, and the CSV and GeoPackage files that a run saves.
- The interference priority of a circle counts only the cells that are shown, so near a border it can be lower than under **All**.
- T1 to T5 are read from the *Territory* column of the weekly file, also when written like `t1`, `Territory 1` or `1`. Without it, `TERR.PROV.TOWN` is tried, then the same columns of the masterlist.
- Province, town and vendor come from `TERR.PROV.TOWN`, written like `T1.ABC.VENDOR.PROVINCE.TOWN`. What comes after the vendor is the province and then the town, which may have a dot in its name. Without a town there, the *Town* column counts.
- The *Vendor* column is in the tables of **Wedges**, **Weeks**, **Visits** and the wedge window, in the CSV of a run and in its layers. There is no filter for it. The card of a site shows its territory, province, town and vendor.
- All this is saved for each site with every run. After updating from a version before 1.8.0, run the wedges once. Until then the province list is empty.
- Cells without a territory or province show only under **All**. While a territory or province is chosen, a line under the choices says how many there are. Point at it for an example.
- Choosing another territory keeps the province when it has sites there too, and else goes back to all provinces.

</details>

### From interference to a drive-test plan

The whole round in pictures: [The week, step by step](weekly-routine.md).

<details>
<summary><b>All details</b></summary>

1. Press **Ctrl+Alt+W**, choose the files and press **Run**.
2. In the side panel, open **Wedges**. The worst sites are at the top.
3. Set the date on the **Visits** page, then select the sites you want on the **Wedges** page and click **Plan on** with that date. When they do not all fit on that day, it offers the next days with room.
4. The **Schedule** tab opens with the new circles. Select a day and use **Route > Play route** to see the visiting order on the map.

Sites are matched by BCF Name. Without a Sites layer, the places come from the masterlist, see *Without a Sites layer* below. Sites that already have a circle keep their date.

</details>

### Tracking and Verification

<a href="images/stops.png#gh-light-mode-only"><img alt="Two kinds of stops. Tracking drives every road inside a circle: Add circle, then click a site. Verification checks if a known source is still active: Verify, then click the source, and it gets a purple pin. A full day is 5 trackings, or 4 and 1 verification, 3 and 2, 2 and 4, 1 and 5, or 7 verifications" src="images/stops.png"></a><a href="images/stops-dark.png#gh-dark-mode-only"><img alt="Two kinds of stops. Tracking drives every road inside a circle: Add circle, then click a site. Verification checks if a known source is still active: Verify, then click the source, and it gets a purple pin. A full day is 5 trackings, or 4 and 1 verification, 3 and 2, 2 and 4, 1 and 5, or 7 verifications" src="images/stops-dark.png"></a>

One day can have both.

<details>
<summary><b>All details</b></summary>

- **Verify** on the Visits page works with a click on the map. For several at once, list sources with **Select inside**, or on the **Schedule** tab with **Visit > List the sources inside**, select rows in the **Sources** tab and press **Verify the selected sources**. The right mouse button there, and on a source on the Search page, has it too.
- Verifications are chosen by people. The board never suggests them, and *Fill the week* only uses the room that they leave for trackings.
- A verification has a date, a visit state and a note like a circle, and the same safety copy. Its name begins with *Verify:*. It has no area, so it counts no cells, gives no overlap warning and is not in *Proof of fix*. In the file it is a circle of 50 m.
- The export of the schedule has a column *Activity*.

</details>

### What fits on a day

A full day is **5 trackings** or **7 verifications**. A mixed day shares it: 4 trackings leave room for 1 verification, 3 for 2, 2 for 4, and 1 for 5.

<details>
<summary><b>All details</b></summary>

No day gets more, whichever way a stop is added:

- **Add circle**, **Verify**, **Plan on**, **Plan this source** and the site card: when the day is full or a day off, the plugin names the next working day with room and asks whether to use it. Many at once are spread over the next days with room, after one question. *No* changes nothing.
- **Change date** and the button for circles whose day has passed work the same way.
- **Add from a list**: a line without a date goes to the next day with room. A line with a date on a full day or a day off is not added, and the table says so in red.
- **Plan my week**: a card dropped on a full day stays where it was, and the line above the board names a day with room. A suggestion goes back to the list when its day got full in another way. Point at a day to see what still fits.

Days that already had more keep their stops and are only marked red. Two things may still fill a day further, because they say what is already so: the real day of a visit, and *Bring back circles*.<!-- github only --> The numbers are `TRACKINGS` and `VERIFICATIONS` in `days.py` of Site Circles.<!-- end -->

</details>

### Days off

<a href="images/daysoff.gif#gh-light-mode-only"><img alt="Days off. 1 press Days off on the plan board, 2 tick a day, national holidays are ticked already, 3 use Several days for a leave" src="images/daysoff.gif"></a><a href="images/daysoff-dark.gif#gh-dark-mode-only"><img alt="Days off. 1 press Days off on the plan board, 2 tick a day, national holidays are ticked already, 3 use Several days for a leave" src="images/daysoff-dark.gif"></a>

<details>
<summary><b>All details</b></summary>

- Nothing is planned on a day off, whichever way a stop is added. When there are stops already, the plugin asks if they have to move to the next days with room. With *No* they stay, and the day is marked.
- **Several days...** takes the first and the last day of a leave.
- Untick a holiday to work on it. The right mouse button on the title of a day does the same.
- The holidays follow the rules for each year, with the extra ones of 2027 (Proclamation 1427). Those of which the date comes later, such as Eid, and local holidays are for you to tick.<!-- github only --> The list is in `daysoff.py` of Site Circles; the extra days of a new year go in `EXTRA`.<!-- end -->
- **Days off > My working days**: tick the days of the week that you work. *Fill the week* and the next free day follow it. It is Monday to Saturday until you change it.
- Your days off and working days are kept on this computer, for every project.

</details>

### The day plan for the DTE

Select a day in the **Schedule** and choose **Route > Copy the day plan**. A window shows the day. Click **Copy** in it, then paste the text in a chat or a mail. On the plan board, it is under the right mouse button on the title of a day.

The stops are blue for a tracking and purple for a verification. The first time, type the project name and the DTE name. After that they are in the card on top, and the last ones are used. Click the card for another DTE. The boxes are also in **Options**.

An example, with made-up names:

```
SAMPLE INTERFERENCE SCHEDULE

January 11, 2027

T1 NLZ @Juan Sample

TRACKING_SITE A_P1001_16.123456, 120.123456
VERIFICATION_SITE B_P1002_31_Booster C_16.234567, 120.234567
```

<details>
<summary><b>Change what is in it</b></summary>

- All stops are always in view. In a small window only their names show; point at one for the rest.
- **Options > Layout**: *Short* is the one above. *Long* also says why, the known sources, the last visit and your note, with a Google Maps link for each stop.
- **Your own layout**: click **Options** and change the boxes. The heading is always the same. A word in braces, such as `{site}`, is filled in by the plugin. **Add a field** lists them all.
- **Only for this copy**: click **Edit as text** and type in it.
- **DTE names** are kept in a list to choose from. The plugin puts the @ in front. Some chats only notify the person when you pick the name yourself after typing @. **Remove** takes one off.
- The names of the project and the DTE stay on your computer.

</details>

<details>
<summary><b>The PLAID is missing</b></summary>

- The plugin looks it up in the masterlist that you chose for the wedges. The first time, and after you choose another masterlist, that takes a moment. The window says so.
- The site of a verification comes from your sources file. The plugin finds the column in which the cells name your sites. With several sites in a cell, it takes the first one that it knows.
- Names may differ in capitals, spaces and signs. When a name fits two sites, or only looks like one, the line says `[PLAID]` and the window says which site it may be: a wrong PLAID is worse than none.
- Other parts that are not known stay as `[SITE NAME]`, `[SOURCE NO.]` or `[SOURCE NAME]`.
- If the plugin takes the wrong column, **Options** has a button for the PLAID and one for the site. Your choice stays on your computer.

</details>

### Pictures for the DTE

Select a day in the **Schedule** and choose **Route > Copy the pictures of the day**. When it says *Copied*, paste in your chat. On the plan board, it is under the right mouse button on the title of a day.

- There is one picture for each tracking: the satellite image with thin roads, the circle and a red point for the site. The land around the circle is darker. The name is beside the point, on the side with the least road, and the line of that stop is under the image. No stores, no other layers.
- The image comes from the satellite layer in your project, also when it is hidden. Without one, you get the map as it is.
- Your map does not move.
- If your chat does not take the paste, click **Open the folder** and drag the pictures in.

<details>
<summary><b>Good to know</b></summary>

- The pictures are in `day plan pictures` beside your project, with a folder for each day. Making them again replaces those of that day.
- They show real sites. The plugin sends them nowhere, only you do.
- With more than one satellite layer, the one without names on it is used. Google Satellite Hybrid has names and shops, Google Satellite does not.
- The roads are those of the plugin, from OpenStreetMap: main roads yellow, the others white. Without the road file there are none.
- The plugin adds no satellite service of its own. Whether you may send its images is up to the terms of the layer that you use. The names of the image and the road data are in the corner, leave them on.
- It needs internet. An image that takes more than 20 seconds is left as far as it got, and the plugin says so. A circle without any image is left out.
- The line follows your layout of the day plan. With a layout of several lines it is the short one.

</details>

### Without a Sites layer

Run the weekly file once. **Plan on**, **Add circle**, **Add from a list** and the plan board then use the places of the masterlist.

<details>
<summary><b>All details</b></summary>

This is only a fallback: as soon as the project has a Sites layer, that one is used. It is the one under **Setup**, else the layer that is selected in the *Layers* panel, else a layer with the columns `SITE NAME` and `BCF Name`. The layer of the sources is never taken for it.

The places come from the saved weeks, so only sites of weekly files that were run are known. The BCF name is the name of the site. When a Sites layer comes later, its sites know the circles that were made with the BCF name. For **Add circle**, click where the wedges of a site meet.

</details>

### Site Circles (Ctrl+Alt+D)

<a href="images/sites.gif#gh-light-mode-only"><img alt="The Visits page. 1 the date for new circles, 2 Add circle, 3 Verify, 4 Plan my week, 5 the Schedule tab, 6 Visit, 7 Route" src="images/sites.gif"></a><a href="images/sites-dark.gif#gh-dark-mode-only"><img alt="The Visits page. 1 the date for new circles, 2 Add circle, 3 Verify, 4 Plan my week, 5 the Schedule tab, 6 Visit, 7 Route" src="images/sites-dark.gif"></a>

<details>
<summary><b>All details</b></summary>

Save the QGIS project first. Circles are stored in `circles.gpkg` beside it. Those from before 1.9.1 stay in `site_circles.gpkg`, so keep both files.

1. Open **Setup** and choose the **Sites** layer or group, the **Sources** layer or group and, if you have one, the **Interference** layer.
2. Pick a date, click **Add circle**, then click a site on the map. The circle goes into *DT Scheduling > week > day*.

   The radius follows the territory that is chosen above the pages: 1500 m for T1, T2 and T5, 500 m for T3 and T4. Under **All** it says *By territory*, and each site gets the radius of its own territory (1500 m when no wedge run has saved it). Type another radius if you need one. It counts until you choose another territory, and the lowest value brings *By territory* back.<!-- github only --> The numbers are in `RADIUS_M` in `territory.py`.<!-- end -->
3. Click **Select inside**, then a site that has a circle, to list its sites and sources.
4. The **Schedule** tab groups circles by week and day, with route order, daily limits, interference priority and a visit log (Planned, Ongoing, Visited). The **Route** menu, also under the right mouse button, has **Play route**, which runs through the day on the map along the real roads and says the km and hours, and **Open route in Google Maps** for the driver. The roads come with the ZIP with roads. Without them the lines are straight, and **Route > Add roads** takes a road file by hand. Dashed parts have no road, for example over water. The hours are a guess from the kind of road and do not know about traffic. Google Maps takes 11 places, and 5 in the browser of a phone. The link sends the coordinates of the circles to Google, without names. Visited circles have a dashed line on the map.

   Adding a circle to a site that has one moves it to the date on the page. When it is marked Ongoing or Visited or has a note, the plugin asks first.

5. When the date of a circle has passed and it is not marked Visited, a button above the schedule says how many there are. It gives all of them one new date. A visited circle in a day or week that moves to the future stays where it is. Select only visited circles to give them another visit.
6. **Add from a list** adds many circles at once. Paste site names or BCF names, one per line, or columns from Excel with the date in one of them (MM-DD-YYYY). Column names above the sites are skipped. The table below shows what happens with each line before you press **Add circles**. Lines without a date get the date on the page, or the next day with room. Sites that already have a circle stay as they are.

**Safety copy.** Each change of a circle also goes to `<project>_schedule_copy.json` beside the project: place, radius, date, visit state and note. When QGIS stopped before the project was saved, a button above the schedule says how many circles differ. It opens the same list as **Edit > Bring back circles**, where you tick what to bring back. *Keep the project as it is* stops the message. Deleted circles stay in the list for a year.

When the file of the circles is damaged, QGIS asks what to do with unavailable layers. Either answer is fine. Then bring the circles back: they go to a new file, such as `circles_2.gpkg`, and the damaged one is left alone. The copy holds real site names, so keep it with the project and do not share it.

After a wedge run, the new wedges become the interference layer by themselves. A new run updates the wedge layer that is there, so its style and its place in the Layers panel stay. To keep a run on the map beside the next one, rename its layer first. Every run also stays in the output folder. **More > Remove only older wedge layers** takes out the layers that earlier versions of the plugin left. Tick *Export table* in the wedge window before a run to get the table of all interfered cells too, indoor and outdoor. The week of the file is in the name of both layers, such as *2026WK51_Interfered Cells (Outdoor)*, and it changes with each run. The interference layer can also be the *Interfered Cells* table or the *Interfered Cells (Outdoor)* wedge layer from Cells Interfered Wedge, or any layer with a BCF Name column and a days column. Cells with 4 days or more count as interfered.

The layer of active sources is found by its name, `Appsheet`, when no Sources layer was chosen. Points made by the toolkit itself (Weeks, Likely sources) never count as sources.

The limit of 40 sources a day and the High and Medium levels are first guesses.<!-- github only --> Column names, limits and priority levels are settings at the top of `interference_toolkit/tools/site_circles/site_circles.py`. The numbers of trackings and verifications for a day are in `days.py`.<!-- end -->

</details>

### Source Finder (Ctrl+Alt+L)

<a href="images/locate.gif#gh-light-mode-only"><img alt="The Locate page. 1 click a spot in the list, 2 the map goes there" src="images/locate.gif"></a><a href="images/locate-dark.gif#gh-dark-mode-only"><img alt="The Locate page. 1 click a spot in the list, 2 the map goes there" src="images/locate-dark.gif"></a>

<details>
<summary><b>All details</b></summary>

It starts by itself after a wedge run (**Choose files and run** on the empty page opens it), and the result is on the **Locate** page.

1. Look at the list. **Strong** and **Fair** spots are worth a drive test. **Weak** ones are hints and stay hidden, unless there is nothing better. The page also says how many cells it read, and why a list is empty.
2. Click a spot to zoom to it. The sites it explains pulse on the map.
3. Click **Plan this source** to add a circle there, on the date set on the **Visits** page.

**How it works.** Each interfered cell points along its azimuth, and each clean cell says the source is probably not in front of it. The finder tries every spot on a 200 m grid and scores how well a source there explains the levels around it. Each band is searched by itself. Only outdoor cells are used.

**What to expect.** On invented networks, spots rated Strong or Fair were nearly always within 1.5 km of a real source. In a city it found about half of the sources. In towns and rural areas it found very few. No spot does not mean no source. It has not been checked against real cases yet.

**Day pattern.** With two to four saved weeks, the finder also looks for cells on one band, on two masts or more, that go bad and recover on the same days. Cells that are only a little raised count too. What all cells around share, such as busy days, is taken out first, and days when the whole area is raised are left out. The strength differences in the group and the quiet cells around it give the place. A spot is listed only when that place is sure to about 1 km. **Found by** says *Levels*, *Day pattern* or *Both*. It helps with sources that switch off now and then, not with ones that are always on. To use it right after updating, add the files of the last three weeks on the **Weeks** page and run the newest week again.

**A whole area on one band.** When most sectors around are bad on one band, there is usually no local source. Far-away stations can reach the area over the air, or a timing fault can cause it. The page then warns, and lists only spots that stand out from their surroundings within 6 km.<!-- github only --> The limits (`AROUND_*` in `source_finder/core.py`) were set on invented networks and need a look at real weeks.<!-- end -->

The file `likely_sources_*.gpkg` goes to the output folder of the run.

</details>

### Site card

<a href="images/wedges.png#gh-light-mode-only"><img alt="The Wedges page with an open site card. 1 a site in the list, 2 its card, 3 the Plan button" src="images/wedges.png"></a><a href="images/wedges-dark.png#gh-dark-mode-only"><img alt="The Wedges page with an open site card. 1 a site in the list, 2 its card, 3 the Plan button" src="images/wedges-dark.png"></a>

<details>
<summary><b>All details</b></summary>

Click a site in any list, or select one site on the map, and its card opens above the page. The bars show the interfered cells of the last saved weeks. **Weekdays** says on which days of the week the site was quiet. The history is in `interference_toolkit/history.sqlite` in the QGIS profile folder of this computer. It holds real site data, so do not share it<!-- github only --> or put it in this repository<!-- end -->.

</details>

### Week Memory (Ctrl+Alt+K)

<a href="images/weeks.gif#gh-light-mode-only"><img alt="The Weeks page. 1 the slider, 2 a site with its state: New, Still, Came back or Cleared" src="images/weeks.gif"></a><a href="images/weeks-dark.gif#gh-dark-mode-only"><img alt="The Weeks page. 1 the slider, 2 a site with its state: New, Still, Came back or Cleared" src="images/weeks-dark.gif"></a>

**Proof of fix** compares the cells before and after a visit.

<a href="images/proof.gif#gh-light-mode-only"><img alt="Proof of fix. 1 the tab, 2 a visited circle with its result, 3 a cell before and after, 4 Save PDF is below" src="images/proof.gif"></a><a href="images/proof-dark.gif#gh-dark-mode-only"><img alt="Proof of fix. 1 the tab, 2 a visited circle with its result, 3 a cell before and after, 4 Save PDF is below" src="images/proof-dark.gif"></a>

<details>
<summary><b>All details</b></summary>

Every wedge run is saved by itself. The **Weeks** page compares each site with the last earlier week that has it.

- **New**: interfered now, not before
- **Still**: interfered now and the time before
- **Came back**: interfered again after a clean week
- **Cleared**: was interfered, now clean
- **The week, such as 2026WK51**: interfered, and this is the first saved week that has this site, so there is nothing to compare

The column **In a row** counts the saved weeks in a row that a site was interfered, up to the week on the slider.

- Move the slider, or press **Play**, to see the weeks on the map. The points are a temporary layer that is filled from the history on this computer. Untick **Show on map** to remove it.
- **Add older weeks...** reads older weekly files, several at once. It uses the masterlist of the last wedge run. A file without dates in its headers is left out, because its week is not known.
- **Remove...** beside the week takes the week on the slider out of the memory, for example after a run with a wrong file. It asks first. Weekly files, wedge layers and circles stay as they are, and **Add older weeks...** or a new wedge run brings the week back.
- Running a week again replaces its sites, but keeps sites that only the earlier file had. To start that week clean, remove it first.
- **Outdoor only.** Cells that the masterlist calls Indoor in Coverage Type are left out of Weeks, Plan my week, Proof of fix, the impact and the site card. A site counts its outdoor cells, and a site with indoor cells only is not listed. The first run with 1.5.1 also takes them out of the weeks that were saved before. Interfered cells with another or no coverage type still count, and the page says how many there are.<!-- github only --> Nothing is lost: with `OUTDOOR_ONLY = False` in `history.py` the next run brings the indoor cells back.<!-- end -->
- The last 26 saved weeks are compared. A site counts as interfered with one or more cells at 4 days or more.

**Proof of fix** lists the circles marked Visited in Site Circles. It takes every saved site inside the circle, and compares the last week before the week of the visit with the newest one after it. The week of the visit itself has days from both sides, so it is left out. When a circle was planned for one week and marked in another, only weeks after the later one count. *Change date* with the real day corrects that. *Came back* means that all cells were clean in a week after the visit and at least half are interfered again. The text says for how many weeks a recovery has held. A circle that was visited more than once has a line for each visit, and the weeks up to the next visit count for it. It also counts the known sources that are inside the circle now. **Save PDF...** makes one page with the map as it is on the screen. It shows that the cells changed, not what caused it.

</details>

### Plan My Week (Ctrl+Alt+B)

<a href="images/board.gif#gh-light-mode-only"><img alt="The plan board before and after filling it. 1 Fill the week, 2 the list To plan, 3 drag a card to another day, 4 Save plan" src="images/board.gif"></a><a href="images/board-dark.gif#gh-dark-mode-only"><img alt="The plan board before and after filling it. 1 Fill the week, 2 the list To plan, 3 drag a card to another day, 4 Save plan" src="images/board-dark.gif"></a>

<details>
<summary><b>All details</b></summary>

1. Open the board with **Plan my week** on the Visits page. **To plan** holds the circles with the most interfered cells of the newest saved week, at all sites inside, that no other circle covers. "14 cells at 5 sites" is what a circle adds to the ones above it. A card in orange with "visited 8 Dec" is a visited circle that holds interfered cells in a later week. Drag it to a day to go again. *Fill the week* leaves those out. "missed 23 Dec" is a circle whose day passed in the last four weeks without being marked Visited. Those are on top, and *Fill the week* gives them a new day first. The likely sources of Locate are not suggested for now: add one by hand with **Plan this source** on the Locate page, and it shows on its day<!-- github only --> (`SUGGEST_SOURCES` in `week_plan/board.py`)<!-- end -->.
2. Press **Fill the week**. It uses your working days without the days off, from today on, keeps each day in one area and stays within the daily limits of Site Circles. A site that is usually quiet on some weekdays waits for another day, and gets a quiet one only when the others are full. The daily levels of the last four saved weeks say which days are quiet: fewer than 30% of its interfered cells were over -105 dBm. A card on a quiet day says so in orange. With one saved week, a quiet day can be chance.
3. Drag cards to other days, also to one that you do not work. Dashed cards are suggestions. A red day is over a limit. "+ about 210 km inside" is the public road inside the circles of that day, for when every road is driven. In practice add about a third, because some roads are driven twice.
4. Press **Save plan** to turn the suggestions into circles. Click a day to play its route.

A solid card is a circle in the schedule. Dragging it changes its date at once. A site inside a planned circle is not suggested again. A visited circle that gets a date in the future starts a new visit: its earlier date and note are kept for *Proof of fix*, and the safety copy has them too. With a date up to today it stays Visited, and that is then the day of the visit. The order, km and hours of a day follow the real roads once the road file is added (see *Site Circles*). They are looked up in the background, so a new day shows an estimate first: the straight distance times 1.3.

Suggestions with a day that are not saved yet are kept on this computer for each project, and come back when the project is opened again.

</details>

### Search Group (Ctrl+Alt+F)

<a href="images/search.gif#gh-light-mode-only"><img alt="The Search page. 1 the layer group, 2 names or a whole list, 3 Search, 4 click a result" src="images/search.gif"></a><a href="images/search-dark.gif#gh-dark-mode-only"><img alt="The Search page. 1 the layer group, 2 names or a whole list, 3 Search, 4 click a result" src="images/search-dark.gif"></a>

<details>
<summary><b>All details</b></summary>

1. Choose a layer group and, if you like, one field.
2. Type or paste terms separated by commas or new lines, or load them from a CSV or TXT file under **More actions**.
3. Press **Search** or Ctrl+Enter. Click a result to zoom to it, or right-click it for more.
4. For a term that was not found, names close to it appear under the status: another dash, space or underscore, or one wrong letter. Click a name to use it and search again. Another number is another site, so that is never suggested. This works for the first 50 terms that were not found.
5. **Show only matches** hides everything else in the group. The project file always keeps your original styles.

</details>

### Cells Interfered Wedge (Ctrl+Alt+W)

<a href="images/run.gif#gh-light-mode-only"><img alt="The wedge window after a run. 1 weekly file, 2 masterlist, 3 output folder, 4 Run, 5 the results" src="images/run.gif"></a><a href="images/run-dark.gif#gh-dark-mode-only"><img alt="The wedge window after a run. 1 weekly file, 2 masterlist, 3 output folder, 4 Run, 5 the results" src="images/run-dark.gif"></a>

<details>
<summary><b>All details</b></summary>

1. Choose the **Weekly** file, the **Masterlist** and an **Output** folder. Both files can be Excel workbooks (`.xlsx`, `.xlsm`) or CSV files. Of a workbook, the sheet with the needed columns is read. When more than one sheet fits, you are asked which one. Choose the file again to be asked again.
2. Set **Min days interfered** (4 by default) and press **Run**.
3. The table and the wedge layer are added to the project, and the results open from the bar at the bottom. The map stays where you are looking: **More > Zoom to wedges** shows them all.

It keeps cells interfered for at least the minimum days and matches them through four lookup columns: Transceiver Name, Cell Name, Valid Cell Name and U2000 Cell Name w/o 4RFS. Outdoor cells become wedges with a radius of 0.00065 degrees (about 72 m) and a width of 60, 35 (L/R) or 20 (LC/RC) degrees.

**Impact.** When the weekly file has a Health Index for the same days, the **Wedges** page shows an Impact column: how much worse the index is on the days with interference, added over the interfered cells of the site. Click the header to sort by it. The columns are found by the words *Health Index* in the header or in the line above it, or else by their place (columns 17 to 23, counting from 0). Without them the column stays hidden.

All wedges have one red. To use your own style, put `wedge_style.qml` in `interference_toolkit/tools/cells_interfered_wedge/`.

</details>

<!-- github only -->
<br>

<div align="center">

← [The week, step by step](weekly-routine.md) &nbsp;&nbsp; · &nbsp;&nbsp; [All pages](README.md) &nbsp;&nbsp; · &nbsp;&nbsp; [Files and data](files.md) →

</div>
<!-- end -->
