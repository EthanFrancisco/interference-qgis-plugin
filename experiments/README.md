# Experiments

Tries of ideas that are not in the plugin. Nothing here goes into the ZIP. Every network, site and source is made up by `world.py`, so the results show whether an idea can work, not how well it does on real data. Only NumPy is needed.

Where a limit had to be chosen, it was chosen on some networks and tested on others.

| Script | Question | Result |
|---|---|---|
| `known_sources.py` | Which sources that were turned off are on again? | Holds up, best in towns and rural areas ([#2](https://github.com/EthanFrancisco/interference-qgis-plugin/issues/2)) |
| `active_sources.py city` | Can cells be matched to the sources known to be active? | Yes: 86 to 94% of matches were right. Mark known spots in Locate, but keep them in the search ([#2](https://github.com/EthanFrancisco/interference-qgis-plugin/issues/2)) |
| `known_speed.py` | Is that fast enough for a real run? | Yes: 3,000 places against 207,000 cells in about 7 seconds |
| `wide_area.py` | What if a whole area goes bad on one band? | Locate showed false spots up to 1.2.6, fixed in 1.3.0. Locate also warns about it now ([#3](https://github.com/EthanFrancisco/interference-qgis-plugin/issues/3)) |
| `day_pattern.py` | Do cells with one source go bad on the same days? | Clear with 28 days, too little with 7 |
| `four_weeks.py city` | Does that find sources Locate misses? Runs the search of the plugin | Yes, if sources switch off now and then. In the plugin since 1.5.0 ([#4](https://github.com/EthanFrancisco/interference-qgis-plugin/issues/4)) |
| `verify_order.py city` | Which known sources went off? | Works where a source was heard before: 115 of 124 that went quiet were off, and none of the 155 still heard. In towns 73% were never heard, in rural areas 93% |
| `search_area.py` | How large should the circle around a Locate spot be? | 800 m held 99% of the sources, in 28% of the area of 1500 m. Fitting it to each spot was worse ([#16](https://github.com/EthanFrancisco/interference-qgis-plugin/issues/16)) |
| `where_to_start.py` | Can the levels tell a fault at the site from an outside source? | **No.** Saying "start at the site" was right 84% of the time in a city, but 81% of all cells were at the site anyway. "Hunt outside" was right 44% of the time |
| `visit_day.py` | Which weekday should a site be visited? | The weekday that was bad most often in the saved levels. For sources off on one or two weekdays, the source was on at 97% of the visits instead of 78%. For sources on four days a week 94% instead of 56%, already with one saved week. No loss worth speaking of for other sources. How many real sources follow the weekdays is not known |
| `most_cells.py` | Should *Plan my week* suggest the worst sites, or the circles that hold the most interfered cells? Runs the planner of the plugin on `world_weeks.py` | The most cells, counted once. 25 circles of 1500 m held 33.5 sources instead of 27.1 in a city, and 15.9 instead of 13.2 in towns. No difference with 500 m. In the plugin since 1.12.0. It needs `world_weeks.py`, a larger world with sources that begin and end |
| `visit_result.py` | Is it worth going back to circles where the drive test found nothing? | In a city yes: 52 sources found instead of 38 after eight weeks of visits. 39% of the circles that stayed interfered had their source found already, so without the result nobody knows which to visit again. No gain in towns. Assumes that a visit finds 60% of the sources that are on |
| `wrong_masterlist.py` | How much do swapped azimuths hurt Locate? | Little: with 10% of masts wrong it found 57% of sources instead of 61%. With 30% wrong, 43% |

Run one with `python3 experiments/known_sources.py 10`. The number is how many networks to test on. `four_weeks.py`, `verify_order.py` and `active_sources.py` take the area first.
