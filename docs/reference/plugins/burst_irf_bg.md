---
type: Plugin Reference
title: Burst IRF & Background
description: Extract a per-detector IRF and background rate from the non-burst photons of a single-molecule measurement, and feed them to the burst MLE lifetime fit.
resource: chisurf/plugins/burst/burst_irf_bg/
tags: [reference, plugins, burst-irf-bg, spectroscopy, single-molecule]
anchor: plugin-burst_irf_bg
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-burst_irf_bg)=
# Burst IRF & Background

**In ChiSurf:** [Open the tool](chisurf:tool/burst_irf_bg) · [load the example](chisurf:example/burst_irf_bg) · [guided tour](chisurf:guide/burst_irf_bg)

Get the instrument response (IRF) and the background count rate of each detector from the photons between the bursts, without a measurement of a scatterer or of buffer.

## What goes in

The photon files in which the bursts were searched, and the detector setup.

## Steps

1. Check the [detectors](chisurf:tool/burst_irf_bg#irf_bg_channels).
2. Pick the [photon files](chisurf:tool/burst_irf_bg#workspace_input_rows) and press **Use selected**.
3. Set what counts as a [burst](chisurf:tool/burst_irf_bg#min_photons) and is left out.
4. Press [Compute](chisurf:tool/burst_irf_bg#irf_bg_run).
5. Check the [response](chisurf:tool/burst_irf_bg#IRF%20%28non-burst%20scatter%29) and the [rates](chisurf:tool/burst_irf_bg#irf_bg_results).
6. Press **Send to MLE** to use the response and the background in Burst MLE. **Export MLE patterns** writes them to a file.

## What is in the non-burst stream

Two things, and they separate cleanly in micro-time:

**Dark counts and after-pulses** are uncorrelated with the laser, so they are
**flat** across the micro-time axis. That flat floor is the background count
rate.

**Scattered excitation light** (Rayleigh and Raman) is instantaneous, so it
produces a sharp prompt peak whose shape *is* the instrument response function.

So one pass over the non-burst photons yields, per detector, both the background
rate and an IRF — with no scatter cuvette, no buffer-only acquisition, and no
possibility of the IRF having been measured under different conditions than the
data, because it came from the same file.

## Why a Gaussian is fitted

A non-burst histogram minus a constant background is not an IRF.

The non-burst periods still contain dim and passing molecules, so the prompt
rides on a slow fluorescent tail. Subtracting a flat baseline removes the dark
counts and leaves that decay in place. Convolving a lifetime model with the
result biases the recovered lifetime roughly **two-fold short** — a genuine
2.2 ns decay came back as ~1.1 ns on real smFRET data, and the prompt's own first
moment moved several nanoseconds late.

The fix is to fit a **Gaussian** to the prompt. The fit is the IRF Estimation
tool's (its *Non-burst* source; [extracting the instrument
response](/concepts/irf_extraction.md)): this tool selects and histograms the
non-burst photons, the IRF shown and sent to Burst MLE is that tool's extraction. A Gaussian *cannot* represent a
slow tail, and that is exactly why it is the right shape: least squares locks
onto the sharp scatter prompt and leaves the fluorescent artefact behind, while
still following the measured position and width.

Two details:

- The width is taken from the **rising edge only**, mirrored. The falling side is
  the fluorescence decay, not the instrument; reading a two-sided half-max opens
  a fit window wide enough for the tail to drag the Gaussian late again (2.5 ns
  against a true 1.0).
- The fit window is the **leading edge**, not a symmetric window, for the same
  reason.

Smoothing is deliberately *not* used anywhere here. The prompt is the sharpest
feature in the histogram, so any kernel wide enough to help also broadens the
width being measured.

## Per detector, always

Each detection channel has its own response. A shared IRF silently replaces
distinct detector responses, and the resulting error is a *systematic* lifetime
shift that differs between channels — indistinguishable from a real difference
between the dyes.

## Results

1. **Does the prompt look like a prompt?** One sharp peak. If it has structure or
   a shoulder, the burst mask is letting fluorescence through.
2. **Is the fitted Gaussian on the rising edge?** That is where the instrument
   is; if the fit sits late, the tail has captured it.
3. **Is the background rate plausible?** A few hundred Hz to a few kHz per
   detector. Much more is stray light, not dark counts.
4. **Does a known sample give its known lifetime?** Only this tests everything together.

## Problems

- No sharp peak: there is hardly any scattered light in the files. Measure an IRF and pick it in the fit.
- The peak is much wider than the response of the detector (0.05 to 0.7 ns, depending on its type): fluorescence contributes. Exclude dimmer events as well.

## Learn more

- Introduction: [Introduction to fluorescence decays](/getting_started/intro_decays.md)
- Theory: [Extracting the instrument response](/concepts/irf_extraction.md)
- Theory: [TCSPC: fluorescence-lifetime fitting](/concepts/tcspc_lifetime.md)
- Theory: [Single-molecule FRET: burst analysis (E, S, corrections)](/concepts/smfret_bursts.md)
- Guide: [Background rates](/guides/15_background_rates.md)
- Guide: [IRF estimation](/guides/irf_estimation.md)
- Guide: [Fluorescence lifetime from photon bursts](/guides/21_lifetime_from_bursts.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `burst_irf_bg` |
| Menu path | not in the menus (opened from a hub or another tool); display name Spectroscopy → Single-Molecule → **Burst IRF & Background** |
| Categories | Spectroscopy, Single-Molecule |
| Version | 1.0.0 |
| Surfaces | emtk |
| State namespace | `burst_irf_bg` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| files | `files` | path_list |  | TTTR files to analyse. |
| Min photons/burst | `min_photons` | int | 2 … 100000 (step 5) | Burst-search minimum photons. Photons NOT in a burst are treated as background/scatter. |
| Photon window | `photon_window` | int | 2 … 10000 (step 1) | Sliding photon window used by the burst search to estimate the local count rate. |
| Time window (ms) | `time_window_ms` | float | 0.001 … 1000.0 (step 0.1) | Burst-search time window (ms). |
| Dark-count floor (quantile) | `baseline_quantile` | float | 0.0 … 0.9 (step 0.05) | Quantile of the non-burst micro-time histogram taken as the flat dark-count floor, subtracted before normalising the IRF. |
| Micro-time binning | `micro_time_binning` | int | 1 … 64 (step 1) | Micro-time coarsening for the MLE IRF/background patterns (match the burst-MLE binning). |

## Source

- Plugin package: `chisurf/plugins/burst/burst_irf_bg/`
- Manifest: {src}`chisurf/plugins/burst/burst_irf_bg/manifest.json`
- UI spec: {src}`chisurf/plugins/burst/burst_irf_bg/gui/irf_bg.view.json`
- UI spec: {src}`chisurf/plugins/burst/burst_irf_bg/gui/irf_bg_results_emtk.view.json`
