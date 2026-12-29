---
type: Subsystem
title: Plotting (emtk.implot)
description: How ChiSurf draws plots -- immediate mode with emtk.implot, fit-window pages through native.py -- and the rules every plot follows (residual strips, settings, colours, log axes).
resource: chisurf/emtk/fit_pages/pages/native.py
tags: [gui, plotting, implot, emtk]
timestamp: '2026-11-24T12:00:00+01:00'
---

# How a plot is drawn

Every plot is drawn in immediate mode with `emtk.implot`:

- **Fit-window pages** use `chisurf/emtk/fit_pages/pages/native.py`: `Trace` (arrays and a style:
  line, scatter, stairs, stems, shaded, h/v lines, fill, dash, opacity, markers), `plot(...)` (one
  implot plot: labels, log axes, limits applied once or every frame, x links, grid opacity and the
  plot font size from *Settings ▸ Plots*), `Panel` (what the fit window's right-click menu acts on:
  CSV and image export, auto-range, the page's own entries), `stack` / `grid` (stacked or 2-up
  panels with `im.splitter` dividers), `heatmap`, `text`, `quality_box` (emtk's `implot.drag_text`).
- **A data plot with its weighted residuals** uses `chisurf.emtk.residual_plot.ResidualPlot`; the
  fit window's `LinePlot` follows the same rule with three linked panels.
- **Guard:** `test/test_pyqtgraph_seam.py` fails on an importer of another plotting library.
- **If emtk cannot draw it, add it to emtk** with a test (`implot.drag_text`, emtk `9069079`).

Traps, each with its guard in [PRD-163](../prds/prd-163.md): implot drops limits set after
`get_plot_pos`; `DragRect` tints the plot at 25 % of its colour's alpha; `FLAGS_EQUAL` crops y; a linked axis
does not fit itself at first; an axis follows its data again after a one-off `COND_ALWAYS` (use `COND_ONCE`,
applied again only when the value changes).

## Residual strips: above the data, one x-axis, symmetric, a thick zero — 2026-11-05

Owner rule: *"wres go on top of data, and scale the same way; make wres always sym and plot
thick 0 line, must be easy to see for user where the deviation comes from."* Every fit plot
that shows weighted residuals draws them in a strip **above** the data (~22 % of the height),
on **the same x-axis** (same limits, linked zoom/pan, x tick labels only under the data), with
a y-range **always** `-r .. r` (never auto-fitted to one side) and a **thick zero line**.
Concatenated VV | VH residuals stay at their data's x, NaN between the fitted windows.

- **Immediate mode** (`emtk.implot` tools): `chisurf.emtk.residual_plot.ResidualPlot` —
  `ResidualPlot(plot_id, fraction=0.22).draw(draw_data, [Residuals(label, x, y, colour)],
  x_extent=(lo, hi), key=…, size=(-1, -1), x_label, y_label, wres_label="w.res.", title,
  log_x, log_y, y_limits, legend, data_flags, percentile=100, minimum=0, wres_tooltip,
  fit_y=True)`. `draw_data` is called inside the data plot (lines, drag tools, hover); a new
  `key` re-fits x to `x_extent` and y to the data. The two plots are linked through
  `ResidualPlot.x_range` (a `[lo, hi]` list, `setup_axis_links`), aligned with
  `begin_aligned_plots`. The strip's name (`wres_label`) is written in its top-left corner,
not as a vertical axis label: in a short strip (LLTF at 1200x800) the aligned layout put the
vertical label over the strip's own tick labels (`-8`), which the layout test caught. Used by IRF Estimation (both views), LLTF, MaxEnt, FCS filter
  calculator, Region MLE.
- **The fit window's line plot** (`LinePlot`, three linked panels): `_symmetric_strips()` sets both strips
  (w.res. and a.corr.) to `symmetric_limit` of their visible traces every update; the zero line has
  `ZERO_LINE_WIDTH` and `zero_line_colour()` of `residual_plot`.
- **The range alone**: `chisurf.core.plotting.residuals.symmetric_limit(values, percentile=100,
  pad=1.08, minimum=0)` (toolkit-free). `core.fluorescence.mle.display.residual_ylim` (the
  MLE family's robust 99th percentile, at least ±5) delegates to it.

Guards: `test/native_emtk/test_residual_plot.py` (above, same x, linked zoom, refit on new data,
symmetric `COND_ALWAYS`, tick labels, thick zero, VV|VH), `test/gui/test_lineplot.py`
(`_symmetric_strips`), emtk `tests/test_emtk_plot.py` (hline width).

## The plot settings reach every plot

A plot reads the settings `gui.plot` through `chisurf/core/plotting/appearance.py` at the moment it draws,
never through a copy taken at import: *Settings ▸ Plots* replaces the dictionary, and a copy would keep the
old colours until the next start. An open plot hears of a change through `appearance.subscribe`. The preview
of the settings page reads the same functions. Guards: `test/gui/test_plot_appearance_live.py`,
`test/core/test_plot_appearance.py`.

## Colours that can be seen in every theme

A curve in the neutral colour takes `chisurf.emtk.plot_ink.ink()`, and `readable()` moves a colour that would be
lost on the ground of the plot. A fixed white or black in drawing code disappears in one of the themes;
`test/test_plot_colours.py` finds the calls.

## A log axis is framed on the data

A decay trails through values of 1e-300, and a log axis fitted to every positive value spans hundreds of
decades. `LinePlot._log_frame` takes the shown data and model curves and goes at most six decades below the
peak (`LOG_FRAME_DECADES_FLOOR`).

## Pictures a program writes

A picture for a report, a diagnostic or an agent tool is drawn by `emtk.figure` (`Figure`, `Axes`), without a
window: [Retiring matplotlib](matplotlib-retirement.md).

# Related

* [GUI & AutoForm](/subsystems/gui-autoform.md): the sections of a form that hold a plot.
* [The fit window](/subsystems/fit-window.md), [Light and dark theme](/subsystems/theme.md),
  [Regions of interest](/subsystems/roi.md).
