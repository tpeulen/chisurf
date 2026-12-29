---
type: Subsystem
title: Tool windows, layout and first steps
description: The order every tool window follows (header, input, settings, run, status, result, export), the helpers that draw it, how a tool behaves as a step of a workflow, how a control that cannot act says why, and the rules the sweep checks.
resource: chisurf/plugins/emtk_layout.py
tags: [gui, emtk, autoform, conventions, usability]
timestamp: '2026-12-29T00:00:00Z'
---

# Where to pick this up

1. Measure: `python -m test.e2e.compute_sweep <tool id>` lists under `usability` what a rule
   (`test/e2e/usability_rules.py`) finds in each state of the window. The rules are a worklist for a
   person; a rule becomes strict (it then fails the sweep, `STRICT`) when no tool breaks it.
2. Open: `im.input_int` / `im.input_float` draw their step buttons on the left, the number fields of
   a spec on the right edge. That is emtk's to settle; do not work around it in a tool.
3. Open: *Load example* of the main window always loads the FCS example, also when TCSPC is chosen.

# The order of a window

A tool opens on one question: what do I do first? Every window therefore has the same order, from top
to bottom of its left or only column.

| Place | What | Drawn by |
|---|---|---|
| 1 | Help, Guide, Load example | `tool_header(app, example=…, example_tip=…, enabled=…)` |
| 2 | Input: what the tool works on, from the workspace | the shared Input section |
| 3 | Settings, the often used first; rare ones in a closed panel | the spec |
| 4 | The run row: one primary button, Cancel beside it | the spec or `button_row` |
| 5 | Status: what happened, what to do next | the app, below the run row |
| 6 | Results in the docks on the right | docks |
| 7 | Export and save, below or beside the result they write | the spec |

The controls are on the left, plots and tables on the right. Intensity Trace had it the other way
round, and its Cancel button lay below the edge of a 1100 x 720 window.

Exceptions: the about box, the molecular viewer, the acquisition window and ndX have a menu bar
instead.

# The helpers (`chisurf/plugins/emtk_layout.py`)

- `tool_header` draws row 1. It finds the help and the tour of the app (`show_help` or
  `help_window` / `help`; `start_guide` or `tour`), remembers the rectangles `help`, `guide` and
  `load_example` (targets of the tour), and tells the tour that a button was used. Do not put these
  three into a spec or a button row.
- `captioned(im.combo, "Input format", …, group="name")` puts the caption of a hand-drawn field on the
  left and aligns the fields of a group, as a spec does. Plain `im.combo("Input format", …)` writes
  the caption on the right.
- `path_line(path, tr("Burst run: {name}"), tr("Burst run: none picked"))` writes a file's name; the
  whole path is the tooltip. Inside a sentence use `short_address(path)`
  (`chisurf/core/support/messages.py`): the name, for a container member with its container
  (`m000.pto/runBursts#1`).
- `plot_hint(text)` inside `begin_plot` writes the sentence an empty plot shows into its middle.
  A dummy entry in the legend was used before and read as the name of a curve.
- `explain_greyed(spec, model)` gives every button of a spec the tooltip of `model.disabled_reason(name)`
  while it is greyed.
- `begin_with_margin(title, box=None, flags=0)` opens a window that is not a dock (the rail, the strip with
  the name of a step, a status bar) with emtk's inner margin. A window has none by default and its text
  then touches the frame. Close it with `im.end()`.
- `typed_number_field(…, width=-1)` (`chisurf/emtk/typed_field.py`): a negative width ends at the right edge,
  so a field never cuts the number it shows.
- `forget_workspace_input(app)` clears "Using m000.ptu" of the Input section; `tool_header` calls it
  before the example loads, so that the line never names a file the tool no longer shows.
- `plain_message(error)` (`chisurf/core/support/messages.py`) turns an exception into its sentence.
  Class names are shown only for a mistake in the program.

# A tool as a step of a workflow

The workflows (Burst Analysis, FCS, Image Tools, ALEX) are drawn by `chisurf/emtk/tool_hub.py` or an app
of the same pattern. The hub calls `mark_step(child)`, which sets `child.workflow_step`:

- `tool_header` then draws nothing. The workflow has one Help, Guide and Load example; the help and the
  tour of the step are *Step help* and *Step guide* beside the step's name. The hub draws them with
  `draw_step_help(child, item_rects)`; `example=True` adds the step's Load example where the collection has
  none of its own (Image Tools, Docking & Screening, Settings). Cards of a tour that point at a button the
  step does not draw are left out.
- The Settings window and Boarding do the same for the pages they show.
- A tool hides what the workflow does for it (its own *Next*, a detector setup page).
- `leave_step(forward)` lets a step hand over what is not yet applied before the next one opens.
- There is one *Next*, at the bottom right, and *Run remaining* for the steps not yet computed.
- A text names a step as the workflow names it ("Run 3. Burst Search first"), never by a fixed number: the
  simple and the full view of ALEX count differently. A result of a later step does not take away what an
  earlier one has shown: the E-S map stays when lifetimes cannot be computed.

A wizard uses `Stepper` (`chisurf/plugins/emtk_wizard.py`). A step gets its tick when its condition
(`complete_when`) holds; a step without one when it was opened. A list full of ticks at the start told the
user that all was done.

# A control that cannot act

A button that would do nothing is greyed, and its tooltip says what it waits for ("Pick an image in the
Input section first."). A message after a useless press is worse: the reader learns of it only by trying.

- A spec: `disabled_reason(name)` of the model returns the sentence or `""`, `enabled(name)` is
  `not busy and not disabled_reason(name)`, and `explain_greyed` puts the sentence into the tooltip.
  The reason of the tool's first action is also the status line of the empty window.
- *add* for a component a model cannot have: `add_refusal(group)` of the model view returns the
  sentence ("This model has at most 2 rotations.").
- Cancel and Stop are greyed while nothing runs.
- A refusal that only reaches the log is a defect. The status strip of the main window keeps warnings
  for ten seconds. Routine lines of libraries and whole paths stay in the Log dock.

# A job that takes long

The shell lays a card over a tool that is busy for half a second (`chisurf/emtk/busy_overlay.py`): what
it does, the progress, and *Stop*. Both know that a tool works from its `running` or `busy` (its own, or
that of its `job`, `model`, …); a window that draws itself without `ImApp` (ebFRET) also needs
`animating()`, else it stands still until the mouse moves. A tool whose curves are watched while it works
sets `busy_overlay = False`. The tool offers the Stop by `stop()`, `cancel()`, a `cancel_event` of its
model, or by naming the methods of its `SnapshotJob` that may be ended:
`SnapshotJob(model, stoppable=("compute_job", "load_job"))`. Such a job is dropped: the window is free at
once and shows what it showed before, the thread ends at its next progress message (`notify`). Do not name a
method that writes one big file or changes a store. The compute sweep reports a job of more than five
seconds without a Stop (`no stop`).

A model needs observers only when its job reports while it runs: `SnapshotJob` puts its listener into
`_observers` of the copy, and each `model.notify(...)` moves the model's `status_text` to the busy line
(the updater's messages). A model without `notify` is merged back and told nothing.

# Room

Corner radii, gaps, paddings and the weight of the text belong to emtk's themes (`emtk.style.METRICS`,
`im.get_style()`); a number of pixels in a tool is wrong in the next theme.

- A form lays its fields out itself: numbers and short choices stand side by side in even columns, all panels share
  one caption column. A spec gives a number or a choice no `width`; `chisurf/plugins/emtk_layout.py` has the helpers a tool
  draws beside its form with (`captioned`, `field_beside`, `number_width`).
- The height of a bar is `im.get_frame_height()` and the window's padding, never a constant.
- A table is as high as its rows (`"fit_rows": true`, `height` is its largest height). Two lists in one dock
  share the height by their rows (`DatasetsModel.share_by_rows`), until the user drags the grip.
- `"selection_note": false` in a table whose tooltip says the same: the note keeps two empty lines.
- A single button stands in the row of the field it belongs to (`"type": "row"`, `"n_col": 2`), not in a row of
  its own. The Input section draws *Use selected* and *Load example* in one row with the hint.
- A field with one choice is hidden (*Show* with one kind of data, *Result* with one result).
- A message is written once: the main window's status bar has it, a dock repeats failures only.
- Buttons take the width of their captions. Nothing is measured with a fixed number of letters or pixels:
  another language and the bold interface font are wider.

`test/e2e/clipped.py` finds the texts a person cannot read to their end at 1100 x 720 and 1500 x 900; the click test
runs it in every tool (phase `clipped`). The cells of a table, typed text, dock titles and parts that
scroll sideways are left out. `test/native_emtk/test_emtk_shell_space.py` holds the rules of the main window.

# Texts

- Units in the label, in round brackets: `Bin width (ms)`; also on the axes of images and in the heads of
  tables. `test/test_view_spec_labels.py` checks the specs. The parameters of a fit (`D[µm²/s]`) and the
  columns of exported files keep theirs.
- Captions written out; an abbreviation only where the field uses it (FRET, IRF, HMM).
- A saved setting is an extra, not the input: a section that takes only setups shows one line while the
  workspace has none (`input_section`), not an empty table.
- A menu's names and the names in legends, status and results are the same. The internal key
  (`fixed_1/7`) is never shown.
- A line whose length changes with a result must not stand above fields: when it wraps, everything
  below moves while it is being clicked. Give it a fixed number of lines.

# Plots

- No place for the legend: emtk then takes the corner with the least data. A named corner only where the
  program draws a box of its own (the fit statistics of the fit plot and the distribution plot); say
  why beside it.
- An empty plot says what it waits for.
- Colours that both themes show. The neutral curve (the measured data beside coloured fits) takes
  `ink()` of `chisurf/emtk/plot_ink.py`, any other fixed colour goes through `readable()`, a text through
  `readable_text()`. `test/test_plot_colours.py` finds a fixed colour that is lost in one of the themes.
  The measured decay of the FCS filter calculator was white on white in the light theme.

See also: [UI vocabulary](ui-vocabulary.md), [AutoForm](gui-autoform.md),
[Help buttons and guided tours](gui-help-and-guides.md), [UI coverage](../workflows/ui-coverage.md).
