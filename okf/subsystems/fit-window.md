---
type: Subsystem
title: Fit window (one emtk surface)
description: A fit window's content -- plot pages, their tabs and dock regions, the data table, the report and the Code face -- is one emtk surface docked in the shell's Workspace.
resource: chisurf/emtk/fit_window.py
tags: [gui, emtk, fitting, plots, code-editor, data-table]
timestamp: '2026-12-29T00:00:00Z'
---

# Fit window

## Where to pick this up

Open, in order:

1. Open: **A project does not keep the plot settings.** The pages have
   `get_settings_state` / `set_settings_state`, and LinePlot has `get_state` /
   `set_state` for the panel split and the zoom, but nothing in the shell calls
   them: `ui_state` of a saved project holds `current_fit_index` only
   (`chisurf/macros/core_fit.py`). A reopened project shows every page with its
   defaults.
2. Open: **emtk view_form: a `weight: 0` `info` leaf inside an `n_col` panel
   collapses to zero width** (seen on the ProteinMC network settings, worked
   around with `width: 70`). The fix belongs in emtk with a test.
3. Open: **FitInfo takes local files only**: a dropped web address is not read.

**Measure** -- `pytest test/gui/test_fit_window_pages_all_models.py --run-slow`
(on home) opens the real science of all catalogued models, visits every page
and fails on a page that declares nothing to draw, or settings that raise while
drawn. A page whose tab is never shown is never built; the sweep visits each
tab, which is why it is slow.

## What it is

`FitWindow` (`chisurf/emtk/fit_window.py`) is one fit's dock window in the
shell's Workspace. Its content is `FitWindowSurface`
(`chisurf/emtk/fit_pages/surface.py`), an `emtk.app.ImApp` that draws

* the **pages** as windows of an `emtk.docking.DockManager`: tabs in one
  region by default; a tab dragged onto a region edge splits it, dragged off
  floats it. A page is built when its tab is first shown;
* each page's **body**: every page that is in view (the front tab of every
  region) is filled and refreshed, not only the current one;
* a **right-click menu** on any plot: Export data as CSV…, Export image…,
  Auto-range, plus the plot's own entries (`_extra_menu_actions` of the panel);
* the **Code face** (`chisurf/emtk/fit_pages/code_face.py`) in place of the
  plots when toggled.

`FitWindow.refresh()` marks the built pages as stale when the server says the
fit changed; `poll()` reads the ones in view before the next frame.

Drawing a page with noisy curves is fast because emtk maps a series vectorised,
thins it per pixel column and draws it with one painter call.

## Page bodies

`chisurf.emtk.fit_pages.pages.emtk_page.page_body(page)` reads what a page declares:

| The page declares | On the surface |
|---|---|
| `emtk_draw(box)` | the page draws itself in immediate mode (MFD map, posterior pages, What-if, Data table) |
| `add_panel(...)` (`emtk_panels`) | a `PaneStack` of the declared `cp.Panel`s weighted by stretch; each canvas wrapped in `PanelItem` (box + owning panel for the right-click menu) |
| `emtk_body()` | the page's own control (LinePlot: a golden-ratio `PaneStack`; FitInfo: the report's `TextEditor`) |
| nothing | reported in `missing`; the surface says so in red and the sweep fails |

## Plot settings

The shell's **Plot settings** dock draws `page.draw_settings()` of the current
page -- by default `draw_form(settings_spec(), settings_model(), settings_form)`.
A page's settings spec lives beside its module
(`lineplot/lineplot_settings.view.json`, `fitinfo_settings.view.json`, ...);
what a spec cannot say is a `custom` section the page registers
(`register_settings_sections`): LinePlot's reference-transform parameters,
Distribution's option tree. Files dropped on the dock go to the page's
`on_paths_dropped` (FitInfo's External data). A value that changes under the
form (playback frame) calls `request_settings_redraw()`.

Text views and the table page take `set_refresh_target(callback)`; the surface
installs its `request_frame`, so a new curve shows without waiting for input.

## The pages

* **Fit** (`LinePlot`): a `PaneStack` in the golden ratio; a dragged
  split holds through resizes.
* **Data table**: Columns, Hide empty, Shade, ∥ (shade scope), Export CSV.
* **MFD map**: an image on the real axes with emtk selectors.
* **State scheme** (`StateSchemePlot`, FCS kinetics, ICS, MFD 2D):
  `chisurf/emtk/fit_pages/pages/state_scheme_emtk.py` -- a `SchemeBinding`
  (scheme from the model, rates, presets, load/save) and a `SchemeCanvas` with
  drag node / bend arc / pan / wheel zoom about the pointer; double-click a
  badge to type a rate (Enter writes it and recomputes the fit). The default
  layout follows the canvas size until the user arranges it.
* **Code face**: `TextEditor` tabs (model source and its `view.json`), toolbar
  (assistant, back/forward, File:, Jump to:, Save/Apply), find bar (Ctrl+F), go
  to definition (Ctrl/Cmd-click, F12). Save/Apply on a read-only install writes
  `<module>__override__<timestamp>.py`, the name `inject_user_models()` applies
  at the next start.

## Tests

`test/native_emtk/test_emtk_shell_fit_windows.py`,
`test/native_emtk/test_fit_window_panel_export.py`,
`test/native_emtk/test_fit_window_is_qt_free.py`,
`test/gui/test_plot_settings_emtk.py`, `test/gui/test_native_fit_pages.py`,
`test/gui/test_table_plot_emtk.py`, and the slow sweep above.

Related: [chiplot](/subsystems/chiplot.md), [GUI & AutoForm](/subsystems/gui-autoform.md),
[user models](../../docs/reference/user_models.md).
