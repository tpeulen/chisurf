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

# Why both buttons

*What does this control mean?* is answered by the help page behind the `?`. It stands behind a button and
not in the panel, because a panel that explains itself in paragraphs has no room left to be a panel.

*Which control do I touch first?* is not answered by that. The **guided tour** points at one control at a
time, says why it is there, and waits for the user to press it. There is no "do it for me": someone who
watched a button being pressed has not learned where it is.

# What a tour can point at

The `target` of a step is a name, or a mapping with one of `name`, `action`, `key`, `attr`, `tab`, `title`,
`panel`; `EmTkGuidedTour.target_rect` looks the name up in the places the window noted while it drew
(`TourTarget.remember`, `item_rects`), then among the docks. `tab` and `window` of a step bring that tab or
window to the front first.

A target nobody draws does not stop the tour: the card stands in the middle and points at nothing. Nothing
crashes, so only a test can see it: the static one compares the targets with the view spec, the walk in
`test/e2e` with the drawn window.

A custom section declared `{"key": "path_list", "target": "files"}` answers `{"attr": "files"}`, not
`{"key": "files"}`.

Prefer a tour that walks on an example the tool makes itself: the reader sees the result the last step names.

# The rule, and how it is enforced

`test/test_plugin_help_guide_seam.py` takes every plugin whose manifest declares a window and requires
`help.md` and `guide.json` beside its module, and an app that draws both buttons.
`test/plugin_help_guide_allowlist.txt` names the tools without them; it can only get shorter.

The files are checked for substance: a tour has at least three steps, every step a title and a text, at least
one step an `await`, and its targets exist. A help page has a least length, and every relative link in it must
lead to a page.

# See also

* [GUI & AutoForm](/subsystems/gui-autoform.md) — the `help` section this reuses.
* [emtk UI action vocabulary](/subsystems/ui-vocabulary.md) — the shared buttons a step can point at.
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
