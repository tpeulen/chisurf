---
type: Plugin Reference
title: Region MLE
description: Region MLE lifetime analysis from TTTR imaging data (PTU).
resource: chisurf/plugins/microscopy/region_mle/
tags: [reference, plugins, region-mle, spectroscopy, imaging, lifetime]
anchor: plugin-region_mle
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-region_mle)=
# Region MLE

**In ChiSurf:** [Open the tool](chisurf:tool/region_mle) · [load the example](chisurf:example/region_mle) · [guided tour](chisurf:guide/region_mle)

Fit one fluorescence lifetime for each cell, spot or other region of an image, using all photons of the region together.

## What goes in

- A photon file (TTTR) of a scan with a parallel (VV) and a perpendicular (VH) detector.
- The regions: from the [Spot Finder](chisurf:tool/spot_finder), or a label image.
- A measurement of the instrument response (IRF) with the same setup.

[Load example](chisurf:example/region_mle) simulates a field of four objects with known lifetimes.

## Steps

1. Pick the scan and the [IRF file](chisurf:tool/region_mle#IRF%20file).
2. Choose the [regions](chisurf:tool/region_mle#Regions) and look at the [Preview](chisurf:tool/region_mle#Preview). The regions you see are those that are fitted.
3. Set the start values and what is held in [Fit](chisurf:tool/region_mle#Fit%20%28Fit23%29).
4. Press **Run** and look at the [Decay](chisurf:tool/region_mle#Decay) of some regions.
5. **Export…** writes the table.

## What a region needs before it can be fitted

- **Two detection channels.** The estimator wants a VV/VH stack: parallel then
  perpendicular, laid end to end. The detector list
  names the VV and the VH channel in turn. With a setup of several detectors, **Detector**
  selects the one that is fitted. The detectors are not summed: their photons together would
  have a mixture of the lifetimes of the dyes.
- **An IRF measurement**, on the same optics and detectors, with the same
  micro-time axis. It is what lets the fit deconvolve rather than assume. An
  analytic, noiseless IRF against noisy data hands the fit an advantage no
  measurement provides.
- **Enough photons.** A region below **Min photons** is not fitted and keeps a
  row with NaN parameters. It is never dropped: a missing row silently shifts
  every result after it when tables are merged by position.

## The parameters

`τ` is the lifetime, `γ` the scatter fraction, `r0` and `ρ` the anisotropy.
With a few thousand photons per region the data cannot support four free
parameters — **fix r0 and ρ** for a first look, and free them only when the
photon count justifies it. With everything free, τ becomes less certain.

`l1` and `l2` are the objective's polarisation mixing corrections and belong to
the detector setup rather than to the sample; the shared Setup panel supplies
them, along with the G factor.

## Results

The **Decay** tab draws the data, the fitted model, the IRF and the background
on a log axis, with the **weighted residuals** above sharing the time axis, so a
systematic deviation lines up with the channel that caused it.

For the display, a diverged model is cut off, IRF and background are scaled to the area of the data, and the axis follows the data.

## Problems

- A row has no values: the region has fewer photons than **Min photons**.
- **2I\*** is much larger than 1: the region holds more than one lifetime, or the IRF does not fit.
- τ changes a lot when you free r0 and ρ: there are too few photons for four parameters.

## The example

**Load example** simulates a field whose four objects have lifetimes of 1.0,
3.6, 2.2 and 0.6 ns, detects them with the standard workflow and fills this
panel in. The dyes have r0 = 0.38 and ρ = 1 ns, the values at which the fit holds them.
Fit it and compare: the lifetimes agree within 3 %, and 2I\* of each region is near 1. The
short lifetimes come out about 1 % too long, because the fit leaves out the part of the
IRF below 8 % of its maximum. As in a measurement
with pulsed excitation, a photon that arrives after the 8.2 ns period is counted in
the next one, and the fit expects it there.

## Learn more

- Introduction: [Introduction to imaging](/getting_started/intro_imaging.md)
- Theory: [Regions and their properties](/concepts/region_properties.md)
- Theory: [TCSPC: fluorescence-lifetime fitting](/concepts/tcspc_lifetime.md)
- Guide: [Regions: selecting pixels, measuring what you selected](/guides/48_regions.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `region_mle` |
| Menu path | not in the menus (opened from a hub or another tool); display name Spectroscopy → Imaging → Lifetime → **Region MLE** |
| Categories | Spectroscopy, Imaging, Lifetime |
| Version | 2.1.0 |
| Surfaces | cli, emtk, services |
| State namespace | `region_mle` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Analysis

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| CLSM imaging files | `sel_files` | path_list |  |  | Confocal (CLSM) TTTR image file(s) to analyse. Drag-drop to add. |
| IRF file | `sel_irf_files` | path_list |  |  | IRF TTTR measurement (the first file is used). |
| Analysis region | `regions` | region_list |  |  | Restricts which of the detected regions are fitted — one cell, one illuminated patch, a field with the bright edge cropped off. Draw one, or load a saved region, a mask or a segmentation; several combine by the rule below. Empty = the whole frame. |
| Detector channels | `detector_chs_text` | str |  |  | Space-separated routing channels, VV and VH in turn (0 1: VV on channel 0, VH on channel 1). |
| Fit start | `mtr_start` | int |  | 0 … 1000000 | Fit-window start on the binned micro-time axis. |
| Fit stop | `mtr_stop` | int |  | 1 … 1000000 | Fit-window stop on the binned micro-time axis. |
| Micro-time binning | `micro_time_binning` | int |  | 1 … 100000 | Integer down-binning of the micro-time axis before fitting. |
| Open results | `results_tsv` | file |  |  | Reopen a saved molecule_data.tsv (or joint_output.tsv) from a previous analysis to browse its molecules. |
| Detector | `detector` | choice |  | choices: `detector_names` | The detector of the setup whose photons are fitted. Selecting one takes over its channels, fit window, corrections and IRF. |

### Regions

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Detection | `region_set` | str |  |  | Which detection in the measurement's container to fit, when it holds more than one. Regions are found by the Spot Finder; this tool fits the ones it is given. |
| Min photons | `min_photons` | int |  | 1 … 10000000 | Regions with fewer photons in the fit window are not fitted; they keep a row, with NaN parameters. |

### Fit (Fit23)

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| τ (ns) | `tau` | float |  | 0.0 … 1000.0 | Initial fluorescence lifetime. |
| fix τ | `fix_tau` | bool |  |  | Hold the lifetime fixed. |
| γ | `gamma` | float |  | 0.0 … 1.0 | Initial scatter fraction. |
| fix γ | `fix_gamma` | bool |  |  | Hold the scatter fraction fixed. |
| r0 | `r0` | float |  | 0.0 … 0.4 | Fundamental anisotropy. |
| fix r0 | `fix_r0` | bool |  |  | Hold the fundamental anisotropy fixed. |
| ρ (ns) | `rho` | float |  | 0.0 … 1000.0 | Rotational correlation time. |
| fix ρ | `fix_rho` | bool |  |  | Hold the rotational correlation time fixed. |
| l1 | `l1` | float |  | 0.0 … 1.0 | Polarisation mixing correction l1. |
| l2 | `l2` | float |  | 0.0 … 1.0 | Polarisation mixing correction l2. |
| 2I* (P+2S) | `p2s_twoIstar` | bool |  |  | Optimise P+2S instead of P and S separately. |
| BIFL scatter | `soft_bifl_scatter` | bool |  |  | Reduce Istar by the background contribution. |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `region_mle.analyze.run` | yes | Run molecule-wise MLE on PTU files. |
| `region_mle.contract.describe` | no | Return the RPC contract. |

## Source

- Plugin package: `chisurf/plugins/microscopy/region_mle/`
- Manifest: {src}`chisurf/plugins/microscopy/region_mle/manifest.json`
- UI spec: {src}`chisurf/plugins/microscopy/region_mle/gui/region_mle.view.json`
- UI spec: {src}`chisurf/plugins/microscopy/region_mle/gui/region_mle_emtk.view.json`
