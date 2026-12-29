---
type: Architecture
title: GUI Layout
description: Compact-layout conventions for ChiSurf panels, and the main window's dock arrangement, persistence and reset.
resource: chisurf/emtk/main_app.py
tags: [gui, layout, docks, emtk]
timestamp: '2026-08-05T00:00:00Z'
---

# GUI Layout Conventions

**General rule: save space — build compact layouts.** ChiSurf tools are dense,
multi-panel scientific UIs that must fit real fit windows and docks. Prefer a
tight, information-dense layout over generous whitespace, everywhere.

Practical guidelines (every window and every plugin):

* **No padding of your own.** Spacing and margins come from the theme (`emtk.theme`); a form adds none.
* **Group related controls into foldables** (`panel` sections of the `view.json`), and fold advanced or
  optional ones at first, so that a user can close what they do not use.
* **Don't duplicate inputs.** When a tool stands inside a workflow that already supplies its inputs, hide the
  controls for them (the burst-MLE panel hides its file list inside Burst Analysis). Keep the tool complete
  when it is opened alone.
* **Compact controls.** An icon button where a label is not needed; narrow label columns; the plot takes the
  room that is left (`expand`, `stretch`).
* **No fixed sizes.** Use splitters and `stretch`, so that the window follows the screen.

Rationale: these tools are used side-by-side in the fit-window dock area; every
row of wasted space pushes plots and results off-screen. Compactness is a
correctness concern for usability, not just aesthetics.

# The main window's docks

`chisurf/emtk/main_app.py` declares the docks (Read data, Datasets, Analysis, Plot settings, Tools, Start, Log,
Console) and where each one stands at first. What the user changes is kept in
`<settings>/emtk/emtk_shell.layout.json` (`chisurf/emtk/state.py`: `bind_layout`) and read at the next start,
**over** the declared places: a change of the declared layout is not seen by someone whose file is there.

*View ▸ Reset layout* puts every dock back where it started; *View ▸ Docks* shows and hides them. Each tool
keeps its own `<tool>.layout.json` the same way.

A test or a script that opens the window points `CHISURF_SETTINGS_DIR` at a folder of its own; a frame drawn
without a window (`--screenshot`, `make_headless_app`) keeps nothing.

The colour of a tab says which kind of task the dock belongs to (`chisurf/emtk/task_colors.py`), by its key and
not by its title.
