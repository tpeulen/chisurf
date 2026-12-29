---
type: Getting Started
title: Introduction to imaging
description: What a scanned photon-counting image tells you beyond intensity (lifetime and phasor per pixel, number and brightness, transport, tracks), what you need to measure, the path through ChiSurf's Image Tools, and the usual mistakes.
tags: [getting-started, introduction, imaging, flim, phasor, clsm, image-correlation, tracking]
anchor: intro-imaging
---

(intro-imaging)=
# Introduction to imaging

(intro-imaging-question)=
## The question

- Where is the labelled species, and what is its fluorescence lifetime there?
- Where does FRET happen, and how much?
- How many molecules are in a pixel, and how bright is one particle (monomer or
  oligomer)?
- How do the molecules move: diffusion, flow, binding?
- Where are single particles, and which path do they take?

(intro-imaging-principle)=
## The principle

A laser-scanning microscope moves the focus over the sample line by line. With
photon counting, every photon is stored with its arrival time, its micro-time
and its detector, and the scanner adds markers for the start of each frame and
line. From these markers ChiSurf sorts the photons into pixels. One scan then
gives several pictures:

- the **intensity**, the number of photons per pixel;
- the **lifetime**, from the micro-times of the photons of a pixel;
- the **phasor**, two numbers $(g, s)$ per pixel that summarize the decay of
  the pixel without a fit. All pixels with the same single lifetime fall on
  one point of a semicircle; a mixture of two species lies on the line between
  their two points.

```{figure} figures/principle_imaging.png
:name: fig-principle-imaging
:width: 100%

A simulated cell with a lifetime of 3.2 ns in the cytoplasm and 1.6 ns in the
nucleus. **Left:** intensity. **Middle:** mean arrival time of the photons of
each pixel. **Right:** the phasor of each bright pixel. The two compartments
form two clouds on the semicircle; the red points mark the exact positions of
1.6 ns and 3.2 ns for a laser period of 25 ns.
```

The scan also has a time structure: neighbouring pixels are recorded
microseconds apart, lines milliseconds apart, frames seconds apart.
Fluctuations of the intensity between pixels, lines and frames therefore
report on motion and on the number of molecules, as in FCS
({ref}`intro-fcs`), but with a map as the result:

- **Number and brightness** uses the mean and the variance of each pixel over
  the frames.
- **Image correlation** (RICS, STICS, pair correlation) uses the correlation
  between pixels in space and time.
- **Particle tracking** follows single bright spots from frame to frame.

Theory: {ref}`concept-imaging-flim-phasor`, {ref}`concept-number-and-brightness`,
{ref}`concept-image-correlation`, {ref}`concept-pair-correlation`,
{ref}`concept-particle-tracking`, {ref}`concept-colocalization`,
{ref}`concept-region-properties`, {ref}`concept-point-spread-function`,
{ref}`concept-frc-resolution`.

(intro-imaging-measure)=
## What you need to measure

| Measurement | Why | Without it |
|---|---|---|
| The scan as a photon file with frame and line markers | pixels are built from the markers | no image; an image stack (TIFF) carries intensity only |
| Enough photons per pixel: about 100 photons give one lifetime to about 10 %; two lifetimes need thousands | the photon number sets the precision | noisy maps; bin pixels or analyse regions instead |
| An instrument response or a reference dye of known lifetime | it fixes the time zero of the decay and the phasor | lifetimes and phasors are shifted |
| For number and brightness and image correlation: 50 or more frames, the pixel size and the pixel dwell time | the analysis uses fluctuations in time and the scan speed | no absolute numbers |
| A sample that does not move or bleach during the scan | both add fluctuations that are not molecular | false brightness, false motion |

(intro-imaging-path)=
## The path through the program

*Spectroscopy → Imaging → Image Tools* holds the imaging steps in one window;
the detector setup and the photon file are chosen once and shared by all steps
({doc}`/guides/98_imaging_tools`). Your own scan gets in through the
**Datasets** list: drop the file on the ChiSurf window or use *File → Add
data…*. Every step then lists it in its input table.

1. **Setup** and **Browser**: define the detectors and choose the photon image
   ({doc}`/guides/86_image_browser`).
2. **1. Intensity**, **3. Mean Micro-Time**: the first maps
   ({doc}`/guides/24_scan_images`).
3. **4. IRF & BG**, **5. Phasor-FLIM**, **6. Pixel-wise MLE**: calibrated
   lifetimes per pixel ({doc}`/guides/99_img_calibration`,
   {doc}`/guides/77_phasor_calculator`).
4. **2. Number & Brightness**: number and brightness maps
   ({doc}`/guides/67_number_and_brightness`).
5. **CLSM Draw**, **Spot Finder**, **Region MLE**: paint or detect regions,
   then get the decay and the lifetime of each region instead of each pixel
   ({doc}`/guides/24_scan_images`, {doc}`/guides/84_spot_finder`,
   {doc}`/guides/48_regions`).
6. **Resolution**, **Flow**, **Colocalization**:
   {doc}`/guides/51_frc_resolution`, {doc}`/guides/55_pair_correlation`,
   {doc}`/guides/38_colocalization`.

Tools with their own input have their own buttons in *Spectroscopy → Imaging*:
**Drift Correction** ({doc}`/guides/43_drift_correction`), **Particle
Tracking** ({doc}`/guides/50_particle_tracking`), **PSF Determination**
({doc}`/guides/93_psf_determination`) and **CLSM Simulator**
({doc}`/guides/98_clsm_generator`). Image correlation curves are fitted in the
fit window with the experiment `Image correlation`.

(intro-imaging-mistakes)=
## The usual mistakes

- **Fitting two lifetimes in a pixel with 200 photons.** The result is noise.
  Use the phasor, the mean arrival time, or pool the pixels of a region.
- **Reading the mean arrival time as the lifetime.** It contains the
  instrument response and the background. Calibrate (**4. IRF & BG**).
- **Uncalibrated phasors.** Without a reference the whole phasor plot is
  rotated and scaled by the instrument.
- **Interpreting a lifetime change as FRET without the donor-only control.**
  The local environment changes the donor lifetime too.
- **Number and brightness on a moving or bleaching cell.** Slow changes add
  variance and look like bright oligomers. Correct the drift and remove the
  trend first.
- **Wrong scan parameters.** Image correlation converts pixels into seconds
  and micrometres with the pixel size, the dwell time and the line time. A
  wrong value scales every diffusion coefficient. A photon file carries the
  times in the markers of its scanner; for an image file they must be entered
  ({ref}`concept-image-correlation`).

## Continue

- Theory: {ref}`concept-imaging-flim-phasor`.
- Step by step: {doc}`/guides/98_imaging_tools`, {doc}`/guides/24_scan_images`.
- Symbols and units: {ref}`symbols-and-units`.
