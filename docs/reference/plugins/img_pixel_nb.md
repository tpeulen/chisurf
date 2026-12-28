---
type: Plugin Reference
title: Number & Brightness
description: 'Per-pixel Number & Brightness from TTTR imaging stacks: apparent B and N, molecular brightness and number, cross N&B, analog-detector calibration, bleaching detrending, and gating a brightness population back onto the image.'
resource: chisurf/plugins/microscopy/img_pixel_nb/
tags: [reference, plugins, img-pixel-nb, spectroscopy, imaging]
anchor: plugin-img_pixel_nb
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-img_pixel_nb)=
# Number & Brightness

**In ChiSurf:** [Open the tool](chisurf:tool/img_pixel_nb) · [load the example](chisurf:example/img_pixel_nb) · [guided tour](chisurf:guide/img_pixel_nb)

Find out where in an image molecules form dimers or larger complexes: Number & Brightness (N&B) measures, pixel by pixel, **how many molecules** are in
the observation volume and **how bright each one is**, from the frame-to-frame
fluctuations of an image stack (Digman et al. 2008).

## What goes in

At least 50, better 100 or more, frames of the same field: a photon file (TTTR) of a scan or a TIFF stack. [Load example](chisurf:example/img_pixel_nb) brings one with a known answer. The pixel dwell must be short compared with the time a molecule stays
in the focus, so that the fluctuation is not averaged out within one dwell. The
frame time must be long compared with it, so that the molecules have exchanged when
the same pixel is measured again.

## What is computed

For every pixel, over the frames, the mean ⟨k⟩ and variance σ² give

| Map | Formula | Meaning |
| --- | --- | --- |
| B | σ²/⟨k⟩ | apparent brightness; 1 for immobile or Poisson-only pixels |
| N | ⟨k⟩²/σ² | apparent number |
| ε | (B − 1)/γ | molecular brightness, counts per pixel dwell per molecule |
| n | γ⟨k⟩/(B − 1) | molecule number |

An **analog** detector with gain S, offset k₀ and read-noise variance σ₀² uses
I = ⟨k⟩ − k₀ and V = σ² − σ₀²: B = V/I, ε = (V − S·I)/(S·I)/γ, n = γ·I²/(V − S·I).
γ is the observation-volume shape factor: 1 reports the values as Digman et al.
define them, 1/√8 = 0.3536 (3-D Gaussian) gives the γ-corrected values.

**Cross N&B** between two detector windows uses the covariance C:
B_cross = C/√(⟨a⟩⟨b⟩) — without −1, because shot noise does not correlate
between detectors — and N_cross = ⟨a⟩⟨b⟩/C.

## Steps

1. Pick the scan and press **Use selected**. The detector windows come from the detector setup, inside [Image Tools](chisurf:tool/imaging_tools) from its step **Setup**.
2. **Correct the stack.** Bleaching and immobile structure add variance that is
   not number fluctuation: use *Detrend segments* for bleaching, *Subtract* /
   *Add back* for immobile structure and drifts. Always add a mean back after
   subtracting one — B divides by it.
3. **Set the detector.** Dead time (with the pixel dwell) for bright samples; for
   an analog detector, image a static gradient, Run, and press
   **Calibrate analog**.
4. **Run**, then read the ε and n maps.
5. **Gate.** Under *Analysis regions* add a rectangle, ellipse or polygon on the *Parameter plane* (default intensity versus B) and drag its handles;
   *Gated pixels* shows where that population is in the image.
6. **Add N&B to HDF5** to keep the maps beside other per-pixel results.

## Results

- **ε**: brightness of one molecule in counts per dwell time. Compare it with the brightness of a monomer measured with the same laser power and dwell time: twice the value means dimers.
- **n**: number of molecules in the focus.
- **B** = 1 means that the pixel fluctuates by photon noise only: nothing moves there.

## Problems

- Everything is brighter than expected, and the edges of cells most: the sample moved or bleached. Correct the stack.
- ε has a large spread: average over an area of pixels; the values of single pixels are very uncertain with few frames.
- ε is close to zero: too few counts per dwell time. Use more laser power or a longer dwell time.

## Settings

* **Background**: counts per dwell time that come from no molecule, for example measured in a
  buffer. They are taken off the mean, and their shot noise off the variance.
* **Dead time** (ns): after a photon the detector is blind for this time. The mean and the variance
  are corrected for the lost photons, so light that does not fluctuate has ε = 0. 0 switches the
  correction off.
* **Moment smoothing** smooths the mean and standard-deviation maps before the
  ratios are formed (box, disk or Gaussian of the given radius). It trades
  resolution for precision.
* **Detrending** divides the variance by K − 2·segments rather than K − 1: each
  fitted line removes two degrees of freedom, and ignoring it biases B low.
* The variance is the unbiased sample variance (K − 1); the population variance
  would bias B low by (K − 1)/K.

## Learn more

- Introduction: [Introduction to imaging](/getting_started/intro_imaging.md)
- Theory: [Number & Brightness: molecule number and oligomeric state from pixel fluctuations](/concepts/number_and_brightness.md)
- Guide: [Number & Brightness](/guides/67_number_and_brightness.md)
- Literature: {cite}`digman2008b`; {cite}`dalal2008`

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `img_pixel_nb` |
| Menu path | not in the menus (opened from a hub or another tool); display name Spectroscopy → Imaging → **Number & Brightness** |
| Categories | Spectroscopy, Imaging |
| Version | 1.0.0 |
| Surfaces | cli, emtk |
| State namespace | `img_pixel_nb` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Settings

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| TTTR file | `filename` | file |  |  | Confocal photon-stream file (PTU/HT3/…) with line and frame markers; N&B needs many frames of the same field. The step-0 detector setup decides which windows are analysed. |
| View | `view_tab` | choice |  | choices: `tab_titles` | Bring any map or plot tab forward, also when the row of tabs is wider than the window. |
| Detector window | `display_window` | choice |  | choices: `window_names` | The detector window shown in the maps. Every window is computed and written; this only chooses which one is drawn. The windows come from the Detectors tab (or the Imaging Tools setup step); without any, the channel-0 window is used. |

### Stack corrections

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Subtract | `subtract` | choice |  | choices: none, frame_mean, pixel_mean, moving_average | Removed from every frame before the moments are taken: the frame mean (whole-frame intensity changes), the pixel mean over frames (immobile structure) or a sliding box average (slow drifts and immobile structure together). The box is set below. |
| Add back | `add` | choice |  | choices: none, total_mean, frame_mean, pixel_mean, moving_average | Added back after subtracting. B = σ²/⟨k⟩ divides by the mean, so a subtraction must be followed by adding a mean back — the total mean or the pixel mean — or B loses its meaning. |
| Box (px) | `box_pixels` | int |  | 1 … 256 | Lateral edge of the moving-average box (both axes). An even box is centred one pixel early, as the reference implementation does. |
| Box (frames) | `box_frames` | int |  | 1 … 10000 | Temporal length of the moving-average box. It must be long compared with the number fluctuations you want to keep, or the subtraction removes the signal N&B measures. |
| Background | `background` | float |  |  | Counts per pixel dwell that come from no molecule (dark counts, scattered light). They are taken off the mean, and their shot noise off the variance. |
| Detrend segments | `detrend_segments` | int |  | 0 … 1000 | Bleaching correction: fit a straight line to every pixel within each of this many time segments, subtract it and add the pixel mean back. 0 switches it off. A bleaching decay inflates σ² and therefore B; several short lines follow the decay where one cannot. |

### Detector

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Dead time (ns) | `dead_time_ns` | float |  | 0.0 … 1000000.0 | Detector dead time. The mean and the variance are corrected for the photons it lost, so light that does not fluctuate has ε = 0; it needs the pixel dwell T below. 0 switches the correction off. |
| Pixel dwell (µs) | `pixel_dwell_us` | float |  | 0.0 … 1000000.0 | Time the beam spends on one pixel; only used by the dead-time correction. |
| Gain S | `gain` | float |  | 0.0 … | Analog detectors only: counts per photon, from a static-gradient calibration (toolbar: Calibrate analog). 1 for a photon-counting detector. |
| Offset | `offset` | float |  |  | Analog detectors only: the signal of zero photons, from the same calibration. 0 for a photon-counting detector. |
| Read variance σ₀² | `read_variance` | float |  | 0.0 … | Analog detectors only: variance of the dark signal (measure it with the shutter closed). 0 for a photon-counting detector. |

### Estimator

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Shape factor γ | `gamma` | float |  | 0.01 … 10.0 | Observation-volume shape factor. ε is divided and n multiplied by γ. 1 reports ε and n as Digman et al. define them; 0.3536 (1/√8, 3-D Gaussian) gives the γ-corrected values of the reference implementation. |
| Moment smoothing | `smoothing` | choice |  | choices: none, average, disk, gaussian | Smooth the mean and standard-deviation maps before forming B and N: a box of Radius pixels, a disk of radius Radius−1, or a Gaussian of σ = Radius/2. Trades resolution for a less noisy brightness map. |
| Radius | `radius` | float |  | 0.0 … 50.0 | Size of the moment smoothing. 1 or less switches the smoothing off. |
| Median filter (ε, n) | `median` | bool |  |  | Pass the ε and n maps through a 3×3 median filter, which removes single hot pixels without blurring edges. |

### Parameter plane / gates

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Plane x | `plane_x` | choice |  | choices: `plane_axis_names` | Horizontal axis of the parameter plane. Intensity ⟨k⟩ against brightness is the classic N&B plot: at equal intensity, monomers and oligomers separate by brightness. |
| Plane y | `plane_y` | choice |  | choices: `plane_axis_names` | Vertical axis of the parameter plane (mean, B, N, epsilon or n). |
| Bins | `plane_bins` | int |  | 8 … 512 | Bins per axis of the parameter-plane histogram. |
| Log counts | `log_histogram` | bool |  |  | Show the parameter-plane histogram on a logarithmic count scale, so a small population stays visible next to the dominant one. |
| Gate regions | `gates` | region_list |  |  | Regions drawn on the parameter plane. The pixels whose (x, y) fall inside are selected and shown in the Gated pixels map — a brightness population, back on the image. Tick to include, ~ for everything outside. |

### Cross N&B

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Cross with | `cross_window` | choice |  | choices: `cross_window_names` | Second detector window for cross N&B with the displayed one. B_cross = cov/√(⟨a⟩⟨b⟩) has no −1: shot noise is uncorrelated between detectors, so B_cross ≈ 0 means the two labels move independently and B_cross > 0 that they move together. |

## Source

- Plugin package: `chisurf/plugins/microscopy/img_pixel_nb/`
- Manifest: {src}`chisurf/plugins/microscopy/img_pixel_nb/manifest.json`
- UI spec: {src}`chisurf/plugins/microscopy/img_pixel_nb/gui/nb.view.json`
- UI spec: {src}`chisurf/plugins/microscopy/img_pixel_nb/gui/nb_emtk.view.json`
