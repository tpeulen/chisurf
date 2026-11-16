---
type: Plugin Reference
title: Burst cleanup & PDA
description: Burst cleanup (Tukey fences on photophysics and multi-molecule quantities, the SVA flag) and burst-wise PDA of the cleaned stoichiometry selection, saved as a ChiSurf session.
resource: chisurf/plugins/burst/burst_pda/
tags: [reference, plugins, burst-pda, spectroscopy, single-molecule]
anchor: plugin-burst_pda
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-burst_pda)=
# Burst cleanup & PDA

Burst cleanup (Tukey fences on photophysics and multi-molecule quantities, the SVA flag) and burst-wise PDA of the cleaned stoichiometry selection, saved as a ChiSurf session.

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `burst_pda` |
| Menu path | not in the menus (opened from a hub or another tool); display name Spectroscopy → Single-Molecule → **Burst cleanup & PDA** |
| Categories | Spectroscopy, Single-Molecule |
| Version | 1.0.0 |
| Surfaces | cli, emtk |
| State namespace | `burst_pda` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Burst run

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Run | `run_name` | str |  |  | The burst run (container / run). Inside a pipeline: the run the burst search wrote. |

### Selection

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| S from | `s_lo` | float |  | -0.5 … 1.5 (step 0.05) | Lower edge of the S selection: the doubly labelled population. |
| to | `s_hi` | float |  | -0.5 … 1.5 (step 0.05) | Upper edge of the S selection. |
| Only the bursts the cleanup kept | `use_cleanup` | bool |  |  | Restrict the selection to the keep mask of the Burst cleanup step (&lt;run>/cleanup). Without a stored cleanup every burst of the S window is used. |

### Cuts

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| \|T_GX − T_RR\| | `cut_tgx_trr` | bool |  |  | Mean macro time of the donor-excited minus the acceptor-excited photons: an acceptor that bleaches or blinks during the burst shifts the two apart. |
| ALEX-2CDE | `cut_alex_2cde` | bool |  |  | Kernel-density burst-dynamics filter of the two excitation streams (computed and stored when the run has none): acceptor photophysics. |
| Photons per burst | `cut_photons` | bool |  |  | Fence on log N: the bright tail (aggregates, several molecules at once). |
| Duration | `cut_duration` | bool |  |  | Burst duration: the same multi-molecule tail in time. |
| SVA flag | `cut_sva` | bool |  |  | Remove the bursts outside the SVA static region (their window-S SD is above the 99 % bound of static simulations with their own window photon numbers): S changed inside the burst. SVA is computed and stored when the run has none. |
| Fence k (× IQR) | `fence_k` | float |  | 0.5 … 10.0 (step 0.25) | The fence factor: Q3 + k IQR. 1.5 is Tukey's; larger keeps more. |

### Windows

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Window T | `window_ms` | float |  | 0.05 … 100.0 (step 0.25) | Observation time of a PDA window. Background per window is rate × T. |
| Fold ALEX alternation | `fold_alternation` | bool |  |  | µs-ALEX: cut the windows on the folded clock (the two laser half-periods overlaid), so every window of real length T holds the same donor-excitation time instead of two or three half-periods depending on where it starts. T stays in real time; recorded with the result. No effect on PIE data. |
| Photons from | `min_photons` | int |  | 1 … 1000 | Fewest photons (green + red) a window needs. |
| to | `max_photons` | int |  | 2 … 2000 | Most photons a window may have (the size of the S1S2 matrix). |

### Model

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| States | `states` | str |  |  | Numbers of Gaussian distance states to fit, comma separated (1,2,3): one fit each, compared by reduced chi-square. |
| R0 | `r0` | float |  | 0.0 … 200.0 (step 0.5) | Förster radius. 0: the one stored with the accurate-FRET calibration. |

## Source

- Plugin package: `chisurf/plugins/burst/burst_pda/`
- Manifest: {src}`chisurf/plugins/burst/burst_pda/manifest.json`
- UI spec: {src}`chisurf/plugins/burst/burst_pda/gui/cleanup.view.json`
- UI spec: {src}`chisurf/plugins/burst/burst_pda/gui/pda.view.json`
