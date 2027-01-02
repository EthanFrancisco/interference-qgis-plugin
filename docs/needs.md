# Needs and ideas

## Asked for

| Need | Status |
|---|---|
| One central plugin package for the interference team | Done in 1.0.0 |
| Room to add more tools later | Done in 1.0.0 |
| Bring in Cells Interfered Wedge, Search Group and Site Circles | Done in 1.0.0 |
| Use the Cells Interfered Wedge design in the other two tools | Done in 1.0.0 |
| Animations in Site Circles and Search Group | Done in 1.1.0 |
| Make the tools seamless with each other | Done in 1.1.0: one side panel, and tools hand work to each other |
| Count 4 days or more as interfered in every tool | Done in 1.1.0 |
| Source finder | Done in 1.2.0 |
| Site card | Done in 1.2.0 |
| Week memory: New, Still, Cleared, Came back, with a week slider | Done in 1.3.0 |
| Plan my week: spread the best circles over the days, drag to adjust | Done in 1.3.0 |
| Proof of fix: did the cells recover after a visit, with a one-page PDF | Done in 1.3.0 |
| Tests and releases that run by themselves on GitHub | Done: see [Development](development.md) |
| No lag with a run and a masterlist of real size | Done in 1.2.6, and in 1.3.1 for the pages of 1.3.0. Measured with `tests/speed.sh` before each release that touches it |
| Remove a saved week that was a mistake | Done in 1.3.4 |
| Keep the map where it is after a wedge run | Done in 1.3.4 |
| Choose a territory, T1 to T5, so each colleague sees only their own. Both vendors stay together | Done in 1.4.0 |
| Choose a province and town too, and see in the tables which vendor a site has | Done in 1.8.0 |
| Default radius by territory: 1500 m for T1, T2 and T5, 500 m for T3 and T4 | Done in 1.7.0 |
| Impact by Health Index, sources from the day pattern, close names in Search | Done in 1.5.0 |
| Outdoor cells only, for the time being | Done in 1.5.1 |
| Plan my week without the likely sources, for the time being | Done in 1.5.1 |
| Smaller points for the weeks on the map | Done in 1.5.1 |
| Ready to share with colleagues: Windows, first install, updates, wrong files, slow computers and small screens | Done in 1.6.0, tested with made-up data |
| Document everything in this repository | Started, kept up with each change |
| Documentation in pictures instead of a wall of text, that fits dark mode, without stray borders, and moves (ethan, 2026-12-31) | Done, see [Documentation](README.md) |
| Excel files in Wedges, not only CSV, with the right sheet of a workbook found by itself (ethan, 2026-12-31) | Done in 1.14.0, tested with made-up workbooks |
| Help for the page you are on, a first run and About inside the plugin, for colleagues who need something while they work (ethan, 2026-12-31) | Done in 1.15.0. The contact is ethan (2027-01-01) |
| Edit what the day plan holds before copying it, in the team's own format (ethan, 2027-01-01) | Done, goes out with the next version |
| Call the Sites page Visits, for now, as it also has the sources. Add circle and Verify beside each other (ethan, 2027-01-01) | Done, goes out with the next version |
| A website of its own that shows what the plugin is: animated, interactive, on phones and computers, with the wiki as the plain reference (ethan, 2027-01-02) | Done, goes out with 1.17.0 |
| The same names and icons for the tools everywhere: plugin, website, wiki, documentation and help (ethan, 2027-01-02) | Done, goes out with 1.17.0. The names stay as they are: the long ones in the menu, the short ones on the tabs |
| A picture of each tracking circle with its line, to send with the day plan (ethan, 2027-01-01) | Done, goes out with the next version |

## To decide

- **Daily limits and priority levels.** Site Circles uses at most 5 trackings or about 7 verifications a day, or a balanced mix (ethan, 2026-12-31) and 40 sources a day, no km limit (the team said km don't matter), High from 10 cells and Medium from 3. These were first guesses.

## To check

- Source Finder on past weeks where the real source is known. So far it was only checked on invented networks.
- Impact and the day pattern on real weekly files: are the right Health Index columns found, and do the new spots make sense?
- First run on a team computer with real data. The automatic tests, also the one on Windows, use made-up data.

- Does more than one person edit the schedule? It is kept in one project file, and the history on one computer.

## Decided against (ethan, 2026-12-29)

Field kit on a phone, bearings, search from the QGIS bar, Undo instead of pop-ups.

## Ideas, not agreed yet

These came up while Site Circles was being planned.

- ~~Show the visit state on the map~~: done, visited circles are dashed, in the version after 1.7.0
- ~~The route of a day on real roads~~: done with a Google Maps link in 1.8.0, and *Play route* follows the roads in 1.9.0
- ~~Use road distances for the visiting order, instead of straight distance x 1.3~~: done, in 1.10.0
- ~~Roads inside the plugin, so colleagues only install one file~~: done, in 1.10.0
- ~~Flag overdue circles and move them to a new date together~~: done, in the version after 1.5.0
- Show sources that no circle covers yet
- Source checklist for each circle: found, not found, cleared
- ~~Add many circles at once from a pasted list of site names~~: done, in 1.7.0
- ~~Back up the visit log beside the project~~: done, in the version after 1.6.0
- ~~Support QGIS 4~~: done in 1.3.2
- Publish on plugins.qgis.org (needs a contact email and a public repository)

## Second round of ideas (2026-12-29, picked 2026-12-30)

The tries behind them are in [`experiments/`](../experiments/README.md).

| Idea | Pick |
|---|---|
| Use four weeks of daily levels to find sources Locate misses (#4) | Done in 1.5.0 |
| Rank sites by how much customers feel it (#6) | Done in 1.5.0 |
| Suggest close names when a search term is not found (#17) | Done in 1.5.0 |
| Warn about interference over a whole area (#3) | Done in 1.3.0 |
| Score Locate against the active sources (#5), separate known from new sources (#2) | Replaced by a new idea that waits for a pick: show which logged sources went quiet, to verify first |
| Use a smaller circle for Locate spots (#16) | Replaced by a new idea that waits for a pick: Verification and Tracking as two activities |
| Say what to look for on each band (#7) | No |

**Verification** checks the status of a known source and needs no radius. **Tracking** drives every route inside a radius and needs the circle. The layer *Appsheet* is updated when it is sent to the team, so it can hold sources that are off by now.

Tried and dropped: telling a fault at the site from an outside source by levels alone.

## Third round of ideas (2026-12-30)

| Idea | State |
|---|---|
| Best day to visit: a strip of weekdays per site, and Plan my week prefers a day on which the site is usually bad | Done, in 1.11.0. Tested in `experiments/visit_day.py`. To check on real weeks: how many sites have quiet weekdays |
| Weekly summary: one page for the lead, with this week against last week per territory, new and cleared sites, visits and what they fixed | Not needed for now: the lead asks for no weekly numbers (ethan, 2026-12-30) |
| Weeks in a row: a column on the Weeks page with how long a site has been interfered, to find the stubborn ones | Done, in 1.11.0 |

## Fourth round of ideas (2026-12-30)

Looked at from four sides: how field teams work, what other tools offer, the weekly routine as a new colleague, and what the saved weeks can still tell.

| Idea | State |
|---|---|
| Visit again: visited circles that are still or again interfered, with the earlier visit kept | Done, in 1.12.0 |
| Proof of fix over every week after a visit, with *Came back* | Done, in 1.12.0 |
| Circles that hold the most interfered cells instead of the worst sites | Done, in 1.12.0 (`experiments/most_cells.py`) |
| Km of road inside each circle, because a Tracking visit drives all of them. In city and town centres 42 to 124 km for 1500 m, in the country up to 19 km | Done, in 1.12.0 |
| Circles that were missed last week show in *To plan* of the new week, to spread them instead of giving all one date | Done, in 1.12.0 |
| Keep suggestions that are not saved yet when the project is closed | Done, in 1.13.0 |
| See the circles of colleagues through a shared folder, only in warnings and on the site card | To ask: is there such a folder, and do two people ever go to the same place? |
| Load the track of a drive and show which roads in the circle were missed | Not possible: the drive test tool can't export its track (ethan, 2026-12-30) |
| Say on which day the cells became quiet, next to the day of the visit | Unsure: only "quiet before the visit" was fairly safe on invented weeks |
| How many cells outside the circles also recovered in the same weeks | Unsure: 21 to 23% on invented weeks. Look at real weeks first |

Tried and dropped: sites that became interfered in the same week share a source (right for 41% of pairs), a warning before a site reaches 4 days (wrong 61% of the time), a rising level (wrong 86%), favouring sites that are bad two weeks in a row (no gain).

## Fifth round of ideas (2026-12-30), the last for now

ethan said this is the last list for now, because the plugin will soon be shared with colleagues. What they run into is worth more than new ideas.

| Idea | State |
|---|---|
| A line that says what comes next in the week | Done, in 1.13.0 |
| What is new, after an update | Done, in 1.13.0 |
| One question about the daily limit when many sites are planned, and the date on the button | Done, in 1.13.0 |
| Say so when a weekly file has no dates | Done, in 1.13.0 |

Left for later, most useful first:

1. See the circles of colleagues through a shared folder. Waits for an answer whether two people ever go to the same place.
2. After *Save as* in the same folder, both projects use the same circles file, so moving a circle in one moves it in the other. Known, use another folder for a copy.
3. Tidying of the code: issue 37.

## Sixth round (2026-12-31), before sharing

| Idea | State |
|---|---|
| The plan of a day as text for the DTE | Done, in 1.16.0 |
| Plan without a Sites layer, only as a fallback | Done, in 1.16.0 |
| Days off and holidays in *Plan my week* | Done, in 1.16.0 |
| Swap in a newer Appsheet, masterlist or weekly file. The team gets the Appsheet as CSV | Done, in 1.16.0 |
| Verification and Tracking on the same day. A full day is 5 trackings or about 7 verifications, a mix has to be balanced | Done, in 1.16.0 |
| Say when there is a newer version | Done, in 1.16.1. It asks GitHub for the newest release |
| Which sources to verify first | Dropped: the seniors and team leads decide that |
| The result of a visit, found or nothing found | Not picked |
