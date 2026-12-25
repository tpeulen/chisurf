---
type: Plugin Reference
title: Burst MLE
description: Maximum likelihood lifetime analysis for single-molecule burst data.
resource: chisurf/plugins/burst/burst_mle_analysis/
tags: [reference, plugins, burst-mle-analysis, spectroscopy, single-molecule]
anchor: plugin-burst_mle_analysis
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-burst_mle_analysis)=
# Burst MLE

Maximum likelihood lifetime analysis for single-molecule burst data.

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `burst_mle_analysis` |
| Menu path | not in the menus (opened from a hub or another tool); display name Spectroscopy → Single-Molecule → **Burst MLE** |
| Categories | Spectroscopy, Single-Molecule |
| Version | 1.1.0 |
| Surfaces | emtk, services |
| State namespace | `burst_mle_analysis` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Burst files

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Fit model | `fit_model` | choice |  | choices: `fit_model_choices` | Registered tttrlib lifetime estimator used by the preview and every detector's batch fit. Fit23 measures a single lifetime with anisotropy, Fit24 a bi-exponential decay, and Fit25 selects among four fixed candidate lifetimes. Each model retains its start values and fixed flags. |

### Detector and window

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Detector | `current_detector` | choice |  | choices: `detector_names` | The detector (colour) whose decay is shown and fitted. Define detectors in the Detector setup tab. |
| Polarization resolved | `polarization_resolved` | bool |  |  | Fit parallel and perpendicular detection separately. Off: combine the detector channels into one scalar lifetime observation with no anisotropy or rotational correlation parameters. A single detection channel always uses the scalar fit. |
| Current file | `current_file` | int |  | 0 … 100000 | Index of the burst file whose decay is shown (0 is the first). |
| Window start [bin] | `micro_time_start` | int |  | 0 … 100000 | First micro-time bin of the fit window, in bins of the setup's micro-time binning. Drag the green line or type it; until set, the window is the detector's gate. It may reach past the gate. |
| Window stop [bin] | `micro_time_stop` | int |  | 1 … 100000 | Micro-time bin after the last bin of the fit window. Leave out the noisy tail. Until set, the window is the detector's gate; it may reach past the gate. |
| Min photons | `min_photons` | int |  | 2 … 100000 | A burst with fewer photons in the fit window is not fitted (its lifetime is left empty). |

### Measured IRF and background

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| IRF: one for all | `irf_one_for_all` | bool |  |  | The IRF files serve every detector; each detector reads its own channels from them. Off: files are set for the selected detector only. |
| Background: one for all | `bg_one_for_all` | bool |  |  | The buffer files serve every detector; each detector reads its own channels from them. Off: files are set for the selected detector only. |
| Save VV/VHs | `save_vv_vhs` | bool |  |  | Write the VV and VH histogram of every IRF or background file beside it (&lt;file>_&lt;channels>.dat) when it is read. |

### IRF from

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| irf_from | `irf_from` | choice |  | choices: `irf_from_choices` | Where the IRF of this detector comes from. Auto is right for a typical run: the reference dye, else the IRF measurement, else the photons outside the bursts, else an estimate from the data. A choice whose measurement is missing is greyed. |

### H2MM states

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Split by H2MM state | `split_by_state` | bool |  |  | Fit each burst once more per H2MM state (Tau S0 (G\|G) ... beside Tau (G\|G)), after a fit of each state's decay pooled over the measurement, whose lifetime also starts the per-burst fits. Needs an H2MM run of this burst folder. |
| State min photons | `state_min_photons` | int |  | 1 … 100000 | A burst's state with fewer photons in the window is not fitted (its columns stay empty). |

### Fit options

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| 2I*: P+2S | `p2s_twoIstar` | bool |  |  | Score the rotation-free sum P + 2S with its exact likelihood (Maus et al. 2001) instead of the default global VV/VH likelihood. Not available with PhotonMLE, which has only the global likelihood. |
| BIFL scatter | `BIFL_scatter` | bool |  |  | Soft BIFL. With a background rate (Background from the rate) it is the background count prior of fit23; without one, fit23's historical term, which weighs a single photon. Not available with PhotonMLE: Background from the rate alone sets its prior. Off by default. |
| Background from the rate | `background_prior` | bool |  |  | Hold a free background fraction at the background the rate predicts: the burst's background photons are Poisson with mean rate x burst duration (fit23 and PhotonMLE). The rate is the buffer's when one is attached, else the burst pipeline's background estimate. Without it the fraction trades off against the lifetime when the background looks like fluorescence (free dye), and r Scatter rises past r0. The burst table records the expected background per burst. On by default. |
| Background from burst duration | `duration_background` | bool |  |  | Experimental: use the measured buffer rate and first-to-last selected-photon duration in the PhotonMLE likelihood. Requires a buffer measurement and a free background fraction. Assumes a stationary Poisson rate; burst-search selection and rate uncertainty are not yet modeled. |
| Opt iterations | `opt_iterations` | int |  | 5 … 999 | Number of fits the Opt button may spend searching the VH shift, sub-bin shifts, IRF window and IRF thresholds for the lowest 2I*. |

### Burst

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Burst | `nav_burst` | int |  | 0 … 100000000 | Index of the burst shown in the inspected-burst plot (all bursts of all loaded files). |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `burst_mle.workflow.prepare` | no | Resolve MLE burst files and channel definitions from workflow context. |
| `burst_mle.contract.describe` | no | Return the Burst MLE workflow contract. |

## Theory and workflow

- **Theory** — [TCSPC: fluorescence-lifetime fitting](/concepts/tcspc_lifetime.md)
- **Workflow** — [Fluorescence lifetime from photon bursts](/guides/21_lifetime_from_bursts.md), [ns-ALEX / PIE: FRET, stoichiometry and lifetime together](/guides/32_nsalex_lifetime.md)

## Source

- Plugin package: `chisurf/plugins/burst/burst_mle_analysis/`
- Manifest: {src}`chisurf/plugins/burst/burst_mle_analysis/manifest.json`
- UI spec: {src}`chisurf/plugins/burst/burst_mle_analysis/gui/mle_native.view.json`
