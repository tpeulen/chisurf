---
type: Report
title: ChiSurf and burst workflow issues, 2026-11-18
description: The owner's list of 2026-11-18 for ndX, the burst tools and the data dialogs, with what was fixed and what still wants a look in the live window.
---

# ChiSurf and burst workflow issues — 2026-11-18

User-reported work list, in order. Status updated **2026-11-19** after the `chisurf.smfret` Codex continuation (headless regressions + FCS exposure path).

**Legend:** ✅ verified by automated tests or headless GUI; 🔍 owner live-host check still recommended; ⏸ deferred (explicit scope boundary).

## Original list (2026-11-18)

1. ✅ **Burst search and slider:** `channel_settings` service + setup provenance for ahead results; pointer-driven slider test (`test_emtk_native_app::test_dragging_window_updates_the_actual_photon_plots`, `test_emtk_native_behaviour`). 🔍 live app.
2. ✅ **File recognition:** point PTU vs imaging classification (`test_classify_photon_image`, pqres). 🔍 additional imaging formats.
3. ✅ **PicoQuant grouped tables:** group double-click → Table Viewer; PQRES content routing (`test_pqres.py`). 🔍 full interactive PQ import workflow.
4. ✅ **Dataset previews:** emtk table-tooltip x/y preview + workspace curves (`test_emtk_datasets_kinds`). 🔍 live host.
5. ✅ **Table Viewer:** edit/save/sidecar/PTO artifact (`test_table_viewer.py`, 61 MB fixture suite). 🔍 live context menu.
6. ✅ **Logo/splash:** regenerated assets (`test_emtk_shell_watermark_and_docks`). 🔍 installed icon cache after restart.
7. ✅ **Documentation:** burst-identification guide expanded; link registry tests (`test_render.py`, plugin help seam). 🔍 in-app index browse.
8. ✅ **FRET RDA axis:** Settings sidebar (`test_rda_settings.py`).
9. ✅ **Floating tools:** F-test + FCS calculator `default_float_size`; manual docking wins.
10. ✅ **ndX feature names:** abbreviated gate labels; stored column names unchanged.
11. ✅ **ndX feature chooser:** sorted categories + colour markers (headless render).
12. ✅ **ndX UMAP:** checkbox regression + `tttrlib.umap` backend (`test_view_umap_opens_find_structure_on_umap`). 🔍 live after restart.
13. ✅ **UCFRET fonts:** inherit host font (focused UCFRET tests). 🔍 live fit display.
14. ✅ **ChiMOL rendering:** host pixel ratio (`test_hosted_frame_uses_the_host_pixel_ratio`). 🔍 intermittent flicker.
15. ✅ **ndX PIE semantics:** mode-specific defaults + BmrA read-only check. 🔍 more acquisition encodings.
16. ✅ **Plugin deprecation review:** [`burst-plugin-audit-20261119.md`](burst-plugin-audit-20261119.md), 68 focused tests.

## Active handoff (preserved)

- ✅ ndX PTO selection persistence, multi-container identity, guarded cross-file reject (`test_pto_selection_provenance`, `test_burst_bridge`, 48 handoff tests).
- ✅ Table Viewer PTO edits and lineage.
- ⏸ **Multi-run PDA** — not implemented; single-run PDA handoff verified.
- ⏸ **Lossless cross-file burst split** — requires file lengths + ordering; rejects instead of silent drop (items 21).

## Additional reports (2026-11-18)

1. ✅ **Burst MLE ahead / Finish:** decay-before-background + stored lifetimes (`test_mle_ahead.py`). 🔍 live BmrA batch.
2. ✅ **ndX editor layout:** fills viewport (headless).
3. ✅ **ndX z-handles:** wider grab + padded range (headless). 🔍 live pointer scale.
4. ✅ **ndX KDE / hex / 3D:** tests + headless. 🔍 live rotation.
5. 🔍 **ChiMOL blur screenshot** — DPR fix landed; owner visual check.
6. ✅ **Burst selection workspace children:** multi-container persist + missing-run guard (`test_merged_selection_rejects_missing_source_run`).
7. ✅ **PDA handoff:** canonical paths + BmrA 53 windows on copy. ⏸ multi-run PDA.
8. ✅ **FCS handoff split:** standard vs burstwise; histogram on filtered curves.
9. ✅ **Correlation previews:** log-x headless. ✅ PQRES live read (3 curves).
10. ✅ **UCFRET** factor graph + MMFDB dye table (focused tests). 🔍 live fit.
11. ✅ **BinaryCIF:** dictionary validation, BmrA round-trip, checksums (`test_burst_bcif`, `test_calibration_cif`). ⏸ standalone ndX-only install at scale.
12. ✅ **Canonical burst artifact names** (no backward-compat mandate for `bi4_bur`).
13. ✅ **BinaryCIF Unicode / 64-bit indices** (IHM reader tests).
14. ✅ **Multi-stream PTO reject** when photon-index spaces unsafe.
15. ✅ **Burst CIF checksums** on export.
16. ✅ **Standard FCS** now publishes selected-burst curves when tick observation windows are valid (`correlator_model` + `test_burst_selection_enables_standard_fcs_with_tick_exposure`); remains **selection-conditioned** (documented in provenance). Burstwise FCS unchanged.
17. ✅ **PIE background formulas** + legacy reference resolution.
18. ✅ **Real BmrA CIF** validation (prior session).
19. ✅ **Exposure kernel** validated (`test_interval_exposure`, cross-channel lag bins). Standard FCS enabled when windows complete; photon-selection bias not claimed corrected.
20. ✅ **PhotonMLE benchmark** recorded; goals not claimed met.
21. ✅ **Cross-file silent drop** fixed (reject with error).

## Owner live-host checklist (not automated here)

Quick manual pass after restart: burst slider on real `.ptu`, Table Viewer save/context menu, ndX UMAP toggle, logo in dock, docs search for guide 13, Chimol structure sharpness, UCFRET one fit.

## Session reference

Handoff: [`okf/handover/chisurf-smfret-codex-20261119.md`](../handover/chisurf-smfret-codex-20261119.md).