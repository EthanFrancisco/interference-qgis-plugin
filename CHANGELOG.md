# Changelog

## 1.17.0 (2027-01-02)

### Added
- **See the day plan before you copy it** (*Schedule > Route > Copy the day plan*, or the right mouse button on a day of the board). You can type in the text and choose what each line holds. Your layout is kept for the next time. The names of the project and the DTE are typed once; the DTE names are kept in a list on your computer.
- The territory, its region and the PLAID of each site are filled in by themselves. The plugin looks the PLAID up in the masterlist that you chose for the wedges, also when the name is written a little differently there. A part that is not known stays in the line, such as `[PLAID]`, and the window says why.
- The site of a verification comes from your sources file. The plugin finds the column by its values. A name that fits two sites gives a remark, never a guess.
- **Pre-releases** (*Interference Toolkit > About Interference Toolkit*, off at first): the notice about a newer version then also comes for versions to try before their release. Without it you hear only of released versions.
- **Check for updates** (*Interference Toolkit > About Interference Toolkit*) looks for a newer version at once and always answers. When there is one, the same button opens its page. QGIS also looks by itself every few hours while it is open; before, only after a start and once a day.
- **My working days** (*Plan my week > Days off*): tick the days of the week that you work, and the plan follows.
- **Pictures for the DTE** (*Schedule > Route > Copy the pictures of the day*, or the right mouse button on a day of the board). One picture for each tracking: the satellite layer of your project with the plugin's roads drawn thin, the circle and a point for the site, without stores and other layers. The land around the circle is darker, the name is beside the point where it covers the least road, and the line of that stop is under the image. Without a satellite layer it is the map as it is. They are made in the background while your map stays where it is, and one paste puts them all in a chat.

### Changed
- When a run can't save its wedge file, for example on a full disk, the status line says so. Before, only the *Summary* tab did.
- **All buttons of the *Schedule* tab are in view.** In a narrow panel *Sources* was hidden behind a gray arrow. It is now *Visit > List the sources inside*, also under the right mouse button, and the row stays one tidy line.
- **The settings have moved from the menu to the top of the About page**: *Animations*, *Next-step hints* (was *Show what comes next*) and *Pre-releases*. What you chose stays.
- **One set of icons for the six tools**, in the menu, on the tabs, on the website and in the documentation. They were drawn for the small size of a toolbar, for light and dark QGIS.
- *Names and shortcuts* in the guide shows the icon of each tool with its name in the menu and its name on the tab.
- **The day plan is now short**: a top with the date, the territory and the DTE, and one line for each stop. The longer text with reasons and map links is still there, as the layout *Long*.
- **The *Sites* page is now called *Visits***, because it holds visits to sites and to sources. Only the name changed: shortcuts, settings and projects stay as they are, and so does the *Sites* layer.
- On that page, *Add circle* and *Verify* are beside each other, and *Select inside* is at the right.
- **The pictures in the help and the full guide move.** They show the steps one after the other, and how a route is drawn. They also fit the dark theme in the help now. A picture stops when you can't see it and after a minute without the mouse. They stand still, with everything in them, when *Animations* is turned off.
- The documentation has nine more moving pictures.
- **The day plan fits its window.** All stops are in view on any screen: with less room the lines get tighter, then only the names show, if needed in two columns. The heading is a card on top: the boxes for the project name and the DTE name show the first time, then with a click on the card or in *Options*. The DTE name gets an @ in front, for a mention in your chat.
- **The plan board needs less room**: days without work get narrower, and full days show the names only when the board is low.
- **The points of *Weeks* and *Likely sources* no longer crowd the Layers panel.** They are still on the map, and *Show on map* on their page shows or hides them. Someone who opens your project without the plugin sees them in the panel as before.
- **A new wedge run updates the wedge layer** that is in the project, so there is no old one to delete. Its style, its place in the Layers panel and your choice under *Interference* stay. If a run stops, the old wedges stay. To keep a run on the map beside the next one, rename its layer first. *More > Remove only older wedge layers* clears what earlier versions left.
- **The names of the wedge layer and its table start with the week of the file**, such as *2026WK51_Interfered Cells (Outdoor)* and *2026WK51_Interfered Cells*. A new run puts the new week there. A name that you typed stays.
- **Weeks are numbered as the team does it**: WK01 begins on January 1 and WK02 on the next Monday, so January 4 to 10 is 2027WK02. Before, it was the calendar week. In 2026 both are the same. Weeks that are saved already, and the groups of your circles, get their new name by themselves.
- **The export table of a wedge run is optional**, and off at first: tick *Export table* beside *Min days interfered* for the attribute table of all interfered cells, indoor and outdoor. Without it, a run makes one file less and no extra table in the Layers panel.
- The help says whom to contact about problems.

### Fixed
- QGIS could close by itself after the plugin was updated without a restart, when a circle in the open project changed, or while a number on a page was counting up. Both came from parts of the older version that QGIS still called.
- **The map no longer gets slow with many circles.** QGIS made a picture as large as the whole map for each circle. It now draws all of them as one. With 100 circles, one move of a Full HD map on Windows took 0.7 seconds and now takes 0.08. On a 4K screen it was 2.8 seconds and 3 GB of memory, now 0.14 seconds and 0.1 GB. This works in QGIS 3.24 and newer. To switch it off: *Properties* of the group *DT Scheduling* > *Render layers as a group*.
- **A moved circle that can't be saved stays on its day, and a message says so.** When another program or person held the file of the circles, the list showed the new day while the file kept the old one.
- A damaged circles file in a shared network folder is recognised now, so *Bring back circles* works there too.
- When QGIS was killed in the moment a circle was saved, that circle could stay there twice. It is repaired when the project opens.
- **QGIS no longer closes by itself when the pictures of a day are made without internet** while the satellite layer is in view. The cause is a fault of QGIS, the plugin now avoids it.
- A circle that was moved while the disk was full could be on both days. It now stays where it was, and a message says so.
- A message says so when the safety copy of the schedule can't be written.
- *Add roads...* while road distances were being looked up could end in an error.
- On Windows, the help could be scrolled sideways.
- **QGIS no longer grows past the screen** when another panel opens above or below the plugin's panel. The plugin asks for less height now, and its page scrolls instead.
- On *Weeks > Proof of fix*, both lists keep all their columns in view, and the last one is no longer cut off. *Save PDF...* is at the top.
- **The green line goes on after a run.** When the file of last week was not there yet, it kept saying "Newest week is 2026WK51. Run the wedges for a newer one", also right after running 2026WK51. Now it goes to the next step, and asks for the newer file again in the next week, by its name.
- Dates with English months, such as *21-Dec* in the weekly file or in a pasted list, are read in a QGIS in another language too. On Linux and Mac they were not. Dates that the plugin writes look the same on every computer now, with English months and the digits 0 to 9.
- An error message could come, or parts of the old version could stay, when the plugin was updated at the moment a search ended.
- After an update of the plugin, the old plan board could show again beside the plugin Data Plotly, with error messages.

## 1.16.1 (2027-01-01)

### Added
- **A notice when there is a newer version**, with a *Download* button that opens the page with the releases. QGIS asks GitHub at most once a day for the number of the newest version and sends nothing about you or your project. Without internet, nothing is said.

### Fixed
- When a route, a road distance or a search was stopped while it was still being worked on, QGIS did not free unused memory any more until it was restarted.

## 1.16.0 (2027-01-01)

### Added
- **Verification beside Tracking.** *Verify* on the *Sites* page plans a stop that only checks a known source, without a circle. Click the source on the map, or select several in the *Sources* tab. It shows as a purple pin and a purple card, and one day can have both kinds.
- **The day plan as text** (*Schedule > Route > Copy the day plan*, or the right mouse button on a day of the board). The stops in order, what to do there and why, known sources, notes and a Google Maps link for each, to paste in a group chat.
- **Days off** on the plan board. National holidays are off by themselves, leave takes a first and a last day. Nothing is planned on them, and stops that are there can move to the next days with room.
- **Swap in a newer Appsheet**, with the third file button of the block diagram or *Sites > Setup > New file...*. CSV, Excel and map files. It takes the place of the old one and keeps its style, and the plugin says which sources are new and which are gone. *Put the old one back* undoes it.
- **Without a Sites layer**, planning uses the places of the masterlist. A Sites layer is used whenever there is one, also when nobody chose it.
- After a run, *Wedges* says as which week the file was saved, how many sites are new, and which sites the masterlist has in another place now.
- **The full guide in the plugin.** The pages of the documentation, with their pictures and a search, in a window of their own: *Full guide* in the help or in the menu. It opens where the help is, fits the light or dark theme and works without internet. The search of the help finds its parts too.

### Changed
- A full day is 5 trackings or 7 verifications. A mixed day shares it, such as 3 and 2.
- **A weekly run takes much less memory**, with the same results. Two runs with the same Excel files of real size, on one test computer: 1.2 GB at the highest instead of 2.0 GB, and 0.9 GB after them instead of 1.5 GB.
- With no Sites layer chosen, a selected sources layer is no longer taken for the sites.
- The help shows steps with numbers in circles, and the problems as rows that open with a click.
- The author of the plugin is ethan and Claude.
- When a newer Appsheet is added with QGIS itself, a message offers to use it instead of the old one. When the one in use is removed, another one takes over.

### Fixed
- QGIS can read a circle as empty while the circles file is being written. Such a circle showed no date, and moving it to another day at that moment did nothing. The plugin now opens it again.
- The schedule and the plan board counted no interfered cells without a Sites layer.

## 1.15.1 (2026-12-31)

### Changed
- Locate and *Add older weeks* read the cells of a week about a third quicker, with the same results.
- The open block diagram holds still after 20 seconds without the mouse. Before, it used 8% of a processor all day, which also cost battery.

## 1.15.0 (2026-12-31)

### Added
- **Help inside the plugin.** The **Help** button beside the green line opens a few short steps and a picture for the page that is open, and a click on it goes back. The block diagram and the plan board have a **?** for the same. It is also in the menu as *Help and guide*. It works without internet.
- **Links that show the button.** A green word in the help opens the right page and puts an orange ring around the button for a few seconds. Press **Help** again to read on where you were.
- **Search** in the help, and a topic **Something is wrong** for an empty list, circles that are gone, files that can not be saved and the like.
- **First run.** After a first install, a message says which files are needed and shows the first three steps. It comes once.
- **About** is a page of the help now, with the version, what is new and *Copy the details*: the versions of the plugin, QGIS and the computer, and where in the code the last error was. The message of the error is left out, because it can hold a site name.

### Changed
- **Never more than 5 sites on a day**, whichever way they are added. When a day is full, the plugin offers the next working day with room. Many sites at once are spread over the next days, after one question.
- *Plan my week*: a card dropped on a full day stays where it was. In a pasted list, a site with a date on a full day is not added and shown in red.
- Days that already had more than 5 keep their sites and are marked red.

## 1.14.0 (2026-12-31)

### Added
- **Excel files in Wedges.** The weekly file and the masterlist can be Excel workbooks (`.xlsx` or `.xlsm`), so nobody has to save them as CSV first. CSV files work as before, and the two kinds can be mixed. There is nothing extra to install.
- **The right sheet is found by its columns**, whatever its name or place, also when the weekly file and the masterlist are in one workbook. Only when more than one sheet fits does a question come, at the start of the run, with the newest week suggested. The answer is remembered for that file, until the file is chosen again. The step in the diagram names the sheet that was read.
- *Add older weeks* on the **Weeks** page reads workbooks too. A workbook with a week on each sheet adds all of them.
- Clear messages for a workbook that is damaged, protected with a password, saved as `.xls` or `.xlsb`, without a fitting sheet, or with formulas that were never calculated.

### Notes
- Reading a workbook takes longer than a CSV, because it has to be unpacked, so the rows of the last weekly file and the last masterlist are kept in the QGIS profile. A masterlist that did not change opens in under a second. One that did change is always read again, also when its name and date are the same.
- A run with about 225,000 weekly rows and 390,000 masterlist rows, on one test computer: 26 seconds the first time with workbooks, 11 seconds again with the same workbooks, 15 seconds with CSV files.

### Changed
- A run is quicker with CSV files too (19 seconds before, 15 now in the same test), because the diagram draws less often while files are read.

## 1.13.1 (2026-12-31)

The version to share. Every button, menu and page was tested with good, odd and broken files, with tens of thousands of random clicks, over 13 made-up weeks of use, and with QGIS closed or killed in the middle of work.

### Fixed
- **QGIS no longer crashes when it is closed** with the **Weeks** page open. The points of the page came back after the project was closed. For the same reason, QGIS asked to save an empty project at each start.
- A click on a column header in the results of the block diagram closed QGIS.
- **A wrong or empty masterlist can no longer replace a good saved week.** *Add older weeks* now says what is wrong with a file, like a run does, and saves nothing.
- Swapped latitude and longitude, zeros or meters in the masterlist drew wedges outside the world. These cells are now left out, and when no cell is left the message says why.
- A site without a usable place in the Sites layer gave an error. Now a message says so, and the lists leave it out.
- When QGIS stayed open into the next week, *Plan my week* stayed on the old week and had nothing to fill.
- *Plan my week* gave an error when the file of a circle was missing, and when *Fill the week* was pressed right after another project was opened.
- A circle that is deleted in the Layers panel also leaves the schedule and the plan board at once. Using its row gave an error.
- An update of the plugin without a restart of QGIS kept the old version in memory, and gave an error when a run was going.
- *Run* stayed grey after *Replay*, and *Zoom to wedges* gave an error when the wedge layer was deleted in the Layers panel.
- A run that is still going stops when its project or QGIS is closed, instead of putting its wedges in the next project.
- An Excel file or a file with other letters as a list of search words gave an error.
- The side panel shares its place with other panels as tabs again.
- When a second QGIS is saving a week, the message says so in plain words, and QGIS no longer asks about road measuring when it closes.

## 1.13.0 (2026-12-30)

### Added
- **What comes next.** A green line under the page buttons says the next step of the week, and a click goes there: run the wedges with a newer weekly file, open today's schedule, mark circles whose day has passed, plan the week, or look at Proof of fix. Point at it to see where the whole week stands. The menu *Show what comes next* switches it off.
- **Suggestions stay.** Suggestions that got a day on the plan board but were not saved are back when the project is opened again on the same computer. Days that have passed are dropped.
- **What is new.** After an update, a message has a button with the list of changes. It shows once, and not after a first install.

### Changed
- *Plan selected sites* on the **Wedges** and **Weeks** pages is now *Plan on* with the date, such as "Plan on Mon 4 Jan". The date is the one on the **Sites** page.
- Planning several sites at once asks one question about the daily limit instead of one for each site, and says afterwards how many circles overlap.
- When QGIS stays open overnight, the date on the **Sites** page follows the day, unless you chose one.

### Fixed
- A weekly file without dates in its headers was saved as the week of today without a word. The **Locate** page now says so.
- Adding an older week no longer replaces the note about unclear coverage types of the newest run.

## 1.12.1 (2026-12-30)

### Changed
- Search: the first search over all fields of a large layer is much quicker. The plugin reads the layers in small pieces while you type, so on a network of real size the search takes 0.04 s instead of 1 s.
- The plugin starts a little quicker together with QGIS.

## 1.12.0 (2026-12-30)

### Added
- **How much road is inside a circle.** A Tracking visit drives every road inside the circle, and *Plan my week* only counted the driving between the circles. The site card now says "about 95 km of public road within 1,500 m", and each day of the plan board has the km inside its circles. A road in two circles counts once. The tooltips have the hours it takes to drive each road once, a guess without traffic. Driveways, parking roads and farm tracks are left out. It is only information, there is no limit. It needs the roads, and is worked out in the background, a tenth of a second for a circle in a city.
- **Missed circles come back.** A circle whose day passed in the last four weeks without being marked Visited is on top of *To plan*, in orange with its old date. *Fill the week* spreads these over the days first. *Save plan* moves the circle, and keeps its note.
- **Visit again.** *Plan my week* now brings back visited circles in which cells are interfered in a later week, with the day of the visit in orange. Drag one to a day to go again. *Fill the week* leaves them out, because their source may be known and waiting for its owner. The circle starts a new visit, and the earlier one is kept with its date and note: *Proof of fix* lists both, and the site card names the earlier days. On the *Schedule* tab, a date in the future does the same for a visited circle.
- **Proof of fix looks at every week after the visit**, not only the newest. *Came back* is new: all cells were clean after the visit, and later they were interfered again. A recovery says for how many saved weeks it has held, and whether the cells stayed interfered for some weeks after the visit.

### Changed
- **To plan holds the circles with the most interfered cells inside**, at all sites together, and not only at the site in the middle. A card says so, such as "14 cells at 5 sites". On invented networks, 25 circles of 1500 m held 6 more sources in a city (27 before) and 3 more in towns (13 before). With 500 m it makes no difference. See `experiments/most_cells.py`.
- After a new wedge run, the wedges of the run before are switched off and get their week in the name. They looked the same as the new ones. Layers that you gave a name of your own stay as they are.
- When a whole day or week moves to a date in the future, its visited circles stay where they are.
- The plan board opens at the week of today again after QGIS was open for days.

### Fixed
- *To plan* could be empty, saying that every interfered site has a circle, while there were many left: only the 60 worst sites were looked at, and when those had circles nothing remained.
- *Proof of fix* could judge a visit by a week from before it, when a circle was planned for one week and marked Visited in another. Now only weeks after the later of the two days count. A date up to today, set with *Edit > Change date*, corrects the day of the visit.
- Marking a visit or writing a note keeps the selection in the schedule. Marking a circle Visited twice keeps the first day.
- When a plan can't be saved completely, the board says so.

## 1.11.1 (2026-12-30)

### Changed
- Choosing a territory, province or town takes about a third less time. The panel answers first, and the tables of the wedge window follow a moment later.
- Adding older weeks in the background (*Weeks > Add older weeks*) no longer stops QGIS for up to half a second now and then.
- A pasted list, *Plan* for several sites and *Save plan* add their circles quicker: the safety copy and the colours are done once at the end, and not after each circle.

## 1.11.0 (2026-12-30)

### Added
- **The best day to visit.** Some sources are off on certain weekdays, and then a drive test finds nothing. The site card now says on which weekdays a site was quiet in the last four saved weeks. *Fill the week* in *Plan my week* gives such a site a day on which it is usually bad, and a card on a quiet day says so in orange. It needs a weekly file with dates in its headers, and starts with the next wedge run. Older weeks join in with *Add older weeks*.
- **In a row**, a column on the *Weeks* page: in how many saved weeks in a row the site was interfered. Sort by it to find the stubborn ones.

## 1.10.0 (2026-12-30)

### Added
- **The roads can come with the plugin.** There are two ZIPs now. `interference_toolkit-1.10.0-with-roads.zip` (about 10 MB) has the roads inside and needs no other step: use it for a first install. The small ZIP is for updates. At the first start the plugin unpacks them in the background, a few seconds, to the QGIS profile (50 MB there). So an update never loses them, and newer roads in a later ZIP replace older ones. *Route > Add roads* stays for a file of your own.
- **The road file is 10 MB instead of 57**, with the same roads. Only bends smaller than about 9 m are left out: on 250 invented trips the km changed by 0.4% in the middle and 4% at most.
- **The visiting order of a day follows the real roads**, on the *Schedule* tab and the *Plan my week* board. The order is the quickest one, not the shortest, and the km and hours beside it are by road too. Distances are looked up in the background and remembered, so a new day shows the estimate first (straight distance x 1.3). The estimate stays without roads, on a day with more than 12 circles, and where no road is found.

### Changed
- **No daily km limit.** Driving far no longer marks a day as over the limit or keeps a site out of *Fill the week*. The km are only information. The limits of 5 sites and 40 sources a day stay. `MAX_KM_PER_DAY` in `site_circles.py` brings a km limit back.

## 1.9.2 (2026-12-30)

A review of the whole plugin before it is shared: every page in light and dark, the texts, and the code.

### Changed
- **The pages have the names of their buttons**: *Sites*, *Search*, *Wedges*, *Locate* and *Weeks*. Messages and tooltips use the same names. The menu, toolbar and shortcuts keep the full names, such as *Site Circles*.
- The line under the territory buttons is short, such as "3 cells without a territory: only under All.", and shows only while a territory or province is chosen. Its tooltip has the whole story with an example. When no province is known, the tooltip of the province list says why.
- *Schedule*: all buttons fit beside each other. *Refresh* is an icon, and *Sources* (before *Sources of selection*) is no longer hidden behind an arrow.
- *Plan my week*: the cards show New, Still or Came back before the number of sources, because the end is cut off in a narrow column.
- *Setup* on the *Sites* page opens by itself when the Sites layer is missing, and now also folds again after you chose one.
- The *Vendor* column is hidden while no site in the table has a vendor.
- The *Plan* button on the site card says why it is grey.
- Texts say "1 circle" and "3 circles" instead of "circle(s)". Green buttons and coloured bars have more contrast, and a button that can't be used now looks like it.

### Fixed
- Tables on the *Sites* page kept the rows of a layer that was removed, or of the project before. Filtering, clicking or saving them gave an error.
- *Add note* for several circles put the note of the first one in the box, so OK gave it to all of them. Different notes now start empty, and the box says that they will be replaced.
- A date in another form, such as 1-5-2027 or 2027-01-05, was ignored without a word in *Change date*. It now works, and a text that is no date gets a message.
- A site without a name gave an error after *Add circle*. It is now refused with a message.
- *Add circle* on a site that has a circle moved that circle without saying so. The message now says from which date. When it was visited or has a note, the plugin asks first.
- The choice of layers in *Setup* was lost when a layer had been removed and added again on another computer, although the project had the right one.
- The site card did not follow a change in the schedule, in *Setup* or of the territory, and stayed open with a site of the project before.
- Questions and messages of the *Sites* page could open behind the QGIS window.
- *Add from a list* showed the headings of a pasted table as a site that is not in the Sites layer.

## 1.9.1 (2026-12-30)

### Changed
- **Projects with many circles open much quicker**, 2 s instead of 5 s with 105 circles, and the difference grows with every circle. New circles are kept together in `circles.gpkg` beside the project. The ones you have stay in `site_circles.gpkg` and work as before, so keep both files. In the *Layers* panel these circles show a filter sign: leave that filter on, it is what makes the layer show one circle.
- A pasted list of 40 sites is added in 2 s instead of 6 s, and one circle takes about half the time.
- *Locate* needs about 40% less time for its search and finds the same places.
- Choosing a territory, province or town is about twice as quick, and going back to one that was chosen before does not read the map layers again.
- QGIS no longer stops for up to half a second at a time while the wedges run and while *Locate* searches in the background. The *Wedges* page is ready when the run ends.
- A click goes before the search now. On Windows a site card could take more than a second to open while *Locate* was searching.

## 1.9.0 (2026-12-30)

### Added
- **Play route follows the roads**, on the *Schedule* tab and on the *Plan my week* board. The line under the list says how many km it is by road and about how many hours of driving. It needs the file `philippines.roads` (57 MB, the whole country), which is separate from the ZIP: choose it once with *Route > Add roads*. It is kept in the QGIS profile, so updates of the plugin leave it alone.
- The route is found on the computer itself, so no place of a site is sent anywhere and it works without internet. A normal day takes under half a second, in the background.
- A part without a road, for example over water, is a dashed straight line. Without the road file, *Play route* draws straight lines as before.
- `scripts/build_roads.py` makes a newer road file from open map data (OpenStreetMap, published by the Overture Maps Foundation).

The visiting order and the daily km on the board are still estimates from straight distances.

## 1.8.0 (2026-12-30)

### Added
- **Province and town.** Two lists below the territory buttons choose one province, and one town in it. Everything that follows the territory follows them too: *Wedges*, *Locate*, *Weeks*, the suggestions of *Plan my week*, the wedge window and the toolkit's own map layers. The choice is remembered on the computer. Run the wedges once after updating, so the plugin learns the province and town of each site.
- A line under the lists says how many cells have no province in `TERR.PROV.TOWN`, with an example, so nothing is hidden without a word.
- **Vendor** column in the *Wedges*, *Weeks* and *Sites* tables, the wedge window, and the CSV and layers of a run.
- The site card shows the territory, province, town and vendor of the site.
- **The route of a day on real roads** (*Sites > Schedule > Route > Open route in Google Maps*). It opens the driving route through the circles of the day, in visiting order. *Copy the Google Maps link* is for sending it to the driver. The link holds the coordinates of the circles, and no names.
- **Visited circles have a dashed line**, so the map shows what is done. The colour still follows the basemap. A line style you chose yourself stays.

### Changed
- *Play route* moved into the new *Route* menu above the schedule.

## 1.7.0 (2026-12-30)

### Added
- **The radius follows the territory.** Choosing T1, T2 or T5 sets the radius on the *Sites* page to 1500 m, and T3 or T4 to 500 m. Under All it says *By territory*: each site gets the radius of its own territory, or 1500 m when no run has saved one. The suggestions of *Plan my week*, the site card, *Plan this source* and *Add from a list* use the same radius, and the list shows it before anything is added. You can still type another radius, which counts until you choose another territory. Circles that exist keep their radius.
- **Safety copy of the schedule.** Visit states and notes were kept only in the QGIS project, so they were gone when QGIS stopped before a save, or when a circle was deleted. Each change now also goes to `<project>_schedule_copy.json` beside the project. When it has more than the project, a button above the schedule says so. *Edit > Bring back circles* shows the difference and brings back what you tick, also circles that were deleted in the last year, and all circles when `site_circles.gpkg` is damaged.
- **Add circles from a list** (*Sites > Add from a list*). Paste site names or BCF names, or columns from Excel with a date. Before anything is added you see what will happen with each line: new, has a circle already, not in the Sites layer, or a date that is not understood.

### Changed
- *Plan my week* suggests a site only when it lies outside every circle, measured with the radius that circle really has. A card that has a day keeps its radius until it is saved.
- The territory of sites that have only indoor cells is saved too, from the next wedge run.

### Fixed
- The question at *Delete* said that the data of a circle stays in the file. That was true for its place, not for its visit state and note.
- After opening the same project again, the schedule could show the circles as they were before for up to 10 seconds.

## 1.6.0 (2026-12-30)

Makes the plugin ready for more computers and more kinds of files, before it is shared with the whole team.

### Added
- **Circles past their date** (*Sites > Schedule*). A button says how many circles are past their date and not marked Visited, and gives all of them one new date.
- The *Wedges* page names the columns of the weekly file that were used for the dBm levels and the Health Index, so a wrong guess can be seen.
- *Export table* checks a new Excel file. When it is not complete, you get a message and a CSV instead.

### Changed
- **Less memory.** From the masterlist only the columns that are used are kept. A run with a masterlist of 390,000 rows and 63 columns took 3.9 GB of memory, now 1.5 GB.
- **The wedge window fits a laptop screen.** It was 1560 x 900 and could not be made lower than 752, which is too tall for a screen of 1366 x 768. Now it opens inside the screen and can be made as small as about 820 x 500.
- **Clear messages for a wrong file.** The wedge window says so when a file is an Excel workbook, is empty, is open in Excel, misses a column, or when the weekly file and the masterlist are swapped. It checks before a run that the output folder can be written, not after it.
- Column names are found when only spaces, capitals or signs differ, such as `Days > -105`. Files that Excel saved as *Unicode Text* can be read too.
- The name of the chosen page is no longer cut off on Windows.
- *Add circle* and *Select inside* say at once that no Sites layer was chosen, and open *Setup*.

### Fixed
- With a weekly file that has only the number of days and no daily levels, Locate stopped with an error and the week was not saved.
- A damaged file with the saved weeks, for example after a power cut, gave an error again and again. It is now put aside with a message, and a new one is begun. The other tools keep working.

### Good to know
- For the first time tested on **Windows**: every tool works in QGIS 3.44 for Windows, also in a folder with a space and a letter like ñ in its name. A run with 225,000 cells takes 9.5 s there, and a click on a site under 0.02 s, the same as on Linux.
- On a third of one processor core, to imitate a slow computer, a weekly run took 30 s and Locate about 4 minutes in the background. QGIS stopped for 1.5 s at most.
- Updating keeps the saved weeks of 1.3.0, 1.3.2 and 1.5.0.

## 1.5.1 (2026-12-30)

### Changed
- **Outdoor cells only.** Indoor cells no longer count in Weeks, Plan my week, Proof of fix, the impact and the site card. The first wedge run also takes them out of the weeks that were saved before. Cells with no clear coverage type still count, and the Weeks page says how many there are.
- **Plan my week suggests sites only.** The likely sources of Locate can still be added by hand with *Plan this source*.
- **Smaller points** for the weeks on the map. They grow a little when you zoom in, and the worst sites are drawn on top. A project that was saved with the big points gets the small ones, unless someone changed the style.
- A site that no earlier week has shows the week itself, such as 2026WK51, instead of "First week".

### Fixed
- Saving the same week a second time took about a minute in the background with 206,700 cells. It now takes about a second.

## 1.5.0 (2026-12-30)

ethan's picks from the second round of ideas.

### Added
- **Impact** (issue 6). The *Wedges* list has a new column when the weekly file has a Health Index: how much worse it is on the days with interference, added over the interfered cells of the site. Click the header to put the sites that suffer most first. The site card shows it too.
- **Sources from the day pattern** (issue 4). Locate now also looks for cells that go bad and recover on the same days, over the last two to four saved weeks. Cells that are only a little raised count too. These spots say *Day pattern* under the new column *Found by*, and are rated Fair.
- **Close names in Search** (issue 17). For a term that was not found, Search suggests names that differ in a dash, space, underscore or one letter. One click puts the name in the list and searches again. A name with another number is never suggested.

### Changed
- When two columns of a weekly file have the same header, the second is kept as `header (2)`. Before, it was dropped, and the table of unmatched cells showed the first column twice.

### Good to know
- Impact compares the bad days of a cell with its own good days. A cell without a good day is compared with the clean cells on its band. The plugin reads from the file whether a high Health Index is good or bad.
- The day pattern needs the daily levels of every cell, which are saved from this version on. To use it at once, add the files of the last three weeks with *Weeks > Add older weeks*, then run the newest week. The newest five weeks are kept.
- On invented networks with four weeks, Locate found 71% of the sources that matter in cities (58% before) and 24% in towns (7% before). All 60 places from the day pattern were right. Sources that are on nearly every day are still missed, and rural areas gain nothing. It has not been checked on real weeks.
- All three were only tried on invented data. At the size of a real run, the day pattern makes the search in the background 35 to 45 s longer.

## 1.4.1 (2026-12-30)

The speed test now has the size of a real run: about 225,000 cells in the weekly file and 390,000 rows in the masterlist, which is almost twice the masterlist of before. The network is invented. The plugin stayed quick, and one thing was made quicker.

### Changed
- Choosing a territory while the wedge window is open takes 0.1 to 0.2 s, it was 0.25 to 0.45 s.

### Good to know, measured in QGIS 3.34 on Linux
- A weekly run takes 9 to 10 s and stops QGIS for less than half a second at a time. Locate then searches in the background for 40 to 50 s, and QGIS can be used meanwhile.
- With the masterlist CSV itself as the Sites layer, the first search takes 14 s and *Select inside* 2.3 s. A GeoPackage with one row for each site takes 1 s and 0.01 s.

## 1.4.0 (2026-12-30)

### Added
- **Territory.** Buttons above the pages choose All, or T1 to T5. *Wedges*, *Locate*, *Weeks*, the suggestions of *Plan my week*, the results in the wedge window and the toolkit's own map layers then show only that territory. The choice is remembered on each computer, and a project that a colleague saved opens in your own territory. It is a filter, not a lock.
- T1 to T5 come from the *Territory* column of the weekly file. Where that says nothing, `TERR.PROV.TOWN` or the masterlist is used. The sites of both vendors are shown together.
- When cells of the last run have no T1 to T5, a line under the buttons says how many and gives an example of the text.

### Good to know
- Run the wedges once after updating. Until then the plugin does not know the territories and shows everything. Wedges from an older version are not filtered.
- Locate still searches with every cell, because a source near a border is found better with the cells on both sides. A source shows in each territory where it has sites.
- Your circles and schedule, *Proof of fix*, *Search* and the CSV files of a run are not filtered.

## 1.3.4 (2026-12-30)

### Added
- **Remove a saved week.** *Remove...* beside the week on the *Weeks* page takes that week out of the memory, after a question. The other weeks are then compared without it. Weekly files, wedge layers and circles are not touched, and adding the weekly file again brings the week back.

### Changed
- After a wedge run the map stays where you are looking. It no longer zooms out to all wedges, which was slow on some computers. *More > Zoom to wedges* in the wedge window still does that.

## 1.3.3 (2026-12-30)

Quicker searching. The results are the same as in 1.3.2. Measured in QGIS 3.34 on Linux with an invented network.

### Changed

| Action | 1.3.2 | 1.3.3 |
|---|---|---|
| Search 22,966 sites again, for 100 names | 0.45 s | 0.03 s |
| Search a CSV of 206,700 rows again | 7 s | 0.2 s |
| Click a search result in that CSV | 2.1 s | 0.02 s |
| Zoom to all matches in that CSV | 1.4 s | 0.15 s |
| Find a site from its card, with that CSV searched before | 7.6 s | 0.2 s |

- The first search reads the layer and keeps its text until the layer changes, so the next searches do not read it again. Layers with more than 500,000 rows are still read each time.
- The longest freeze during a search of that CSV went from 1 s to 0.2 s.
- Clicking a search result of a CSV layer can zoom in a little closer than before.

### Known
- The first search of a CSV with 206,700 rows still takes 5 to 8 s, and *Select inside* 1.4 s. A GeoPackage is much quicker.

## 1.3.2 (2026-12-30)

### Added
- **QGIS 4.** The same ZIP now runs on QGIS 3.22 and newer and on QGIS 4 (issue 15). Before, the plugin did not start there. Tested with every tool on 3.34 and 4.4.1, now also with right-click menus, a click on the map with the circle tool, and zooming in the wedge diagram. Nothing works differently on QGIS 3.

## 1.3.1 (2026-12-30)

Makes the new pages of 1.3.0 as quick as the rest, and fixes one bug. The results are the same as in 1.3.0. Measured in QGIS 3.34 on Linux with an invented network of 206,700 cells, 22,966 sites, 12 saved weeks and 75 circles (`T_PART=weeks tests/speed.sh`).

### Changed

| Longest time that QGIS did not respond | 1.3.0 | 1.3.1 |
|---|---|---|
| Open the Weeks page right after a run | 1.4 s | 0.13 s |
| Move the week slider one step | 0.2 s | 0.08 s |
| Play all weeks | 0.36 s | 0.13 s |
| Save a plan of 15 circles | 0.64 s | 0.05 s |
| Open Proof of fix with 75 visits | 0.54 s | 0.07 s |

- The saved weeks are read in small pieces while QGIS has nothing to do. Right after a new week was added, Proof of fix can take 2 or 3 seconds to fill, but QGIS keeps responding.
- The points of a week are put on the map in small pieces, and the circles of a saved plan appear one by one.
- Adding older weeks no longer holds up the window: 0.1 s at most.
- Adding a circle with 60 circles in the project takes 0.12 s.

### Fixed
- Saving a circle while the map was being drawn could give "database disk image is malformed", and a circle could be missing until the next redraw (issue 22). The plugin now waits until the map is drawn.

## 1.3.0 (2026-12-30)

### Added
- **Week Memory** (Ctrl+Alt+K, the *Weeks* page). Every interfered site is New, Still or Came back, and sites that recovered are Cleared. A slider goes through the saved weeks and *Play* runs them on the map.
- **Add older weeks.** Reads several older weekly files at once in the background, so there is something to compare with.
- **Plan my week** (Ctrl+Alt+B, or the button on the *Sites* page). A board under the map with a column for each day. *Fill the week* spreads the likely sources and the worst sites over the working days, close together and within the daily limits. Drag cards to adjust, then save the plan. Circles that are already in the schedule can be dragged to another day too.
- **Whole-area warning.** Locate says when a whole area is bad on one band. That often comes from far-away stations or a timing fault, and there is no single source to find.
- **Proof of fix**, on the *Weeks* page. For each visited circle it compares the last week before the visit with the newest week after it, and saves one page as PDF with the map, the weeks and the cells.

### Changed
- The site card says New, Still, Came back or Cleared.
- Site Circles chooses the layer *Appsheet* for the sources by itself when none was chosen.

### Fixed
- With no Sources layer chosen, the points of Locate were counted as known sources.
- Locate showed false sources when a whole area went bad on one band. A source now has to stand out from its surroundings within 6 km. In invented networks this took 29 false spots down to 2, and the real ones were still found (issue 3).
- A circle moved to another site when two site names differed only in symbols or capitals, like `TOWN-A 1` and `TOWN A-1` (issue 13). Circles that already moved have to be added again.
- A circle and its visit note were lost when saving its replacement failed (issue 14).

## 1.2.6 (2026-12-30)

Speed only. Nothing works differently, and the results are the same. Measured against 1.2.4 in QGIS 3.34 on Linux with an invented network of 206,700 cells, 22,966 sites and 60 circles (`tests/speed.sh`).

### Changed

| Action | Before | 1.2.6 |
|---|---|---|
| Click a site, a circle, a table row or a search result | 440 to 680 ms | under 10 ms |
| Open the Wedges page again | 520 to 1,080 ms | 20 to 80 ms |
| Add a circle | 860 ms | 170 ms |
| Plan three sites | 3.2 s | 0.7 s |
| Refresh the schedule, change a visit | 260 ms | 45 ms |
| Search the sites for 100 names | 2.0 s | 0.7 s |
| Weekly run, without the animation pauses | 13 s | 8 s |
| Draw the map with Show only matches, 5,760 matches | 7.2 s | 0.2 s |

- The Sites layer, the interference layer and the wedges are read once and remembered until they change, instead of on every click. A layer without a local file is read again after a minute, because nothing tells when someone else changes it.
- CSV layers get a spatial index of their own in memory, so circles and counts are quick with them too.
- A progress bar only appears when a task takes longer than a moment, so quick ones no longer make the page flicker.
- The block diagram stops drawing while you work in another window, and draws its finished blocks once instead of 20 times a second.

### Fixed
- While the source search ran in the background, QGIS could stop for up to three seconds, again and again. Three causes: a check for new panels every three seconds, Python's own memory clean-up, and the site card waiting for the week to be saved.

### Known
- With a CSV of 200,000 rows as the Sites layer, a search and "Select inside" still take seconds, because QGIS reads the whole file. Save such a layer as a GeoPackage first.

## 1.2.5 (2026-12-29)

### Fixed
- **Change date** on the Schedule tab removed the circle from the project, with its visit state and note. QGIS deletes a layer that leaves the layer tree, and the circle left it for a moment while it moved to the other day.

## 1.2.4 (2026-12-29)

### Fixed
- The heat map loaded but the Locate table stayed empty. A source with a long list of cells went over a limit of 255 characters, and QGIS then refused every source. Versions 1.2.0 to 1.2.3 had this.
- If sources ever can't be saved, Locate now says so instead of showing an empty list.
- The wedge, export and Site Circles layers had the same limit and no longer do.

### Changed
- All interfered wedges are one red, on the map and in the block diagram, whatever their beam width. The beam type is still in the attribute table and in the counts.
- The plugin no longer picks up `wedge_style.qml` from the old model's folder in Downloads, because that would bring the colours back.
- Strong sources are purple on the map, so they stand out from the red wedges.

### Removed
- The heat map. Its squares covered a lot of ground and looked more exact than they were. Locate keeps the rated list and the points on the map. An old heat map layer goes away at the next run.

## 1.2.3 (2026-12-29)

### Fixed
- Saving the project under a name while Locate was still searching threw the result away, and the page looked as if nothing had run.
- When there were only weak guesses, the list was empty until a box was ticked. They are now shown at once, marked as hints.
- Other dBm columns with dates could be taken for the daily UL interference. The columns are now checked against the number of days, and headers such as 20261221 or without a date also work.

### Changed
- The Locate page says how many cells it read, how many are interfered, and why a list is empty. This is kept in the project.

## 1.2.2 (2026-12-29)

### Fixed
- Opening the site card could make the QGIS window grow past the edge of the screen. The side panel now scrolls instead.

### Changed
- Source Finder is about ten times faster: a test with 206,700 invented cells went from minutes to about 20 seconds. Reading the cells and saving the week also run in the background now, so QGIS stays usable.
- Ratings are stricter where many cells are interfered. Scattered bad cells could be rated Fair or Strong before. Some spots that were Fair are now Weak.
- The progress bar shows the whole search instead of starting again for each band.

## 1.2.1 (2026-12-29)

### Fixed
- Updating without restarting QGIS mixed old and new code, which gave the error *'SiteCirclesTool' object has no attribute 'site_info'* and kept Source Finder from starting.

### Added
- The empty Locate page has a button, *Choose files and run*, that opens the wedge block diagram.

## 1.2.0 (2026-12-29)

### Added
- **Source Finder** (Ctrl+Alt+L, the *Locate* page). After every wedge run it works out where the interference probably comes from. It draws a heat map and a list of spots rated Strong, Fair or Weak. *Plan this source* adds a drive-test circle there.
- **Site card.** Click a site in any list or select it on the map, and a card above the page shows its interfered cells, saved weeks, likely source, known sources nearby and drive test.
- **Saved weeks.** Every wedge run is kept in a small history file in the QGIS profile. The site card shows the last 8 weeks. Comparing weeks on the map comes next.
- The daily UL interference levels (dBm) are read from the weekly file. The columns are found by their dates and values, so their position does not matter.

## 1.1.0 (2026-12-29)

### Added
- **One side panel.** Sites, Search and Wedges are pages of one panel, with a switcher on top. It remembers the last page.
- **Wedges page.** Lists the sites of the newest wedge layer, worst first, and shows which are already planned.
- **Tools hand work to each other:**
  - Wedges: *Plan selected sites* adds a circle for each site, and *Find in Search* searches for them.
  - Search Group: right-click a site to add its circle or select inside it.
  - Site Circles: right-click a site, a source or a circle to find it in Search Group.
  - A finished wedge run becomes the interference layer of Site Circles, unless another layer was picked by hand.
- **Map animations.** New circles grow, a radar sweep finds the sources, search matches pulse, a target closes in on the clicked result, and *Play route* runs through a day in visiting order.
- **Panel animations.** Bars for visit progress, matches per layer and beam types, and a slide between pages.
- **Interference Toolkit > Animations** turns them off. The wedge window keeps its own Speed setting.

### Changed
- Site Circles counts **4 days or more** as interfered (it was 5), the same as Cells Interfered Wedge. Some sites may get a higher priority than before.
- Names of wedge output files now include seconds, so two runs in the same minute no longer share a file.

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
