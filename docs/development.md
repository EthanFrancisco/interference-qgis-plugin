# Development

## Layout

| Path | What it holds |
|---|---|
| `interference_toolkit/plugin.py` | Loads the tools; toolbar, menu, shortcuts, old-plugin check |
| `interference_toolkit/registry.py` | List of tools |
| `interference_toolkit/layer_cache.py` | Remembers what was read from a layer until the layer changes |
| `interference_toolkit/workbook.py` | Reads the sheets of Excel workbooks in plain Python, in pieces, and keeps the rows of the last ones (`Kept`). When a cell is read in another way than before, raise `KEPT_VERSION` in `core.py` |
| `interference_toolkit/exports.py` | Checks a new Excel file. Both *Export table* buttons use it |
| `interference_toolkit/tools/site_circles/days.py`, `daysoff.py` | What fits on a day, and the days off. Everything that gives a stop a date asks `room()`, `share_out()` or `next_with_room()` |
| `interference_toolkit/tools/site_circles/check.py` | Tracking or Verification. A verification is a circle of 50 m whose name begins with *Verify:* |
| `interference_toolkit/tools/site_circles/sources.py` | Swapping in a newer Appsheet |
| `interference_toolkit/tools/site_circles/day_pictures.py` | The pictures of the trackings of a day |
| `interference_toolkit/tools/site_circles/day_plan.py` | A day as text for the drive test engineer |
| `interference_toolkit/ui/updates.py` | Says when there is a newer version. It asks GitHub for the newest release, at most every four hours, and at once for *Check for updates* |
| `interference_toolkit/tools/site_circles/safety.py` | The safety copy of the schedule. Code that changes the date, visit or note of a circle calls `copy_circles()` after it |
| `interference_toolkit/tools/site_circles/paste.py` | Circles from a pasted list |
| `interference_toolkit/tools/site_circles/roads.py` | Finds driving routes in the road file, in plain Python and NumPy |
| `interference_toolkit/tools/site_circles/roadpack.py` | The small form of the road file that comes with the plugin, and how it is unpacked |
| `interference_toolkit/tools/site_circles/drive.py` | *Play route*: the background search, and adding the road file |
| `interference_toolkit/territory.py` | The choice of territory, province and town, and how they are read from the files |
| `interference_toolkit/rows.py` | Rows of a big file in little memory |
| `interference_toolkit/docks.py` | Placement of the side panel |
| `interference_toolkit/ui/help_text.py` | What the Help page says. Plain text, change it here |
| `interference_toolkit/guide/` | The text and the pictures of the full guide, and the pictures of the help, made by `scripts/guide.py` |
| `interference_toolkit/ui/help.py` | The Help page, and `TARGETS`: where the button of each link is |
| `interference_toolkit/ui/` | The side panel, shared design and animations |
| `interference_toolkit/tools/` | One folder for each tool |

## Add a tool

1. Make `interference_toolkit/tools/<your_tool>/__init__.py` with a class that has `name`, `load()` and `unload()`, and set `TOOL` to it.
2. Add the folder name to `TOOLS` in `registry.py`.
3. For a page in the side panel, build it with `ui.widgets.PanelShell` and call `host.panel.add_page(...)`.
4. To work with another tool, use `host.tool("<folder>")` and check for `None`.
5. If the tool shows sites, filter them with `host.territory` and add `territory_changed()` to its class.
6. For a map animation, use `ui.motion.play(...)`. Keep coordinates in effects, never layers or features.

A tool that fails to start is reported in QGIS and does not stop the others.

## Test

`tests/run.sh` (or `tests/run.sh dark`) installs the ZIP into a throwaway QGIS profile over version 1.1.0 without a restart, uses every tool on made-up data, then reloads and unloads the plugin. It needs `qgis` and `xvfb-run`.

`tests/run.sh light NAME` runs one of the longer tests the same way:

- `every_button`: every button, menu entry, export and message that the first test does not reach.
- `odd_files`: weekly files, masterlists and layers that are wrong, damaged, locked or gone.
- `random_use`: random clicks, menus and project changes. `T_SEED=5` picks another order, `T_STEPS=3000` the number. It looks for errors and for work that never ends.
- `long_session`: the same actions up to 150 times each, as in a QGIS that stays open for days. Widgets, Qt objects, layers, Python objects and memory may not grow with each time. `T_ONLY="run"` does one of them.
- `circle_storm`: circles are saved, moved, removed and read in a random order while another program uses their file and projects close. After each step every circle must have the day it was given, also while QGIS reads the file as empty.
- `circles_drawn`: all circles are one picture for QGIS ("Render layers as a group"), and hiding, identifying, saving and switching that off still work. Without it 40 circles make every move of a Full HD map take 0.3 s
- `picture_storm` and `two_maps_offline`: pictures and maps with online layers that fail, again and again, to look for crashes of QGIS. They run only in the Stress workflow
- `day_storm`: a day with 12 trackings, and its pictures with an online satellite layer that is quick, slow, half there, broken, full of junk or never answers, while circles are moved, removed and the project closes
- `many_weeks`: 13 weeks of a team on a moved clock, with a run, plan, visits, notes and a restart each week. The answers are compared with what really happened. `T_SITES=60000 T_WEEKS=5 T_MAX=2000` tries it at real size.

`tests/killed.sh` kills or closes QGIS in the middle of adding weeks, a run, moving circles and planning, starts it again and looks if anything was lost. When one of these fails, `crash.txt` in the folder that it prints says where Python was. In QGIS 3.22.4, *closing gave 134* during planning is a fault of QGIS itself: `QgsMapCanvas::cancelJobs` deletes the previews of the map twice. It comes now and then, after everything is saved, also with 1.16.1. The source of 3.22.16 and newer has it corrected.

- `fails_at`: the disk fails at each single write of a run, a save, a move, a visit and a plan, as SQLite is tested. Nothing that was saved may be lost, and the person is told.

`tests/upgrade.sh 1.13.1 1.16.1` makes work with these releases, then opens and continues it with this version.

`python3 tests/same_answer.py FIRST RUNS` (no QGIS) changes what must not matter, such as the order of rows or the kind of file, and the answer must stay. It also checks the week names day by day for 30 years. `python3 tests/changed_files.py FIRST RUNS` damages files at random: reading may only fail with a message for people.

`python3 tests/faster.py OLDER.zip` times this version against an earlier one on the same computer and fails when something got slower or needs more memory. `tests/mistakes.py` puts mistakes into the code to see whether a test notices, and `tests/lines.py` lists the lines that no test runs.

`python3 tests/source_finder_check.py SEED SCENARIO` checks the source finder on invented networks (needs only NumPy). Run it after any change to its scoring.

`python3 tests/roads_check.py` checks the routes on invented roads (needs only NumPy).

`history.py` and `tools/week_plan/planner.py` do not need QGIS, so they can be tried in plain Python.

The **Windows** workflow (*Actions > Windows > Run workflow*) installs the ZIP with roads and runs the same tests in QGIS for Windows with `tests/run_windows.ps1`, and with *speed* on it also times every action at real size. Windows minutes count double, so run it by hand before a bigger release: it takes about 15 minutes, and more with *speed*.

To move a layer between groups, add it to the new group first and remove the old node after that. QGIS deletes a layer that leaves the layer tree.

The **Stress** workflow runs many tests side by side: Windows, Linux and Mac, all QGIS versions, small and scaled screens, another language, a shared folder, an update from the last release, and random clicks in many orders. `tests/stress_plan.py` has the rounds. Push `tests/stress.json` with the names of the rounds on a `claude/` branch to start them (what follows a `#` only makes the file different). One summary lists every kind of problem once. Run the rounds `before older` ahead of each version.

The **Full check** workflow (`full.yml`, jobs in `tests/full_plan.py`) does everything there is, in stages that wait for each other. It runs each night on main, where a problem that is new becomes an issue with the label *nightly*. Push `tests/full.json` on a `claude/` branch to start it (`"site"` in that file names a website in another branch to test).

| Stage | What it looks for |
|---|---|
| Numbers | The calculations without QGIS on Linux, Windows and Mac: known answers (`known_answers.py`), and the same facts written in many ways give the same answer (`same_answer.py`) |
| Damaged files | Thousands of files with something broken in them (`changed_files.py`) |
| Nothing private, Security | No addresses, keys or data files in the repository and the ZIPs (`private.py`), mistakes in the code and the workflows that let someone in (CodeQL, zizmor) |
| Website | Every page in Chromium, Firefox and WebKit, from a small phone to a large screen (`website.cjs`) |
| Versions | Every QGIS version on Linux, Windows and Mac |
| Files, Upgrades, Map, Computers, On a Mac | One area each, side by side |
| Dates, time zones and languages | New Year, a leap day, a year with 53 weeks, other time zones, commas for decimals (`T_DATE`, `T_CULTURE`) |
| Beside other programs | Two QGIS with the same saved weeks and project (`two_at_once.py`), and other plugins that many people have (`with_others.py`) |
| Like a colleague | The newest published version, downloaded and installed in a new profile, and who gets its update notice (`published.py`) |
| Pictures of every page | Older and new side by side, with what changed in red (`pictures.sh`) |
| Speed and memory, Long use | Nothing slower than the last release, files of twice the real size, weeks of use, random clicks |
| Mistakes on purpose, Lines | How good the tests are themselves (`mistakes.py`, `lines.py`) |

Random clicks that find a problem are repeated with fewer and fewer steps, and the log then has the few that matter: `T_SEED=5 T_TAKE="31 77" tests/run.sh light random_use` does only those. When results of the calculations change on purpose, run `python3 tests/known_answers.py new`.

GitHub Actions runs all of these except the last two on every pull request that touches the plugin or its tests, in QGIS 3.44 (light and dark), 4.4 and 3.22, the oldest supported version. A failed run keeps its logs and screenshots for 7 days under **Actions**. The last check, **Tests passed**, also reports when a pull request touches only documentation, and then the QGIS tests are left out. The rule “Protect main” (`.github/protect_main.json`, imported under Settings > Rules > Rulesets) asks for that check and for a pull request, but not for another person's approval. The repository is public, so runs on GitHub's standard runners are free. Still push finished work rather than every small step, and keep real site data out: everyone can read the logs.

## QGIS 3 and 4

One code base runs on both. In new code:

- Write Qt names in full: `Qt.AlignmentFlag.AlignRight`, not `Qt.AlignRight`. `scripts/scope_enums.py FOLDER` fixes this, run with the Python of a QGIS 4 install.
- Use `exec()`, not `exec_()`, and `flags()` from `ui/theme.py` where Qt wants flags as a number.
- Use `event.position()` for the wheel and `event.pos()` for the mouse. `event.x()` is gone.

## Keep QGIS from crashing

- A nested function that handles a signal of an object that Qt made, such as `view.horizontalHeader()`, must not use that same object as a variable. Python then sees a circle of objects that nobody else holds, cleans it up, and the next signal crashes QGIS. Ask the view for it again inside the function. `every_button` cleans up Python all the time to find these.
- Never add a layer because the project was closed (`QgsProject.cleared`). That signal also comes when QGIS closes, and a layer that comes after it crashes QGIS on its way out. At the start, a layer in the empty project makes QGIS ask to save it.
- A layer or widget that the person can delete may be gone at the next click: look for it by its id, or ask `sip.isdeleted()`.

## Keep it quick

`tests/speed.sh` runs the plugin on an invented network of real size and prints how long each action takes and how long QGIS was frozen. Give it a folder with another version of the plugin to compare. `T_PART=run`, `T_PART=map`, `T_PART=weeks` and `T_SITES=csv` run parts of it, see the top of `tests/speed_check.py`.

- Never loop over a whole layer in a click. Read it with `LAYERS.get()` or `LAYERS.warm()` from `layer_cache.py`, or use `site_index()`, `ids_in_shape()` and `get_rows()` in Site Circles.
- Put `heavy_start()` and `heavy_end()` around work on a whole weekly run. Start a background task with `start_task(task)` and call `task_over(self)` first in its `finished()`. QGIS never calls `finished()` of a running task that nobody in Python holds, and then the plugin stays busy for good.
- Reading many rows from SQLite on a click takes seconds while a background task runs, because the task gets a turn at every row. Ask for one row, or put them together with `group_concat`.
- Never call `findChildren` on the QGIS window without `Qt.FindChildOption.FindDirectChildrenOnly`, given as `options=`. With `""` as the name it finds only widgets that have no name.
- `$id IN (...)` with thousands of numbers makes every redraw of the map slow. See `apply_filter` in Search Group.
- Split work that takes longer than about 50 ms into a builder with `yield`, and run it with `Slices` from `layer_cache.py`. A page that needs the saved weeks asks `host.when_ready()` first.
- Memory counts too: many laptops have 8 GB. Rows of a big file go through `Rows` in `rows.py`, which takes a third of what dictionaries take. Look a row up with `.get(name)`. Never keep a whole file longer than it is needed, and share texts that repeat. `T_PART=excel` of `tests/speed.sh` runs twice with workbooks and prints the memory and its highest point.
- Empty long lists in a background task with `let_go()`. Dropping them in one go stops the window too.
- Never give each item a table of its own in a GeoPackage. QGIS looks at every table for every layer it opens, so 160 circles took 9 seconds to open. All circles are rows of one table, and each layer has a filter on `circle_id`.
- Python runs one thread at a time, and on Windows a click waits up to 15 ms for each row it reads while a background task computes. So put `@goes_first` from `turns.py` on what a click calls, and loop over long lists in the background with `in_turns()`. To see this on Linux, set the time in `heavy_start()` to 0.015.
- Read a layer that the search needs later before the search starts (`LAYERS.read()`). While a background task runs, each row that Python reads from a layer waits for its turn.
- Keep a network reply in a list of the module until it is finished, as `ui/updates.py` does. A reply and a handler that only know each other are thrown away by Python, and QGIS crashes when the answer comes.
- Write to the file of the circles only inside `with QuietMap():`. QGIS reads that file while it draws the map, and the two get in each other's way.
- Read the rows of a circle with `circle_rows(layer)`, not with `getFeatures()`. While QGIS writes to the circles file it puts the file in another mode (WAL), and a layer that already had it open then reads nothing, without an error.

Before using a signal or method of QGIS for the first time, look up its *since* version: one that is newer than 3.22 stops the whole tool there. An example is `aboutToBeCleared`, which is new in 3.34.

## Texts and looks

- Name a page like its button: *the Visits page*, *Visits > Schedule*. The full names (*Site Circles*) are only for the menu, because QGIS stores shortcuts under them. The page of Site Circles was called *Sites* until 1.16.1. Its name is `PAGE` in `site_circles.py`; the help, `docs/` and `scripts/pictures/pictures.html` say it too.
- Write a number with its noun with `counted(3, "circle")` from `ui/widgets.py`, never "circle(s)".
- Text needs a contrast of 4.5 to 1 with what is behind it. `readable_on(color)` picks dark or white text for a coloured bar.
- When a button or a step changes, change `ui/help_text.py` too. `every_button` follows every link in the help and fails when its button is gone.
- Give a button that is grey a tooltip that says why.
- Open message boxes with `iface.mainWindow()` as the parent. With `None` they can hide behind QGIS.
- Rows that keep a layer or a feature must go when `layersWillBeRemoved` names that layer. See `rows_leave()` in Site Circles.
- Write a date with `weeks.say(day, form)` and read a month name with `weeks.read_day`. `QDate.toString(form)` and `strftime("%b")` follow the computer: German months, or Arabic digits.

## Files of other people

- Read a CSV or an Excel workbook with `read_table()` and give it `keep`, the columns you need. Real masterlists have many columns, and keeping them all takes gigabytes.
- Connect a signal of something that stays when the plugin goes (a layer, the project, the map) to a method or a function that you keep, and disconnect it in `unload()`. Never to a `lambda`. Python cleans it up after an update, and the next call closes QGIS. Animations and timers of a window are stopped with `still()` in `ui/motion.py` before the window goes. Never read `f.__code__` of functions found with `gc.get_objects()`: Python up to 3.10 empties functions that it cleans up, and reading an empty one closes QGIS. `gc.get_referents()` is safe (`keep_older()` in `__init__.py`).
- The side panel and the plan board must ask for very little height (`PageScroll`, `room_test` in the smoke test). Their minimum is added to that of the panels above and below, and when the sum is more than the screen, QGIS grows past its edge.
- A window must fit 1280 x 680, a laptop at 150% scaling. Labels with messages need word wrap, or one long message makes the window wider than the screen.
- Check a file with `check_files()` before anything is saved from it, and a place with `on_earth()` or `usable()`: swapped, empty and zero coordinates happen.
- Say what the person can do in every message about a file: close it in Excel, choose another folder.

## Release

1. Change `version` and `changelog` in `metadata.txt`, and `CHANGELOG.md`.
2. Run the tests in light and dark.
3. Run `python3 scripts/build_zip.py` and commit the ZIP in `releases/`.
4. Merge to `main`. The Release workflow tests the new version and publishes it under **Releases** with its ZIP and changelog section. If the tests fail, nothing is published.

For a try before the release, change `scripts/trial.md` on a `claude/` branch: the number of the trial in the first line, and below it what changed and what to try. The Trial workflow tests it and publishes the ZIP with roads as a pre-release, such as v1.17.0-trial2. A published ZIP can't be swapped, so each trial gets the next number. Push workflow files in a commit before it: GitHub lets a workflow tag no commit that changes workflows. The website's download link and the update notice only follow full releases, so colleagues hear nothing. Only who ticked *Pre-releases* on the About page hears of trials. Who has a trial gets the notice when the version itself is released. To make such a ZIP by hand: `python3 scripts/build_zip.py philippines.roads FOLDER --trial 2`.

## Road file

`philippines.roads` is not in the repository, because of its size. `.github/workflows/roads.yml` takes it from the last release, puts it in the ZIP with roads, and the Release workflow publishes that ZIP beside the small one. For newer roads, write a newer release of the map data in `scripts/roads_release.txt`, and the next release makes them. To make the file by hand: `python3 scripts/build_roads.py RELEASE philippines.roads`, about 2 minutes, then `python3 scripts/build_zip.py philippines.roads FOLDER`. At the first start the plugin unpacks the file to the QGIS profile (`settle()` in `drive.py`). The data is from OpenStreetMap contributors under the [ODbL](https://opendatacommons.org/licenses/odbl/), so keep that name where the route is shown. The packed form is described in `roadpack.py`; `roads.py` reads the unpacked one.

## Website and wiki

`docs/` is the only source. After each change on `main`, `.github/workflows/website.yml` makes the [website](https://ethanfrancisco.github.io/interference-qgis-plugin/) and the [wiki](https://github.com/EthanFrancisco/interference-qgis-plugin/wiki) from it with `scripts/web/make.py`. Edits made in the wiki itself are replaced. To look first:

```
pip install markdown-it-py
python3 scripts/web/make.py /tmp/web          # then open /tmp/web/site/index.html
```

The script stops at a link to a page or heading that is not there, also on a pull request. A new page of `docs/` needs a line in `PAGES`. The first page of the repository (`README.md`) links to the website and the wiki, so when a heading it links to gets another name, change it there too.

## Documentation

The start page is `docs/README.md`. Each fact has one place, and other pages link to it:

| Page | Holds |
|---|---|
| `getting-started.md` | Installing, setting up, the first run, updating |
| `weekly-routine.md` | The order of the week, short, with links |
| `tools.md` | Every tool in full |
| `files.md` | Columns, saved files and what to keep private |
| `troubleshooting.md` | Messages and what to do. A new message for the person belongs here too |
| `words.md` | The signs on the map, and the words of the team and the plugin |

**Pictures come first.** A page shows a step in a picture with numbers, and says in words only what the picture can't. Put details in a fold (`<details>`), and describe the picture in its alt text.

When a page or button of the plugin changes, make the pictures again. It takes about four minutes, with made-up sites only:

```
scripts/pictures/make.sh philippines.roads          # take the screenshots in QGIS and draw everything
ONLY=draw scripts/pictures/make.sh                   # only the numbers and texts, on the last screenshots
```

`scene.py` works through a week in QGIS and writes down where every button is. `pictures.html` says what each picture shows, and marks buttons by their name. When a button has another name or is gone, the script stops and says which. Look at the result before you commit it.

Every picture has a light and a dark version, taken in the light and the dark theme of QGIS. Write both on a page, one after the other, and GitHub hides the one that does not fit:

```html
<a href="images/run.gif#gh-light-mode-only"><img alt="What it shows" src="images/run.gif"></a><a href="images/run-dark.gif#gh-dark-mode-only"><img alt="What it shows" src="images/run-dark.gif"></a>
```

The ends `#gh-light-mode-only` and `#gh-dark-mode-only` follow the appearance that is set in GitHub. They belong in the link around the picture, never in `src`: the GitHub app on a phone can't load a picture with an end in `src` and shows only its description. The app doesn't load the `<picture>` element either, and on a computer that follows the computer instead of GitHub.

A picture that leads to a page has that page in both links:

```html
<a href="tools.md#gh-light-mode-only"><img alt="Tools" src="images/go-tools.png"></a><a href="tools.md#gh-dark-mode-only"><img alt="Tools" src="images/go-tools-dark.png"></a>
```

A picture that jumps to a heading of the same page can't have an ending too. Such a picture has one version that fits both, like the coloured buttons in `troubleshooting.md` (`fix-...` in `pictures.html`). That page has a heading for each group and a fold for each problem, and the answer begins with **Fix:** and what to do. The cards in `words.md` say the same as the text below them, so change both.

The ends are not in GitHub's documentation any more, and work only with paths inside the repository, not with full web addresses. If a page ever shows both versions of a picture, GitHub has stopped supporting them: then keep only one version.

The figures with `moves` in `pictures.html` also become a moving GIF. GitHub stops those for people who turned motion off. Each one begins with the complete picture, so it is also clear when it stands still. Don't put pictures in a table, because GitHub draws lines around every cell. Use tables only for data. The pages end with links to the page before and after them.
 The road file is in the QGIS profile, see [Road file](#road-file).

Change the page in the same pull request as the plugin, and describe only what is in it. Keep vendor names, real sites and real file sizes out. All pages are in one folder without subfolders, so they can move to a GitHub wiki later. A wiki needs a public repository or a paid plan.

### The full guide in the plugin

Colleagues can not open this repository, so the plugin has these pages too, except the start page, `development.md` and `needs.md`. They are shown by `ui/guide.py`. After each change of a page or picture, run:

```
python3 scripts/guide.py          # needs pillow, numpy and imagequant, but only for pictures that changed
```

It writes `interference_toolkit/guide/`: the text, and small copies of the pictures, 900 points wide with 64 colors. The pictures of the help are parts of them, listed in `HELP` in the script. Commit that folder with the page. The tests stop when it was forgotten. The rows that open, the numbers and the points are drawn by `ui/rich.py`, for the help too. The script also stops at a link that leads nowhere, and at Markdown it does not know.

Moving pictures are GIFs that `Text` in `ui/rich.py` plays. They stop when they are scrolled away, when the window is hidden, after a minute without the mouse, and when **Animations** is turned off on the About page. Then they show their first moment, so that one must have everything in it.

Put what is only for GitHub, such as names of code files or a link to the issues, between `<!-- github only -->` and `<!-- end -->`. GitHub does not show these marks, and the plugin leaves out what is between them. Do not begin a line with one when text follows on it, because GitHub then shows the Markdown of that line as it is typed.

Where the help of each page goes on in the guide is in `GUIDE` in `ui/help.py`. It holds the names of headings, so change it when a heading of `tools.md` changes. `every_button.py` checks it.

## Issues

- One label says what kind it is: `bug`, `enhancement`, or `enhancement` with `idea` while it still waits for a pick.
- `tool: ...` labels say which tool it is about. Others are `performance`, `compatibility` and `tests and releases`.
- A [milestone](https://github.com/EthanFrancisco/interference-qgis-plugin/milestones) is one coming version. Ideas get one only after they are picked. Close it when the version is released.
