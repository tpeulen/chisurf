---
type: Plugin Reference
title: Mean Micro-Time
description: Per-pixel mean micro-time (arrival time) maps from TTTR imaging data.
resource: chisurf/plugins/microscopy/img_pixel_micro_time/
tags: [reference, plugins, img-pixel-micro-time, spectroscopy, imaging]
anchor: plugin-img_pixel_micro_time
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-img_pixel_micro_time)=
# Mean Micro-Time

**In ChiSurf:** [Open the tool](chisurf:tool/img_pixel_micro_time) · [load the example](chisurf:example/img_pixel_micro_time) · [guided tour](chisurf:guide/img_pixel_micro_time)

Compute for every pixel the mean arrival time of its photons after the laser pulse, as a quick picture of where the lifetime differs.

## What goes in

A photon file (TTTR) of a scan with line and frame markers, from the **Input** section. The detector setup gives the detector windows; without one, channel 0 is used.

## Steps

1. Pick the scan in the [Input section](chisurf:tool/img_pixel_micro_time#workspace_input_rows) and press **Use selected**.
2. Set [Min. photons](chisurf:tool/img_pixel_micro_time#n_ph_min). Pixels with fewer photons are set to 0.
3. Check the windows in **Detectors**.
4. Press [Run](chisurf:tool/img_pixel_micro_time#run). **Cancel** drops an unfinished result.
5. Choose the **Detector window** and look at **Intensity**, **Mean micro-time (ns)** and **Mean micro-time movie**.
6. **Add mean micro-time to HDF5** adds the maps to the imaging file, **Save container** writes them beside the photon file, and **ndX** opens them as a table of pixels.

## Results

The map is in ns: the mean of the micro times of all photons of a pixel. It is not a fluorescence lifetime. It contains the delay of the electronics, the width of the instrument response and the background, which are the same for all pixels of a detector; differences between pixels are therefore meaningful, the absolute value is not. The error of a pixel is about the lifetime divided by the square root of its number of photons: with 100 photons and 4 ns, 0.4 ns.

## Problems

- The whole map looks alike: the range of the colours is set by a few bright or empty pixels. Raise **Min. photons**.
- Values drift from frame to frame in the movie: the sample bleaches or moves, or the count rate changes.
- For a lifetime use [Phasor-FLIM](chisurf:tool/img_pixel_phasor) or [Pixel-wise MLE](chisurf:tool/img_pixel_mle).

## Learn more

- Introduction: [Introduction to imaging](/getting_started/intro_imaging.md)
- Theory: [FLIM and the phasor approach](/concepts/imaging_flim_phasor.md)
- Guide: [Confocal scan images (CLSM)](/guides/24_scan_images.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `img_pixel_micro_time` |
| Menu path | not in the menus (opened from a hub or another tool); display name Spectroscopy → Imaging → **Mean Micro-Time** |
| Categories | Spectroscopy, Imaging |
| Version | 1.0.0 |
| Surfaces | cli, emtk |
| State namespace | `img_pixel_micro_time` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Controls

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| TTTR file | `filename` | file |  |  | PTU/HT3 imaging file; CLSM markers are auto-detected from the header. |
| Min. photons | `n_ph_min` | int |  |  | Pixels with fewer photons than this are discriminated (set to 0); press Run to apply. |

### Settings

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| TTTR file | `filename` | str |  |  | PTU/HT3 imaging file with line and frame markers (or drop one onto the window: it is loaded and run). Press Enter to select a typed path. |
| Min. photons | `n_ph_min` | int |  | 0 … 1000000 | Pixels with fewer photons than this are discriminated (set to 0); press Run to apply. |
| Detector window | `display_window` | choice |  | choices: `window_names` | The detector window shown in the maps. Every window is computed and written; this only chooses which one is displayed. The windows come from the Detectors tab (or the Imaging Tools setup step); without any, the channel-0 window is used. |

## Source

- Plugin package: `chisurf/plugins/microscopy/img_pixel_micro_time/`
- Manifest: {src}`chisurf/plugins/microscopy/img_pixel_micro_time/manifest.json`
- UI spec: {src}`chisurf/plugins/microscopy/img_pixel_micro_time/gui/micro_time.view.json`
- UI spec: {src}`chisurf/plugins/microscopy/img_pixel_micro_time/gui/micro_time_emtk.view.json`
