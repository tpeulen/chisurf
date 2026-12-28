---
type: Plugin Reference
title: CLSM Simulator
description: Generate a synthetic CLSM photon image from an intensity image + per-detector lifetime map(s).
resource: chisurf/plugins/microscopy/clsm_generator/
tags: [reference, plugins, clsm-generator, spectroscopy, imaging, simulation]
anchor: plugin-clsm_generator
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-clsm_generator)=
# CLSM Simulator

**In ChiSurf:** [Spectroscopy → Imaging → CLSM Simulator](chisurf:tool/clsm_generator) · [load the example](chisurf:example/clsm_generator) · [guided tour](chisurf:guide/clsm_generator)

Simulate the photons of a confocal scan from an image of the intensity and an image of the lifetime, to test an imaging analysis on data whose answer you know.

## What goes in

- [Intensity map](chisurf:tool/clsm_generator#Intensity%20image): the relative brightness of each pixel.
- [Lifetime maps](chisurf:tool/clsm_generator#Add%20lifetime%20maps): one image in ns for each detector, in the order of the detectors.

Both are TIFF, NPY or NPZ files of the Datasets, all with the same number of pixels. [Load example](chisurf:example/clsm_generator) brings a set.

## Steps

1. Pick the maps and press **Use selected** in each section.
2. Under **Simulation** set the pixel size (µm), the dwell time, the number and width (ns) of the micro-time channels, the instrument response and the brightness. The time between two pulses is the number of channels times their width.
3. Press [Generate](chisurf:tool/clsm_generator#Generate).
4. Compare the [maps](chisurf:tool/clsm_generator#Maps): the brightness and lifetimes that went in and the intensity that came out.
5. [Save photon stream](chisurf:tool/clsm_generator#Save%20photon%20stream) writes a container (`.pto`), PTU, SPC, HT3 or NPZ, and a TIFF of the intensity beside it.

**Save settings** writes paths, order and numbers to a file that you can pick again under **Load settings**.

## Results

The number of photons in a pixel scatters around the given brightness as in a real measurement (Poisson), and their micro times follow the lifetime convolved with the instrument response. Lifetimes and intensities are rounded to a fixed number of levels (**τ levels**, **Intensity levels**); more levels take longer.

## Problems

- *Different sizes*: all maps need the same shape. A stack of images is reduced to one image.
- The decay does not end within the period: choose channels times width at least five times the longest lifetime.
- **Cancel generation** waits for the running step and then drops the result. An earlier result stays.

## Learn more

- Introduction: [Introduction to simulation](/getting_started/intro_simulation.md)
- Theory: [Simulating single-molecule photon streams](/concepts/photophysics_simulation.md)
- Guide: [CLSM Simulator: a scan whose answer is known](/guides/98_clsm_generator.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `clsm_generator` |
| Menu path | Spectroscopy → Imaging → **CLSM Simulator** |
| Categories | Spectroscopy, Imaging, Simulation |
| Version | 1.0.0 |
| Surfaces | emtk |
| State namespace | `clsm_generator` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Inputs

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Intensity image | `sel_intensity` | file |  |  | Intensity image (TIFF or .npy/.npz); sets the per-pixel brightness. |
| Lifetime map(s) | `sel_lifetime_files` | path_list |  |  | One fluorescence-lifetime map (ns) per detector channel, matching the intensity-image shape. |

### Simulation

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Pixel size (µm) | `pixel_size` | float |  | 0.001 … 100.0 | Physical pixel size. |
| Dwell | `dwell` | float |  | 0.0001 … 100.0 | Per-pixel dwell time (simulator macro-time units). |
| Micro-time channels | `n_micro` | int |  | 8 … 65536 | Number of micro-time (TAC) channels. |
| Channel width (ns) | `dt` | float |  | 0.0001 … 10.0 | Micro-time channel width; the excitation period is n_micro × dt. |
| Brightness | `brightness_scale` | float |  | 1.0 … 1000000.0 | Peak photon emission rate per detector at the brightest input pixel. Counts also depend on dwell time and the excitation profile. |
| IRF centre | `irf_center` | float |  | 0.0 … 100000.0 | Gaussian IRF centre (micro-time channels). |
| IRF σ | `irf_sigma` | float |  | 0.1 … 10000.0 | Gaussian IRF width (micro-time channels). |
| τ levels | `n_lifetime_levels` | int |  | 1 … 256 | Quantisation levels for the lifetime axis (more = finer, slower). |
| Intensity levels | `n_intensity_levels` | int |  | 1 … 256 | Quantisation levels for the intensity axis. |

## Source

- Plugin package: `chisurf/plugins/microscopy/clsm_generator/`
- Manifest: {src}`chisurf/plugins/microscopy/clsm_generator/manifest.json`
- UI spec: {src}`chisurf/plugins/microscopy/clsm_generator/gui/generator.view.json`
