---
type: Report
title: Burst and integrated-analysis plugin audit
description: Which burst tools the integrated workflow replaces, which stay, and what each still needs before it can go (2026-11-19).
status: active
---

# Burst and integrated-analysis plugin audit — 2026-11-19

## Where to pick this up

1. Open: Once ndX and the integrated burst workflow provide all of Burst Browser's
   gated table and row-selection behavior, compare those workflows against the
   browser tests before retiring its embedded view. Its current hidden GUI is
   still a Burst Analysis step; the whole plugin must not be marked deprecated
   merely because its standalone menu item is hidden.
2. Open: Before retiring BID→Analysis, give Formats a tested, documented API for
   resolving an external `.bid`/`.bst` against its photon stream and writing a
   provenance-linked PTO burst run. The other converter outputs are separately
   available features; neither the normal search nor the current ndX gate is
   equivalent to this import operation.
3. Open: Burst folder export remains the explicit source of ALEX-Suite CSV and historic
   burst-folder outputs. If those formats are eventually retired, deprecate the
   relevant output commands individually; do not remove modern PTO operations.

## Decisions

The `deprecated` manifest flag describes a whole plugin, including its API,
CLI and service entrypoints. Marking an integrated component deprecated while
Burst Analysis itself invokes that component would also incorrectly label the
current workflow. Standalone GUI duplication alone is therefore insufficient
to set that flag. No new whole-plugin deprecations are justified by this audit.
The already deprecated VV/VH Anisotropy Decay plugin retains its existing
documented replacement, the VV/VH G-Factor and reader workflow.

| Plugin(s) | Integrated relationship and decision |
| --- | --- |
| `burst_analysis` | Current integrated pipeline and parent of the embedded analysis steps. Retain. |
| `burst_selection`, `burst_mle_analysis`, `burst_background`, `burst_irf_bg`, `burst_bva`, `burst_browser` | Burst Analysis embeds or depends on these components. Their standalone menu entries are already hidden. Keep the implementations and any declared CLI/services: the pipeline imports or invokes them. |
| `accurate_fret`, `burst_2cde`, `burst_fusion`, `burst_gs`, `burst_h2mm`, `burst_pda`, `burst_sva` | Hidden standalone entries expose distinct calibration, dynamics, burst fusion, kinetic or PDA computations, with CLI/services where declared. They are analysis capabilities, not obsolete copies of burst search. |
| `burst_fcs_correlator` | Burstwise FCS is an independent selected-burst operation and is also the available route while standard FCS selected-interval normalization is guarded. Retain its GUI and service. |
| `bid_to_analysis` | External burst-ID import and scriptable `convert_bid_file` / `convert_many` remain useful and are not provided by the integrated burst search. Retain the GUI and API pending the migration above. |
| `mfd_prepare` | Prepares burst data for 2D MFD and exposes `mfd_prepare.prepare` and a CLI including `fit`. Retain its GUI, service, and CLI; this is not the normal burst workflow. |
| `alex_suite` | Supplies µs-ALEX-specific workflow and titration/stack analysis; legacy CSV export has a converter. PIE and µs-ALEX have different timing semantics, so retain it. |
| `burst_ebfret` | Empirical-Bayes analysis of binned trajectories is distinct from burst search and photon-by-photon H2MM; retain GUI, CLI and services. |
| `fret_check` | The one-action measurement quality check has its own service and decision output. Retain. |
| `burst_folder_export` and `formats` | Explicit converters and format APIs serve import/export and agent/CLI callers; retain. Burstwise import is now provided within Formats, including its GUI, CLI and service rather than as a separate plugin. |

## Evidence and limits

The manifest inventory covers all 20 plugins under `chisurf/plugins/burst`,
plus Formats, Burst folder export and the existing deprecated VV/VH plugin. A
focused 52-test run passed for BID import and PTO lineage, MFD preparation and
CLI, ALEX titration and CSV export, burst-fusion RPC contract, browser container
opening, and burst-selection services. Sixteen additional Formats tests passed
for burst-folder import's plugin and GUI/API/CLI/service surfaces. These checks
establish distinct features and live entrypoints; they do not claim that every
plugin has been exhaustively tested or that all distinct features have a
current command-line interface.
