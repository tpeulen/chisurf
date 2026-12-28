---
type: Plugin Reference
title: Pixel-wise MLE
description: Pixel-wise MLE lifetime analysis for TTTR imaging data.
resource: chisurf/plugins/microscopy/img_pixel_mle/
tags: [reference, plugins, img-pixel-mle, spectroscopy, imaging, lifetime]
anchor: plugin-img_pixel_mle
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-img_pixel_mle)=
# Pixel-wise MLE

**In ChiSurf:** [Open the tool](chisurf:tool/img_pixel_mle) · [load the example](chisurf:example/img_pixel_mle) · [guided tour](chisurf:guide/img_pixel_mle)

Fit a fluorescence decay in every pixel of a scan and show the lifetime as a map. The fit is a maximum likelihood fit for counted photons, which works with few photons.

## What goes in

- Photon files (TTTR) of scans, with parallel and perpendicular detectors.
- A measurement of the instrument response (IRF).
- Optional: regions from [CLSM Draw](chisurf:tool/clsm), a label image or a mask, to fit only a part of the image.

[Load example](chisurf:example/img_pixel_mle) brings a scan with known lifetimes. Inside [Image Tools](chisurf:tool/imaging_tools), channels, G factor, IRF and background come from the steps **Setup** and **IRF & BG**.

## Steps

1. Add the [scans](chisurf:tool/img_pixel_mle#files) and the **IRF file**.
2. Enter the [VV and VH channels](chisurf:tool/img_pixel_mle#channels_parallel_text) and the range **Fit start** to **Fit stop**, in channels after the binning.
3. Set [Min photons](chisurf:tool/img_pixel_mle#min_photons). Pixels with fewer photons are not fitted. A scan of several frames is fitted frame by frame; tick **Sum frames** to add the frames up and fit one image.
4. Choose the [Fit model](chisurf:tool/img_pixel_mle#fit_model): **fit23** has one lifetime and the anisotropy, **fit24** two lifetimes, **fit25** picks the best of four given lifetimes.
5. Press [Run](chisurf:tool/img_pixel_mle#run). **Cancel** stops after the current file and keeps the finished ones.

## Results

The [Lifetime map](chisurf:tool/img_pixel_mle#Lifetime%20map) shows τ in ns. A table `<name>_pixel_mle.csv` beside each scan holds all parameters and the quality **2I\*** of each pixel. 2I\* near 1 means that the model describes the pixel.

The error of a lifetime from N photons is about τ/√N at best: 100 photons give 10 %, 1000 give 3 %.

## Problems

- Noise like salt and pepper: too few photons. Tick **Sum frames** if the sample did not move, raise **Min photons**, use a coarser **Micro-time binning**, or sum neighbouring pixels.
- All lifetimes are too short or lie at a limit: the IRF is shifted against the data. Use **IRF preparation**, **Shift VV** and **Shift VH**.
- Dark areas have a long lifetime: the background is missing in the fit.
- To fit whole cells or spots with all their photons, use [Region MLE](chisurf:tool/region_mle).

## Learn more

- Introduction: [Introduction to imaging](/getting_started/intro_imaging.md)
- Theory: [FLIM and the phasor approach](/concepts/imaging_flim_phasor.md)
- Guide: [Confocal scan images (CLSM)](/guides/24_scan_images.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `img_pixel_mle` |
| Menu path | not in the menus (opened from a hub or another tool); display name Spectroscopy → Imaging → Lifetime → **Pixel-wise MLE** |
| Categories | Spectroscopy, Imaging, Lifetime |
| Version | 2.0.0 |
| Surfaces | cli, emtk, services |
| State namespace | `img_pixel_mle` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Analysis

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| CLSM imaging files | `sel_files` | path_list |  |  | Confocal (CLSM) TTTR image file(s) to analyse. Drag-drop to add. |
| IRF file | `sel_irf_files` | path_list |  |  | IRF TTTR measurement (the first file is used). |
| VV channels | `channels_parallel_text` | str |  |  | Space-separated routing channels forming the VV detection. |
| VH channels | `channels_perpendicular_text` | str |  |  | Space-separated routing channels forming the VH detection. |
| Fit start | `micro_time_start` | int |  | 0 … 1000000 | Fit-window start on the binned micro-time axis. |
| Fit stop | `micro_time_stop` | int |  | 1 … 1000000 | Fit-window stop on the binned micro-time axis. |
| Micro-time binning | `micro_time_binning` | int |  | 1 … 100000 | Integer down-binning of the micro-time axis before fitting. |
| Min photons | `min_photons` | int |  | 1 … 10000000 | Pixels with fewer photons in the fit window are not fitted. |
| Region | `roi_path` | file |  |  | Optional region confining the fit to part of the frame — regions saved in CLSM Draw (.json), a Cellpose segmentation (_seg.npy), a label image or a binary mask. Leave empty to fit the whole frame. |

### IRF preparation

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Threshold | `irf_threshold` | float |  | 0.0 … 1.0 | Fraction of the IRF maximum below which bins are zeroed. |
| Shift VV | `shift_sp` | float |  | -1000.0 … 1000.0 | Parallel-channel sub-bin IRF shift. |
| Shift VH | `shift_ss` | float |  | -1000.0 … 1000.0 | Perpendicular-channel sub-bin IRF shift. |

### Fit flags

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| 2I* (P+2S) | `twoi_star` | bool |  |  | Optimise P+2S instead of P and S separately. |
| BIFL scatter | `bifl_scatter` | bool |  |  | Reduce Istar by the background contribution. |

### Background

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Subtract | `use_bg` | bool |  |  | Subtract a flat background from the fit window. |
| bg VV | `bg_p` | float |  | 0.0 … 1000000.0 | Parallel background counts spread over the fit window. |
| bg VH | `bg_s` | float |  | 0.0 … 1000000.0 | Perpendicular background counts spread over the fit window. |

### Performance

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Engine | `engine` | choice |  | choices: auto, fast, loop | How the photons are sorted into pixels. auto and fast: all at once; loop: pixel by pixel, slow, for comparison. The result is the same. |
| Threads | `n_workers` | int |  | 0 … 256 | Fit worker threads. 0 = auto (cpu − 1); 1 = serial. |

### Settings

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Detector | `detector` | choice |  | choices: `detector_names` | The detector of the setup whose photons are fitted. Selecting one takes over its channels, fit window, corrections and IRF. |
| VV channels | `channels_parallel_text` | str |  |  | Space-separated routing channels forming the VV detection. |
| VH channels | `channels_perpendicular_text` | str |  |  | Space-separated routing channels forming the VH detection. |
| Fit start | `micro_time_start` | int |  | 0 … 1000000 | Fit-window start on the binned micro-time axis. |
| Fit stop | `micro_time_stop` | int |  | 1 … 1000000 | Fit-window stop on the binned micro-time axis. |
| Micro-time binning | `micro_time_binning` | int |  | 1 … 100000 | Integer down-binning of the micro-time axis before fitting. |
| Min photons | `min_photons` | int |  | 1 … 10000000 | Pixels with fewer photons in the fit window are not fitted. |
| Sum frames | `stack_frames` | bool |  |  | Add up all frames of the scan and fit one image. Off: every frame is fitted on its own and needs the minimum photons by itself. |
| Region | `roi_path` | str |  |  | Optional region confining the fit to part of the frame — regions saved in CLSM Draw (.json), a Cellpose segmentation (_seg.npy), a label image or a binary mask. Leave empty to fit the whole frame. |
| Fit model | `fit_model` | choice |  | choices: fit23, fit24, fit25 | Per-pixel MLE decay model. fit23 = one lifetime + anisotropy; fit24 = bi-exponential; fit25 = pick the best of four fixed lifetimes. The tau map is x[0] for every model. |

### Fit parameters (fit23)

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| τ (ns) | `p0_value` | float |  | 0.0 … 100.0 | Starting fluorescence lifetime in nanoseconds for the single-exponential decay; it is optimised unless fixed. |
| fix | `p0_fix` | bool |  |  | Hold tau fixed during the fit. |
| γ | `p1_value` | float |  | 0.0 … 1.0 | Starting dimensionless scatter/background fraction (0–1); the remainder is assigned to the fluorescence decay. |
| fix | `p1_fix` | bool |  |  | Hold gamma fixed during the fit. |
| r0 | `p2_value` | float |  | 0.0 … 0.4 | Fundamental anisotropy at time zero, set by the absorption/emission dipole angle; dimensionless, with 0.4 for parallel dipoles. |
| fix | `p2_fix` | bool |  |  | Hold r0 fixed during the fit. |
| ρ (ns) | `p3_value` | float |  | 0.0 … 1000.0 | Starting rotational correlation time in nanoseconds, controlling the anisotropy decay r(t) = r0 exp(−t/ρ). |
| fix | `p3_fix` | bool |  |  | Hold rho fixed during the fit. |

### Fit parameters (fit24)

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| τ1 (ns) | `p0_value` | float |  | 0.0 … 100.0 | First fluorescence lifetime in nanoseconds; a fitted component for fit24 or a fixed candidate for fit25. |
| fix | `p0_fix` | bool |  |  | Hold tau1 fixed during the fit. |
| γ | `p1_value` | float |  | 0.0 … 1.0 | Starting dimensionless scatter/background fraction (0–1); the remainder is assigned to the fluorescence decay. |
| fix | `p1_fix` | bool |  |  | Hold gamma fixed during the fit. |
| τ2 (ns) | `p2_value` | float |  | 0.0 … 100.0 | Second fluorescence lifetime in nanoseconds; a fitted component for fit24 or a fixed candidate for fit25. |
| fix | `p2_fix` | bool |  |  | Hold tau2 fixed during the fit. |
| A2 | `p3_value` | float |  | 0.0 … 1.0 | Starting amplitude fraction of the second exponential (0–1); the first component has amplitude fraction 1 − A2. |
| fix | `p3_fix` | bool |  |  | Hold A2 fixed during the fit. |
| offset | `p4_value` | float |  | 0.0 … 1000000.0 | Starting total flat baseline contribution, divided equally among the micro-time channels by fit24. |
| fix | `p4_fix` | bool |  |  | Hold offset fixed during the fit. |

### Fit parameters (fit25)

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| τ1 (ns) | `p0_value` | float |  | 0.0 … 100.0 | First fluorescence lifetime in nanoseconds; a fitted component for fit24 or a fixed candidate for fit25. |
| fix | `p0_fix` | bool |  |  | Hold tau1 fixed during the fit. |
| τ2 (ns) | `p1_value` | float |  | 0.0 … 100.0 | Second fluorescence lifetime in nanoseconds; a fitted component for fit24 or a fixed candidate for fit25. |
| fix | `p1_fix` | bool |  |  | Hold tau2 fixed during the fit. |
| τ3 (ns) | `p2_value` | float |  | 0.0 … 100.0 | Third fixed candidate lifetime in nanoseconds; fit25 selects the candidate that best describes each pixel. |
| fix | `p2_fix` | bool |  |  | Hold tau3 fixed during the fit. |
| τ4 (ns) | `p3_value` | float |  | 0.0 … 100.0 | Fourth fixed candidate lifetime in nanoseconds; fit25 selects the candidate that best describes each pixel. |
| fix | `p3_fix` | bool |  |  | Hold tau4 fixed during the fit. |
| γ | `p4_value` | float |  | 0.0 … 1.0 | Starting dimensionless scatter/background fraction (0–1); the remainder is assigned to the fluorescence decay. |
| fix | `p4_fix` | bool |  |  | Hold gamma fixed during the fit. |

### Lifetime map

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Result | `current_result_name` | choice |  | choices: `result_file_names` | The analysed file whose lifetime map is shown. |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `img_pixel_mle.analyze.run` | yes | Run pixel-wise MLE on TTTR imaging data. |
| `img_pixel_mle.contract.describe` | no | Return the RPC contract. |

## Source

- Plugin package: `chisurf/plugins/microscopy/img_pixel_mle/`
- Manifest: {src}`chisurf/plugins/microscopy/img_pixel_mle/manifest.json`
- UI spec: {src}`chisurf/plugins/microscopy/img_pixel_mle/gui/pixel_mle.view.json`
- UI spec: {src}`chisurf/plugins/microscopy/img_pixel_mle/gui/pixel_mle_emtk.view.json`
