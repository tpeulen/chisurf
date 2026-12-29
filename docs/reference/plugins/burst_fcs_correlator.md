---
type: Plugin Reference
title: Burst-wise FCS
description: Compute fluorescence correlation functions on a per-burst basis from Burst-ID (.bst) / BUR files.
resource: chisurf/plugins/burst/burst_fcs_correlator/
tags: [reference, plugins, burst-fcs-correlator, spectroscopy, fluorescence-correlation-spectroscopy, correlation]
anchor: plugin-burst_fcs_correlator
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-burst_fcs_correlator)=
# Burst-wise FCS

**In ChiSurf:** [Spectroscopy → Correlation → Burst-wise FCS](chisurf:tool/burst_fcs_correlator) · [load the example](chisurf:example/burst_fcs_correlator) · [guided tour](chisurf:guide/burst_fcs_correlator)

Correlate only the photons of single-molecule bursts, to get the diffusion time of the molecules in a population without the solvent between the bursts.

## What goes in

- A burst run from the [Input section](chisurf:tool/burst_fcs_correlator#workspace_input_rows).
- Channel pairs: from a detector setup or a file with channel pairs, picked the same way, or entered in the table.

[Load example](chisurf:example/burst_fcs_correlator) brings simulated bursts with a known diffusion time.

## Steps

1. Pick the burst run and press **Use selected**.
2. Check the [channel pairs](chisurf:tool/burst_fcs_correlator#pairs). The same channel on both sides gives an autocorrelation, two different ones a cross-correlation.
3. Set **Padding** (ms), the time before and after each burst that is correlated too, and, if needed, the points per cascade (**FCS bins**) and the number of **Cascades**. **Fine grid** also uses the micro times, for lag times below the laser period.
4. Press [Run FCS](chisurf:tool/burst_fcs_correlator#run).
5. Click a row of the [curves](chisurf:tool/burst_fcs_correlator#curves) to see it.
6. Choose the [fit](chisurf:tool/burst_fcs_correlator#fit_mode) and drag the two lines of the [fit window](chisurf:tool/burst_fcs_correlator#fit_min_line).

## Results

- **Simple** fits one diffusing species: $G(\tau) = b + G_0 (1 + \tau/\tau_D)^{-1} (1 + \tau/(S^2\tau_D))^{-1/2}$ with the axial ratio S = 3.5 fixed. It has no term for blinking: start the fit window above the triplet time, a few µs.
- **MaxEnt** gives a distribution of diffusion times instead of one value.
- **None** shows the curve only.

Diffusion times are written to the container of the measurement. They are times, not diffusion coefficients: convert them with the size of your focus in the [Diffusion/Volume Calculator](chisurf:tool/fcs_calculator).

## Problems

- One burst has too few photons for a reliable curve. Compare the average of many bursts, not single values.
- The diffusion time grows with the padding or is close to the burst duration: the curve is cut by the length of the burst. Compare samples only with equal settings.
- The fit crosses the end of the curve or ends below 0: a burst ends when the molecule leaves the focus, so its curve falls faster than the model, and the offset $b$ is free. Read the diffusion time, not the offset, and end the fit window where the curve has reached its base.
- Bursts are selected for being long and bright. Their diffusion time is not that of all molecules in the solution.

## Learn more

- Introduction: [Introduction to fluorescence correlation spectroscopy](/getting_started/intro_fcs.md)
- Theory: [FCS: the correlation curve and its models](/concepts/fcs_correlation.md)
- Guide: [FRET-FCS](/guides/16_fret_fcs.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `burst_fcs_correlator` |
| Menu path | Spectroscopy → Correlation → **Burst-wise FCS** |
| Categories | Spectroscopy, Fluorescence Correlation Spectroscopy, Correlation |
| Version | 1.0.0 |
| Surfaces | cli, emtk, services |
| State namespace | `burst_fcs_correlator` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Correlator

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| FCS bins (B) | `n_bins` | int | 1 … 65535 (step 1) | Number of linear correlation bins per cascade. |
| Cascades | `n_casc` | int | 1 … 64 (step 1) | Number of multi-tau cascades. |
| Fine grid | `make_fine` | bool |  | Use the fine (micro-time resolved) correlation grid. |
| Padding +- (ms) | `padding_ms` | float | 0.0 … 1000000.0 (step 0.5) | Photon time added before and after each burst before correlation. |
| Fold ALEX alternation | `fold_alternation` | bool |  | µs-ALEX data: correlate on the folded clock (the two laser half-periods overlaid), so the curve does not oscillate with the alternation period; lags stay in real time. No effect on PIE/TCSPC data or the fine grid. |

### Fitting

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Mode | `fit_mode` | choice | choices: `fit_modes` | Per-curve fit: none, single-component diffusion, or a MaxEnt distribution of diffusion times. |
| MaxEnt reg (log10) | `maxent_log10_reg` | float | -12.0 … 12.0 (step 0.5) | MaxEnt regularisation strength as log10(reg). Used in MaxEnt mode. |
| τ_D min (ms) | `maxent_td_min` | float | 0.0 … 1000000.0 | Lower diffusion-time bound of the MaxEnt grid (0 = automatic). Used in MaxEnt mode. |
| τ_D max (ms) | `maxent_td_max` | float | 0.0 … 1000000000.0 | Upper diffusion-time bound of the MaxEnt grid (0 = automatic). Used in MaxEnt mode. |
| t_min (ms) | `tmin_fit` | float | 0.0 … 1000000000.0 | Lower correlation-time bound of the fit window (0 = from the start). The left line on the correlation plot drags it. |
| t_max (ms) | `tmax_fit` | float | 0.0 … 1000000000.0 | Upper correlation-time bound of the fit window (0 = to the end). The right line on the correlation plot drags it. |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `burst_fcs.fit_curve` | no | Fit a correlation curve (simple/MaxEnt) per settings. |
| `burst_fcs.fit_diffusion` | no | MaxEnt diffusion-time summary of a correlation curve. |
| `burst_fcs.fit_simple` | no | Single-component diffusion-time fit of a correlation curve. |
| `burst_fcs.correlate_file` | yes | Correlate every burst x pair for one TTTR file. |

## Source

- Plugin package: `chisurf/plugins/burst/burst_fcs_correlator/`
- Manifest: {src}`chisurf/plugins/burst/burst_fcs_correlator/manifest.json`
- UI spec: {src}`chisurf/plugins/burst/burst_fcs_correlator/gui/burst_fcs.view.json`
