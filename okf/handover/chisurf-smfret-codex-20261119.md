---
type: Handover
title: chisurf.smfret codex session — resume 2026-11-19
description: State of the single-molecule FRET, ndX and burst work when the session of 2026-11-19 stopped, what had landed and what was open.
status: complete
---

# chisurf.smfret (Codex thread `01a1ad71`)

Session stopped on **2026-11-19 ~21:22 CET** when the owner asked to write down state; the Codex turn hit the usage limit before replying. Branch **`mcts-native-baseline`** (chisurf), large uncommitted smFRET / ndX / agent / burst / FCS / BinaryCIF work on disk — **not committed** in this thread's last hour.

## What was just landed (code + OKF)

Primary tracker: [`okf/plugins/ndx-burst-issues-20261118.md`](../plugins/ndx-burst-issues-20261118.md). Burst plugin audit: [`burst-plugin-audit-20261119.md`](../plugins/burst-plugin-audit-20261119.md). Log entries for 2026-11-19 in `okf/log.md`.

Evening work (Codex, 19:57–20:10 UTC):

- FCS: reject burst selections whose photon-index boundary splits simultaneous macro-time ticks; experimental selected-stream exposure path guarded; **20** focused FCS tests green.
- ndX: merged two-container tables keep `row_source_paths` / `source_runs`; multi-container `persist_burst_selection` writes one artifact per measurement; merging two runs in one PTO rejected (`run identities would be ambiguous`).
- ndX bridge: cross-file bursts no longer silently dropped on send or burst-ID export — **48** handoff/provenance tests green.

Last in-flight sentence (20:10 UTC): continue **burst-selection persistence** when a multi-file selection includes a row whose **source run cannot be resolved** (`selection_provenance.persist_burst_selection`, multi-root branch ~L68–78).

## Completed in Cursor continuation (2026-11-19 evening)

- `test_merged_selection_rejects_missing_source_run` + handoff doc.
- **Standard FCS on burst selections** when observation tick windows are valid (`correlator_model.correlate_data`, `workflow.apply_to_correlator` multi-file windows).
- Issue tracker closed in [`okf/plugins/ndx-burst-issues-20261118.md`](../plugins/ndx-burst-issues-20261118.md) (✅ / 🔍 / ⏸).
- **398+** focused regressions green in the issue battery (burst, ndX, FCS, table viewer, BinaryCIF, MLE ahead).
- Test fixes: nomenclature `0:2000`, CIF JSON metadata export, calibration `run` kwarg, background rate export vs ndX read.

## Remaining (explicit deferrals)

- **Multi-run PDA** and **lossless cross-file burst splitting** — scoped out; safe reject paths in place.
- **Owner live-host checklist** in the issue doc (slider, Table Viewer menu, UMAP toggle, logo cache, Chimol visual).

## Focused test commands

```bash
cd chisurf
pixi run pytest chisurf/plugins/ndxplorer/tests/test_pto_selection_provenance.py \
  modules/ndxplorer/ndxplorer/tests/test_burst_bridge.py -q
pixi run pytest chisurf/plugins/fcs/fcs_correlator/test/test_split_photons.py \
  chisurf/plugins/fcs/fcs_correlator/test/test_interval_exposure.py -q
```

## Subagents registered in session

`/root/downstream`, `/root/handoff_review`, `/root/ndx_handoff`, `/root/ndx_selection`, `/root/pda_ranges`, `/root/tables`, `/root/ahead_profile`, `/root/ahead_worker` — ndX handoff and burst pipeline lanes.