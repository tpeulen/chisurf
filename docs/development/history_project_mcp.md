---
type: Development Note
title: Actions and the history
description: How a change of the session is made through a named action, how it is written to the history, and how the history is saved with a project.
tags: [development, actions, history, project]
audience: developer
---

# Actions and the history

A change of the session that a user can make (load a dataset, add a fit, set
a parameter, save a project) is a **named action**. A window, a macro, the
console and an outside program all call the same action. The action does the
work and writes one event to the **history**. The history is saved with the
project.

## Where the code is

| Part | File |
|---|---|
| `@action`, `dispatch`, `is_dispatching` | `chisurf/core/actions/_decorator.py` |
| `ActionSpec`, `ActionRegistry`, `ActionDispatcher`, the catalogue | `chisurf/core/actions/_infra.py` |
| The actions | `chisurf/core/actions/dataset_actions.py`, `fit_actions.py`, `model_actions.py`, `parameter_actions.py`, `project_actions.py` |
| `OperationHistory` | `chisurf/history/core.py` |
| State of the session at a place in the history | `chisurf/history/projection.py`, `chisurf/history/replay.py` |
| History in a project file | `chisurf/core/project/history.py` |

## Write an action

```python
import typing

from chisurf.core.actions._decorator import action


@action("dataset.remove", schema={"dataset_indices": list})
def remove_datasets(dataset_indices: typing.List[int]):
    """Remove datasets by index."""
    ...
```

The decorator puts the function into the registry under its name. Its
arguments:

| Argument | Meaning |
|---|---|
| `name` | the name, words joined by dots: `"parameter.value"` |
| `schema` | the keys the payload must have, each with its type (`None`: any type) |
| `replayable` | the action can be run again from the history |
| `debounce_ms`, `debounce_keys` | equal calls within this time (ms) count as one; the keys say which payload values make two calls equal |
| `side_effect_class` | `"state"`, `"execution"` or `"diagnostic"` |

Rules:

* One action for one thing the user does. A second way to do the same thing
  calls the same action.
* An action takes plain values (numbers, text, lists, dictionaries), so that it
  can be written to the history and sent from another program.
* A dataset, fit or parameter is named by its UID where the action has one. A
  list index changes when the list is sorted.

## Call an action

```python
import chisurf
import chisurf.core.actions

chisurf.core.actions.dispatch("dataset.remove", {"dataset_indices": [0]})
chisurf.action_execute("fit.run", {"fit_index": 0})
```

Both go through the `ActionDispatcher`. It checks the payload against the
schema, joins equal calls within the debounce time, runs the function and
writes the event. A name may be written with dots or with underscores
(`dataset.remove`, `dataset_remove`); the registry finds the same action.

A call of the decorated function itself (`remove_datasets([0])`) takes the
same way: the decorator sends it through the dispatcher.

## The catalogue

`chisurf.action_catalog()` returns every action as a dictionary with the keys
`name`, `schema`, `replayable`, `debounce_ms`, `debounce_keys` and
`side_effect_class`. The action `action.catalog.export` and the macro
`chisurf.macros.export_action_catalog` write it to a JSON file. A program that
steers ChiSurf from outside reads the catalogue to learn what it can call.

A name begins with the thing the action changes: `dataset.`, `fit.`, `model.`,
`parameter.`, `project.`, `experiment.`, `setup.`, `app.`, `action.`.

## The history

`chisurf.history` is the `OperationHistory` of the session. An event is a
dictionary with `event_id`, `timestamp`, `action_type`, `summary`, `payload`,
`source_uid` and `target_uid`.

| Call | What it does |
|---|---|
| `record(action_type, summary, payload, ...)` | add an event |
| `list_events()`, `tail(n)` | read the events |
| `subscribe(callback)` | be called with every new event |
| `step_target(direction)`, `navigate(index)` | go one step back or forward, or to an event |
| `export_state()`, `import_state(state)` | take out and put back the whole history |
| `save_jsonl(filename)`, `load_jsonl(filename)` | write and read the events as a file |

The window shows the events in its log and steps through them with Undo and
Redo.

`chisurf.history.projection.build_target_state` gives the state of the session
at one event: which datasets and fits exist, the values of the parameters, the
fit ranges, the detector setup and the models. It is a `DomainState` of plain
dictionaries.

## The history in a project

Saving a project writes the history with it. The project carries the entries
`history_state` (the whole history) and `history_events` (the events alone).
Loading checks both against each other before anything in the session
changes; a project whose history does not fit is refused. The events of the
history and the action catalogue do not count for the fingerprint that says
whether a project has unsaved changes (`chisurf/core/project/lifecycle.py`):
saving and loading change them.

## Tests

`test/history/` tests the history, how it is saved and how actions write to
it. An action is tested without a window: call `dispatch`, then read the
session and the last event of `chisurf.history`.
