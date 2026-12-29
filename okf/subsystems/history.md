---
type: Subsystem
title: Operation History
description: Record of user and scripted actions with the scientific state of every step, also written to the MMFDB provenance store.
resource: chisurf/history/
tags: [history, core, provenance]
timestamp: '2026-12-29T00:00:00Z'
---

# Scope

`chisurf/history/` records every traceable state change as an ordered event log
and restores the scientific state of any step (undo and redo).

| Module | Role |
| --- | --- |
| `core.py` | `OperationHistory` — the event log, its subscribers, the cursor and the states it restores |
| `science.py` | A project as a detached, comparable record: what one step restores |

The package name doubles as the history of the process: `chisurf.history` passes
every name it does not define on to the `OperationHistory` it holds.

# Recording

State changes call `record_action(...)`
(`chisurf/core/actions/_infra.py`), which forwards to `cs.history.record(...)`.
So macros, the [action layer](/architecture/action-layer.md), and GUI clicks all
produce identical events `{action_type, summary, payload, source_uid,
target_uid}`. `suppress_recording()` guards against recording while a step is
restored.

**Open (2026-12-29):** the log holds at most 10,000 events; the next `record` raises
"History event limit reached". `compact_history(keep_recent)` drops the oldest steps, and
nothing calls it. The shell should offer it or call it.

**Open (2026-12-28):** an action whose macro records itself gives two rows of the same name in
`cs.history` and in the MMFDB event log, for example `dataset.group`. No result and no undo step
depends on it: the window's undo has its own history (`chisurf/emtk/shell_session.py`). The dispatcher
should take the summary and the payload from what the handler returns, and the macros should stop
recording.

# Undo and redo

- `configure_science(capture, publish)` binds the owner of the session. From then on each
  recorded event keeps the whole science after it (`science.encode_science`).
- `navigate(index)` publishes the state of a step through the same transaction that opens a
  project, and moves the cursor only when the owner acknowledged it.
- `step_target(direction)` finds the next stop: a recompute (`side_effect_class` `derived`)
  belongs to the step before it.
- `export_state` / `import_state` are the form in which a project file holds the history. Its
  field `checkpoints` is always empty.

# Audit contracts

`test/history/test_action_history_audit.py` pins three rules:

- **Catalogue consistency** — a `side_effect_class == "state"` action is replayable; a
  non-replayable one is `execution` or `diagnostic`. (`fit.mask_set` was state but
  non-replayable; it is replayable now.)
- **Recorded names resolve** — every action-type literal reaching `record_action` at the
  direct call sites (including through a same-module wrapper such as `_record_history`)
  names a registered action via `cs.action_registry.resolve_name`. This registered
  `fit.group_auto_link` and `parameter.prior.set` (both added to the MMFDB
  `_mmfdb_event_log.action_type` enumeration) and moved the agent's `set_parameter` from
  the unregistered `agent.parameter.set` to `parameter.bounds.set` / `parameter.value` /
  `parameter.fixed` rows.
- **Navigable cursor** — with science bound, after `apply_edit` and an audit
  `record("fit.run.finish")` the cursor `can_navigate`. Assert `can_navigate`, not
  `len(events)`: an unchanged-science `record` at a historical cursor *inserts* a row.

`test/project/test_e2e_undo_redo_save_reload.py` runs add fit → edit → fit → undo → redo
→ `storage.save_file` → `load_file` on the real owner and requires equal
`snapshot_fingerprint`.

# Where to pick this up

1. Measure: `pixi run -e test python -m pytest test/history/test_action_history_audit.py
   test/history/test_vocabulary.py -q -p no:cacheprovider` (8 passed 2026-10-10). The
   vocabulary test needs the MMFDB dictionary rows for any new `@action`.
2. Open: the audit reads only the eight `RECORD_SITES` modules; a new direct
   `record_action` caller elsewhere is not audited until it is added there.
3. Open: `record_action` writes the action type verbatim (`fit_mask_set`,
   `parameter_prior_set`); it resolves, but the stored row is not the dotted canonical
   name. Normalising at `record_action` would change persisted rows — decide with the
   history browser/MMFDB projection owners.

# Durable projection into MMFDB ([PRD-43](/prds/prd-43.md))

The in-memory list is authoritative for the live session; each event is also
**best-effort** persisted to the [MMFDB](/architecture/mmfdb.md) durable event log:

- `OperationHistory._persist_event` → `chisurf.core.mmfdb.event_log.append_event`
  (into `mmfdb_event_log`). This is a no-op without a database, so history works
  identically offline (local mode).
- `list_events(source="mmfdb")` reads the durable log back; `source="memory"`
  (default) returns the live view. `action_type` values use the dotted MMFDB
  vocabulary (`core.dictionary_name`).

Per [PRD-43](/prds/prd-43.md) the GUI history browser is a **projection over
MMFDB** rather than a parallel store, aligning session history with the
provenance DAG.

See also: [overview](/overview.md), [Core](/subsystems/core.md),
[macros & CLI](/subsystems/macros-cli.md), [server](/architecture/server.md).
