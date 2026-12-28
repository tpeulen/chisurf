---
type: Subsystem
title: Help buttons and guided tours
description: The `?` and **Guide** pair every modern plugin carries — one explaining what a control means, the other saying which control to touch first — attached through one shared mixin so any tool can have them, and enforced by a shrinking allow-list.
resource: chisurf/emtk/help_guide.py
tags: [gui, emtk, help, documentation, onboarding, plugins, conventions]
timestamp: '2026-12-28T00:00:00Z'
---

The window those links open into is a subsystem of its own:
[the documentation browser](documentation-browser.md).

# State on 28 December 2026: help, tours and the program lead to each other

What this section says is current; the sections below it tell how it came about and still describe
the Qt widgets.

**The parts**

| Part | File |
|---|---|
| Links into the program: the grammar, and what is a dead link | `chisurf/core/support/program_links.py` |
| The one place that opens a link of any kind | `chisurf/emtk/doc_links.py` (`open_link`) |
| What a link into the program does | `chisurf/emtk/program_links.py` (`follow`) |
| From models, file types, pages, panels and messages to the documentation | `chisurf/core/support/help_topics.yaml`, `help_topics.py` |
| Finding a tool by the words a user types | `chisurf/core/support/tool_search.py` (`find_tools`); words in the manifest's `keywords` |
| The same links on the web page | `docs/_ext/program_links.py` |
| The page of a tool in the reference | `build_tools/docs/generate_plugin_docs.py`; it starts with the whole `help.md` |
| Help window, tour | `chisurf/emtk/help_guide.py`; the tour card is emtk's |

**A link into the program** is `chisurf:<verb>/<name>`: `tool/<id>[#control]`, `example/<id>`,
`guide/<id>`, `settings/<page>[#control]`, `panel/<panel>[#control]`, `model/<key>`. The names are looked up
in the manifests, the view specs and the tours. Anything else is refused, so a page cannot carry
code or a path. A control is named as in the view spec (`attr`) or as in the tour (`target`). On the web
page the link becomes the menu path of the tool; on the page of the tool itself, the bold name.

**The form of a help page.** `test_every_help_page_has_the_same_form` holds it:

1. `# <name in the menu>`
2. One paragraph: what the tool is for and what it gives.
3. `## What goes in`, `## Steps` (numbered; names of controls in bold or as a link to the control),
   `## Results` or `## Problems` (at least one), further sections as needed.
4. `## Learn more` last: links to `docs/` (theory, manual, guide), works cited by `{cite}`.

A link to a section of a documentation page names its heading (`page.md#txtcsv`), not a `(label)=`:
the web page resolves labels only on their own. Links to `okf/` and to source files are refused: a
user has neither.

**A tour** has at most 420 characters per step, plain titles, one thing to do per step and ends with
a result the user can recognise. The faults that made tours stop or mislead:

* a step waited (`await`) for something that is already done, for example a page that is open or
  data that the example loaded. Such a step has no `await`;
* a target that is only there in **Advanced** or after another choice. Name the control that is always
  there, or let the step before show the page;
* a job that needs files the sweep does not have. A tool that needs a burst run brings **Load
  example** (a simulated run with a known answer);
* a button that is grey until there are data. A new user cannot press it: the step before loads the
  example. A reader who presses the grey button nevertheless is not held: the card says so and
  **Next** opens (`EmTkGuidedTour._refused`), except while the tool calculates, when the button comes
  back by itself. The tour test does not take this way out (`hold_at_greyed_controls`);
* a hint with a name the window does not show ("Press the **run** button" beside a button *Compute*).
  The tour test compares the names in bold in the hint with the texts of the window, without
  pictograms and numbers;
* a card that runs ahead of the window. In a window of numbered steps **Next** opens every step, also
  the optional ones, so a card headed "5. ..." must come when step 5 is open;
* a control behind a tab the user left in front. The tour now looks for it: a place counts only when it
  was drawn since the step began, else the tabs are brought forward one after the other, once per
  step, and go back when none holds the control (`EmTkGuidedTour._look_behind_tabs`). For this the
  tour's `owner` must be the object that holds the dock manager (`docks` or `native_layouts`), not
  the model;
* a control that does not tell the tour it was used. A step with `await` goes on only after
  `tour.notify_used(name)`; the **Next** of a workflow window did not call it;
* a control below the visible part of a page: the tour scrolls to it when the tool notes the place
  with `TourTarget.remember(name, rect)`, not when it writes into `item_rects` itself;
* a plot remembered with `get_item_rect()` after `implot.end_plot()`: before emtk 0.1.62 that is the legend. Take
  `implot.get_plot_pos()` and `get_plot_size()` inside the plot. The tour test refuses a target
  named `plot` that is less than 40 pixels high.

**Two kinds of example.** The button of a tool itself (**Load example** in its header, `load_example`)
is written in `demo.py` and follows the demo contract (`DEMO`, `demo_folder()`, `make_demo()`, second
step of the tour; `build_tools/dev_utils/demo_contract_audit.py`). The button of the Input section comes
from `accepts[].from_workspace.example` in the manifest; its function lives in a module named
`example_data`. A tool has one of the two, not both: two buttons with the same name stand side by side
otherwise.

**An asterisk in a text** (2I\*, π\*) is written `\*`. emtk's Markdown reader knows no backslash
escapes, so the help window and the documentation browser show it as ∗
(`help_guide.literal_asterisks`); the list of references is written that way by
`bibliography.emphasised`.

The translations of a tour are keyed by the English text. A changed sentence needs new German
and French texts, otherwise the step appears in English.

**The tests**

```bash
pytest test/core/test_help_and_program_lead_to_each_other.py   # links both ways, form of the pages
pytest test/test_plugin_help_guide_seam.py                     # a tool without help or tour, targets
pytest test/native_emtk/test_help_from_the_main_window.py      # clicks from the window to the page and back
CHISURF_E2E_DIR=<folder> pytest "test/e2e/test_click_all_plugins.py::test_guided_tour_reaches_its_last_step"
```

The last one opens all tools, does what each step asks and takes a picture of each step. It needs
one to three minutes per tool. It also walks the windows that only open inside a tool (`PARTS` in
`test/e2e/tour_sweep.py`) and the steps of the burst workflow, inside the workflow
(`WORKFLOW_STEPS`); `test_the_tour_of_every_window_is_walked` names a tour that is in neither list.
`CHISURF_TOUR_TABS=other` starts every tour with the last tab of each region in front, as a user may
have left it.

# Where to pick this up

**The measurement.** `pytest test/test_plugin_help_guide_seam.py` — the number
that matters is the line count of `test/plugin_help_guide_allowlist.txt`
(`grep -c '^chisurf' test/plugin_help_guide_allowlist.txt`). It went **105 → 96
→ 93 → 92 → 91 → 89 → 87 → 83 → 81 → 79**; 109 plugins declare a `gui`
entrypoint. (Global View is one of the two most recent: a `help.md` and a
ten-step `guide.json` landed with its rebuild onto docks — see
[core tools](../plugins/core-tools.md#global-view-the-parameter-network).) Regenerate the list from the tree
with the `gui_plugins()` helper in that test file rather than by hand — a plugin
whose `entrypoints.gui` names a *package* rather than a module resolves to that
package's `gui/` subdirectory, not to the folder you would guess, and
hand-editing puts the entry where no lookup will find it.

**Done, with real content:** burst analysis, accurate FRET, burst GS, burst
selection, decay analysis, TTTR Tools, FCS filter calculator, burst background,
burst IRF & background, **2CDE, BVA, H2MM**, the whole **FCS group** (2D-FLCS,
the lifetime-FCS simulator, the confocal calculator, the curve merger) and two of
the **decay group** (synthetic decay, time-resolved anisotropy), and four
**imaging** tools that already had help and needed only a tour (colocalization,
drift correction, FRC resolution, particle tracking), the **RICS-precision
planner** and the **binned-trace HMM**.

**Prefer a tour that walks on a demo the plugin generates itself.** 2D-FLCS is
the model: its *Simulator* panel makes a two-state exchanging stream whose answer
is arithmetic — τ = 1 and 3 ns with k₁₂ = 30 s⁻¹, k₂₁ = 10 s⁻¹ gives populations
0.25/0.75 and a 25 ms relaxation — so the tour states the answer *before* pressing
Run, and the default 1 ms lag then demonstrates the real lesson (a lag 25× below
the exchange time shows no cross-peaks, and that is not a failure). `fcs_lfcs_sim` now
carries the same shape (τ_D = w₀²/4D puts its two species at 2.8 µs and 45 µs
before anything is pressed), and so does `synthetic_decay` — whose whole purpose
is data with a known answer.

**A hand-built panel needs `objectName`s before a tour can point into it.** The
`{"attr"}` / `{"key"}` targets only resolve against an AutoForm view spec, and
most of the burst tools are hand-built Qt. Give the two or three controls the
tour actually names an `objectName` — prefixed, because `{"name": …}` matches by
**suffix**, so a bare `"seed"` also finds the decoder's own seed box. `2cde`
(`twocde_*`) and `h2mm` (`h2mm_*`) are the worked examples.

**An inline `help` section is not the `?`, and it is not a Guide.** Once the
toolbar exists, delete the inline section — `core/hmm`'s pointed at the same
`help.md` with the same title, so it was simply a second door to one room. `core/hmm`
declares `{"type": "custom", "key": "help"}` in its view spec, so it looked
finished — it shipped `help.md`, and the harness reported *no Guide button*
because nothing had ever added a toolbar. An AutoForm `help` section answers what
a control means; it cannot answer which one to touch first, and it gives the tour
nowhere to live. Such a tool still needs the strip.

**A strip carrying only `?` and Guide is chrome — promote the tool's primary
actions onto it.** `promote_to_toolbar(form, toolbar, actions)` moves buttons up
by the **`action` their view spec names**, not by label. Only the ones that make
sense: *Fit* and *Scan states* (hmm), *Generate* and *Save* (synthetic decay),
*Simulate + Correlate* (FLCS sim) are window-level; *Add row*, *Remove*, *Load*,
*Apply to this field* stay where they are, because on a window-level bar they
read as nonsense. An emptied button row is hidden — but **only when nothing at
all is left in it**: a custom section may pair its action with a status label,
and hiding the container took the status line with it.

**Still to promote** (their buttons carry no `action` tag yet, so each needs one
line where the button is built): `fcs_merger`'s *save* (`request_save` in its emtk view spec),
`fcs_calculator`'s JSON import/export — its *Apply Dref* / *Apply shape* are
section-scoped and should stay. `tr_anisotropy`'s *create the fit* belongs to the
wizard's Finish **step**, not the window, and is deliberately left alone.

**A tool with no toolbar gets a hairline one.** The FCS group is three of these:
`fcs_lfcs_sim` and `fcs_calculator` are plain `QWidget`s, and `fcs_merger` is a
`QWizard` whose button box is reserved for navigation. Each grows a borderless
`QToolBar` for the pair rather than letting the buttons land inside the form or
beside a plot. For the wizard the strip is inserted at index 0 of the *page's*
layout while the tour host stays the *wizard*, so the spotlight still covers the
whole window; pass `owner=type(self)` so the resource lookup finds the plugin's
`help.md` rather than looking beside the shared wizard-page class.

**A tool with its own `HelpDialog` loses it.** BVA and H2MM each carried their
help as an HTML literal plus the CLI `--help` output inside a `QDialog`. Both are
deleted in favour of `help.md` behind the shared `?`, as burst selection was
before them. When a tool builds its own toolbar and already right-aligns with a
spacer, set `toolbar.setProperty("_chisurf_right_spacer", True)` — two stretches
share the slack rather than adding, and the pair ends up mid-bar.

**Always walk a new tour with the harness**,
`build_tools/dev_utils/check_plugin_guide.py`. **It needs the full stack** — a
broken `tttrlib` blocks every walk, which is what stranded `irf_estimator` (see
above), so check it imports before planning GUI work. It checks three things no
unit test can: both buttons exist, every step's target resolves, and **no step
scrolls** (i.e. nothing is cut off). The truncation check exists because the
bubble silently cut long steps off mid-sentence for as long as the feature had
existed — see the fit-to-content note below.

```bash
QT_QPA_PLATFORM=offscreen CHISURF_SETTINGS_DIR=/tmp/qa-settings \
PYTHONPATH="modules/mmfdb/src:modules/chinet:modules/imp-tricks/src:." \
python build_tools/dev_utils/check_plugin_guide.py --all /tmp/guide-shots
```

Current result: **25/26 tours clean**. The one failure is `PSFCalculator`, which
aborts on plain construction under the offscreen platform for OpenGL reasons
that predate this work — see
[known issues](/references/known-issues.md). Its shipped tour is therefore
unverified.

Running the sweep is *not* a substitute for looking at the PNGs it writes. It
proves a step points at *something*; only your eyes prove it points at the right
thing and that the prose belongs where it sits.

**Next, in priority order** (the user's order: most-used analysis tools first):

1. Open: **`irf_estimator`** — `help.md` and `guide.json` are **written and sitting
   uncommitted in the tree**, along with the `tool.py` change that deletes its
   `HelpDialog`, names two spin boxes for the tour and attaches the shared pair.
   The static guard passes; the *tour has never been walked*, because the arm64
   env's `tttrlib` symlinks went dangling mid-session
   ([known issues](/references/known-issues.md)). Restore the env, run the
   harness, look at the PNGs, then commit — do not commit it on the strength of
   the guard alone. Then **`maxent_decay`**.
2. Open: **`microscopy/img_*`** and the rest of the list — every remaining plugin now
   needs *both* files written; the cheap "help already exists" set is exhausted.

**What a gap blocks.** Nothing blocks the remaining plugins — the seam is
finished and **all three attachment routes are committed and exercised by a
shipped tool**: `NavigationPanelTool` → decay analysis and TTTR Tools,
`ChisurfDockTool` → burst selection and 2CDE, `attach_help_and_guide` → FCS
filter calculator and H2MM. The work left is content.

## A staged blob in `navigation.py` can still revert the shells

The whole seam landed on 2026-08-04, in `903f1e403` (mixin, guard, harness,
twelve tours) and `b2558fd3d` (`NavigationPanelTool`). Both shells — decay
analysis and TTTR Tools — build their `?` and **Guide**, verified headlessly.

`navigation.py` was committed through a **temporary `GIT_INDEX_FILE`** carrying
only these four hunks, because the file was `MM`: another instance has a partial
revert of it *staged*, and `git commit -- <path>` would have committed their
unfinished work with it. Their staged blob is untouched and still staged — and it
now reads as **−41/+3 against HEAD**, so committing it wholesale would take the
mixin wiring with it and the two shells would silently lose their buttons again.

If that happens, the symptom is only visible by construction:

```python
tool = LifetimeAnalysisTool()
tool._help_button is not None and tool._guide_button is not None
```

`okf/log.md` and `okf/references/known-issues.md` carry other instances' entries
too; append to them and stage **the hunk, never the file**. Building the blob on
`HEAD` rather than on the index matters there — the index held a *stale* log.
See [change tracking](/workflows/change-tracking.md).

**Traps, all of them paid for once already.**

* A tour target that does not resolve **does not fail** — the bubble is shown
  centred, so a whole tour can look authored and point at nothing. Walk every new
  tour with the harness.
* **The static target check had a false negative of its own.** Only a *section*
  answers `{"key": …}` at run time, and a section is what carries a `type` — but
  the collector took **every** `key` in the view spec, including table columns,
  plot series and legend entries. So `{"key": "correlation"}` passed the guard by
  matching an FRC *table column* and resolved to nothing in the window. Four such
  targets slipped through in one batch; the collector now requires a sibling
  `type`, and re-running it flagged all four.
* **A resolved target is not a visible one, and the harness cannot tell.** A
  `DockArea` tab closed with `close_mode="hide"` stays in the registry, so a
  `{"tab": …}` step still resolves — to a hidden page carrying whatever geometry
  it had when it was closed. `unresolved=[]` and the spotlight lands on a
  rectangle of unrelated panel. Only the PNG showed it. `_resolve_tab` now calls
  `DockArea.showTab` before returning such a page.
* **A wizard step must move the *nav list*, not the stack.** An AutoForm wizard
  is a nav list driving a `QStackedWidget`, and the list is what updates the
  page, the title and the subtitle together. Setting the stack directly showed
  the anisotropy wizard's g-factor fields under the heading **"Welcome"** — a
  window contradicting itself, which reads as a bug in the tool rather than in
  the tour. `_reveal` now selects the row.
* **And the bubble itself can cover what the step points at.** When a tall
  bubble, a short window and a full-width target row leave no candidate position
  clear of the target, some overlap is unavoidable — minimum overlap alone then
  picks arbitrarily among near-equal choices, and on the FCS calculator it chose
  the half holding the dye combo the step was explaining. `_place` now buckets
  the overlap and breaks the tie toward the **bottom right**, because a form
  fills left to right and top to bottom, so the label, the editor and the first
  control all live at the target's top left.
* **A folded panel hides the control just as effectively.** An AutoForm `panel`
  is a `CollapsibleBox`, and a form of any size folds most of them; the target
  still resolves, to a widget with a real geometry that is not drawn, so the
  spotlight lands on a header bar elsewhere in the column. `_reveal` now expands
  it — **and suspends `auto_fold`**, because that setting folds a box when the
  pointer *leaves* it and during a tour the pointer is never on it, so a panel
  opened without that would shut again mid-step. Restored in `stop()`.
* **`CHISURF_SETTINGS_DIR` does not cover `QSettings`.** Tools that persist their
  dock layout through `QSettings("chisurf", "<Tool>")` — BVA, H2MM and most
  hand-built tools — read `~/Library/Preferences/com.chisurf.<Tool>.plist`
  regardless, so a headless QA render inherits *your own* closed tabs. Neither
  `HOME=` nor `QSettings.setDefaultFormat(IniFormat)` redirects it on macOS. To
  judge an authored default, apply it explicitly:
  `area.set_layout_state(Tool._default_dock_layout())` and inspect that. This is
  how "the authored layout is broken" was ruled out — it was not.
* Restoring a hidden dock used to put it in **whichever stack `findChildren`
  returned first**, including a stack `deleteLater`-ed by a layout rebuild but not
  yet destroyed. A settings page then rendered at its last standalone size *on
  top of* the real docks. `find_main_tab_widget` now skips anything outside the
  layout tree, and `hideTab` records the stack a page came from so `showTab` can
  put it back. Pinned by `test/gui/test_dock_area.py`.
* Do **not** let the harness *press* an awaited control. `toolAction_add` opens a
  modal file dialog and hangs a headless run forever. Mark the step satisfied
  instead — that is what the shipped harness does.
* Do **not** run `--all` in one process. The OpenGL-backed tools abort under the
  offscreen platform and take the sweep down with them; the harness forks per
  tool for exactly this reason.
* Set `CHISURF_SETTINGS_DIR` to a scratch directory when judging a GUI
  headlessly, or a persisted dock layout restores itself over the authored one.
* Check `sysctl vm.swapusage` and `pgrep -f pytest` before starting a suite —
  other agent instances share this machine, and a second concurrent run fills
  swap and produces crashes that look like code defects.
* `{"key": …}` and `{"attr": …}` are different namespaces. A custom section
  declared `{"key": "path_list", "target": "files"}` answers `{"attr": "files"}`,
  **not** `{"key": "files"}`. The guardrail now tells you which spelling to use.

# Why it exists

A scientific tool has to answer two questions, and they are not the same one.

*What does this control mean?* is answered by long-form help behind a small `?`
button — behind it, not inline, because a panel that explains itself in
paragraphs has no room left to be a panel.

*Which control do I touch first?* is not answered by that at all. A dense panel
of correct, well-documented settings is still unusable if nothing says where to
start, and this is where a scientific tool loses people. That is the **guided
tour**: it points at one real widget at a time, says why it is there, and waits
for the user to press it.

Both used to live on `ChisurfDockTool`, which made them a feature of a base
class rather than of ChiSurf: a tool built on a plain `QMainWindow`/`QWidget`, or
on `NavigationPanelTool`, had no seam at all — roughly thirty tools that could
not have the buttons however much they needed them. They now live in
`chisurf/gui/widgets/tools/help_guide.py`, as a mixin plus a free function.

# The three ways in

Ordered by how little code they need.

**Nothing at all.** `HelpGuideMixin` is mixed into `ChisurfDockTool` *and*
`NavigationPanelTool`, both of which call `ensure_help_toolbar()` themselves. A
plugin gets both buttons by shipping `help.md` and `guide.json` beside the module
its `entrypoints.gui` names — no code change anywhere. A tool that ships neither
gets **no toolbar**, rather than an empty strip of chrome.

**One call.** A tool that builds its own toolbar calls `add_toolbar_help(...)`,
which right-aligns the `?` and adds **Guide** beside it when a tour exists.

**A free function.** `attach_help_and_guide(window, toolbar_or_layout, …)` does
the same for a window that cannot take the mixin — an already-built `QDialog`, a
plain `QWidget` tool such as the FCS Filter Calculator.

Resources resolve relative to (1) the model's view spec, (2) the model's module
directory, (3) **the tool class's own MRO module directories**. That third anchor
is what makes the zero-code path work for a tool with no model at all, since
`gui/tool.py` sits beside `gui/help.md`.

# What a tour can point at

`guided_tour.py` resolves a step's `target` by any of:

| key | points at |
|---|---|
| `attr` | the model attribute a view-spec field is bound to |
| `key` | a `custom` section's key |
| `title` | a section's title — **including a `panel`**, which is the natural grouping to name |
| `action` | a toolbar action's text; falls back to a plain button's text *or tooltip*, which is how the icon-only shared action bars are found |
| `name` | a widget's `objectName`, exactly or by suffix, case-insensitively — `{"name": "run"}` finds `toolAction_run` in any tool using the [shared action vocabulary](/subsystems/gui-action-vocabulary.md) |
| `tab` | a dock tab or `QTabWidget` page — ChiSurf tools are built out of these far more often than out of view specs |
| `panel` | a row of a `NavigationPanelTool`'s left navigation list, so a *hub* tool's steps can be its panels |

`await` makes a step wait for the user to use the highlighted control. There is
deliberately no "do it for me": someone who watched a button being pressed has
not learned where it is.

## The failure mode this design is built against

A step whose target does not resolve is **shown centred rather than skipped** —
so a wrong target never crashes and never disappears. It silently degrades the
tour into the slideshow the format exists not to be, and no construction test can
see the difference. That is why the resolver grew `panel`, `tab`, `name` and the
button-tooltip fallback rather than tours being written around what happened to
work, and why `test_plugin_help_guide_seam.py` checks targets statically against
the view spec.

Two traps found by rendering it rather than by reasoning about it:

* A **waiting panel step whose row is already current** strands the user — a list
  emits nothing when you select the row you are on, and the first panel of a
  workflow shell is always current. Such a step is now satisfied on entry.
* `HelpButton(align="right")` adds a stretch **inside itself**, which competes
  with the toolbar's right-aligning spacer; the two share the slack and strand
  **Guide** mid-toolbar. Inside a toolbar the button is added with no alignment
  of its own.
* The bubble **cut long steps off mid-sentence**, with the buttons drawn neatly
  underneath — indistinguishable from a step written that way.
  `adjustSize()` cannot size word-wrapped rich text, because the label's
  `sizeHint` does not know the width it will wrap to. `_Bubble.fit_to_content`
  fixes the width first, measures with `heightForWidth` at the width the body
  *actually* gets (minus the scroll bar, which otherwise costs a line), then
  **corrects from the measured scroll-bar range** — `heightForWidth` is itself
  only an estimate for rich text and under-reports by a line or two. A step that
  genuinely cannot fit scrolls rather than pushing *Next* off-screen.

The `key` / `attr` namespaces are also kept apart in the guardrail. A custom
section is declared `{"type": "custom", "key": "path_list", "target": "files"}`:
`files` answers `{"attr": …}` and `path_list` answers `{"key": …}`. Pooling them
let `{"key": "files"}` pass the static check and resolve to nothing at run time.

# The rule, and how it is enforced

`test/test_plugin_help_guide_seam.py` enumerates every plugin whose manifest
declares a `gui` entrypoint and requires both files.
`test/plugin_help_guide_allowlist.txt` is a **shrinking** record of the
not-yet-modernised, in the same spirit as the
[chiplot](/subsystems/chiplot.md) migration list: a modernised plugin that stays
listed fails as a stale entry, and an unlisted plugin without the files fails as
a regression. Adding a line is never the fix. The end state is an empty list.

Shipped files are checked for substance, not just presence: a guide must have at
least three steps, every step a title and text, at least one step an `await`, and
its `attr`/`key` targets must exist in the view spec. A help page must clear a
minimum length and every relative Markdown link must resolve — help links are
live, routed to the documentation browser, so a dead one is only discovered by
clicking it.

# See also

* [GUI & AutoForm](/subsystems/gui-autoform.md) — the `help` section this reuses.
* [Toolbar action vocabulary](/subsystems/gui-action-vocabulary.md) — the
  `toolAction_*` object names `{"name": …}` targets.
* [Testing workflow](/workflows/testing.md) — why a GUI change is unfinished
  until the PNG has been looked at.


## Shared text and tooltip contract (2026-10-08)

The renderer exports TEXT_KEYS; the extractor now includes bare/named views,
guides and authored arrays while excluding binding identities. Committed9010
sources are present in German/French catalogues; unfinished entries remain
audit-visible but are not installed as translations. Unambiguous finished text
survives retired-form context changes. The new GUI-free tooltip audit records
1143committed omissions separately from1106live omissions. Its initial shrinking
baseline protects against new/stale debt; coverage is not complete until empty.
[Developer workflow](../../docs/development/ui_contracts.md).
