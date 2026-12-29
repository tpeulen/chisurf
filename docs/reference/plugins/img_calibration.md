---
type: Plugin Reference
title: IRF & BG
description: Per-detector IRF file and background (kHz) calibration; transferred to phasor and pixel-wise MLE. Optional (skippable) pipeline step.
resource: chisurf/plugins/microscopy/img_calibration/
tags: [reference, plugins, img-calibration, spectroscopy, imaging]
anchor: plugin-img_calibration
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-img_calibration)=
# IRF & BG

**In ChiSurf:** [Open the tool](chisurf:tool/img_calibration) · [load the example](chisurf:example/img_calibration) · [guided tour](chisurf:guide/img_calibration)

Give every detector its instrument response (IRF), background and fit range once, for the phasor and the lifetime image.

## What goes in

The photon file of the scan, a detector from the setup, and for each detector one or more photon files of a scatterer or a reflection, measured with the same settings. [Load example](chisurf:example/img_calibration) brings both.

## Steps

1. On the **Data** tab click the row of the [photon file](chisurf:tool/img_calibration#open_source) of the scan. Inside Image Tools it comes from the step **Browser**.
2. Choose the [Detector](chisurf:tool/img_calibration#display_detector). All settings below belong to it.
3. On the **Data** tab select the [IRF files](chisurf:tool/img_calibration#add_irf) of this detector and press **Use selected**. Several files are added up.
4. Set the ranges, by number or by dragging the lines in the plot: **Conv start/stop** (blue) is the fit range, **IRF start/stop** (green) the part of the IRF that is used.
5. Drag the grey range over channels before the pulse. Its mean becomes the [background](chisurf:tool/img_calibration#sel_bg_vv) of VV and VH, in counts per micro-time channel.
6. Move the IRF with **Shift VV** and **Shift VH** (in micro-time channels, fractions allowed) until it lies on the rising edge of the decay.
7. Repeat for the other detectors, then press [Apply](chisurf:tool/img_calibration#apply).

## Results

The plot shows the decay, and each IRF after subtraction of its background, scaled to the height of the decay. The IRF must lie on the rising edge: if it is late, short lifetimes come out too short, if it is early, too long. **Apply** hands files, ranges, shifts and background of all detectors to Phasor-FLIM and Pixel-wise MLE.

## Problems

- A background of 0 means that the lowest level of the decay is used, not that there is no background.
- The background is given in counts per channel, not in kHz. It belongs to this file; measure it again for a scan of another length.
- **Apply** refuses an empty range or a negative background and says which detector is meant.
- Without this step the later steps use the raw decay, and the lifetimes include the width of the IRF.

## Learn more

- Introduction: [Introduction to imaging](/getting_started/intro_imaging.md)
- Theory: [Extracting the instrument response](/concepts/irf_extraction.md)
- Guide: [IRF and background calibration of an imaging detector (IRF & BG)](/guides/99_img_calibration.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `img_calibration` |
| Menu path | not in the menus (opened from a hub or another tool); display name Spectroscopy → Imaging → **IRF & BG** |
| Categories | Spectroscopy, Imaging |
| Version | 1.0.0 |
| Surfaces | emtk |
| State namespace | `img_calibration` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Detector | `display_detector` | choice | choices: `window_names` | Detector to calibrate (settings are per detector). |
| IRF files (this detector) | `sel_irf_files` | path_list |  | IRF TTTR file(s) for this detector (summed); carried to Phasor + pixel-wise MLE. Drag-drop to add. |
| Conv start | `sel_conv_start` | int | 0 … 1000000 | Convolution/fit window start (micro-time channel). Drag the blue region. |
| Conv stop | `sel_conv_stop` | int | 0 … 1000000 | Convolution/fit window stop (micro-time channel). Drag the blue region. |
| IRF start | `sel_irf_start` | int | 0 … 1000000 | IRF window start (separate from the conv window). Drag the green region. |
| IRF stop | `sel_irf_stop` | int | 0 … 1000000 | IRF window stop (separate from the conv window). Drag the green region. |
| Bg VV | `sel_bg_vv` | float | 0.0 … 1000000.0 | Parallel-channel background subtracted from the VV IRF (0 = auto baseline). |
| Bg VH | `sel_bg_vh` | float | 0.0 … 1000000.0 | Perpendicular-channel background subtracted from the VH IRF (0 = auto baseline). |
| Shift VV (ch) | `sel_shift_vv` | float | -100000.0 … 100000.0 (step 1.0) | Circular (wrap-around) shift of the VV IRF, in micro-time channels. |
| Shift VH (ch) | `sel_shift_vh` | float | -100000.0 … 100000.0 (step 1.0) | Circular (wrap-around) shift of the VH IRF, in micro-time channels. |

## Source

- Plugin package: `chisurf/plugins/microscopy/img_calibration/`
- Manifest: {src}`chisurf/plugins/microscopy/img_calibration/manifest.json`
- UI spec: {src}`chisurf/plugins/microscopy/img_calibration/gui/calibration.view.json`
