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

**In ChiSurf:** [Open the tool](chisurf:tool/burst_cleanup) · [load the example](chisurf:example/burst_cleanup) · [guided tour](chisurf:guide/burst_cleanup)

Remove bursts that do not belong to a population although their stoichiometry fits: molecules that bleached or blinked, aggregates, and two molecules at once. Do this before a distribution is fitted (PDA).

## What goes in

A burst run of the Datasets. Quantities it lacks (2CDE, burst variance of *S*) are computed first and stored with it.

## Steps

1. Pick the [burst run](chisurf:tool/burst_cleanup#workspace_input_rows).
2. Set the [range of S](chisurf:tool/burst_cleanup#s_lo) of the doubly labelled molecules.
3. Choose the [cuts](chisurf:tool/burst_cleanup#cut_sva) and the factor k.
4. Press [Clean up](chisurf:tool/burst_cleanup#run).

Each cut removes the bursts above *Q3 + k·IQR* of its quantity (Q3: the value that a quarter of the bursts exceed; IQR: the range that holds the middle half), measured inside the range of S. The usual k is 1.5.

| Cut | What it removes |
|---|---|
| **\|T_GX − T_RR\|** — mean macro time of the donor-excited minus the acceptor-excited photons | acceptor bleaching and blinking during the burst |
| **ALEX-2CDE** (τ = 100 µs) | acceptor photophysics on the burst timescale |
| **Photons per burst** — fence on log N | aggregates and several molecules at once (the bright tail is 7–20× the median) |
| **Duration** | the same multi-molecule tail in time |
| **SVA flag** — outside the SVA static region | bursts whose stoichiometry changes inside the burst (window-S SD above the burst's own static bound; SVA Class 0) |

FRET-2CDE is computed and stored, **not cut**: under conformational dynamics it is the signal. A quantity the run does not have yet (2CDE, SVA) is computed and stored beside the
bursts first.

## Results

The plots show each quantity with its limit as a red line. The result is stored beside the bursts as `<run>/cleanup` — **Cleanup keep** (1/0),
**Cleanup selected**, **|TGX-TRR| (ms)** per burst, the thresholds in its parameters — so the
PDA step, the burst table and ndX read the same mask.

On the command line: `csc burst-cleanup cleanup m.pto/<run>`.

## Problems

- More than about a fifth of the bursts is removed: look at the [plots](chisurf:tool/burst_cleanup#fences) before you go on. The range of S may contain a second population.
- A cut changes the FRET histogram: the removed bursts were not a random part. Report the cuts with the result.

## Learn more

- Introduction: [Introduction to single-molecule burst analysis](/getting_started/intro_bursts.md)
- Theory: [Burst cleanup before a population analysis](/concepts/burst_cleanup.md)
- Theory: [Stoichiometry variance analysis (SVA)](/concepts/sva.md)
- Theory: [FRET-2CDE and ALEX-2CDE](/concepts/burst_2cde.md)
- Guide: [SVA and burst cleanup](/guides/117_burst_sva.md)
- Literature: {cite}`kudryavtsev2012`; {cite}`tomov2012`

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
