---
type: Development Note
title: ChiSurf Software Architecture
description: The source layout of ChiSurf, the layers of the running program and the names of the server methods.
tags: [development, architecture]
audience: developer
---

# ChiSurf Software Architecture

This page says where the parts of ChiSurf are and how they work together in
the running program. If the page and `chisurf/` disagree, the source is right
and the page has a fault.

## Source layout

| Path | What is there |
|------|------|
| {src}`chisurf/__init__.py` | the names of the running session (`chisurf.fits`, `chisurf.history`, ...), logging |
| {src}`chisurf/__main__.py` | start of the program: `python -m chisurf` |
| `chisurf/core/` | data, curves, models, fitting, mathematics, file readers, settings |
| `chisurf/core/actions/` | the named actions and their dispatcher ([Actions and the history](history_project_mcp.md)) |
| `chisurf/core/api/` | `ChiSurfAPI`, the client of the server, the proxy objects |
| `chisurf/core/cli/` | the command `csc` |
| `chisurf/core/dataspec/` | the schemes of `view.json` and `guide.json` ([UI data scheme](ui_data_scheme.md)) |
| `chisurf/core/plugin/` | manifest, discovery, dependencies and hand-off of plugins ([Plugins](plugin_architecture.md)) |
| `chisurf/core/project/` | saving and loading a project |
| `chisurf/emtk/` | the window: the shell, its docks, the fit pages, help and guided tours |
| `chisurf/gui/` | translations (`i18n/`) and pictures (`resources/`) |
| `chisurf/history/` | the history of the session |
| `chisurf/macros/` | functions for scripts and the console |
| `chisurf/plugins/` | the tools that ship with ChiSurf |
| `chisurf/server/` | the JSON-RPC server ([The server and the Python interface](architecture_client_server.md)) |
| `chisurf/startup/` | the stages of the start and the self-test |
| `chisurf/web/` | the version that runs in a browser |
| `build_tools/` | installers, the documentation tools, tools for developers |
| `test/` | the tests |

## The window

Every window is drawn by [emtk](https://github.com/tpeulen/emtk), a toolkit in
a package of its own. A form is an AutoForm `view.json` specification that
emtk draws (`emtk/widgets/view_spec.py`). Hand-written draw code is for what a
specification cannot say: plots, images, canvases.

```bash
python -m chisurf                       # the window
python -m chisurf --size 1400x900       # with this size (px)
python -m chisurf --app acq             # one tool alone in the window
python -m chisurf --screenshot out.png  # draw one frame without a window, then stop
python -m chisurf --self-test           # check the installation without a window
python -m chisurf.emtk --plugin <id>    # one plugin in its own window
python -m chisurf.emtk --list           # the plugins that have a window
```

## Layers of the running program

```text
What the user sees
  chisurf.emtk (shell, docks), chisurf.plugins, chisurf.macros, csc
      |
      v
Interface and actions
  chisurf.core.api.ChiSurfAPI
  chisurf.core.api.context.PluginContext
  chisurf.core.actions (ActionRegistry, ActionDispatcher)
      |
      v
Server
  chisurf.server.app.ChiSurfServer
  chisurf.server.dispatcher.ServiceDispatcher
  chisurf.server.transport (zmq, in_process)
      |
      v
Session and science
  chisurf.server.session.SessionState
  chisurf.core data, models, fitting
```

The shell starts a server on a thread of its own process and talks to it only
through `ChiSurfAPI` in `"server"` mode. A window redraws when the server
sends an event.

## Names of the session

| Name | Meaning |
|--------|---------|
| `chisurf.fits` | the fits of this process |
| `chisurf.imported_datasets` | the datasets of this process |
| `chisurf.cs` | the main window, when there is one |
| `chisurf.experiment` | the experiments by name |
| `chisurf.working_path` | the folder file dialogs start in |
| `chisurf.history` | the history of the session |
| `chisurf.settings` | the settings |
| `chisurf.action_dispatcher`, `chisurf.action_registry` | the dispatcher and the registry of the actions |
| `chisurf.action_catalog()` | every action with its payload scheme |
| `chisurf.action_execute(name, payload)` | run an action by name |

Code that needs datasets, fits, parameters or the project uses
`chisurf.core.api.ChiSurfAPI` or the `PluginContext` it is given, so that it
works the same with a server in another process.

## Server

The server answers JSON-RPC 2.0 requests over ZMQ, or in the same process
without a socket. It imports no window code. Its files are under
`chisurf/server/`:

| Path | What is there |
|------|------|
| `app.py` | `ChiSurfServer` |
| `__main__.py` | `python -m chisurf.server` |
| `startup.py` | start and stop of a server in another process |
| `dispatcher.py` | `ServiceDispatcher`: method name to service function |
| `server_methods.json` | every core method, its service function and its events |
| `client_methods.json` | the methods the client offers by name |
| `burst_consumers.json` | the analyses a selection of bursts can be sent to (`bursts.consumers`) |
| `protocol.py` | JSON-RPC messages, `METHOD_SCHEMAS` |
| `session.py` | `SessionState` |
| `eventbus.py` | `EventBus`, `InProcessEventBus` |
| `jobs.py` | `JobManager` for long work |
| `rpc_logging.py` | `RpcLogWriter`: sends log records to the server (`log.write`) |
| `services/` | the service functions: `datasets`, `fits`, `parameters`, `models`, `model_svc`, `model_sections`, `projects`, `session_svc`, `graph`, `plot_svc`, `bursts`, `pda`, `detector_setups`, `flr`, `code_editor`, `log_svc`, `agent` |
| `transport/zmq.py` | sockets: REP and PUB in the server, REQ and SUB in the client |
| `transport/in_process.py` | the same calls without a socket |

A service function gets the `SessionState` and plain values and returns a
dictionary with `"ok"`. A failure is made with
`chisurf.server.services.service_error()`. The codes are `NOT_FOUND` -32004,
`INVALID_INPUT` -32005, `INVALID_STATE` -32006, `OPERATION_FAILED` -32007.
JSON-RPC's own codes keep their meaning: method not found -32601, invalid
params -32602, internal error -32603.

A result holds plain values only: no Python object of the session, no array
object. A dataset, a fit and a parameter carry a `uid`; a caller compares by
`uid`. Each service module makes the dictionaries it returns
(`services/fits.py::_fit_dto` for a fit); `METHOD_SCHEMAS` of
`chisurf/server/protocol.py` names the parameters and the result of a method.

## Server methods

{src}`chisurf/server/server_methods.json` is the list the server works from;
the table is a copy of its names. `meta.methods` returns the methods of a
running server, `meta.protocol` their namespaces.

| Namespace | Methods |
|-----------|---------|
| `meta` | `meta.methods`, `meta.ping`, `meta.protocol` |
| `dataset` | `dataset.clear`, `dataset.curve_data`, `dataset.get`, `dataset.group`, `dataset.list`, `dataset.load`, `dataset.remove`, `dataset.rename`, `dataset.tag`, `dataset.ungroup` |
| `fit` | `fit.add`, `fit.clear`, `fit.create`, `fit.curve_data`, `fit.derived`, `fit.diagnostics`, `fit.export`, `fit.export_all`, `fit.export_existing`, `fit.get`, `fit.group.add_member`, `fit.group.link_parameters_by_name`, `fit.group.remove_member`, `fit.group.select_member`, `fit.import`, `fit.list`, `fit.mask.set`, `fit.model_search`, `fit.model_search.available`, `fit.parameter_scan.cancel`, `fit.parameter_scan.result`, `fit.parameter_scan.start`, `fit.parameter_snapshot`, `fit.posterior`, `fit.range.auto`, `fit.remove`, `fit.reorder`, `fit.restore_parameters`, `fit.reweight_prior`, `fit.run`, `fit.sample.cancel`, `fit.sample.start`, `fit.sample.status`, `fit.save`, `fit.select`, `fit.set_dataset`, `fit.set_fit_range`, `fit.set_grid_range`, `fit.set_result_idx`, `fit.update` |
| `parameter` | `parameter.get`, `parameter.link`, `parameter.set_bounds`, `parameter.set_bounds_on`, `parameter.set_fixed`, `parameter.set_prior`, `parameter.set_value`, `parameter.unlink` |
| `model` | `model.action`, `model.code.apply`, `model.code.files`, `model.component.add`, `model.component.remove`, `model.curve.set`, `model.curve.unload`, `model.editor`, `model.finalize`, `model.section.call`, `model.set_parse_function`, `model.state.get`, `model.state.set` |
| `project` | `project.info`, `project.load`, `project.save` |
| `session` | `session.clear`, `session.describe`, `session.restore`, `session.snapshot` |
| `graph` | `graph.build`, `graph.build_fits` |
| `plot` | `plot.fit_data` |
| `detector_setups` | `detector_setups.current`, `detector_setups.get`, `detector_setups.list`, `detector_setups.save`, `detector_setups.set_current` |
| `bursts` | `bursts.consumers` |
| `tcspc` | `tcspc.from_bursts` |
| `pda` | `pda.from_bursts` |
| `pch` | `pch.from_bursts` |
| `flr` | `flr.analysis.update`, `flr.export`, `flr.metadata.add`, `flr.metadata.delete`, `flr.metadata.get`, `flr.metadata.set`, `flr.photon_stream.add`, `flr.photon_stream.list`, `flr.probe_types`, `flr.probes` |
| `editor` | `editor.document.apply_edits`, `editor.document.get`, `editor.document.list`, `editor.document.ruff_check`, `editor.document.ruff_fix`, `editor.document.set` |
| `log` | `log.write` |
| (no namespace) | `list_methods` |

A method has one name. `list_methods` has no namespace, so that a client of
any protocol version can ask a server what it offers.

A plugin adds methods of its own: its manifest names a function under
`entrypoints.services` and lists the methods under `rpc_methods`. The server
calls the function with the dispatcher when it starts. These methods are not
in the table.

## Plugins

A tool is a plugin: a folder under `chisurf/plugins/` (or
`~/.chisurf/plugins/` for a user's own) with a `manifest.json`. The manifest
names the window (`entrypoints.emtk`), the command line (`entrypoints.cli`)
and the server methods (`entrypoints.services`). See
[Plugins](plugin_architecture.md).

## Projects

A project is saved and loaded by `chisurf/core/project/` and reached through
the methods `project.save`, `project.load` and `project.info`. A project file
(`.cs.pto`) holds the datasets or their links, the fits with their models and
parameters, and the history.

## Rules

| Rule | Why |
|------------|-----------|
| The sample arrays of a curve are write-locked. Change them in place only inside `with curve.unlocked(...)` | a curve is used by a fit, a plot and several tools at once; a write in place changes the result of all of them |
| `chisurf.server` imports no window code | the server runs without a screen and in other processes |
| One protocol to the server: JSON-RPC 2.0 | one contract for the window, scripts and other programs |
| A result of the server holds plain values and `uid`s | JSON keeps no Python identity and no object behaviour |
| A new window is an emtk app with an AutoForm `view.json` | one look, one way to test, the same form in the browser |
| This page follows the source | a wrong page is worse than none |
