---
type: Plugin Reference
title: Drift Correction
description: Measure and remove inter-frame sample drift in TIFF stacks and photon-stream images. Photon streams are corrected photon by photon, so lifetimes and correlations stay valid.
resource: chisurf/plugins/microscopy/img_drift/
tags: [reference, plugins, img-drift, spectroscopy, imaging]
anchor: plugin-img_drift
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-img_drift)=
# Drift Correction

**In ChiSurf:** [Spectroscopy → Imaging → Drift Correction](chisurf:tool/img_drift) · [load the example](chisurf:example/img_drift) · [guided tour](chisurf:guide/img_drift)

Measure how the sample moved between the frames of an image series, and move the frames back. Stacks of a camera and photon files of a scan are both possible.

## What goes in

A TIFF stack or a photon file (TTTR) of a scan with several frames. [Load example](chisurf:example/img_drift) brings a stack with a known drift.

## Steps

1. Pick the [stack](chisurf:tool/img_drift#filename).
2. Choose the [Reference](chisurf:tool/img_drift#reference) and the [channel](chisurf:tool/img_drift#channel) with the clearest structure.
3. Press [Measure](chisurf:tool/img_drift#computed).
4. Look at the [Drift trace](chisurf:tool/img_drift#Drift%20trace): it must be smooth. Then compare the images [before and after](chisurf:tool/img_drift#Projection).
5. **Export stack** writes the corrected images, **Export shifts** the numbers.

It is its own tool (**Spectroscopy › Imaging › Drift Correction**), not a step
of the Image Tools pipeline: it reads its own stack and takes neither the shared
detector setup nor the pipeline's source. Use it *before* the per-pixel maps,
because every map is built from frames that must already be aligned: correct the
stack here, export it, and open the corrected stack where the analysis continues.

## Why it matters

For a plain intensity image, drift is a cosmetic blur in the summed projection.
For anything that correlates frames it is a **systematic error**, because a
translation lowers the overlap of two frames just as diffusion does. TICS, which
looks at zero spatial lag only, reports a larger diffusion coefficient. STICS sees
the correlation peak move and reports a flow that is not there. iMSD does the same
when its fit lets the peak move, and gives a larger diffusion coefficient when the
peak is kept at the origin (flow fixed at 0, the default of ChiSurf's image
correlation model).

The number to look at is the **maximum drift** in the status line:

* **below one pixel** — the correction changes nothing; leave it off;
* **a few pixels** — worth correcting before any frame-lag analysis;
* **beyond the beam waist** — any frame-lag result from the raw data was
  compromised, not merely noisy.

## How the measurement works

Each frame is cross-correlated with a reference frame by FFT, and the position
of the correlation peak is the displacement. The correlation is blurred
slightly before the peak is located, so that a noise-driven tie between two
neighbouring pixels cannot flip the answer by a whole pixel.

It assumes **pure translation** — no rotation, no scaling, no deformation. A
sample that rotates or a cell that changes shape will not be corrected by this,
and the drift trace will look erratic rather than smooth.

**Reference**

* **First frame** — every frame compared with frame 0. Right for slow monotonic
  stage drift, and error never accumulates.
* **Previous frame** — consecutive frames compared and the shifts accumulated.
  Follows non-monotonic wander, but small per-frame errors add up over a long
  series.
* **Stack mean** — compared against the average of all frames; a compromise for
  noisy data with no single good reference.

**Measure on** picks the channel that drives the estimate. The sample moves as a
whole, so one channel is measured and the correction is applied to all of them.
Choose the brightest, most structured channel — a flat or empty channel gives a
soft peak and an unreliable shift.

## How the correction is applied

**Wrapping** rolls the content that leaves one edge back in at the other. No
signal is lost, which is why it is the reference behaviour, but the wrapped
strip at the edge is meaningless — do not analyse it.

**Blanking** discards what moves out of frame and leaves the vacated strip
empty. The edges then carry no signal.

Either way the correction is applied in **whole pixels**. Sub-pixel refinement
sharpens the *measurement* (useful for reading off a slow drift rate) but the
image itself is only ever moved by integers, since moving photons between
pixels cannot be fractional.

## Photon files are corrected photon by photon

A photon-stream image is not an array of intensities — each pixel holds a list of
photons, with their arrival times and micro-times. Correcting it therefore
**moves photons between pixels** rather than resampling numbers.

That matters because the corrected image is still a real photon image: lifetime
fits, decay extraction and correlation all remain valid afterwards. Shifting a
rendered intensity image would have thrown that information away.

## Results

* **Drift trace** — displacement per frame. A straight line is stage drift; a
  step is a bump or a refocus; noise about zero means there was nothing to
  correct.
* **Before / After projections** — all frames summed, either side of the
  correction. If it worked, features are visibly sharper on the right. If the
  two look the same, there was no drift.
* **Shifts table** — the per-frame numbers, exportable as CSV.
* **Export stack** — the corrected stack as a multi-page TIFF.

## Problems

- The trace jumps from frame to frame: too little structure or too few photons. Raise the **Smoothing (σ px)** or choose another channel.
- The images do not get sharper: the sample rotated or changed its shape. This tool corrects shifts only.

## Learn more

- Introduction: [Introduction to imaging](/getting_started/intro_imaging.md)
- Theory: [Drift correction](/concepts/drift_correction.md)
- Guide: [Drift correction](/guides/43_drift_correction.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `img_drift` |
| Menu path | Spectroscopy → Imaging → **Drift Correction** |
| Categories | Spectroscopy, Imaging |
| Version | 1.0.0 |
| Surfaces | cli, emtk |
| State namespace | `img_drift` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Settings

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Image | `filename` | data_source |  | The stack to correct: a TIFF stack, or a photon-stream file (PTU/HT3/…) reconstructed into a confocal-scan image. Photon streams are corrected photon by photon, so the result stays usable for lifetime and correlation analysis. |
| Measure on | `channel` | choice | choices: `channel_names` | Channel the drift is measured on. The sample moves as a whole, so one channel drives the estimate and the correction is applied to all of them. Pick the brightest, most structured channel — a flat, empty channel gives a soft correlation peak and an unreliable shift. |
| Reference | `reference` | choice | choices: First frame (`first`), Previous frame (`previous`), Stack mean (`mean`) | Which frame each frame is compared with. 'First frame' is right for slow monotonic drift and never accumulates error. 'Previous frame' follows non-monotonic wander but lets small per-frame errors add up over a long series. 'Stack mean' is a compromise for noisy data. |
| Apply by | `mode` | choice | choices: Wrapping (keep all signal) (`wrap`), Blanking (drop what leaves) (`constant`) | Wrapping rolls the content that leaves one edge back in at the other, conserving every photon but making the wrapped strip meaningless. Blanking discards it and leaves the vacated strip empty — honest, but the edges then carry no signal. Wrapping matches the reference implementation. |

### Estimator

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Smoothing (σ px) | `smooth` | float | 0.0 … 20.0 | Gaussian blur applied to the correlation before the peak is located. Guards against a noise-driven tie between two neighbouring pixels flipping the answer by one pixel. Zero disables it. |
| Sub-pixel refinement | `subpixel` | bool |  | Refine each integer peak by fitting a parabola through its neighbours. Useful for slow drift measured over many frames; the correction itself is still applied in whole pixels. |

## Source

- Plugin package: `chisurf/plugins/microscopy/img_drift/`
- Manifest: {src}`chisurf/plugins/microscopy/img_drift/manifest.json`
- UI spec: {src}`chisurf/plugins/microscopy/img_drift/gui/drift.view.json`
- UI spec: {src}`chisurf/plugins/microscopy/img_drift/gui/drift_emtk.view.json`
