---
type: Development Note
title: Plugins
description: How a ChiSurf plugin is built and found - its folder, its manifest, its window from a view.json, its help page and guided tour, its command line, its server methods and its tests.
tags: [development, plugins, manifest]
audience: developer
---

# Plugins

A tool of ChiSurf is a **plugin**: a Python package with a `manifest.json`.
The manifest says what the plugin is called, where its window, its command
line and its server methods are, and what it needs. ChiSurf reads the
manifests and imports the code of a plugin only when the plugin is used.

## Where plugins are

| Folder | Whose |
|---|---|
| `chisurf/plugins/` | the plugins that ship with ChiSurf |
| `~/.chisurf/plugins/` | the plugins of the user (the settings folder; `CHISURF_SETTINGS_DIR` moves it) |

The shipped folder is searched first. Inside a folder the packages are taken
in the order of their names. A package that Python would not import because
another one hides it is not offered either. The first valid manifest with an
`id` owns that `id`; a later one with the same `id` is left out and named in
the log.

| What reads the manifests | For |
|---|---|
| `chisurf.plugins.iter_plugins()` | the ribbon, the Tools list and the help; cached, `invalidate_plugin_cache()` reads again |
| `chisurf.emtk.plugins.manifests()` | the shell, to open a tool by its `id` |
| `chisurf.core.plugin.registry.PluginRegistry` | the server (`register_services`) and the load order |
| `chisurf.core.cli` | the command `csc` ([contract](plugin_cli_contract.md)) |

The **Plugin Manager** installs, updates and removes plugins of the user
folder. It unpacks a plugin into a staging folder, checks its manifest and
puts it in place only when the check passes. **Plugin Check** loads every
plugin once and lists the ones that do not start, with the faults of their
dependencies.

## Start from the template

```bash
pip install cookiecutter
cookiecutter chisurf/plugins/cookiecutter-chisurf-plugin
```

Answer the questions (`plugin_name` is the package name and the `id`), then
put the new folder into `chisurf/plugins/` or `~/.chisurf/plugins/`.

```bash
python -m chisurf.plugins.<plugin_name>      # the plugin in its own window
python -m chisurf.emtk --plugin <plugin_name>
```

## The folder of a plugin

```text
<plugin_name>/
  manifest.json                 what the plugin is and where its parts are
  __init__.py                   short; imports nothing heavy
  __main__.py                   python -m chisurf.plugins.<plugin_name>
  icon.png
  api/models.py                 the settings and results as dataclasses
  api/serialization.py          to and from plain dictionaries
  core/algorithms.py            the computation; no window, no server
  backend/services.py           register_services(dispatcher): the server methods
  backend/state.py              what the plugin keeps in the session
  cli/__init__.py               the command line (csc)
  gui/app.py                    the emtk app; make_app() is the entry
  gui/view_model.py             the state of the window; no toolkit
  gui/client.py                 the only way from the window to the backend
  gui/<plugin_name>.view.json   the form
  gui/help.md                   the page behind the Help button
  gui/guide.json                the guided tour
  tests/                        manifest, client, the window drawn without a screen
```

The rule behind the folders: `core/` computes, `backend/` offers the
computation to the server, `gui/` shows it and reaches it only through the
client, `cli/` offers it to the command line.

## The manifest

```json
{
  "id": "my_plugin",
  "version": "1.1.0",
  "display_name": "Tools:My Plugin",
  "description": "One sentence on what it does.",
  "authors": ["A. Author <author@example.org>"],
  "categories": ["Tools"],
  "icon": "icon.png",
  "keywords": ["words", "a user", "looks for"],
  "state_namespace": "my_plugin",
  "statefulness": {"enabled": true, "window": {"enabled": true, "settings_key": null}},
  "entrypoints": {
    "emtk": "chisurf.plugins.my_plugin.gui.app:make_app",
    "cli": "my-plugin=chisurf.plugins.my_plugin.cli:cli",
    "services": "chisurf.plugins.my_plugin.backend.services:register_services"
  },
  "rpc_methods": [
    {"name": "my_plugin.ping", "summary": "Liveness check."},
    {"name": "my_plugin.compute", "summary": "Compute the result of a settings dictionary."}
  ],
  "events": [],
  "dependencies": {},
  "requires": {},
  "optional_requires": {}
}
```

`id` and `version` are required. The scheme of a manifest is made from the
`PluginManifest` dataclasses of {src}`chisurf/core/plugin/manifest.py`
(`chisurf/core/plugin/schemas/manifest.schema.json`); a key the scheme does
not know is a fault, and a test checks every shipped manifest.

| Key | Meaning |
|---|---|
| `id` | the name of the plugin for programs |
| `version` | the version of the plugin |
| `display_name` | the name a user sees. A path with colons puts the tool into a group: `"Tools:My Plugin"` |
| `description` | one or two sentences; shown as tooltip and in the help |
| `authors` | list of names |
| `categories` | labels for the catalogue of plugins; none twice |
| `icon` | picture file of the plugin folder |
| `keywords` | words a user may look for that are not in the name or the description; the Tools list and the search of the help use them |
| `entrypoints` | where the parts are (next table) |
| `rpc_methods` | the server methods of the plugin: `name`, `summary`, `description`, `params_schema`, `result_schema`, `long_running`, `cancelable`, `events` |
| `events` | the event topics the plugin sends |
| `state_namespace`, `state_schema` | the name and the JSON scheme of what the plugin keeps in the session |
| `statefulness` | whether the window keeps its state between sessions (below) |
| `accepts` | the payloads the plugin takes from other plugins and from the Datasets workspace (below) |
| `dependencies`, `requires`, `optional_requires` | what the plugin needs (below) |
| `library` | `true`: code that other plugins import; no tool, never in a menu |
| `menu_hidden` | `true`: not in the menus; the tool is opened by another tool |
| `opened_from` | the `id` of the tool a hidden one is a step or a page of; the help says from it where a user finds the tool |
| `single_instance` | `true`: one window at most; opening it again shows the open one. Other tools open again as "name #2" |
| `dock_side` | where the tool docks the first time: `"center"` (a tab over the open tool) or `"right"` (a region to the right of the centre). A layout the user made wins |
| `default_float_size` | the first size of the tool as a floating window |
| `experimental`, `experimental_message` | the tool is not validated: its ribbon entry carries a warning mark and the message |
| `demo` | `true`: a demonstration; in the menus only when the setting `plugins.show_demo_plugins` is on |
| `operation_types` | the operation types of a `.pto` container this tool is the analysis step for; a reader of a container finds the tool by them |
| `data_types` | file types the plugin brings: suffix or `.pto` profile, how a dropped file is sorted, which tool a double click opens |
| `brand` | for a tool that is also a program of its own (`--app <id>`): `name`, `logo`, `icon`, `app_id` |
| `settings_panel` | the page of the plugin in the settings: `key`, `label`, `description`, `icon`, `order`, `filename`, `entry` |

### Entry points

| Key | Value | Used by |
|---|---|---|
| `emtk` | `module:function` that returns the emtk app of the tool | the shell, `python -m chisurf.emtk --plugin <id>`, the browser version |
| `cli` | `command=module:attribute` | `csc <command>` |
| `services` | `module:function`, called as `function(dispatcher)` | the server, when it starts |
| `action` | `{"target": "module:function", "description": "...", "requires_main_window": true}` | a tool that does one thing and has no window; run by `execute_plugin_action()` |
| `drop` | `module:function` that sorts files dropped on the main window | the shell |
| `script` | a file of the plugin folder that is run to open the tool | the shell |

A manifest is read without importing the plugin. The module of an entry point
is imported when the tool is opened.

### The state of the window

With `statefulness.enabled` the shell saves what `export_settings()` of the
app returns and gives it back to `restore_settings(state)` at the next start,
with the size and the dock layout of the window. `settings_key` names the
place in the settings; without it the `state_namespace` is used, then the
`id`.

The setting `plugins.statefulness.mode` decides for all plugins:
`plugin_default` (each manifest decides), `enabled` or `disabled`.
`plugins.statefulness.per_plugin` holds the choice for single plugins; the
Plugin Manager edits it.


## The window: a form from `view.json`

The window of a plugin is an emtk app. Its form is the file
`gui/<plugin_name>.view.json`; `gui/app.py` loads it and lets emtk draw it:

```python
import json
from pathlib import Path

from emtk import im
from emtk.app import ImApp
from emtk.view_form import FormState, draw_sections

SPEC = Path(__file__).parent / "my_plugin.view.json"


class MyPluginApp(ImApp):
    window_title = "My Plugin"

    def __init__(self, model):
        self.model = model
        self.sections = json.loads(SPEC.read_text(encoding="utf-8"))["sections"]
        self.form = FormState()
        super().__init__(gui=self.render, continuous=False)

    def render(self):
        vp = im.get_main_viewport()
        im.set_next_window_pos(vp.pos, im.Cond.ALWAYS)
        im.set_next_window_size(vp.size, im.Cond.ALWAYS)
        if im.begin("##my_plugin", flags=im.WindowFlags.NO_TITLE_BAR | im.WindowFlags.NO_RESIZE):
            draw_sections(self.sections, self.model, self.form)
        im.end()
```

Every control is a section of the form, bound to the view model:

| Section | What it is |
|---|---|
| `value` | a field that edits the attribute `attr` of the view model (`kind`: `float`, `int`, `str`, ...) |
| `choice` | one of several values |
| `button_row` | buttons; each calls the method `action` of the view model |
| `info` | text that the method `source` returns |
| `table`, `data_table` | a small fixed table; a table of data rows (`source`, `columns`, `editable`, `selected_call`) |
| `panel` | a titled group of sections |

Every section and every button has a `description`: it is the tooltip and the
cell of the generated reference page of the plugin. Draw code by hand is for
what a form cannot say (a plot, an image). The keys of a form, its scheme and
its test are on [The UI data scheme](ui_data_scheme.md); the rules for text,
tooltips and the first size on [Rules](ui_contracts.md).

The view model holds the state of the window and imports no toolkit. It
reaches the computation only through `gui/client.py`, which calls the server
methods of the plugin. So the same window works with the server of the shell,
with a server in another process and in the browser.

## Help and the guided tour

A plugin with a window ships `help.md` and `guide.json` beside the module its
`entrypoints.emtk` names, and its app draws a **Help** and a **Guide**
button. The two answer different questions: Help says what a control means,
the Guide says which control to use first.

```python
from chisurf.emtk.help_guide import EmTkGuidedTour, EmTkHelpWindow

self.tour = EmTkGuidedTour(
    steps=HERE / "guide.json",
    owner=self,
    wait_for_controls=True,
    get_target_rect=lambda key: self.form.rects.get(key),
)
self.form = FormState(on_used=self.tour.notify_used)
self.help_window = EmTkHelpWindow(
    title="My Plugin - Help",
    resource=HERE / "help.md",
    owner=self,
    on_start_guide=self.tour.start,
)
```

`help.md` is a Markdown page. `build_tools/docs/generate_plugin_docs.py`
makes the reference page of the plugin (`docs/reference/plugins/<id>.md`)
from the manifest, the form and this page.

`guide.json` is a list of steps:

```json
{
  "steps": [
    {"title": "What this tool is for", "text": "One paragraph.", "target": {}},
    {"title": "Start here", "text": "Press Run.", "target": {"action": "run"},
     "await": {"hint": "Press the highlighted button."}},
    {"title": "The setting that decides", "text": "What goes wrong when it is wrong.",
     "target": {"attr": "example_number"}}
  ]
}
```

* A `target` names one control that exists: a field by `attr`, a button by
  `action`, a named control by `name`, a dock by `tab`, a page by `panel`. An
  empty target puts the bubble in the middle; that is right for the first and
  the last step only.
* A step with `await` waits until the user has used the control. A tour never
  presses a button for the user.
* A step may carry `links`: `{"doc": ...}`, `{"cite": ...}`, `{"src": ...}`,
  `{"url": ...}`.
* A target that is not found does not fail: the step is shown in the middle.
  Walk every new tour without a window
  (`build_tools/dev_utils/check_plugin_guide.py`, see [Rules](ui_contracts.md)).

{src}`test/test_plugin_help_guide_seam.py` fails for a plugin with a window
that ships no `help.md` or `guide.json`, or ships them and does not draw the
buttons.

## Server methods

`backend/services.py` has one function that the manifest names under
`entrypoints.services`:

```python
def register_services(dispatcher):
    dispatcher.register("my_plugin.ping", lambda params: {"ok": True, "result": "pong"})
    dispatcher.register("my_plugin.compute", _compute)


def _compute(params):
    from ..api.serialization import settings_from_dict
    from ..core.algorithms import compute_example

    return {"ok": True, "result": compute_example(settings_from_dict(params or {}))}
```

* A method is called `<plugin id>.<what it does>`. Every method is listed in
  `rpc_methods` of the manifest.
* A handler takes a dictionary of plain values and returns a dictionary with
  `"ok"`. It imports no window code.
* The server calls the function of every plugin when it starts, in the order
  of the dependencies. If a plugin fails while it registers, the methods it
  had already registered are taken back
  (`ServiceDispatcher.registration_transaction`) and the other plugins load.
* A handler that runs long is marked `"long_running": true` and reports
  through its `events`.

The window calls its methods through `chisurf.core.plugin.client.PluginClient`
(`call`, `subscribe`, `unsubscribe`, `is_connected`).
`chisurf.core.plugin.client.InProcessClient` is such a client on a dispatcher
of the same process; the tests and a plugin started alone use it. More on the
server: [The server and the Python interface](architecture_client_server.md).

## The command line

```python
import click

from chisurf.core.cli.support import DidYouMeanGroup


@click.group(cls=DidYouMeanGroup)
def cli():
    """My Plugin on the command line."""
```

With `"cli": "my-plugin=chisurf.plugins.my_plugin.cli:cli"` in the manifest
the tool is the command `my-plugin` of `csc`. `csc --help` lists the commands of all plugins
and imports none of them; a plugin is imported when its command runs. A
mistyped subcommand gets the nearest names as a hint (`DidYouMeanGroup`). The
command line imports `core/` directly: it needs no server. All rules:
[Plugin CLI contract](plugin_cli_contract.md).

## What a plugin depends on

Plugins depend on each other, and the manifest is where that is written down.
Three fields, easily confused:

| field | means | affects load order |
|---|---|---|
| `dependencies` | **external** distributions — PyPI/conda names, e.g. `{"ruff": ">=0.4"}` | no |
| `requires` | **sibling plugins imported at module import time**, `{plugin_id: specifier}` | **yes** |
| `optional_requires` | sibling plugins reached only after boot — a function-local import, a `try`-guarded import, or a `"chisurf.plugins.x:Class"` string resolved on click | no |

A specifier is either `"*"` (any version — it just has to be installed) or a
PEP 440 bound such as `">=2.0"`. Write `"*"` unless the plugin genuinely needs a
newer sibling: a bound invented without a reason is maintenance on every version
bump and asserts nothing.

```json
{
  "requires": {"mle_common": "*"},
  "optional_requires": {"ndxplorer": "*", "spot_finder": "*"}
}
```

Put an edge in `requires` only if the import runs when the module is imported.
If it runs inside a function, or inside `try`/`except`, it belongs in
`optional_requires` — that distinction is what keeps the dependency graph
acyclic, since several plugin pairs reference each other in opposite directions.

Two more fields exist for packages that are not ordinary tools:

- `"library": true` — shared code other plugins import, not something a user
  runs (`imaging_common`, `mle_common`). It carries an id so edges can name it,
  offers no entrypoint, and never reaches a menu.
- `"entrypoints": {"script": "__init__.py"}` — a file of the plugin folder
  that is *run* to open the tool, where `emtk` names a function that is
  imported.

You do not have to work the edges out by hand:

```bash
python -c "from chisurf.core.plugin.edges import collect_edges; \
  [print(e.source, '->', e.target, e.kind, e.where) for e in collect_edges()]"
```

`test/test_plugin_dependencies.py` compares that derived graph against the
manifests and fails on any disagreement, in either direction — an undeclared
coupling *or* a declaration the code no longer backs up.

At startup `chisurf/core/plugin/dependencies.py` resolves `requires` into a load
order so a dependency is registered before its dependants. It never raises: a
missing target, an unsatisfied bound or a cycle each produce a warning and the
application still starts. Problems are listed per plugin in the **Plugin Check**
tool.

## Handing a payload to another plugin (`accepts`)

A tool that has something another tool works on (a trace for the HMM tool, a
burst folder for ndX) never builds that tool's window. It asks the host:

```python
from chisurf.core.plugin import handoff

if handoff.available("ndxplorer", "open_path"):   # greys the button otherwise
    handoff.hand_off("ndxplorer", "open_path", {"path": folder})
```

The emtk shell opens the target as a **dock** (tools are docks; the workspace
holds only fits) and, once the target's app is built, calls the receive hook
the target **declares** in its manifest:

```json
"accepts": [
  {"name": "open_path",
   "summary": "Open a burst-analysis folder, a .pto or a table file.",
   "receive": "chisurf.plugins.ndxplorer.gui.app:receive_path",
   "required": ["path"]}
]
```

`receive(app, payload)` gets the target's own app. A kind the target does not
declare, or a payload without a `required` key, is refused (`HandoffError`)
before anything opens; a hook that raises is said in the shell's status line. A
hook that cannot take the payload now (the tool is busy) raises
`chisurf.core.plugin.handoff.HandoffRefused` with the sentence for the user: the
log gets one line then, and a traceback for every other exception. A tool that
is already open keeps its dock and gets the payload at once. Without
the shell there is no host and `available()` is `False`. Declared, for
example:
Intensity Trace `tttr_trace`, TTTR Time Window `tttr_files`, ndX `open_path`
and `table`; used by the Trace Browser (HMM/TW/NDX), H2MM (dwells → ndX), Burst
Selection (→ ndX, through `open_path_in_ndxplorer`) and the sampling
diagnostics page (`open_in_ndx`). Test: `test/core/test_plugin_handoff.py`.

## How a plugin takes its input (`from_workspace`)

Data enters ChiSurf one way: files dropped on the window become rows of the
**Datasets workspace** (and so of the project). A plugin never asks for an input
file — no input `FileDialog`, no drop hook, no MMFDB picker handing it a local
path. It **declares** what it takes on an `accepts` entry, and the host does the
rest — including a file dropped *on the tool*: the shell links it into the
workspace as any drop, then feeds the rows of a kind the tool accepts to it
(`EmtkShellApp._feed_dropped`), as if they had been dragged over from Datasets.
A workspace group (files dropped together) is one folded row of the generated
Input table, its files under it; using the group hands over its files:

```json
"accepts": [
  {"name": "decays",
   "summary": "Fit a decay with its instrument response.",
   "receive": "chisurf.plugins.fluorescence_decay.lltf.gui.app:receive_decays",
   "required": ["decays"],
   "from_workspace": {"kinds": ["decay"], "many": true, "key": "decays"}}
]
```

`from_workspace` keys (schema: `manifest.schema.json` `$defs.handoff`):

| key | meaning |
|---|---|
| `kinds` | data kinds taken (`chisurf.core.data_kinds`: `photons`, `bursts`, `decay`, `correlation`, `image`, `setup`, …) |
| `experiments` | or by experiment name (`"TCSPC"`, `"Single photon counting"`, …); a row matches either |
| `representations` | images only: `photons` and/or `intensity` |
| `many` | several rows at once (a list under `key`) or exactly one |
| `key` | the payload key the addresses go under (default `address`) |
| `with_setup` | also take one `setup` row; its address travels as `setup` |
| `defaults` | constant payload values, so a `required` key the workspace cannot give is still met |

The manifest validator refuses a `required` key that neither `key`, `datasets`,
`setup` nor `defaults` provides.

**Payload values are addresses**: a file, a member of a container
(`m000.pto/runBursts#1`), or `@<uid>` for a curve that lives in the session
(resolve with `workspace_input.resolve_dataset`, or `read_address` for a linked
dataset's local read path). `datasets` carries the rows' uids — keep the first
as the source of what you write back.

What the host builds from the declaration:

* **Open in…** on a Datasets row lists the plugins whose declaration matches the
  selected rows; **dragging rows onto a plugin** feeds it (the drag label reads
  "*name* → *tool*" or "not accepted"). Both call
  `EmtkShellApp.feed_from_workspace(plugin_id, rows)` → `hand_off` → your
  `receive(app, payload)`.
* The **Input section** — a table of the workspace rows the plugin takes —
  generated from the declaration (`chisurf.core.plugin.workspace_input`):
  * a view-spec plugin splices it in: `with_workspace_input(spec, inputs)` (first
    section, once), with `inputs = spec_for(manifest)[1]`;
  * a hand-drawn plugin draws `{"sections": [input_section(inputs)]}` with
    `emtk.view_form.draw_form`;
  * the form model inherits `WorkspaceInputMixin` and sets
    `workspace_input_plugin = "<id>"` and `workspace_input_app = <app>`; a pick
    calls your receive hook exactly as *Open in…* does. Set
    `workspace_input_on_used` to the tour's `notify_used` so a guided-tour step
    targeting `workspace_input_rows` can await the pick;
  * besides a click (one dataset) or *Use selected* (several), a row is handed
    over by dragging it out of the table and letting go anywhere in the tool
    but on the table itself (`workspace_input_drag`, told `on_table` by emtk's
    data table), or by the table's right-click *Add to this tool*
    (`workspace_input_add`); either takes the whole selection when the row is
    part of it.

**Results go back** through the API seam: `register_result(result, kind=...,
result_of=source_uid, name=...)` takes a dataset object (a computed curve; set
`data_kind`) or an address the tool wrote (a burst run, a table member of a
container, an image, a setup file), and the workspace shows it as a child row of
the dataset it came from.

A dialog that is not an input (repairing a link, choosing an output folder)
carries the comment `# not-input: <reason>`. `test/test_no_input_file_dialogs.py`
fails on a new input dialog in a plugin.

## Experimental tools

`"experimental": true` says that the results of a tool are not validated. The
ribbon shows a warning mark after the name of the tool and puts the message
(`experimental_message`, or a general sentence with the name of the tool)
first in its tooltip. The mark and the sentence come from
`chisurf.core.plugin.maturity`, so every place that lists the tool shows the
same.

## Tests of a plugin

The template brings three test files; keep them green and add your own:

| Test | What it shows |
|---|---|
| `tests/test_manifest.py` | the manifest is valid and the client reaches the server methods |
| `tests/test_app.py` | the window draws every declared control, a button does its work through the client, a failing backend gives a status line, Help and Guide open, the settings come back |
| a test of `core/` | the numbers, against a known answer |

```python
from emtk.testing import RecordingPainter

painter = RecordingPainter()
for _ in range(3):
    painter = RecordingPainter()
    app.draw(painter, 0, 0, 900, 600)
assert "Run" in " ".join(painter.strings)
```

Click tests use the driver of [Testing a window without a screen](emtk_interaction_testing.md).

The tests of the whole program check every shipped plugin too:

| Test | Rule |
|---|---|
| `test/test_ui_schemas.py` | every `view.json` and `guide.json` follows its scheme |
| `test/test_plugin_help_guide_seam.py` | help page and tour are there and are drawn |
| `test/test_plugin_dependencies.py` | `requires` and `optional_requires` say what the code imports |
| `test/test_no_input_file_dialogs.py` | input comes from the Datasets workspace, not from a file dialog |
| `test/test_tooltips.py` | every control has a tooltip |
| `test/core/test_plugin_cli_robustness.py` | the `csc` contract |
| `test/e2e/test_click_all_plugins.py` | the plugin opens without a screen and its controls, tooltips and tour work |

## Checklist

- [ ] `manifest.json` is valid.
- [ ] `__init__.py` imports nothing heavy.
- [ ] The window is `gui/app.py` with a `view.json`; every control has a `description`.
- [ ] `gui/help.md` and `gui/guide.json` are there, and the tour was walked.
- [ ] The window reaches the computation only through the client.
- [ ] Input comes through `accepts` with `from_workspace`; results go back with `register_result`.
- [ ] `requires` and `optional_requires` say what the code imports.
- [ ] Tests for `core/`, the manifest and the window.
- [ ] `pixi run docs-plugins` made the reference page of the plugin.
