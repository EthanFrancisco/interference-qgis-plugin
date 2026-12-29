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
| Document everything in this repository | Started, kept up with each change |

## To decide

- **Daily limits and priority levels.** Site Circles uses 5 sites, 40 sources and 120 km a day, High from 10 cells and Medium from 3. These were first guesses.

## To check

- First run on a team computer with real data. So far it has only run on made-up data in QGIS 3.34 on Linux.

## Ideas, not agreed yet

These came up while Site Circles was being planned.

- Colour circles on the map by visit state
- Flag overdue circles and move them to a new date together
- Show sources that no circle covers yet
- Suggest a day's sites from priority and daily limits
- Source checklist for each circle: found, not found, cleared
- Add many circles at once from a pasted list of site names (from the wedge list it works since 1.1.0)
- Show how each circle's interfered cells changed since last week
- Back up the visit log beside the project
- Undo the last change
- Support QGIS 4
- Publish on plugins.qgis.org (needs a contact email and a public repository)
