# Getting started

From an empty QGIS to your first drive-test plan.

## What you need

- QGIS 3.22 or later, or QGIS 4. Nothing else has to be installed.
- The ZIP of the plugin **with roads** (about 10 MB), from the [latest release](https://github.com/EthanFrancisco/interference-qgis-plugin/releases/latest) or from the colleague who shares it.
- The weekly assessment and the masterlist. See [Files and data](files.md#files-you-need) for the columns.
- A QGIS project with a layer of your sites. A layer of sources is useful too.

## Install

1. If you load any of these tools from `startup.py`, remove that code first.
2. In QGIS, open **Plugins > Manage and Install Plugins > Install from ZIP**.
3. Choose the ZIP and click **Install Plugin**. Do not unpack it.
4. If a message says that old copies are still on, click **Turn them off**. Your circles, visits and choices from the separate plugins are kept.

The tools are now on the **Interference Toolkit** toolbar and under **Plugins > Interference Toolkit**. They share one side panel, with the buttons **Sites**, **Search**, **Wedges**, **Locate** and **Weeks** at the top.

## Set it up once

1. Open your project and **save it**. Circles are stored beside the project file, so the plugin can't add any before that.
2. Choose your territory, **T1** to **T5**, above the pages. This computer remembers it. **All** shows everything. The province list is empty until the first run.
3. Press **Ctrl+Alt+D** for the **Sites** page and open **Setup**. Choose the **Sites** layer and, if you have one, the **Sources** layer. A layer named `Appsheet` is found by itself.

## Your first run

1. Press **Ctrl+Alt+W**. Choose the **Weekly** file, the **Masterlist** and an **Output** folder, then press **Run**. The diagram shows each step.
2. When it is done, the red wedges are on the map. The map stays where it was: **More > Zoom to wedges** shows them all.
3. Open **Wedges** in the side panel. The worst sites are at the top. Click one to see its card.
4. Open **Locate**. The search for sources started by itself and shows its list here when it is finished.
5. Press **Ctrl+Alt+B** for the plan board, then **Fill the week**, look it over, and **Save plan**.
6. Save the project.

The files and the folder are remembered for the next run. Continue with [The week, step by step](weekly-routine.md).

To compare with earlier weeks right away, open **Weeks** and use **Add older weeks...** with the weekly files you still have.

## Update

Install the new ZIP the same way, over the old version. The small ZIP is enough when you had the one with roads before: the roads stay. Circles, visits, saved weeks and choices stay too. A message with **What is new** shows the changes.

## Remove

Uninstall it under **Plugins > Manage and Install Plugins > Installed**. Your projects and circles are not touched. The saved weeks also stay on the computer, see [Files and data](files.md#what-the-plugin-saves) for where.
