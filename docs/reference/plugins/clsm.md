---
type: Plugin Reference
title: CLSM-Draw
description: Create CLSM-TTTR image representations, select pixels interactively, and export fluorescence-decay histograms.
resource: chisurf/plugins/microscopy/clsm/
tags: [reference, plugins, clsm, spectroscopy, imaging, lifetime]
anchor: plugin-clsm
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-clsm)=
# CLSM-Draw

**In ChiSurf:** [Open the tool](chisurf:tool/clsm) · [load the example](chisurf:example/clsm) · [guided tour](chisurf:guide/clsm)

Build images from a confocal scan recorded photon by photon, paint pixels on an image, and get the fluorescence decay of exactly those pixels.

## What goes in

A photon file (TTTR) of a laser scan with frame and line markers, or an imaging file that names its photon file. [Load example](chisurf:example/clsm) simulates a small scan of a laminar flow.

## Steps

1. Open the scan. The markers and the pixels per line are read from the header and shown under **Acquisition**.
2. Choose the [detector channels](chisurf:tool/clsm#channels_text) that are added up.
3. Press **Build CLSM**.
4. Press **Add representation**: intensity, mean micro time, or mean micro time weighted by the intensity. **Frames** shows the sum, the average or single frames.
5. Paint on the image with the left mouse button. The middle button moves the image, the wheel zooms. **Brush size (px)** and **Brush width (px)** set the brush; the brush also erases.
6. With **Live update** the decay of the painted pixels follows the brush.
7. **Add decay → ChiSurf** puts the decay into the Datasets, where you can fit it. The decay, the image (TIFF) and the regions can also be written to files.

Under **Regions** you can keep a painted area under a name, draw rectangles, ellipses and polygons, and combine regions; an inverted region selects everything outside it.

## Results

The decay holds the photons of the selected pixels in all frames, with the time axis in ns from the header. Its noise is that of counting: a region needs some thousand photons for one lifetime, and many more to tell two lifetimes apart.

## Problems

- The image is empty or sheared: the frame or line markers are wrong. Compare **Frame markers**, **Line start** and **Line stop** with the settings of the microscope.
- The mean micro time is not a lifetime: it contains the delay of the electronics and the instrument response. Compare pixels with it, and fit the decay for a lifetime.

## Learn more

- Introduction: [Introduction to imaging](/getting_started/intro_imaging.md)
- Theory: [FLIM and the phasor approach](/concepts/imaging_flim_phasor.md)
- Guide: [Confocal scan images (CLSM)](/guides/24_scan_images.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `clsm` |
| Menu path | not in the menus (opened from a hub or another tool); display name Spectroscopy → Imaging → **CLSM-Draw** |
| Categories | Spectroscopy, Imaging, Lifetime |
| Version | 2.0.0 |
| Surfaces | cli, emtk, services |
| State namespace | `clsm_draw` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### File

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| File | `filename` | file |  |  | Load a TTTR CLSM file, or an imaging HDF5 (resolved to its source photon data via the stored back-reference); markers are auto-detected. |
| Setup | `setup_name` | choice |  | choices: `setup_names` | Acquisition-setup preset. |
| Channels | `channels_text` | str |  |  | Routing channels, comma separated (e.g. 0,1). |
| CLSM | `current_clsm_name` | choice |  | choices: `clsm_image_names` | CLSM images built for the selected channels (+ to create, − to remove). |
| Image | `current_representation_name` | choice |  | choices: `representation_names` | Image representations (+ to create from the current CLSM image). |

### Acquisition

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| TTTR type | `tttr_type` | str |  |  | The photon file container type, if the file does not name it. |
| Routine | `routine` | str |  |  | The reading routine of the setup preset. |
| Frame markers | `frame_marker_text` | str |  |  | Frame marker numbers, comma separated. |
| Line start | `line_start_marker` | int |  |  | Routing marker of the start of a line. |
| Line stop | `line_stop_marker` | int |  |  | Routing marker of the end of a line. |
| Event marker | `event_type_marker` | int |  |  | Event type that carries the scanner markers. |
| Pixel/line | `pixel_per_line` | int |  |  | Pixels per line. 0 makes it equal to the number of lines. |

### Brush & Decay

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Brush size (px) | `size` | int |  | 1 … 99 | Edge length of the brush in pixels (1 to 99). |
| Brush width (px) | `width` | float |  | 0.1 … 50.0 | Width (sigma) of the brush kernel in pixels; a smaller value gives a harder edge. |
| Brush | `mode` | choice |  | choices: select, deselect | select paints pixels into the selection; deselect erases them. |
| Live update | `live_update` | bool |  |  | Recompute the decay while brushing. |
| Image type | `image_type` | choice |  | choices: Intensity, Mean micro time, Intensity, Mean micro time | Which representation Add representation computes: intensity, mean micro-time or both. |
| Min #Ph | `n_ph_min` | int |  | 0 … | Minimum photons per pixel for the mean micro time. |
| Coarsen | `tac_coarsening` | choice |  | choices: 1, 2, 4, 8, 16 | Micro-time (TAC) binning factor. |
| Frames | `frame_mode` | choice |  | choices: sum, mean, frame | How the frames of the scan are combined: sum, mean, or one frame. |
| Frame | `frame_idx` | int |  | 0 … | The frame used when Frames is set to frame. |

### General

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Regions | `regions` | region_list |  |  | Named regions. Tick to include, ~ to use everything outside one, and pick how the ticked ones combine into the selection the decay is built from. + keeps the current brush stroke. |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `clsm.setups.list` | no | List built-in CLSM acquisition-setup presets. |
| `clsm.image.info` | yes | Load a TTTR file, build a CLSM image and report its dimensions. |
| `clsm.image.representation` | yes | Compute an intensity / mean-micro-time image representation. |
| `clsm.decay.extract` | yes | Extract a decay histogram from a pixel selection. |
| `clsm.contract.describe` | no | Return the RPC contract descriptor. |

## Source

- Plugin package: `chisurf/plugins/microscopy/clsm/`
- Manifest: {src}`chisurf/plugins/microscopy/clsm/manifest.json`
- UI spec: {src}`chisurf/plugins/microscopy/clsm/gui/clsm.view.json`
