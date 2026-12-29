---
type: Development Note
title: The server and the Python interface
description: How the ChiSurf window, scripts and other programs reach one session through the JSON-RPC server, the client and the API facade.
tags: [development, server, rpc, api]
audience: developer
---

# The server and the Python interface

A ChiSurf session (datasets, fits, models, parameters, project) lives in a
server. The window, a script and another program all reach it the same way:
they send JSON-RPC 2.0 requests and hear events. This page says where the
parts are and how to use them. The method names are listed in
[Architecture](architecture.md); the server also lists them itself
(`meta.methods`).

## Who talks to whom

```text
window (chisurf/emtk)            script, notebook, other program
        |                                     |
   ChiSurfAPI (mode "server")           ChisurfClient
        |                                     |
        +------------ JSON-RPC 2.0 -----------+
                          |
                   ChiSurfServer
        ServiceDispatcher -> services -> SessionState
                          |
                      EventBus -> subscribers
```

* The window starts its own server on a thread of the same process
  (`chisurf/emtk/session.py`), on free loopback ports. It calls the server
  through `ChiSurfAPI(client=..., mode="server")` and hears its events through
  `chisurf.core.server_events.ServerEventSubscriber`. It reads no session
  object directly.
* A server without a window is started from the command line (below).
* The browser version has no sockets. There the same dispatcher answers in the
  page through `chisurf/server/transport/in_process.py`.

## The parts of the server

| Part | File | What it does |
|---|---|---|
| Server | `chisurf/server/app.py` | `ChiSurfServer`: owns the dispatcher, the event bus and the transport |
| Dispatcher | `chisurf/server/dispatcher.py` | `ServiceDispatcher`: maps a method name to a service function |
| Method table | `chisurf/server/server_methods.json` | the RPC name of every core method and the service function behind it |
| Services | `chisurf/server/services/` | the functions that do the work: datasets, fits, models, model sections, parameters, projects, session, plots, graph, bursts, PDA, detector setups, FLR, code editor, agent, log |
| Session | `chisurf/server/session.py` | `SessionState`: the datasets, fits and project of this server |
| Events | `chisurf/server/eventbus.py` | `EventBus` (ZMQ PUB) and `InProcessEventBus` |
| Jobs | `chisurf/server/jobs.py` | `JobManager`: work that runs longer than one request |
| Transport | `chisurf/server/transport/` | `zmq.py` (REQ/REP and PUB/SUB sockets), `in_process.py` (no socket) |

A plugin adds its own methods: its manifest names a function under
`entrypoints.services`, and the server calls it with the dispatcher at start
(see [Plugins](plugin_architecture.md)).

## Start a server without a window

```bash
python -m chisurf.server --cmd-port 8765 --pub-port 8766 --host 127.0.0.1 --log-level INFO
```

`--cmd-port` is the request socket, `--pub-port` the event socket. The server
binds to the loopback address by default. It has no login: bind it to another
address only on a network you trust.

## Call the server from Python

```python
from chisurf.core.api._client import ChisurfClient, RemoteError

client = ChisurfClient(cmd_port=8765, pub_port=8766)
client.connect()
try:
    print(client.ping())
    for row in client.list_datasets():
        print(row)
    client.call("fit.run", {"fit_index": 0})
except RemoteError as error:
    print(error)
finally:
    client.close()
```

* `client.call(method, params)` sends any method by its RPC name.
* Every method of `chisurf/server/client_methods.json` is also a Python method
  of the client. The dots of the RPC name are two underscores:
  `dataset.load` is `client.dataset__load(...)`, `fit.run` is
  `client.fit__run(...)`.
* Short names exist for the common calls: `list_datasets`, `get_dataset_info`,
  `remove_datasets`, `clear_datasets`, `list_fits`, `get_fit_info`, `run_fit`,
  `remove_fits`, `clear_fits`, `save_project`, `load_project`,
  `get_project_info`, `list_methods`, `ping`.
* `client.subscribe(topic, callback)` calls `callback` for every event whose
  topic starts with `topic`.

## The API facade

`chisurf.core.api.ChiSurfAPI` is the one interface for code inside ChiSurf
(the window, macros, plugins). It has the same calls in three modes:

| Mode | Where a call goes |
|---|---|
| `"server"` | to the server, through the client it was given |
| `"local"` | to the objects of this process |
| `"hybrid"` | to the server where a client is set, else to this process |

The window uses `"server"`. A tool that needs its own connection gets one with
`chisurf.core.api.fitting_client.install_fitting_client`.

## Proxy objects

Code written for objects (`fit.model.parameters_all`, `fit.data.name`) can run against
a server without a change. `chisurf/core/api/_proxies.py` has one class per
object. Each reads its values from the server when asked and sends an RPC call
when changed:

| Class | Stands for | Calls that change the server |
|---|---|---|
| `DatasetProxy`, `DataProxy` | a dataset and its curve | none |
| `FitProxy` | a fit | `run`, `save`, `update`, `set_result_idx`, `set_dataset`, `model_finalize`, `model_set_parse_function` |
| `ModelProxy` | the model of a fit | none |
| `ParameterProxy` | one fitting parameter | `set_value`, `set_fixed`, `set_bounds`, `set_bounds_on`, `link_to`, `unlink` |
| `ProxyDatasetList`, `ProxyFitList` | `chisurf.imported_datasets`, `chisurf.fits` | `remove`, `pop`, `clear` |

`install_proxies(client)` puts the two lists in place of `chisurf.fits` and
`chisurf.imported_datasets`. A proxy is found by its UID, so it stays valid
when the order of the fits changes.

## Events

The server publishes an event after a change of the session. A topic is a
dotted name. A subscriber names a prefix: `"fit."` gets every fit event.

| Topics | Sent when |
|---|---|
| `dataset.added`, `dataset.removed`, `dataset.cleared` | the list of datasets changes |
| `fit.created`, `fit.removed`, `fit.cleared`, `fit.reordered`, `fit.selected` | the list of fits or the selected fit changes |
| `fit.ran`, `fit.updated`, `fit.result_idx_changed` | a fit has new results |
| `fit.dataset_changed`, `fit.mask_changed` | the data or the fit range of a fit changes |
| `fit.group.member_added`, `fit.group.member_removed`, `fit.group.member_selected`, `fit.group.parameters_linked` | a global fit changes |
| `model.state.changed`, `model.component.added`, `model.component.removed` | a model changes |
| `session.restored` | a saved session is put back |

The topics a method sends are named in its entry of `server_methods.json`
(`events`). `test/server/test_event_topic_contract.py` fails when a service
sends a topic that no entry names, and the other way round.

A window redraws from events. It does not ask in a loop.

## Errors

A service function returns a dictionary. With `"ok": true` the transport sends
its content as the JSON-RPC `result`. With `"ok": false` the transport sends a
JSON-RPC `error`:

```json
{
  "jsonrpc": "2.0",
  "id": 7,
  "error": {
    "code": -32004,
    "message": "fit not found",
    "data": {"error_code": "NOT_FOUND", "exception_type": null}
  }
}
```

| `error_code` | `code` | Meaning |
|---|---|---|
| `NOT_FOUND` | -32004 | the named dataset, fit or parameter does not exist |
| `INVALID_INPUT` | -32005 | a parameter of the call is missing or wrong |
| `INVALID_STATE` | -32006 | the call is not possible in the present state |
| `OPERATION_FAILED` | -32007 | the work started and failed |
| (an exception) | -32603 | the service function raised |

A service makes such a result with `service_error` of
`chisurf/server/services/__init__.py`. The client raises `RemoteError` for a
JSON-RPC error and for a failed connection (`TRANSPORT_ERROR`).

## Long work

A call that takes long returns a job id at once and the work runs in the
`JobManager`. The caller asks for the state or hears the events:

| Start | State or result | Stop |
|---|---|---|
| `fit.sample.start` | `fit.sample.status` | `fit.sample.cancel` |
| `fit.parameter_scan.start` | `fit.parameter_scan.result` | `fit.parameter_scan.cancel` |

## Rules for new code

* A service function takes a dictionary of plain values and returns one. It
  imports no window code.
* A new core method gets a line in `server_methods.json`; a method the client
  should offer by name also gets a line in `client_methods.json`.
* A change of the session is followed by an event.
* A window calls the API and redraws from events.

## Tests

`test/server/` tests the dispatcher, the services, the two transports, the
client and the proxies. `test/server/test_rpc_method_names.py` checks that an
operation has one RPC name, `test/server/test_service_module_contract.py`
that the service modules of the method table exist and name no function
twice.
