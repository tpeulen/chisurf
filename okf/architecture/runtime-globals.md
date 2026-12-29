---
type: Architecture
title: Runtime Globals
description: Process-local globals in chisurf/__init__.py and what to use instead.
resource: chisurf/__init__.py
tags: [globals, state]
timestamp: '2026-12-29T00:00:00Z'
---

# Status

`chisurf/__init__.py` has several process-local globals: the session of this
process, for scripts and the console. State that a server owns is reached
through the API.

| Global | Meaning |
|--------|---------|
| `chisurf.fits` | Process-local list of current fit groups |
| `chisurf.imported_datasets` | Process-local list of imported datasets |
| `chisurf.experiment` | Registered experiment objects keyed by name |
| `chisurf.working_path` | Current working path used by GUI and macros |
| `chisurf.action_dispatcher` | Lazily created `ActionDispatcher` |
| `chisurf.action_registry` | Dispatcher registry for action metadata |

# What to use

New code that needs datasets, fits, parameters, project state, or server
communication should prefer the [API facade](/architecture/api-facade.md)
(`ChiSurfAPI`) or `PluginContext`, not these globals.

The facade does not hold a *copy* of the two list globals: in local
mode its `SessionState` binds `chisurf.fits` and `chisurf.imported_datasets`
themselves, so a mutation through either surface is visible from the other.
Anything reaching for those lists must therefore return the list object, never
a fresh one — a helper that falls back to a literal (`getattr(cs, "fits", None)
or []` on an empty global) silently forks the session in two.

# Citations

[1] [ChiSurf architecture doc](/references/architecture-doc.md)
