---
type: Plugin Reference
title: FCS
description: 'The FCS workflow: multi-tau correlation of TTTR photon streams in five steps -- channel definitions (detectors and PIE windows), files, optional photon/burst filter, correlation, and screening and merging of the curves. Filter Calc... hands the files to the fFCS Filter Calculator.'
resource: chisurf/plugins/fcs/fcs_correlator/
tags: [reference, plugins, fcs-correlator, spectroscopy, fluorescence-correlation-spectroscopy, correlation]
anchor: plugin-fcs_correlator
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-fcs_correlator)=
# FCS

**In ChiSurf:** [Spectroscopy → Correlation → FCS](chisurf:tool/fcs_correlator) · [load the example](chisurf:example/fcs_correlator) · [guided tour](chisurf:guide/fcs_correlator)

Compute correlation curves from photon streams: G(τ), how much more likely a second photon is at lag τ after a first
one, normalised so that uncorrelated photons give 1. The amplitude G(0) − 1 is about one over the mean number of
molecules in the focus; the lag where the curve falls is the time a molecule needs to cross it.

## What goes in

Photon files (TTTR) of a solution, best several measurements of the same sample, and a detector setup. The files
come from the Datasets workspace: drop them on the ChiSurf window, or use **File → Add data…**.

## Steps

1. **Detector setup**: the detector setup, and which detectors are the logical channels of A and B.
2. **Files & Steps**: select the photon files in the table of the workspace and press **Use selected** (ticked files
   are correlated; a folder adds the TTTR files in it). Choose whether the photon filter (3) and the merger (5) run. [Load example](chisurf:example/fcs_correlator) adds a simulated measurement whose curve falls near 0.5 ms.
   A Burst-ID (`.bst`) file switches the filter off. With several files, **Correlate files separately** correlates
   each file on its own (Splits within each file) and the merger averages the files' pieces (`<file>-<n>`); off, the
   files' photons are stacked into one stream first.
   The file table lists every file (a folder's files under it); its **Regions** column counts each file's time
   regions. Select one file to draw its count-rate trace below. With **✏ Draw** on, drag on the trace to add a time
   region, drag an edge to move it, right-click a region to remove it; only the photons inside a file's regions are
   filtered and correlated (a file without regions is used whole). **To all files** copies the regions to the other
   files.
3. **Photon / Burst Filter**: keep only the photons in bursts or under a count-rate cut, so that aggregates and
   background do not dominate the curve. The plots show what is kept; drag the blue lines to set min / max dMT.
4. **Correlator**: routing channels and micro-time windows of A and B (empty = all detectors), multi-tau **Bins per cascade** and
   **Cascades**, **Splits** (the stream is cut into pieces correlated separately: their spread is the error, an odd
   one flags a bubble or bleaching), **Method** (Laurence at the start, Wahl, Felekyan), **Use the micro times** for
   lag times below the laser period. **Correlate** adds the mean of the pieces to Datasets as `FCS · <file>`. Picking filters under **Lifetime filters** (a
   Filter Calculator export or a `.npy`/`.npz` matrix from the Datasets workspace) switches to
   lifetime-filtered (FLCS) species correlation.
5. **FCS Merger**: untick the pieces that do not belong; the mean and its standard error are saved as `.cor` or added
   to ChiSurf for fitting. Every `.cor` gets
   a settings file beside it, `<name>.cor.json`: the raw files (with checksums), their regions, the filter and
   correlator settings and the pieces merged. `python -m chisurf.plugins.fcs.fcs_correlator.provenance <name>.cor.json`
   computes the curve again from the raw photons.

## Results

A curve that starts at 1 + 1/N and falls to 1, over the lag time in ms. Judge it before you fit: it must reach 1 at long lag times and stay there, and the pieces must lie on each other within their noise.

## Problems

- The curve does not come down to 1 at long times: bleaching, drift of the laser, or aggregates passing. Leave out the pieces concerned.
- A rise below about 1 µs is no diffusion: afterpulsing of the detector. Use the cross-correlation of two detectors that see the same light.
- The amplitude is very small: too many molecules in the focus, or much background, which lowers the amplitude by the square of the signal fraction.

## The other FCS tools

**Filter Calc...** in the Correlator step opens the FCS Filter Calculator in its own window with the ticked files as
its mixed decay (the calculator keeps a mixed decay you loaded there yourself). 2D-FLCS, Lifetime-FCS Simulator,
Burst-wise FCS and the Diffusion/Volume Calculator are buttons of their own in **Spectroscopy → Correlation**, each with
its own **Help** and **Guide**.

## Learn more

- Introduction: [Introduction to fluorescence correlation spectroscopy](/getting_started/intro_fcs.md)
- Theory: [FCS: the correlation curve and its models](/concepts/fcs_correlation.md)
- Theory: [Filtered FCS (fFCS/FLCS) and 2D-FLCS](/concepts/filtered_fcs.md)
- Guide: [Diffusion FCS](/guides/09_diffusion_fcs.md)
- Guide: [FCS toolbox: from photon stream to a curve worth fitting](/guides/75_fcs_toolbox.md)
- Guide: [Three-photon correlation g(3)](/guides/06_nsfcs_second_order.md)
- Manual: [Correlator](/manual/correlator.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `fcs_correlator` |
| Menu path | Spectroscopy → Correlation → **FCS** |
| Categories | Spectroscopy, Fluorescence Correlation Spectroscopy, Correlation |
| Version | 1.0.0 |
| Surfaces | cli, emtk |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Correlation Channels

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Channels A | `channel_a` | str |  | Routing channels of signal A, separated by commas or spaces. Empty: all detectors. |
| Channels B | `channel_b` | str |  | Routing channels of signal B, separated by commas or spaces. Empty: all detectors. |
| Micro times A | `microtime_range_a` | str |  | Micro-time ranges of channel A in micro-time bins, separated by semicolons: start:end;start:end. Empty: all. |
| Micro times B | `microtime_range_b` | str |  | Micro-time ranges of channel B in micro-time bins, separated by semicolons: start:end;start:end. Empty: all. |

### Correlation Settings

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Bins per cascade | `n_bins` | int | 1 … 65535 | Number of linear correlation bins per cascade. |
| Cascades | `n_casc` | int | 1 … 64 | Number of multi-tau cascades. |
| Splits | `n_splits` | int | 1 … 128 | Number of chunks to split data into for block averaging. |
| Method | `method` | choice | choices: Laurence (`laurence`), Wahl (`wahl`), Felekyan (`felekyan`) | Correlation algorithm (tttrlib). laurence: pair counting with symmetric normalization, no long-lag upturn when the intensity drifts (the default). wahl: multiple-tau on the time tags. felekyan: the Felekyan variant with its own lag axis. |
| Use the micro times | `make_fine` | bool |  | Use the micro-time-resolved correlation grid. |
| Micro-time binning | `microtime_binning` | choice | choices: 1, 2, 4, 8, 16 | Micro-time binning factor for fine correlation. |

### Channel selection

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Channels | `channel_numbers` | str |  | Detector routing channels to keep (comma/space separated; empty = all). |
| Micro-time range | `microtime_range` | str |  | Micro-time range(s) to keep, e.g. 0:2048;3000:4095. |

### Macro time interval

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Min dMT (ms) | `min_dmt` | float | 0.0 … 100000.0 | Lower inter-photon-time threshold. |
| Use min | `use_min` | bool |  | Apply the lower dMT threshold. |
| Max dMT (ms) | `max_dmt` | float | 0.0 … 100000.0 | Upper inter-photon-time threshold; also the burst/count-rate time window. |
| Use max | `use_max` | bool |  | Apply the upper dMT threshold. |

### Filter

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Mode | `filter_mode` | choice | choices: burst, count_rate, bocpd, kalman, cusum | burst / count-rate thresholding, or change-point burst detection (BOCPD / Kalman / CUSUM). |
| Apply the filter | `filter_enabled` | bool |  | Apply the burst/count-rate filter (channel/µt/dMT selections always apply). |
| Min photons | `min_ph` | int | 1 … 100000 | Minimum photons per burst (burst) / max photons in window (count-rate). |
| Photon window | `cr_tw` | int | 1 … 100000 | Number of photons over which the local count rate is computed (burst mode). |
| Keep the rejected photons | `invert` | bool |  | Keep the photons this filter rejects instead. The channel, micro-time and dMT selections still apply. |

### Change-point parameters (BOCPD / Kalman / CUSUM)

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Bin of the binned trace (ms) | `trace_bin_width` | float | 0.001 … 10000.0 | Bin width for the binned-intensity trace used by BOCPD/Kalman. |
| Fill gaps | `use_gap_fill` | bool |  | Merge selected segments separated by up to 'Max gap' photons. |
| Max gap | `max_gap` | int | 0 … 100000 | Maximum gap (photons) bridged when filling gaps. |
| BOCPD prior count | `bocpd_prior_count` | float | 0.0 … 100000.0 | Prior photon count for the BOCPD Gamma prior. |
| BOCPD prior duration | `bocpd_prior_duration` | float | 0.0 … 100000.0 | Time window assumed for the BOCPD prior count. |
| BOCPD change probability | `bocpd_changepoint_prob` | float | 0.0 … 1.0 | Probability of a burst start in any bin (BOCPD). |
| Kalman Q | `kalman_q` | float | 0.0 … 100000.0 | Process-noise parameter (Kalman). |
| Kalman R scale | `kalman_r_scale` | float | 0.0 … 100000.0 | Measurement-noise scaling (Kalman). |
| Kalman z threshold | `kalman_z_thresh` | float | 0.0 … 100000.0 | Burst-detection threshold (Kalman). |
| Kalman minimum length (bins) | `kalman_min_len` | int | 1 … 100000 | Minimum burst length in bins (Kalman). |
| Kalman merge gap | `kalman_merge_gap` | int | 0 … 100000 | Maximum gap between bursts to merge (Kalman). |
| CUSUM background (Hz) | `cusum_bg_rate` | float | 0.0 … 1000000.0 | Background count rate in photons per second (Hz, not kHz); default 1000. A value far below the true background keeps no photon. |
| CUSUM signal/background | `cusum_sb_ratio` | float | 0.0 … 100000.0 | Expected signal-to-background rate ratio of a burst; 0 (default) estimates it from the data. |
| CUSUM alpha | `cusum_alpha` | float | 0.0 … 1.0 | False-alarm probability of the sequential test, 0-1 (default 0.05). |
| CUSUM beta | `cusum_beta` | float | 0.0 … 1.0 | Missed-detection probability of the sequential test, 0-1 (default 0.05). |

### Plot settings

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Bin of the count-rate trace (ms) | `mcs_bin_width` | float | 0.001 … 10000.0 | Bin width of the count-rate trace. |
| Plot from photon | `range_lo` | int | 0 … 1000000000 | The dT plot starts at this photon (counted from 0). It changes the plot only: the filter always uses every photon. |
| Plot up to photon (0 = all) | `range_hi` | int | 0 … 1000000000 | The dT plot ends before this photon (counted from 0; 0 = all). It changes the plot only: the filter always uses every photon. |

### General

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Folder | `folder_path` | str |  | Folder containing .cor or .json.gz correlation chunk files. |

## Source

- Plugin package: `chisurf/plugins/fcs/fcs_correlator/`
- Manifest: {src}`chisurf/plugins/fcs/fcs_correlator/manifest.json`
- UI spec: {src}`chisurf/plugins/fcs/fcs_correlator/correlator.view.json`
- UI spec: {src}`chisurf/plugins/fcs/fcs_correlator/files.view.json`
- UI spec: {src}`chisurf/plugins/fcs/fcs_correlator/filter.view.json`
- UI spec: {src}`chisurf/plugins/fcs/fcs_correlator/merger.view.json`
