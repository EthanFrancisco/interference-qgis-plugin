"""What the Help page says. Plain text only, so anyone can change it.

TOPICS: (key, title, [(question, words for the search, lines)]). The key of a page of the side panel is that of
panel.add_page(). A line that starts with "- " is a remark, all other lines are numbered steps.
In a line, **Run** is bold and [Run](show:run) is a link that shows the button: its place is in TARGETS of help.py.

Say one thing for each line. Keep a question under 6 lines, nobody reads more while working.
"""

# Shown in About, written like this. QGIS shows the author of metadata.txt.
AUTHOR = "ethan and Claude"

# Who helps with problems, such as "Ana (ana@example.com)". The word CONTACT in a line is replaced by it.
CONTACT = "the colleague who gave you the plugin"

TOPICS = [
    ("start", "Start here", [
        ("What you need", "first time begin install files needed setup new", [
            "- Your QGIS project with a layer of your sites. A layer of sources is useful too.",
            "- The **weekly assessment** and the **masterlist**, as Excel or CSV files.",
        ]),
        ("The first three steps", "first time begin setup new project save territory layer start", [
            "Save your QGIS project. The circles are kept beside it. Then press your [territory](show:territory).",
            "Open [Setup](show:setup) and choose your **Sites** layer. A sources layer named Appsheet is found by itself.",
            "Press [Open block diagram](show:wedges), choose the files and press **Run**.",
        ]),
        ("The work of a week", "weekly routine order steps monday", [
            "**Wedges**: [run the weekly file](show:wedges). The worst sites come first.",
            "**Locate**: look at the [likely sources](show:locate).",
            "**Sites**: press [Plan my week](show:week), fill the week and save the plan.",
            "After a visit, mark the circle as **Visited** in the [Schedule](show:schedule).",
            "**Weeks**: after the next weekly file, see in [Proof of fix](show:proof) if the cells recovered.",
        ]),
        ("What do I do next?", "green line next step", [
            "- The [green line](show:next) at the top says the next step. Click it to go there.",
        ]),
        ("See only my sites", "territory province town filter all T1 T2 T3 T4 T5", [
            "Press your [territory](show:territory), or **All**.",
            "To see less, choose a [province or town](show:places) below it.",
            "- Your circles, Proof of fix and Search always show everything.",
        ]),
    ]),
    ("cells_interfered_wedge", "Wedges", [
        ("Run the weekly file", "import csv excel weekly assessment masterlist output run start", [
            "Press [Open block diagram](show:wedges).",
            "Choose the [weekly file, the masterlist and an output folder](show:files).",
            "Press [Run](show:run). The wedges come on the map by themselves.",
            "- The files are remembered. Next week you only choose the new weekly file.",
        ]),
        ("Use an Excel file", "excel xlsx xlsm csv sheet workbook xls password convert", [
            "Choose the Excel file [as it is](show:files). You don't have to make a CSV first, but a CSV works too.",
            "- The plugin finds the right sheet by itself. When more than one fits, it asks **Choose the sheet** after you press Run.",
            "- Chose the wrong sheet? Choose the same file again, and it asks again.",
            "- Is it an .xls, .xlsb or password-protected file? Save it in Excel as **.xlsx** first.",
        ]),
        ("Read the list", "worst sites cells max days impact planned column", [
            "- The sites with the most interfered cells are at the top. A cell counts from 4 days in the week.",
            "- **Impact** says how much worse the health index is on days with interference. It shows only when the weekly file has that index.",
            "- **Planned** is the date of the circle of that site.",
        ]),
        ("Plan the worst sites", "circle drive test date plan on", [
            "Set the [date](show:date) on the Sites page.",
            "Select sites in the [list](show:wedge_list). Hold **Ctrl** for more than one.",
            "Press [Plan on](show:wedge_plan) with that date.",
        ]),
        ("Find the wedges on the map", "zoom where invisible not visible see", [
            "Click a site in the [list](show:wedge_list) to zoom to it.",
            "To see all of them, use [More](show:more) **> Zoom to wedges** in the block diagram.",
        ]),
    ]),
    ("source_finder", "Locate", [
        ("Find where the interference comes from", "source likely search start", [
            "Run the [weekly file](show:wedges). The search starts by itself after it.",
            "Click a line in the [list](show:locate) to see the spot on the map. The sites that it explains light up.",
            "Press [Plan this source](show:source_plan) to add a circle there.",
        ]),
        ("Strong, Fair and Weak", "rating guess trust sure", [
            "- **Strong** and **Fair** spots are worth a drive test. They are good guesses, not proof.",
            "- **Weak** spots are only hints.",
            "- No spot does not mean that there is no source.",
        ]),
        ("Find more sources", "older weeks day pattern few none", [
            "Add the files of the last weeks with [Add older weeks](show:older).",
            "Run the newest weekly file again.",
            "- With two weeks or more, sources that switch on and off can be found too.",
        ]),
    ]),
    ("site_circles", "Sites", [
        ("Add a circle", "draw circle site map click radius", [
            "Set the [date and radius](show:date). The radius follows your territory.",
            "Press [Add circle](show:add), then click a site on the map.",
            "- A day takes at most 5 sites. When it is full, the plugin offers the next working day with room.",
            "- For many sites at once, paste them in [Add from a list](show:list).",
        ]),
        ("See which sources are inside", "select inside list sources", [
            "Press [Select inside](show:inside), then click a site that has a circle.",
            "Look at the **Sites** and **Sources** [tabs](show:tabs).",
        ]),
        ("Mark a visit", "visited ongoing planned done note", [
            "Select the circle in the [Schedule](show:schedule).",
            "Choose [Visit](show:visit) **> Visited**.",
            "Save the QGIS project.",
        ]),
        ("Change the date or delete", "move edit remove wrong date reschedule", [
            "Select a circle, a day or a week in the [Schedule](show:schedule).",
            "Choose [Edit](show:edit) **> Change date** or **Delete**.",
        ]),
        ("See the drive of a day", "route play google maps roads km hours driver", [
            "Select a day in the [Schedule](show:schedule).",
            "Choose [Route](show:route) **> Play route** to see it on the map.",
            "For the driver, choose **Route > Open route in Google Maps**.",
            "- The hours are a guess and do not know about traffic.",
        ]),
    ]),
    ("week_plan", "Plan my week", [
        ("Plan a week", "board fill save plan drag cards", [
            "Press [Plan my week](show:week). A board opens under the map.",
            "Press [Fill the week](show:fill). It puts the best circles on the working days.",
            "Drag a card to another day if you like.",
            "Press [Save plan](show:save_plan). The cards become circles.",
            "- A day takes at most 5 sites. A card that you drop on a full day stays where it was.",
        ]),
        ("What the cards mean", "dashed solid red orange missed visited colour color", [
            "- **Dashed**: a suggestion that is not saved yet. **Solid**: a circle in the schedule.",
            "- **Red day**: more than 5 sites, from before the limit or because of a real visit.",
            "- **missed**: its day has passed and it is not marked Visited.",
            "- **visited**, in orange: visited before, and cells inside are interfered in a later week.",
        ]),
    ]),
    ("week_memory", "Weeks", [
        ("See what changed", "new still came back cleared compare slider state", [
            "Move the [slider](show:slider) to a week, or press **Play**.",
            "- **New**: was clean before. **Still**: was interfered before too.",
            "- **Came back**: interfered again after a clean week. **Cleared**: clean now.",
            "- A week as the state, such as 2026WK51: the first saved week of that site.",
        ]),
        ("Add weeks from before", "older weeks history past files", [
            "Press [Add older weeks](show:older) and choose the weekly files, Excel or CSV, several at once.",
            "- Every new run is saved here by itself.",
        ]),
        ("Prove that a fix worked", "proof pdf report recovered visit", [
            "Mark the circle as **Visited** in the [Schedule](show:schedule).",
            "Run a weekly file of a later week.",
            "Open [Proof of fix](show:proof) and select the visit.",
            "Press **Save PDF** for a page to send.",
        ]),
        ("Remove a wrong week", "delete week wrong file", [
            "Move the [slider](show:slider) to that week and press [Remove](show:remove_week).",
        ]),
    ]),
    ("search_group", "Search", [
        ("Find a site or a list of sites", "search find name list paste terms", [
            "Choose a layer [group](show:group).",
            "Type or paste [names](show:terms), one per line or with commas between them.",
            "Press **Ctrl+Enter**. Click a result to zoom to it.",
        ]),
        ("Hide everything else", "only matches filter show all layers back", [
            "Press [Show only matches](show:only) after a search. Press it again to see everything.",
        ]),
    ]),
    ("trouble", "Something is wrong", [
        ("My list is empty", "nothing no sites blank empty missing", [
            "Press **All** as [territory](show:territory), and All provinces. Your choice may hide everything.",
            "Is there a run in this project? If not, [run the weekly file](show:wedges).",
        ]),
        ("The province list is grey", "province town grey disabled empty", [
            "Run the [weekly file](show:wedges) once. The provinces are read from it.",
        ]),
        ("The run stops with a message about a column", "column wrong file swapped renamed error masterlist weekly", [
            "Check that the weekly file and the masterlist are [not swapped](show:files).",
            "Check that nobody renamed a column. The message says which one is missing.",
        ]),
        ("A file can not be saved", "excel open locked permission export output folder", [
            "Close the file in Excel and try again.",
            "Or choose another [output folder](show:files), one that you may write to.",
        ]),
        ("Clicking a site adds no circle", "add circle nothing happens click", [
            "Save the QGIS project first.",
            "Choose your Sites layer in [Setup](show:setup).",
            "Press [Add circle](show:add) again, zoom in and click right on the site.",
        ]),
        ("My circles are gone", "lost disappeared crash bring back deleted recover restore", [
            "Open the project that they belong to.",
            "Choose [Edit](show:edit) **> Bring back circles**, tick them and save the project.",
        ]),
        ("The route is a straight line", "roads play route line straight dashed", [
            "Install the ZIP **with roads** instead of the small one. Or choose [Route](show:route) **> Add roads** if you have the road file.",
            "- A dashed part has no road, for example over water.",
        ]),
        ("The side panel is gone", "closed panel missing open shortcut", [
            "Press **Ctrl+Alt+D**, or a button on the Interference Toolkit toolbar.",
        ]),
        ("It feels slow", "lag slow animations freeze", [
            "Switch off **Plugins > Interference Toolkit > Animations**.",
            "Hide map layers that you don't need.",
        ]),
        ("I still need help", "ask contact report problem error bug version colleague", [
            "Take a screenshot of the whole QGIS window.",
            "[Copy the details](copy:details). They hold the versions and the last error, and no site data.",
            "Send both to CONTACT, and say what you clicked last.",
        ]),
    ]),
    # what is new and the versions are put above this by help.py
    ("about", "About", [
        ("Report a problem", "contact bug error copy details version about", [
            "[Copy the details](copy:details). They hold the versions and the last error, and no site data.",
            "Send them to CONTACT with a screenshot, and say what you clicked last.",
        ]),
        ("Where the roads come from", "openstreetmap credit license licence", [
            "- Roads: OpenStreetMap contributors (openstreetmap.org/copyright), by Overture Maps Foundation.",
            "- The plugin is by ethan and Claude, and is free software under the GNU General Public License, version 3 or later.",
        ]),
    ]),
]
