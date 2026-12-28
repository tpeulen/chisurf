---
type: Plugin Reference
title: Phasor-FLIM
description: Per-pixel phasor (g, s) maps and phasor plot from TTTR imaging data.
resource: chisurf/plugins/microscopy/img_pixel_phasor/
tags: [reference, plugins, img-pixel-phasor, spectroscopy, imaging, phasor-flim]
anchor: plugin-img_pixel_phasor
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-img_pixel_phasor)=
# Phasor-FLIM

**In ChiSurf:** [Open the tool](chisurf:tool/img_pixel_phasor) · [load the example](chisurf:example/img_pixel_phasor) · [guided tour](chisurf:guide/img_pixel_phasor)

Compute the phasor of every pixel of a scan, to see and select areas with different fluorescence lifetimes without fitting.

## What goes in

A photon file (TTTR) of a scan with line and frame markers, from the **Input** section, and if possible a measurement of the instrument response (IRF) for each detector.

## Steps

1. Pick the scan in the [Input section](chisurf:tool/img_pixel_phasor#workspace_input_rows) and press **Use selected**.
2. Set **Min photons**. Pixels with fewer photons get no phasor: they are empty in the maps and in the table and do not count in a mean.
3. Set the [Frequency](chisurf:tool/img_pixel_phasor#frequency) in MHz; −1 takes the repetition rate from the file.
4. Choose the **IRF reference** of each detector window.
5. Press [Run](chisurf:tool/img_pixel_phasor#run).
6. In the [Phasor plot](chisurf:tool/img_pixel_phasor#Phasor%20plot), add a region under **Analysis regions** (rectangle, ellipse or polygon) and drag it onto a group of pixels. **Invert** selects everything outside it; several regions are combined by *or*, *and* or *xor*.
7. [Selected](chisurf:tool/img_pixel_phasor#Selected) shows where these pixels are in the image.
8. **Add phasor to HDF5** adds the maps to the imaging file, **Save container** writes them beside the photon file, **ndX** opens them as a table.

## Results

The phasor has two coordinates, g and s: the cosine and sine transform of the decay at the chosen frequency.

- A decay with one lifetime lies on the semicircle, short lifetimes at the right (g = 1), long ones at the left (g = 0).
- A mixture lies inside, on the straight line between its components, closer to the one with more photons.
- FRET moves the donor along a curve from its lifetime without acceptor towards the right.

The more photons a pixel has, the smaller the cloud: its width falls with the square root of the number of photons.

## Problems

- Points outside the semicircle, or a dye with one lifetime inside it: the IRF is missing or wrong, or the frequency is not the repetition rate.
- All points are drawn towards g = s = 0: background without time structure. Raise **Min photons** or correct the background in [IRF & BG](chisurf:tool/img_calibration).
- Where a lifetime should lie can be looked up in the [Phasor Calculator](chisurf:tool/phasor_calculator).

## Learn more

- Introduction: [Introduction to imaging](/getting_started/intro_imaging.md)
- Theory: [FLIM and the phasor approach](/concepts/imaging_flim_phasor.md)
- Guide: [The phasor calculator: where a lifetime lands before you measure it](/guides/77_phasor_calculator.md)
- Guide: [Confocal scan images (CLSM)](/guides/24_scan_images.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `img_pixel_phasor` |
| Menu path | not in the menus (opened from a hub or another tool); display name Spectroscopy → Imaging → **Phasor-FLIM** |
| Categories | Spectroscopy, Imaging, Phasor-FLIM |
| Version | 1.0.0 |
| Surfaces | cli, emtk, services |
| State namespace | `img_pixel_phasor` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Controls

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| TTTR file | `filename` | file |  |  | PTU/HT3 imaging file; CLSM markers auto-detected. |
| Min photons | `n_ph_min` | int |  | 1 … 10000 | Minimum photons per pixel for a valid phasor. |
| Frequency (MHz, -1=auto) | `frequency` | float |  | -1.0 … 1000.0 (step 1.0) | Modulation frequency; -1 auto-derives from the TTTR header. |
| Phasor cursors | `cursors` | region_list |  |  | Cursors on the (g, s) plane. Draw an ellipse round a lifetime cluster, a polygon round one that is neither round nor elliptical, or several combined; ~ selects everything outside. The Selected dock shows the pixels they pick out. |

### Settings

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| TTTR file | `filename` | str |  |  | PTU/HT3 imaging file with line and frame markers (or drop one onto the window: it is loaded and run). The scanner geometry is read from its header. Press Enter to select a typed path. |
| Min photons | `n_ph_min` | int |  | 1 … 10000 | Minimum photons per pixel for a valid phasor; Run applies a changed value. |
| Frequency (MHz, -1=auto) | `frequency` | float |  | -1.0 … 1000.0 (step 1.0) | Modulation frequency in MHz; -1 derives it from the TTTR header. Run applies a changed value. |
| View | `view_tab` | choice |  | choices: `tab_titles` | Bring any map or plot tab forward, also when the row of tabs is wider than the window. |
| Detector window | `display_window` | choice |  | choices: `window_names` | The detector window shown in the maps. Every window is computed and written; this only chooses which one is drawn. The windows come from the Detectors tab (or the Imaging Tools setup step); without any, the channel-0 window is used. |

### IRF reference

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Window | `irf_window` | choice |  | choices: `irf_window_choices` | The detector window whose IRF is edited. |
| IRF file | `irf_path` | str |  |  | Photon file of the instrument response of this window. Empty: the uncalibrated phasor. Press Enter to adopt a typed path. |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `phasor.describe` | no | Return phasor toolkit capabilities and defaults (frequency, harmonic, overlay sets, filters). |
| `phasor.apparent_lifetime` | no | Apparent phase (tau_phi) and modulation (tau_m) lifetimes from g, s maps. |
| `phasor.filter` | no | NaN-safe median or gaussian filtering of g, s phasor maps. |
| `phasor.component_fraction` | no | Fraction of component 1 by projection onto the two-component line. |
| `phasor.unmix` | no | Non-negative, sum-to-one fractions for N >= 2 component phasors. |
| `phasor.cursor_mask` | no | Boolean mask of the pixels a phasor cursor selects (circle, ellipse, or any region). |
| `phasor.pseudo_color` | no | Colorize a stack of boolean masks into an RGB label image. |
| `phasor.overlays` | no | Reference-geometry polylines (semicircle, lifetime grid/ticks, FRET, component line). |

## Source

- Plugin package: `chisurf/plugins/microscopy/img_pixel_phasor/`
- Manifest: {src}`chisurf/plugins/microscopy/img_pixel_phasor/manifest.json`
- UI spec: {src}`chisurf/plugins/microscopy/img_pixel_phasor/gui/phasor.view.json`
- UI spec: {src}`chisurf/plugins/microscopy/img_pixel_phasor/gui/phasor_emtk.view.json`
