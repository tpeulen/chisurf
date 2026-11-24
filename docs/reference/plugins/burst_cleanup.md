---
type: Plugin Reference
title: Burst cleanup
description: 'Burst cleanup: Tukey fences on photophysics and multi-molecule quantities and the SVA flag, stored beside the bursts as a keep mask.'
resource: chisurf/plugins/burst/burst_cleanup/
tags: [reference, plugins, burst-cleanup, spectroscopy, single-molecule]
anchor: plugin-burst_cleanup
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-burst_cleanup)=
# Burst cleanup

Burst cleanup: Tukey fences on photophysics and multi-molecule quantities and the SVA flag, stored beside the bursts as a keep mask.

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `burst_cleanup` |
| Menu path | not in the menus (opened from a hub or another tool); display name Spectroscopy → Single-Molecule → **Burst cleanup** |
| Categories | Spectroscopy, Single-Molecule |
| Version | 1.0.0 |
| Surfaces | cli, emtk |
| State namespace | `burst_cleanup` |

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

### Cuts

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| \|T_GX − T_RR\| | `cut_tgx_trr` | bool |  |  | Mean macro time of the donor-excited minus the acceptor-excited photons: an acceptor that bleaches or blinks during the burst shifts the two apart. |
| ALEX-2CDE | `cut_alex_2cde` | bool |  |  | Kernel-density burst-dynamics filter of the two excitation streams (computed and stored when the run has none): acceptor photophysics. |
| Photons per burst | `cut_photons` | bool |  |  | Fence on log N: the bright tail (aggregates, several molecules at once). |
| Duration | `cut_duration` | bool |  |  | Burst duration: the same multi-molecule tail in time. |
| SVA flag | `cut_sva` | bool |  |  | Remove the bursts outside the SVA static region (their window-S SD is above the static bound (default 95 % quantile) of static simulations with their own window photon numbers): S changed inside the burst. SVA is computed and stored when the run has none. |
| Fence k (× IQR) | `fence_k` | float |  | 0.5 … 10.0 (step 0.25) | The fence factor: Q3 + k IQR. 1.5 is Tukey's; larger keeps more. |

## Source

- Plugin package: `chisurf/plugins/burst/burst_cleanup/`
- Manifest: {src}`chisurf/plugins/burst/burst_cleanup/manifest.json`
- UI spec: {src}`chisurf/plugins/burst/burst_cleanup/gui/cleanup.view.json`
