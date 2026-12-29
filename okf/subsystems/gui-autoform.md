---
type: Subsystem
title: GUI & AutoForm
description: The emtk window and the data-driven AutoForm view specs (`*.view.json`) that declare its forms, with the rules every form follows.
resource: chisurf/emtk/
tags: [gui, emtk, autoform, viewspec]
timestamp: '2026-12-29T00:00:00Z'
---

# GUI

`chisurf/emtk/` is the program's window: one emtk surface with the ribbon, the
docks and the workspace (`chisurf/emtk/main_app.py`), started with
`python -m chisurf`. `chisurf/gui/` holds the icons and the translation
catalogues only. Plots are drawn with [chiplot](/subsystems/chiplot.md).

## Fit window

A fit window's content is one emtk surface (plots, tabs and dock regions, data
table, report, Code face); see [Fit window](/subsystems/fit-window.md).

# AutoForm

A form is declared in a JSON view spec (`*.view.json`): sections bound to
attributes and methods of a plain model object. `chisurf/core/dataspec/` holds
the section types and the [scheme](../../docs/development/ui_data_scheme.md);
emtk draws the form (`emtk.view_form.draw_form`, `emtk.widgets.view_spec`), and
`chisurf/emtk/model_editor.py` draws the editors of the fitting models. Keep
configuration, validation, computation and actions in the model object; hand-write
drawing code only for what a spec cannot say (plots, images, canvases), as a
`custom` section the app registers.

### Declarable graph and store sections

Two general sections make a *graph* and a *store* declarable, and both were
added for the [PTO inspector](/plugins/core-tools.md) while belonging to nobody
in particular:

- **`node_graph`** — a read-only node-editor graph bound to a model method
  returning the [node-editor](/subsystems/graph.md) JSON. Anything whose
  structure is a directed graph (a provenance chain, a pipeline, an evaluation
  network) could until now only be drawn as a list or a tree, and both lie the
  same way: a node reached by two paths is either duplicated or one of its edges
  is dropped. `selected_call` / `activated_call` bind selection and double-click
  back to the model. **Trap:** the section compares `(nodes, edges)` and ignores
  `meta`, because a model reporting its selection through `meta.focus` hands back
  a different dict on every click, and reloading on that resets the zoom. A node
  whose config says `"shape": "circle"` is drawn as a coloured circle with its
  name beneath it (see [the node editor](/subsystems/graph.md)), which is the
  right shape for a graph whose nodes *name* things rather than hold editors.
- **`store_table`** — a table bound straight to a `tttrlib.DataStore`. The built-in
  `table` section takes a list of row mappings, which is right for a few dozen
  records and wrong for data. A store column states its own unit, and the header
  shows it (see [tables](/subsystems/gui-tables.md)).

`table` has **`selected_call`** (the row dict
on every selection change, `{}` when cleared) — a master list driving a detail
panel is the commonest table idiom there is, and `selected_attr` covered it only
for a model willing to expose a reacting property setter.

**`data_table` and `table` take the same options** (`emtk/widgets/data_table.py`):
a column's **`"display": "bar"`** with a **`"range"`** draws the value as a bar under
its text (diverging from zero, coloured by sign, when the range spans zero),
**`format`**, **`columns_source`** (columns known only at run time), **`sort`**
`{key, descending}`, **`tooltip_key`** and **`row_key`**. A record list that grows in
place is read again and keeps sort and selection; `selected_call` is not fired again
for the row already selected.

**An `expand` table measures what follows it; there is no `reserve`.** In emtk the
table takes the height left in its region less the rows drawn after it (fields, a
button row, a host-drawn status line, rows after an enclosing tab bar). Those rows
are measured when the region ends (window `end`, `end_child`, `end_frame`) and the
table fits from the next frame on (`emtk.layout.Fill`); two expanding tables in one
region share the room. The hand-set `"reserve": <px>` this replaced (33 specs) went
wrong whenever a translation, a label stacking under its field or HiDPI changed the
rows' height. Do not reintroduce a pixel number for it; the key is no longer valid.
`"stretch": <weight>` (with `"min_height"`) shares the room among several such items by
weight — the shell's Datasets dock gives its datasets and fits tables 1:1 and the status
line one text line; hand-drawn emtk code calls `im.stretch_height(id, weight, minimum)`
(the Read data dock's reader form, which used to leave a guessed 40 px).

#### Where to pick this up — vertical space (2026-10-12)

1. **Fixed-height tables still in specs.** Re-derive the list: walk every `*emtk*.view.json` and
   `chisurf/emtk/views/*.json` for `table`/`data_table` sections with neither `expand`, `stretch` nor
   `fit_rows` (26 on 2026-10-12, mostly in long scrolling settings forms: LUT tools, FCS filter calculator,
   FCS saturation, FRET lines, VV/VH batch files, ALEX regions). Two traps decide each one: in a form that
   already overflows its dock a stretching table drops to `min_height` (so set `min_height` to its old
   `height`, as the HMM / G-factor / Spectra / Burst-wise FCS docks do); and a table drawn *before* a host
   plot that sizes itself from `get_content_region_avail()` steals the plot's room — give the plot
   `im.stretch_height(...)` with a larger weight instead of stretching the table alone.
2. **Hand reserves in host code**: `avail_h - 4.0`, `avail[1] - 10.0`, `bar = 34.0` (pch, audifier,
   tttr_image_browser, burst_background, mfd_prepare, tr_anisotropy's wizard body; grep
   `avail_h - [0-9]` / `avail\[1\] - [0-9]`). Each is the same defect as the old `reserve`; port to
   `im.stretch_height`. Not done here: their files carry other agents' uncommitted edits.
3. **Datasets dock at 800x600** gives its tables ~50 % of a 217 px dock, not 70 %: the left column's
   default split is 0.5 (`main_app.py`, `Split("v", 0.5, …)`) and the Model label stacks above its combo
   at 200 px. Changing the split trades Analysis room — a product decision, not taken.

Section types beside the plain fields (the full list is in
[the scheme](../../docs/development/ui_data_scheme.md)):

- **`parameter_group_table`** — a table of a `FittingParameterGroup`, one row per
  parameter: name, value, fixed, bounds, error. A right click links and unlinks,
  a click on the name opens the parameter's details.
- **`dynamic_group`** — a list of components with add and remove buttons, driven by
  the model's own append/pop methods; `row_width` parameters form one component.
  `style: "table"` puts a component in one row, `style: "list"` one parameter in
  each row. `slot_labels` names the columns, `columns` says which are shown.
- **`rate_matrix`** — an N×N grid of the rates between N states, the diagonal fixed
  at 0; `"popup": true` puts it behind a button. The grid shows and never writes
  back by itself: a rate outside `minimum`/`maximum` is shown clamped and in red
  while the model keeps the real value.
- **`state_table`** — one row per state, one column per property.
- **`scalar_table`** — name and value of plain attributes (`{rows: [{attr, label,
  kind}], call}`).
- **`image`**, **`waterfall`**, **`image_browser`**, **`path_list`** — custom
  sections the app registers.

# Conditions and options

`hidden_when: {target?, attr, equals|not_equals}` leaves a section out, header
included; `collapsed_when` (same shape, on a panel) starts it folded. Both are
read in every frame, so a mode selector shows the panel of the active mode at once
(`chisurf/core/models/fcs/general.view.json`).

The options of a `choice` are inline (`options`/`labels`) or come from
`options_source`, a method or attribute of the model that returns values or
`(value, label)` pairs.

**Help behind `?`.** Keep forms uncluttered: short labels, detail in tooltips,
longer explanations behind the `?` of the window; see
[Help buttons and guided tours](/subsystems/gui-help-and-guides.md).

## Safe expression engine

`chisurf/core/support/expressions.py` is a **safe expression engine**:
an AST-whitelist parser/validator/evaluator for *user-entered* formulas (derived
columns, analytical parameter relations, model equations). It replaces the
codebase's ad-hoc alternatives — `eval` under `from numpy import *`, a
`re.Scanner` tokeniser — none of which sandboxes input or gives structured
feedback. Everything is governed by an `ExpressionPolicy`: which node kinds are
allowed (arithmetic, optional comparisons/bit-ops), the whitelisted function set
(`DEFAULT_POLICY` ships a rich NumPy library — `sin/cos/exp/log/sqrt/where/clip/
minimum/maximum/…`), the named constants (`pi/e/inf/nan`), and how names
resolve: **quoted** references (`'G|G Count Rate'`, so names may contain
spaces) vs **bare** identifiers (`tau`), optionally case-insensitive and matched
on the part left of a `|` (the `"Name | unit"` column convention). A caller
symbol always **shadows** a constant of the same name — a column called `e` is
that column, and the constant only fills in when no such symbol exists — so the
engine can never silently swap a user's data for a number. (The rewriter cannot
decide this: it runs at compile time and its result is cached per
`(text, policy)`, with no symbol table in sight. A constant name is therefore
rewritten to a `_c{j}` slot next to the `_r{i}` reference slots and resolved at
evaluation time. `refs` stays free of constants, so a constant is neither an
unresolved name nor a discovered fitting parameter.) Public surface:
`validate_expression(expr, known_names, policy) -> ValidationResult(ok, message,
refs)` for GUI ✓/✗, plus `compile_expression`/`evaluate_expression`. Two presets:
`DEFAULT_POLICY` (rich, Python-like, bare names) and `NDX_POLICY` (ndX
burst-column convention — quoted names, arithmetic + `abs`, case-insensitive,
left-of-`|`).

A `value` section of `kind: "expression"` is the one-line formula field: it colours
the text by whether it parses and shows it typeset. `PARSE_MODEL_POLICY` treats
every name that is not the independent variable, a function or a constant as a
fitting parameter (`discover_parameters`); `tau` is deliberately no constant. Do not
check a formula a second time at a call site.

## Prefer the table rendering of a parameter group (repo-wide)

**`parameter_group_table` is the default; `parameter_group` is the exception.**
This was already universal practice before it was written down: every
`*.view.json` in the tree uses the table form, and *none* uses the verbose one.
Only the FCS-scoped statement existed, so the rule read as a local preference
rather than the convention it is.

A parameter group is a homogeneous list of parameters each carrying the same
columns — value, fixed, bounds, error. That is a table. The stacked form spends a
labelled row plus six controls per parameter, so an eleven-parameter convolve
group fills the panel on its own and pushes the rest of the editor below the
fold.

Reach for the verbose `parameter_group` only when:

- a parameter needs a control a table cell cannot host — a prior editor, a
  bespoke widget; or
- the group is short enough (one or two parameters) that a table's header row
  costs more vertical space than it saves.

Both are `target`/`exclude_source`/`collapsible`-compatible, so the choice is one
word in the JSON.

`Model.view_spec()`'s auto-derive fallback emits `ParameterGroupTableSection` for
the same reason: a model with no authored spec should get the rendering every
authored spec chose, not the one none of them did.

## A fixed parameter set is still a table

`parameter_group_table` originally rendered exactly `target.parameters_all`, one
per row. Two knobs cover the cases that were otherwise written as columns of
standalone parameter rows:

- **`parameters_source`** — a method returning the parameters to show, in order. A
  model that carries its own parameters (a chain model's contour and persistence
  lengths, a maximum-entropy model's grid settings) has no group to target, and
  `parameters_all` on the *model* is every nuisance group as well.
- **`row_width`** (+ `slot_labels`, `row_labels` / `row_labels_source`) — packs
  parameters side by side, reusing the paired widget the component tables use over
  a *fixed* list. For a group that is really a **matrix** — PDDEM's quantities ×
  fluorophore A/B — a flat one-per-row list hides the pairing that is the entire
  structure of the group.

  Rows must be **named** when they are quantities rather than interchangeable
  components: the first column otherwise numbers them, and `1..5` beside `A`/`B`
  says nothing about which row is the transfer rate. `row_labels` are drawn in a
  table **cell**, so unlike the slot/column headers they are *not* rich text — use
  the literal character (`α`), not an HTML entity.

Both also mean a section can omit `target`: **no target means the model itself**,
consistently across bound controls (`_BoundControlMixin._group`) and group
resolution (`AutoForm._resolve_group`). Before, one honoured it and the other did
not, so whether a section could address the model depended on its type.

## Columns are dropped by priority as the table narrows

A parameter table fits anything from a wide fit window to a docked side panel.
Instead of squeezing every column it drops whole columns in the order of emtk's
**`collapse_order`** column key (1 goes first, 0 never): bounds and prior, then the
error, then *fixed*. **Name and value are never dropped.** What is dropped stays in
the tooltip of the row and in the parameter's details. The orders are declared in
`chisurf/emtk/model_editor.py` (`PARAMETER_COLUMNS`, `_SLOT_COLLAPSE`),
`chisurf/emtk/model_sections.py` (`GLOBAL_COLUMNS`) and
`chisurf/emtk/fit_pages/pages/table_plot_emtk.py`. The `columns` whitelist of a
section is the most a table may show; the width can hide more, never less.

## Every fitting model's editor is generated — there is no model-widget layer

A fitting model is a class under `chisurf/core/models/` with a co-located
`<model>.view.json`; `chisurf/emtk/model_editor.py` and
`chisurf/emtk/model_sections.py` draw that spec.

Three things follow from this and are easy to undo by accident:

- **A model never names a plot class.** `view_spec().plots` lists registry
  *keys*; `chisurf/emtk/fit_pages/plots.py` (`PLOT_CLASSES`, `resolve_plot_specs`)
  maps them to classes. A model that declares no plots gets **no** plot tabs.
- **A model never opens a dialog.** Anything a model must *do* is a zero-arg
  method a `button_row` calls, or an attribute a `choice`/`toggle`/`value` writes.
  Work that takes time is a plain `threading.Thread` on the model plus a
  `background_run` section, which owns the buttons, the bar and the repaint timer.
- **A computed output is a parameter write.** Publishing one through
  `get_fitting_client()` inside a bare `except` — the pattern that made four
  models hard to extract — does nothing whenever that client is absent and says
  nothing about it.

The migration record, including what each model needed and what its port found,
is [PRD-38](/prds/prd-38.md).

## No `.ui` forms

There are no `.ui` files and no loader for them: every form is an
AutoForm `*.view.json` drawn by emtk, so text goes through the
[i18n seam](/subsystems/i18n.md) on every build and one UI path carries the
glossary, tooltip and theming conventions. [INC-13](/specs/assessment.md#inc-13)
(43 runtime forms at its peak) is closed. `test/test_no_ui_files.py` fails on any
`*.ui` file in the tree, any `loadUi`-style loader name or `uic` import, any
`".ui"` suffix literal in Python, and any `*.ui` packaging glob; it has no
allow-list.

## UI convention: space-efficient labels + tooltips (general rule)

Screen space is a first-class constraint everywhere in ChiSurf — panels dock
side by side and controls must stay narrow. Therefore, for **all** UI:

- **Labels are terse** — one or two short words, abbreviations welcome (`Ch A`,
  `µt A`, `Bins`, `Fine`, `Width`, `Skew`, `AP`, `IRF`). Never put a full phrase
  or a unit-laden sentence in a label.
- **The full meaning goes in the tooltip** — the complete description, units,
  and examples. In AutoForm this is the section `description`. A field section
  (`value`/`choice`/`toggle`) without one shows the text of the shared parameter
  registry (`chisurf.core.settings.describe_parameter`), so a field bound to a
  registered parameter has its help already (see [Parameters](parameters.md)).
- **Prefer vertical stacking over wide side-by-side rows** when horizontal space
  is tight (`n_col: 1`). Default to the layout that keeps a panel usable at its
  *narrowest* docked width.

This is a standing rule: when adding or editing any control, choose the
space-efficient form by default and move detail into the tooltip.

## UI convention: a filter stays above its list

A filter or search field drawn as the first row *inside* a list's scrolling region scrolls away
with the first rows (the shell's *Filter tools* field did, 2026-10-20). The field is laid out in
the parent and the list scrolls in the height left: `im.begin_filtered_list(id, text, hint)` /
`im.end_filtered_list()` (emtk >= 0.1.25), with `height=` or `stretch=True` (measured room for a
button row after the list) and `tooltip=`. Escape clears, Down moves into the list, Up/Down walk it
(the focused entry scrolled into view), Enter activates. Where something sits between the field and
the list (a Refresh button, a status line) use `im.filter_field` and keep the list a child of its
own. A data table needs nothing: `DataTable` keeps its filter and header above its rows and pins them
to the top of a scrolled parent (a `fit_rows` table in a long form), so a view spec's `"filter":
true` is sticky declaratively; `ViewSpecPanel`'s group/filter toolbar is fixed the same way. Do not
hand-roll the field + `begin_child` pair.

On the pattern: the shell Tools panel, tool hubs (`ToolHubApp`), Settings (destinations and *Find a
setting*), the help browser's search, the MMFDB admin rail, Image Tools; `filter_field` in the
dataset picker, the wiki pages list, the code editor's file filter and Data Selection.

## UI convention: write labels plain, let them be typeset

A quantity has two names — the one code and translators use (`tau_D(0)`,
`R_DA`, `Phi_A`, `kappa^2`) and the one a physicist reads (τ with a real
subscript). Writing the second by hand as HTML in a view spec buys the
typography and loses everything else: the string stops being greppable, the
translator is handed markup, and the generated documentation cell renders
literal angle brackets.

So **spell view-spec labels plain** and let `chisurf/core/support/labels.py`
derive the typeset form. The convention is the one already used in the models:
`_` opens a subscript, `^` a superscript, braces group an explicit run
(`tau_{D,app}`), and a spelled-out Greek name becomes the letter — only when it
is the whole word, so `alphabet` survives.

Three renderings, one source:

- `to_rich` — HTML, for documentation and reports. Labels that already carry
  markup are passed through untouched.
- `to_unicode` — Greek plus Unicode sub/superscripts, for the places markup
  cannot go: table cells, plot axes, CSV headers, log lines. Only digits and
  signs have subscript glyphs, so `R_DA` deliberately keeps its underscore rather
  than being mangled into `RDA`, which names a different thing.
- `to_plain` — markup stripped, for tooltips, documentation tables and search.

A `FittingParameter` follows the same split: `name` is what links, state files
and the ndxplorer mapping key on and must not move; `label_text` is what the
parameter table shows.

From emtk 0.1.62 on, emtk itself draws `R_{DA}` with a subscript in labels, text, tables and plots; in
tooltips and menus the braces stay visible. A bare `R_DA` stays as written, since `file_name` must. The
axis labels of plots go to emtk unchanged, so they are spelled with braces: `G_{c}(t_{c})`.

# Glyph registry

`chisurf/core/glyphs.py` is the single source of truth for the small pictographic
"emoticon" icons used in widget labels, actions, menus and `icon` metadata. It
exposes named canonical constants grouped by concept (`Glyphs.SAVE`,
`Glyphs.DELETE`, `Glyphs.REFRESH`, `Glyphs.SEARCH`, …) plus a `normalize(text)`
helper that rewrites the *unambiguous* historical variants to canonical form —
synonyms (`🔎`→`🔍`, `✎`→`✏️`, `✖`→`✕`) and missing emoji **variation selectors**
(`⚙`→`⚙️`, `🗑`→`🗑️`, …) so text-default symbols always render as colour emoji.
`normalize` is idempotent and leaves directional arrows, tree markers and plugin
brand icons untouched (`test/test_glyphs.py`).

Genuinely distinct semantics stay distinct: `❌` = error status vs `✕` =
interactive close/cancel; `🗑️` = destructive delete vs `➖` = remove-a-row;
`🔄` = refresh vs `🔁` = loop/brand-icon vs `♻️` = reset-to-defaults. These
collisions are resolved per-site, not by `normalize`. New/edited GUI code should
reference `Glyphs.*` rather than hardcoding a glyph; JSON view/manifest files use
the same canonical literals by convention. Production GUI Python has been swept
to follow this: inline emoji literals are `Glyphs.*` references (whole-string
literals as attribute refs, `icon = "ℹ️"` → `icon = Glyphs.INFO`; mixed strings as
f-strings, `"💾 Save"` → `f"{Glyphs.SAVE} Save"`), so each concept has one authored
source. Left as literals on purpose: **directional arrows** `→`/`←` (prose- and
identifier-dominant), docstrings and multi-line help text, tests (literal
regression anchors). Plugin **brand** icons are a parallel axis: every plugin now
declares a single **emoji** brand icon (in its `manifest.json` `icon` field, or a
module `icon` attribute for manifest-less legacy plugins) — the former mix of
raster `icon.png`, dangling image references, and blank/name-fallback icons was
eliminated so a family reads coherently in the menu/ribbon (icons are distinct
within a family; cross-family repeats are fine since they live in separate menus).
Superseded and dead `icon.png` assets were removed; the resolver order is manifest
icon → on-disk image → module attribute → name fallback, so a leftover png would
otherwise shadow a module emoji. `chisurf/emtk/plugin_icons.py` reads the icon of a plugin.

# Citations

[1] [ChiSurf architecture doc](/references/architecture-doc.md)

## Window size

A view spec declares the first size of its window with `window_size`
(`width`, `height`, each 120–8192 px); a size the user chose replaces it.

## Shell key routing: a release goes where its press went — 2026-10-20

A tool docked in the emtk shell (`chisurf/emtk/main_app.py`) or a hub
(`chisurf/emtk/tool_hub.py`) gets each key's **release** from the child that
took its **press** (`_key_owners` / `_child_keys`), even when the focus moved on
meanwhile; `focus_lost` releases every key a child still holds. Before this the
shell forwarded presses only, so a game opened from Tools > Games never saw a key
go up: Tetris auto-repeated the move and Pong's paddle kept going ("too many
presses land and do not stop landing"). Separately, emtk's native host
(`emtk/native.py`) sends a printable key's release with the text its `char` event
typed: with a char backend (glfw) the key_down carries neither key nor text, so
the release of "w" arrived as `(0, "", 0)` and Pong's W/S paddle never stopped,
even standalone. Guards: `test/native_emtk/test_emtk_shell_game_keys.py` (real
key_down/key_up through `RealisticDriver` into the shell) and emtk's
`tests/test_native_events.py::test_a_printable_key_typed_via_char_is_released_as_its_text`.

Where to pick this up:
1. Any new composite host (a surface hosting child apps) must forward
   `key_release` to the press's owner and `focus_lost`; there is no shared emtk
   mixin for child composition yet — a third copy is the moment to add one to emtk.
2. emtk `tests/test_testing_realistic.py::test_hidden_glfw_window_{press,wheel}_after_the_window_moved_under_a_still_hand`
   fail identically with and without this change on this machine (pointer, not
   keys; a real hidden GLFW window) — not investigated.
