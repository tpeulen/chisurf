---
type: Development Note
title: Rules for text, tooltips, window size and residual plots
description: The rules every ChiSurf window keeps for translated text, tooltips, its first size, guided tours and the plot of weighted residuals, with the test of each rule.
tags: [development, plugins, contracts]
audience: developer
---

# Rules for text, tooltips, window size and residual plots

Every window of ChiSurf keeps the rules of this page. Each rule has a test
that fails when a window breaks it.

## Text that is translated

The texts a user reads in a form are the values of the keys in
`emtk.view_form.TEXT_KEYS` (labels, descriptions, titles, the labels of
choices). `build_tools/i18n/extract_strings.py` collects them from every
`view.json`, `manifest.json` and guide file, and the `tr()` calls from the
Python source, into the catalogues `chisurf/gui/i18n/chisurf_<locale>.ts`.
The window reads the `.ts` files as they are (`chisurf.emtk.i18n`).

```bash
pixi run i18n-extract                     # all locales
pixi run i18n-extract --locales de fr     # these locales
pixi run -e test python -m pytest test/test_i18n_extraction.py test/test_i18n.py -q
```

* A text drawn by hand-written code goes through `tr()` of
  `chisurf.core.support.i18n`.
* A text without a finished translation is shown in English.
* Keep the translations a person wrote when you run the extractor again.
* A shipped JSON or Python file that cannot be read is an error of the
  extractor, never a skipped file.

Texts in hand-written draw code that do not go through `tr()` are listed by:

```bash
pixi run -e test python build_tools/dev_utils/ui_contract_audit.py --contract translation --revision HEAD --output i18n-literals.json
```

Numbers and hidden `##` identifiers are not texts. The audit reads the source
of the named revision; it imports no window code.

## Tooltips

Every control a user can change or press has a tooltip. In a form the tooltip
is the `description` of the section, button, radio choice or table column. In
hand-written draw code it is the tooltip call for the same item.

```bash
pixi run -e test python -m pytest test/test_tooltips.py -q
pixi run -e test python build_tools/dev_utils/ui_contract_audit.py --revision HEAD --output tooltips.json
```

`test/tooltip_allowlist.txt` names the controls that are let through without a
tooltip. The test fails on a new control without a tooltip and on a line of
the list that is not needed. The list only gets shorter.

## The first size of a window

A form says the size of its window at the top of its `view.json`:

```json
{"window": {"width": 640, "height": 480}, "sections": []}
```

Both values are whole numbers of logical pixels from 120 to 8192 (px). No
other key is allowed in `window`. An app reads the size with
`chisurf.plugins.emtk_layout.window_size(spec, default)`.

The size a user gave the window is saved and put back by
`chisurf.emtk.state.attach_native_state`. It wins over the declared size.

```bash
pixi run -e test python -m pytest test/native_emtk/test_declared_window_size.py test/native_emtk/test_state.py -q
```

## Guided tours

Every step of a tour points at a control that exists. A step with a target
that is not found is shown in the middle of the window; it does not fail.
Walk a tour without a window to find such steps:

```bash
pixi run -e test python build_tools/dev_utils/check_plugin_guide.py <plugin id> guide-check --width 1100 --height 720
pixi run -e test python build_tools/dev_utils/check_plugin_guide.py --all
```

The checker writes for every step whether its target was found, whether its
text was cut, and whether a step that waits for the user got what it waits
for. It presses a `load_example` control when the tour has one. `--revision`
(default `HEAD`) checks the committed files; `--live` checks the files of the
working folder.

## Weighted residuals: above the data, one x-axis, symmetric

Every plot that shows a fit's weighted residuals draws them in a strip **above**
the data, about a fifth of its height, on **the same x-axis** (same limits, zoom
and pan linked, x tick labels only under the data), with a y-range that is
**always symmetric** about zero and a **thick zero line**. Concatenated data
(VV | VH) keep their residuals at their own x, NaN between fitted windows. The
user has to see at a glance where a deviation comes from; an auto-fitted strip
moves zero to wherever the residuals land and hides which way the model misses.

- immediate-mode tools: `chisurf.emtk.residual_plot.ResidualPlot` —
  `ResidualPlot(id).draw(draw_data, [Residuals(label, x, wres)], x_extent=…,
  key=…, x_label=…, y_label=…, log_y=…)`;
- fit windows (chiplot `LinePlot`): `symmetric_limit`, `ZERO_LINE_WIDTH` and
  `zero_line_colour` from the same module;
- the range alone, toolkit-free: `chisurf.core.plotting.residuals.symmetric_limit`.

Never a separate residual dock or tab. Guard:
`test/native_emtk/test_residual_plot.py`.

