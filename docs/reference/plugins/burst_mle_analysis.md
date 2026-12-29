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

**In ChiSurf:** [Open the tool](chisurf:tool/burst_mle_analysis) · [load the example](chisurf:example/burst_mle_analysis) · [guided tour](chisurf:guide/burst_mle_analysis)

Fit the fluorescence lifetime, and the anisotropy, of every single burst and detector. A burst has a few hundred photons only; the fit therefore uses the statistics of counted photons (maximum likelihood) and not least squares.

## What goes in

- A burst run of the Datasets.
- The instrument response (IRF): from a reference dye, a scatterer, or the photons outside the bursts.
- The background: from a buffer measurement or from the measurement itself.

[Load example](chisurf:example/burst_mle_analysis) makes 16 bursts of 1000 photons with a lifetime of 2 ns.

## Steps

1. Pick the [burst run](chisurf:tool/burst_mle_analysis#workspace_input_rows) and press **Use selected**.
2. Choose the [Fit model](chisurf:tool/burst_mle_analysis#fit_model) and the [detector](chisurf:tool/burst_mle_analysis#detector).
3. Press [Auto IRF/background](chisurf:tool/burst_mle_analysis#auto) and check [where the IRF comes from](chisurf:tool/burst_mle_analysis#irf_from).
4. Set the [fit window](chisurf:tool/burst_mle_analysis#window_start) and look at the [decay](chisurf:tool/burst_mle_analysis#decay) and its residuals.
5. Press [Fit bursts](chisurf:tool/burst_mle_analysis#toolAction_run) and read the [lifetimes](chisurf:tool/burst_mle_analysis#results).

## What the windows show

Everything in the windows is read from the fit that the engine computed. With no fit they say so; nothing is drawn as a
placeholder.

* **Burst MLE** tab: the **Input** section lists the burst runs of the measurement containers in the Datasets
  workspace (drop a measurement on the ChiSurf window and run a burst search; *Open in…* or dragging rows onto this
  window does the same as **Use selected**), then **Clear**, **Auto IRF/background**, **Fit this decay**, **Fit bursts**,
  **Stop**, **Save results** and **Save settings**; below them the burst-file table, the detector and fit window
  and the editable *Fit parameters* table (start value, fixed flag, fitted value). A change refits the
  current decay. Its last three rows are the detector's time shifts, in Simple mode too: **IRF shift VV** and
  **IRF shift VH** (the IRF against the VV and VH data, bins) and **Shift VV/VH** (the VH decay against the VV decay,
  whole bins). They start at the calibration on the reference dye (hover a row: from which dye, its χ²ᵣ, or "set by
  hand"), fixed; unfixed, the fit refines them within half a bin (one bin). A start you type replaces the calibration
  until **Reset shifts**. **Detector setup** is the shared detector editor. Every finished **Fit bursts** writes its lifetimes
  into the burst run they were fitted from (`<run>/mle G|G`, one row per burst, linked to the run's burst table): ndX
  opens that run with `Tau (G|G)`, `Tau (R|G)`, `Tau (R|R)` beside the burst columns. **Save results** writes them
  again.
* **IRF** tab: one choice, **IRF from** -- **Auto** (the reference dye of Data Selection, else the IRF
  measurement, else the photons outside the bursts, else an estimate from the data), or one of them; a
  source whose measurement is missing is greyed. One line says what the IRF is (details in its tooltip),
  then the IRF and **IRF tool**: it opens the IRF Estimation tool on the same data, and what you estimate
  there comes back here ("IRF tool (tuned)") and is fitted. The IRF's settings are the tool's. With a
  reference dye the IRF's time shift (VV, VH) is calibrated before the fit against it, its lifetime
  fixed to the dye database's; a single-molecule dye measurement is preferred ("shift calibrated").
  `R|G` is recorded by the detectors of `R|R`: it takes `R|R`'s calibration
  on the red dye (G, IRF shape, shifts), the IRF placed at the green pulse by the setup's PIE windows.
  Then the dye itself is fitted with the IRF and the burst model (one amplitude, the setup's G, l1, l2,
  its rotation): the line shows that **reference fit's χ²ᵣ** -- about 1 when the IRF, G and the rotation
  describe the reference -- and ⚠ when the dye asks for another G than the setup has (apply Data
  Selection's G). The IRF tool's **Reference fit** view draws it with its residuals.
* **IRF/BG files** tab (outside Burst Analysis only; in the pipeline the files are Data Selection's): the **Measured IRF** and **Measured background** sections take photon streams from the
  workspace (measured patterns, per detector or *one for all*), **Save VV/VHs**. **Optimize settings** (in the *Burst MLE* tab) searches the
  shifts, IRF window and thresholds for the lowest 2I*; **Save fit** stores a detector's fit settings on the selected
  detector setup. The fit model **Tail fit (single-exp)** fits one exponential to the tail of the VV + VH decay
  (no IRF); it is the start model of `R|G` and `R|R`.
* **Decay and fit**: the micro-time decay of the current file (data), the fitted model, the IRF and the
  background, VV window followed by VH window, on a log axis. IRF and background are scaled to the area of the data for
  display only; their fit weight is the scatter parameter. Under it, on the same x axis, the **weighted residuals**
  (data − model) / √model of each fit window (√data where the model is zero) around a zero line, and in its title
  χ²ᵣ = Σ w.res.² / (bins − free parameters): about 1 and no structure for a good fit.
* **Lifetime table**: one row per detection colour with the number of bursts, the bursts left out (hover the row for
  the reason), and the median and mean of the fitted lifetimes. In the segment-level analysis (split by H2MM state)
  each state has its own rows.
* **Inspected burst**: the micro-time histogram of one burst, a line per detector.

## The model

The start model of the detector `G|G` is PhotonMLE. Like Fit23 (`fit23`, Maus 2001) it fits the lifetime $\tau$, the scatter fraction $\gamma$, the fundamental
anisotropy $r_0$ and the rotational correlation time $\rho$ to the VV and VH decays together; PhotonMLE computes them photon by photon, Fit23 from the histogram of the burst. The
quantity minimised is the likelihood statistic $2I^*$; it is about one per degree of freedom for a good fit. The model
curve is the exponential decay convolved with the IRF, plus the scaled background and the scattered light.

* **rho is free by default** ($r_0$ fixed): fit23 takes it from the decay's steady-state anisotropy (Perrin), so it
  costs no stability; a fixed 1.22 ns fitted the Rh110 reference at $\chi^2_r$ 212, free at 1.21.
* The background's **flat part is the burst decay's own floor** before the prompt (dark counts, afterpulsing of the
  burst photons, uncorrelated light); the rate measured outside the bursts misses the afterpulsing.
* A burst whose fit is no lifetime (too few photons, not converged, a lifetime under half a bin or longer than the
  window, all background) is written as the skipped sentinel and counted under **Excluded** in the table.

* The **IRF** and **background** belong to the setup, not to a burst. The background is the **buffer** of Data
  Selection when there is one (its shape and rate); else the **strict background selection** of the measurement --
  not the photons outside the bursts, which hold molecules below the threshold and the bursts' flanks (a decay), but
  only the stretches away from every burst (margins) whose local count rate stays at the background's level -- when
  its histogram is a background's; else a **flat + scatter model** (the flat level before the prompt, a scatter of
  the IRF's shape), never a decay. Its rate times the time in the bursts is what the plot draws; the fit text and
  the detector line say which it is, how much time the strict selection kept and its rate.
* **Background: 0.2% fitted, 0.6% expected**: two shares of the photons in the fit window. *Fitted* is what the fit
  found (its $\gamma$). *Expected* is the rate of the detector line (kHz, measured outside the bursts or in the buffer)
  times the time inside the bursts. They differ a little in every measurement. An expected share far above the fitted
  one means that the rate holds more than background: bursts that the search missed, or a buffer brighter than the
  sample's.
* The **fit window** is fitted as a window: the model is normalised over the window's bins, not over the period
  with the bins outside it scored as zeros (that would bend the fit).
* The **fit window** is given in micro-time bins after binning. Leave out the empty bins before the prompt and the
  noisy tail.
* A fit whose $\gamma$ ran to its bound is marked as diverged; the displayed model is then clipped and the status line
  says so. Fix $\gamma$ or use a measured IRF.

## Fit23, Fit24 and Fit25

**Fit model** selects PhotonMLE, Fit23, Fit24, Fit25 or the tail fit for both preview and batch. Double-click a parameter's **Start** to edit it; click **Fixed** to hold a fitted parameter. Each model retains its edits in saved settings.

* **PhotonMLE** and **Fit23:** tau, gamma, r0 and rho; one lifetime with polarization.
* **Tail fit (single-exp):** tail_start and tau; one exponential from the channel tail_start on, without IRF.
* **Fit24:** tau1, gamma, tau2, A2 and offset; a two-lifetime mixture. A2 reports the effective second-component amplitude.
* **Fit25:** four fixed candidate lifetimes and gamma. Candidate values are editable but remain fixed inputs; the winner is reported as selected_index (0-based). Its r0 is always 0.38.

Fit26 needs two reference patterns and fit_nexp needs array inputs, so neither is offered here. A completed batch retains its original model and output schema even if you change the selector before saving.

The setup gives the TAC linearization tables (LUT) and the time shifts of the channels; they are applied when the files are read. The timing of the file header is used unless a timing value is typed into the reading fields of **Detector setup**; micro-time values there are in ps and period values in ns. Binning is applied once.

## Results

- **τ** in ns for each burst and detector. With *N* photons its error is at best τ/√N: 10 % for 100 photons. The width of the distribution is therefore no sign of several states by itself.
- **2I\*** near 1 per degree of freedom means that model, IRF and background describe the burst.
- **Excluded** counts the bursts that could not be fitted.

## Problems

- All lifetimes are too short or too long by the same amount: the IRF is shifted. Look at **IRF shift VV** and **IRF shift VH**.
- The line under the IRF says **the dye does not fit, IRF uncertain**: one lifetime and one rotation do not describe the
  reference dye. Check its G factor in Data Selection, or take the IRF from a scatterer measured on the same setup.
- Short lifetimes in dim bursts only: the background is too low or of the wrong shape.
- Bursts of a dye with one lifetime give 2I\* far above 1: the fit window contains the rise of a second pulse, or empty channels.

## Splitting by H2MM state

A burst that changes state has no single lifetime. With **split by H2MM state** every burst is also fitted once per
Viterbi state, and the pooled decay of each state gives the state's lifetime. This needs a run of
[H2MM](chisurf:tool/burst_h2mm) for the same bursts.

## Learn more

- Introduction: [Introduction to fluorescence decays](/getting_started/intro_decays.md)
- Theory: [TCSPC: fluorescence-lifetime fitting](/concepts/tcspc_lifetime.md)
- Guide: [Fluorescence lifetime from photon bursts](/guides/21_lifetime_from_bursts.md)
- Guide: [ns-ALEX / PIE: FRET, stoichiometry and lifetime together](/guides/32_nsalex_lifetime.md)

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

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Fit model | `fit_model` | choice | choices: `fit_model_choices` | Registered tttrlib lifetime estimator used by the preview and every detector's batch fit. Fit23 measures a single lifetime with anisotropy, Fit24 a bi-exponential decay, and Fit25 selects among four fixed candidate lifetimes. Each model retains its start values and fixed flags. |

### Detector and window

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Detector | `current_detector` | choice | choices: `detector_names` | The detector (colour) whose decay is shown and fitted. Define detectors in the Detector setup tab. |
| Polarization resolved | `polarization_resolved` | bool |  | Fit parallel and perpendicular detection separately. Off: combine the detector channels into one scalar lifetime observation with no anisotropy or rotational correlation parameters. A single detection channel always uses the scalar fit. |
| Current file | `current_file` | int | 0 … 100000 | Index of the burst file whose decay is shown (0 is the first). |
| Window start (bin) | `micro_time_start` | int | 0 … 100000 | First micro-time bin of the fit window, in bins of the setup's micro-time binning. Drag the green line or type it; until set, the window is the detector's gate. It may reach past the gate. |
| Window stop (bin) | `micro_time_stop` | int | 1 … 100000 | Micro-time bin after the last bin of the fit window. Leave out the noisy tail. Until set, the window is the detector's gate; it may reach past the gate. |
| Min photons | `min_photons` | int | 2 … 100000 | A burst with fewer photons in the fit window is not fitted (its lifetime is left empty). |

### Measured IRF and background

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| IRF: one for all | `irf_one_for_all` | bool |  | The IRF files serve every detector; each detector reads its own channels from them. Off: files are set for the selected detector only. |
| Background: one for all | `bg_one_for_all` | bool |  | The buffer files serve every detector; each detector reads its own channels from them. Off: files are set for the selected detector only. |
| Save VV/VHs | `save_vv_vhs` | bool |  | Write the VV and VH histogram of every IRF or background file beside it (&lt;file>_&lt;channels>.dat) when it is read. |

### IRF from

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| irf_from | `irf_from` | choice | choices: `irf_from_choices` | Where the IRF of this detector comes from. Auto is right for a typical run: the reference dye, else the IRF measurement, else the photons outside the bursts, else an estimate from the data. A choice whose measurement is missing is greyed. |

### H2MM states

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Split by H2MM state | `split_by_state` | bool |  | Fit each burst once more per H2MM state (Tau S0 (G\|G) ... beside Tau (G\|G)), after a fit of each state's decay pooled over the measurement, whose lifetime also starts the per-burst fits. Needs an H2MM run in the measurement's container. |
| State min photons | `state_min_photons` | int | 1 … 100000 | A burst's state with fewer photons in the window is not fitted (its columns stay empty). |

### Fit options

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| 2I*: P+2S | `p2s_twoIstar` | bool |  | Score the rotation-free sum P + 2S with its exact likelihood (Maus et al. 2001) instead of the default global VV/VH likelihood. Not available with PhotonMLE, which has only the global likelihood. |
| BIFL scatter | `BIFL_scatter` | bool |  | Soft BIFL. With a background rate (Background from the rate) it is the background count prior of fit23; without one, fit23's historical term, which weighs a single photon. Only for Fit23 and Fit25; with PhotonMLE, Background from the rate alone sets the prior. Off by default. |
| Background from the rate | `background_prior` | bool |  | Hold a free background fraction at the background the rate predicts: the burst's background photons are Poisson with mean rate x burst duration (fit23 and PhotonMLE). The rate is the buffer's when one is attached, else the burst pipeline's background estimate. Without it the fraction trades off against the lifetime when the background looks like fluorescence (free dye), and r Scatter rises past r0. The burst table records the expected background per burst. On by default. |
| Background from burst duration | `duration_background` | bool |  | Experimental: use the measured buffer rate and first-to-last selected-photon duration in the PhotonMLE likelihood. Requires a buffer measurement and a free background fraction. Assumes a stationary Poisson rate; burst-search selection and rate uncertainty are not yet modeled. |
| Optimization iterations | `opt_iterations` | int | 5 … 999 | Number of fits **Optimize settings** may spend searching the VH shift, sub-bin shifts, IRF window and IRF thresholds for the lowest 2I*. |

### Burst

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Burst | `nav_burst` | int | 0 … 100000000 | Index of the burst shown in the inspected-burst plot (all bursts of all loaded files). |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `burst_mle.workflow.prepare` | no | Resolve the burst runs and channel definitions from the workflow context. |
| `burst_mle.contract.describe` | no | Return the Burst MLE workflow contract. |

## Source

- Plugin package: `chisurf/plugins/burst/burst_mle_analysis/`
- Manifest: {src}`chisurf/plugins/burst/burst_mle_analysis/manifest.json`
- UI spec: {src}`chisurf/plugins/burst/burst_mle_analysis/gui/mle_native.view.json`
