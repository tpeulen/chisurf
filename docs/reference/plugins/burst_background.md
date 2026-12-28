---
type: Plugin Reference
title: Burst Background Estimation
description: Estimate detector background rates from TTTR burst data.
resource: chisurf/plugins/burst/burst_background/
tags: [reference, plugins, burst-background, spectroscopy, single-molecule]
anchor: plugin-burst_background
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-burst_background)=
# Burst Background Estimation

**In ChiSurf:** [Open the tool](chisurf:tool/burst_background) · [load the example](chisurf:example/burst_background) · [guided tour](chisurf:guide/burst_background)

Determine the background count rate of each detector from the measurement itself. It is subtracted from every burst before *E* and *S* are computed.

## What goes in

The photon files of the bursts and the detector setup.

## Steps

1. Check the [detectors](chisurf:tool/burst_background#bg_channels).
2. Pick the [photon files](chisurf:tool/burst_background#workspace_input_rows) and press **Use selected**.
3. Press [Run](chisurf:tool/burst_background#bg_run).
4. Check in the [histogram](chisurf:tool/burst_background#bg_iht_plot) that the line lies on the tail; change **Fit from (ms)** if not.
5. Read the [rates](chisurf:tool/burst_background#bg_rate_plot).

## How the rate is measured

From the measurement itself: no buffer measurement and no blank region of the
trace is needed.

Build the histogram of **inter-photon times**: the gap between each photon and
the next, on one detector. Background photons arrive as a Poisson process, so
their gaps are distributed exponentially, `A·exp(−rate·t)`. Photons from a
molecule crossing the focus arrive in a tight cluster, so they pile up at *short*
gaps and leave the long-gap region alone.

That is the whole idea: **the tail of the inter-photon-time histogram is pure
background**, because a bright burst cannot produce a long gap. Fit an
exponential to the tail and its rate constant *is* the background count rate.

The approach follows Ingargiola *et al.*, PLoS ONE (2016).

## Buffer or measurement

Two sources exist, and they measure different things.

- A **buffer** measured under the same conditions gives the background without any
  molecules. Burst Analysis uses it when step 1 has one.
- **This tool** estimates the background from the measurement itself. It follows
  drifts of the laser power and includes the dim, out-of-focus molecules that also
  lie under the bursts.

Use this tool when there is no buffer, and compare the two when there is one.

## The start of the tail

**Where the tail starts.** Too early and burst photons are included, which biases
the rate *upward* — and a background that is too high subtracts real signal,
pushing dim bursts toward the wrong efficiency. Too late and you fit noise, and
the rate becomes unstable between files that should agree.

Look at the diagnostic plot rather than trusting a default: the fitted line
should lie on the data over the whole region it covers, and the region should
start where the curve has clearly stopped bending.

## Per detector, always

Each detection channel has its own dark-count rate and its own share of scattered
light. A single shared background is not a simplification — it moves *E* by
different amounts in the two channels, which is exactly the signature of a real
FRET difference.

## Results

1. **Is the rate plausible?** Typical background rates are a few hundred Hz to a
   few kHz per detector. The dark counts of the detector are the smaller part
   (about 25 to 1500 counts/s for common SPAD modules, see the data sheet). A rate
   of tens of kHz is scattered or ambient light and is worth fixing at the
   microscope instead.
2. **Do repeats agree?** Files from one session should give consistent rates. A
   rate that drifts across a session is real information — about the sample or
   the laser, not about the detector.
3. **Does the fit lie on the tail?** The most common failure is a tail region
   that starts inside the burst-dominated part of the histogram.

Once a burst search has run, the rates of the **strict selection** of
background photons around that run's bursts are stored with the run
(`<run>/background`); ndX opens the run with them as `Bg_<detector>` (kHz), and
subtracts rate × burst duration.

On the command line: `csc burst-background --help`.

## Problems

- *Background not determined*, followed by the reason, for example too little time between the bursts. The rates in the plot are those of all photons, and they are not subtracted from the bursts. Measure longer or a more dilute sample, or use the rates of a buffer measurement.
- *E* of donor-only bursts is not zero after the correction, or low-FRET bursts of few photons are shifted: a rate is too high or too low.
- The rate differs between files of one day: evaporation, drift of the laser, or molecules that stick to the glass. Use the rate of each file for its own bursts.

## Learn more

- Introduction: [Introduction to single-molecule burst analysis](/getting_started/intro_bursts.md)
- Theory: [Single-molecule FRET: burst analysis (E, S, corrections)](/concepts/smfret_bursts.md)
- Theory: [Accurate FRET: correction factors, FRET lines, and where they come from](/concepts/accurate_fret.md)
- Guide: [Background rates](/guides/15_background_rates.md)
- Guide: [Photon burst identification and the burst list](/guides/13_burst_identification.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `burst_background` |
| Menu path | not in the menus (opened from a hub or another tool); display name Spectroscopy → Single-Molecule → **Burst Background Estimation** |
| Categories | Spectroscopy, Single-Molecule |
| Version | 1.0.0 |
| Surfaces | cli, emtk |
| State namespace | `burst_background` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Files

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| files | `files` | path_list |  |  | Drop or add the TTTR files whose background is estimated. |

### Fit

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Fit from (ms) | `fit_from_ms` | float |  | 0.001 … 1000.0 (step 0.01) | Lower edge of the background tail fit, in milliseconds. This is the judgement call in a background estimate: too small and bursts are fitted as background, so the rate comes out too high. Drag the shaded band in the Inter-photon time plot instead if you prefer — it is the same setting. |
| Fit to (ms) | `fit_to_ms` | float |  | 0.001 … 1000.0 (step 0.01) | Upper edge of the fit. The far tail is bins holding one count each: including it stretches the fit over a decade that carries almost no information and visibly pulls the line off the points. Set it where the points stop being dense. |
| Bin width (ms) | `binsize_ms` | float |  | 0.001 … 10.0 (step 0.01) | Inter-photon-time histogram bin width. Wider bins are smoother and coarser; the fitted rate should not depend on it. |
| Min. counts per bin | `min_counts` | int |  | 0 … 1000 (step 1) | Bins with fewer counts than this are left out of the tail fit, so the sparse far tail does not dominate it. |

## Source

- Plugin package: `chisurf/plugins/burst/burst_background/`
- Manifest: {src}`chisurf/plugins/burst/burst_background/manifest.json`
- UI spec: {src}`chisurf/plugins/burst/burst_background/gui/background.view.json`
