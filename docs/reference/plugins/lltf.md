---
type: Plugin Reference
title: Lazy Lifetime Analysis
description: Lazy Lifetime Analysis for TCSPC fluorescence decay data.
resource: chisurf/plugins/fluorescence_decay/lltf/
tags: [reference, plugins, lltf, spectroscopy, fluorescence-decay, decay]
anchor: plugin-lltf
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-lltf)=
# Lazy Lifetime Analysis

**In ChiSurf:** [Spectroscopy → Decay → Lazy Lifetime Analysis](chisurf:tool/lltf) · [load the example](chisurf:example/lltf) · [guided tour](chisurf:guide/lltf)

Fit one decay with a sum of exponentials without setting anything by hand: fit range, background, shift of the instrument response and, if you want, the number of lifetimes are chosen by rules. In **VV/VH** mode the tool fits a parallel and a perpendicular decay together and gives the rotation times as well.

## Steps

1. Pick the decay and its IRF in the [Input section](chisurf:tool/lltf#workspace_input_rows), or press [Load example](chisurf:example/lltf).
2. Choose the [mode](chisurf:tool/lltf#mode) and the **Number of Lifetimes**, or let the tool find it with [Find Optimal](chisurf:tool/lltf#Find%20Optimal).
3. Press [Fit](chisurf:tool/lltf#Fit).
4. Look at the residuals in the [Results](chisurf:tool/lltf#Results): they must scatter around zero without a pattern.

## What goes in

The **Input** section lists the decay curves in the workspace: files dropped on
the ChiSurf window are read there, and *Open in…* on a Datasets row (or dragging
the row onto this tool) does the same as picking it here. Select the decay and
its IRF, then **Use selected**: the curve named *IRF* (or *prompt*) is the
instrument response, else the second one picked; a curve named *VH* fills the VH
row of a VV/VH fit. The fitted decay goes back to the workspace as a child of
the decay it was fitted to.

## What it decides for you

1. **Fit range** — from where the rise crosses `start_fraction` of the peak to
   where the counts reach `area` of the total (then back to the last channel
   with `count_threshold` counts).
2. **Background** — the mean of the last `average_window` channels, as a start.
3. **IRF shift** — a grid scan over `irf_time_shift_scan_range`, refined by the
   fit.
4. **Number of components** — only with **Find Optimal**.

Everything except the four fitting options on the panel lives in the **Config
File**; **Edit…** opens it.

## Results

Species fractions (they sum to 1 — not intensity fractions) and lifetimes, the
IRF shift, two backgrounds and χ². No uncertainties. The results are written as
`<decay>_fit.json` and `<decay>_fit.png` to the output directory.

## VV/VH mode

- **Data → VV/VH**: the decay file is a stacked VV/VH file (one column), a
  three-column file (time, VV, VH), or the VV channel with **VH File**. One IRF
  serves both channels unless **VH IRF** is given.
- The model is VV = F (1 + (2 − 3 l1) r), VH = F (1 − (1 − 3 l2) r) / G with
  r(t) = Σ b exp(−t/ρ) (+ r∞); both channels are fitted together, sharing one
  scale, each with its own background and IRF shift.
- **G, l1, l2** come from the data when it carries them, else from the
  configuration; **Override calibration** uses the panel's. G is not fitted —
  a wrong G shows as a misfit and a wrong ρ. Measure it with the VV/VH G-Factor
  Calculator.
- **Load example** simulates a pair with a known answer (1 + 4 ns, ρ 1.5 ns,
  r0 0.35, G 1.2). On the command line: `csc lltf fit-vvvh`.
- **r(t)** shows data and fit, both reconvolved; the fit is made on the
  decays, not on this noisy curve.

## Problems

- **Change the fit range** (`start_fraction`, `area`). On the example decay a
  short component moves from 0.78 to 1.27 ns between two reasonable ranges.
- **Check the automatic number of lifetimes.** Its F test is an
  approximation (an added component sits on a parameter boundary). Read the χ²ᵣ of
  every model in the JSON (`optimal_fitting`) and decide yourself.
- **The fit assumes raw photon counts** (Noise Model `poisson`, the Poisson
  deviance). For a curve that is not counts (normalised, background-subtracted,
  averaged) choose `neyman`, which weights each channel by its own value and is
  biased at low counts: 3.0 + 4.5 ns comes back as about 2.4 + 4.1 ns, where the
  deviance gives 2.8–3.0 + 4.4–4.5 ns at 2×10⁶ photons.
- **Test it on a synthetic decay** made with your IRF, window and photon count
  (Synthetic Decay Generator, `csc synth-decay`).

## Learn more

- Introduction: [Introduction to fluorescence decays](/getting_started/intro_decays.md)
- Theory: [TCSPC: fluorescence-lifetime fitting](/concepts/tcspc_lifetime.md)
- Theory: [Fitting objectives: which statistic a fit minimises](/concepts/fitting_objectives.md)
- Guide: [The decay tools, Lazy Lifetime Analysis and synthetic decays](/guides/76_decay_analysis_tools.md)
- Guide: [Maximum-entropy decay analysis](/guides/62_maxent_decay.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `lltf` |
| Menu path | Spectroscopy → Decay → **Lazy Lifetime Analysis** |
| Categories | Spectroscopy, Fluorescence decay, Decay |
| Version | 1.0.0 |
| Surfaces | cli, emtk |
| State namespace | `lltf` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Input Files

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Data | `mode` | choice |  | choices: Magic angle, VV/VH | Magic angle: one decay. VV/VH: a polarization-resolved pair fitted jointly — shared lifetimes, an anisotropy decay r(t) and the G/l1/l2 calibration. The decay file is then a stacked VV/VH file (one column), a three-column file (time, VV, VH), or the VV channel with a separate VH file. |

### Fitting Options

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Number of Lifetimes | `n_lifetimes` | int |  | 1 … 6 (step 1) | Exponential components of the fit. Used when Find Optimal is off; it then also switches the configuration file's own find_optimal off. |
| Noise Model | `noise_model` | choice |  | choices: poisson, neyman | Objective of the fit. poisson (default): the Poisson deviance 2I*, unbiased; the decay must be raw photon counts. neyman: χ² weighted by the data, for curves that are not counts, but biased at low counts (3.0 + 4.5 ns comes back near 2.4 + 4.1 ns). Overrides the configuration's noise_model. |
| Find Optimal | `find_optimal` | bool |  |  | Find the optimal number of lifetimes: fit 1 … Max Lifetimes components and pick a count by the probability test. Read the χ²ᵣ sequence (Analysis Output, or optimal_fitting in the JSON) rather than taking the count as a verdict. |
| Max Lifetimes to Try | `max_lifetimes` | int |  | 2 … 6 (step 1) | Largest component count the search fits. |
| Probability Threshold | `prob_threshold` | float |  | 0.0 … 1.0 (step 0.01) | Probability a further component must reach to be kept: the F distribution's CDF of the extra-sum-of-squares F statistic of the χ² drop against the added parameters. |
| Verbose Output | `verbose` | bool |  |  | Print the fitter's progress and diagnostics in Analysis Output. |

### Anisotropy (VV/VH)

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Rotations | `n_rotations` | int |  | 1 … 3 (step 1) | Rotational correlation times in r(t) = Σ b_j exp(−t/ρ_j); the lifetimes are counted separately (Number of Lifetimes / Find Optimal). |
| Residual anisotropy r∞ | `fit_r_inf` | bool |  |  | Add an anisotropy that does not decay (hindered rotation); r0 is then Σ b_j + r∞. |
| Override calibration | `override_calibration` | bool |  |  | Off: G, l1 and l2 come from the data (a vv_vh footer, the TTTR reader's anisotropy panel), else from the configuration's polarization_parameter; after a fit the greyed fields show the values used. On: the three values below are used. |
| G-factor | `g_factor` | float |  | 0.01 … 10.0 (step 0.01) | G = S_VV/S_VH, the VV/VH detection sensitivity ratio; it divides the VH channel. The VV/VH G-Factor Calculator measures it. |
| l1 | `l1` | float |  | 0.0 … 0.3 (step 0.001) | Schaffer polarization mixing of the VV channel (high-aperture objective); 0 for an ideal polarizer. |
| l2 | `l2` | float |  | 0.0 … 0.3 (step 0.001) | Schaffer polarization mixing of the VH channel; 0 for an ideal polarizer. |

## Source

- Plugin package: `chisurf/plugins/fluorescence_decay/lltf/`
- Manifest: {src}`chisurf/plugins/fluorescence_decay/lltf/manifest.json`
- UI spec: {src}`chisurf/plugins/fluorescence_decay/lltf/gui/lltf.view.json`
