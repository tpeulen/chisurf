---
type: Plugin Reference
title: RICS Precision
description: Predict how precisely a raster scan (RICS) will measure a diffusion coefficient, and find the dwell time that measures it best — from the intended settings alone, before the microscope time is spent.
resource: chisurf/plugins/calculator/rics_precision/
tags: [reference, plugins, rics-precision, tools, calculators, imaging]
anchor: plugin-rics_precision
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-rics_precision)=
# RICS Precision

**In ChiSurf:** [Tools → Calculators → RICS Precision](chisurf:tool/rics_precision) · [guided tour](chisurf:guide/rics_precision)

Find out before the measurement how precisely a scan will measure a diffusion coefficient, and which scan speed is best.

## Steps

1. Enter the [D](chisurf:tool/rics_precision#diffusion_coefficient) you expect (µm²/s), the number of molecules in view and the brightness (kHz per molecule).
2. Enter the beam waist (µm) and the [pixel size](chisurf:tool/rics_precision#pixel_size_nm) (nm).
3. Enter the [pixel dwell time](chisurf:tool/rics_precision#pixel_time_us) (µs), the image size and the number of frames of your plan.
4. Press [Predict](chisurf:tool/rics_precision#request_predict) and look for the lowest point of the [curve](chisurf:tool/rics_precision#plot).

## Why there is a best speed

Choosing a scan speed is a trade-off with a minimum in the middle:

* **Too fast** — the molecule has barely moved between neighbouring pixels, so
  the correlation carries almost no information about D, and few photons land in
  each pixel.
* **Too slow** — it has already decorrelated by the time the next pixel is read,
  so the correlation has decayed before you sample it.

Where that minimum lies depends on the D you are trying to measure — which is
the number you do not have yet. Hence a planner: put in the D you expect, and
see which settings can resolve it.

## Results

The plot is the predicted relative error against pixel dwell time, with your own
setting marked in orange. Both ends rise; the useful region is the trough. The
slow end may flatten or fall again: the number of frames is fixed, so a slower
scan is also a longer one. Compare the **Frame (ms)** column of **Numbers** before
you choose such a dwell time.

The status line turns that into a sentence — how good your setting is, and how
much better the best dwell would be. If the error still falls at the shortest or
the longest dwell time tried, it says that the best one lies beyond.

Rough guide to the numbers:

| Predicted error | Meaning |
| --- | --- |
| below 5 % | good; differences between conditions will be measurable |
| 5–20 % | usable for a large effect |
| 20–50 % | poor; only order-of-magnitude statements |
| above 50 % | the acquisition cannot measure this D |

**Read the position of the minimum as an order of magnitude, not a setting to
dial in.** The prediction is a Monte-Carlo estimate and carries roughly
1/sqrt(2 × repeats) of its own uncertainty — about 11 % at the default. On a
flat stretch of the curve, neighbouring points swap places from noise alone.

## What actually moves the answer

* **Frames** — precision improves as the square root, so halving the error costs
  four times the acquisition. This is usually the cheapest lever.
* **Brightness** — the dominant lever after that. A dim label cannot be rescued
  by scanning cleverly.
* **Molecules in view** — too few is noisy; too many sinks the correlation
  amplitude (which goes as 1/N) into the background.
* **Image size** — a larger frame averages more pixel pairs, at the cost of a
  longer frame time.
* **Beam waist** — measure it with the waist calibration rather than guessing.
  Every predicted error scales with it.

## Problems

The prediction takes long:

The estimator computes the full covariance of the correlation estimator, which
grows as the **fourth power** of the number of lags fitted. Raising *Lags fitted*
from 4 to 8 costs sixteen times as much. The default is deliberately below the
reference implementation's 15.

## Learn more

- Introduction: [Introduction to imaging](/getting_started/intro_imaging.md)
- Theory: [Scan precision: choosing a dwell time before you measure](/concepts/scan_precision.md)
- Guide: [Planning a scan: which dwell time measures D best?](/guides/45_scan_precision.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `rics_precision` |
| Menu path | Tools → Calculators → **RICS Precision** |
| Categories | Tools, Calculators, Imaging |
| Version | 1.0.0 |
| Surfaces | cli, emtk |
| State namespace | `rics_precision` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Sample

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| D (µm²/s) | `diffusion_coefficient` | float |  | 1e-06 … 100000.0 | The diffusion coefficient you expect to measure. This is the awkward part of planning a scan: the best settings depend on the answer you do not have yet, so use a literature value or a guess and check how sensitive the prediction is to it. A free dye is a few hundred; a labelled protein a few tens; a membrane protein below one. |
| Molecules in view | `n_particles` | float |  | 0.01 … 1000000.0 | Number of fluorescent molecules in the illuminated region. Too few and the correlation is noisy; too many and its amplitude (which goes as 1/N) sinks into the background. |
| Brightness (kHz/molecule) | `brightness_khz` | float |  | 0.001 … 100000.0 | Photons per second from a single molecule at the centre of the focus. This is the dominant lever on precision after the number of frames — a dim label cannot be rescued by scanning cleverly. |

### Optics

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| w_r (µm) | `w_r` | float |  | 0.001 … 100.0 | Lateral beam waist. Measure it with the waist calibration rather than guessing: every predicted error scales with it. |
| w_z (µm) | `w_z` | float |  | 0.001 … 1000.0 | Axial beam waist. Only its ratio to w_r matters here. |
| Pixel size (nm) | `pixel_size_nm` | float |  | 1.0 … 100000.0 | Physical pixel size. It should sample the waist several times over — around 4 to 6 pixels across w_r — or the spatial shape of the correlation is undersampled. |
| Membrane (2-D) | `two_d` | bool |  |  | Use the 2-D geometry for a membrane or a surface, which has different shape factors from a 3-D focus. |

### Scan

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Pixel dwell (µs) | `pixel_time_us` | float |  | 0.01 … 100000.0 | The dwell time you plan to use. It is marked on the curve so you can see how far it sits from the optimum. |
| Line overhead × | `line_overhead` | float |  | 1.0 … 100.0 | How much longer a line takes than the sum of its pixels, from flyback and settling. 1.2 means 20 % overhead. The sweep scales the line time with the dwell, because a line cannot stay short as its pixels grow. |
| Pixels per line | `nx` | int |  | 8 … 4096 | Image width. A larger image averages more pixel pairs and so measures better, at the cost of a longer frame. |
| Lines per frame | `ny` | int |  | 8 … 4096 | Image height. |
| Frames | `n_images` | int |  | 1 … 100000 | Frames averaged. Precision improves as the square root of this, so halving the error costs four times the acquisition time. |

### Estimator

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Lags fitted | `n_lags` | int |  | 1 … 15 | Largest lag included on each axis. Cost grows as the fourth power of this, so raising it is expensive; the reference implementation uses 15. It must stay below half the smaller image dimension — a lag is averaged over the pixel pairs that realise it, and a small image holds too few. |
| Repeats | `n_repeats` | int |  | 5 … 2000 | Monte-Carlo realisations behind each point. The predicted error carries an uncertainty of roughly 1/sqrt(2N) itself — about 11 % at 40 — which is why the position of the minimum is only good to an order of magnitude. |
| Seed | `seed` | int |  | 0 … 1000000 | Random seed, so a quoted prediction can be reproduced. |

## Source

- Plugin package: `chisurf/plugins/calculator/rics_precision/`
- Manifest: {src}`chisurf/plugins/calculator/rics_precision/manifest.json`
- UI spec: {src}`chisurf/plugins/calculator/rics_precision/gui/precision.view.json`
- UI spec: {src}`chisurf/plugins/calculator/rics_precision/gui/precision_emtk.view.json`
