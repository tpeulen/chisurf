---
type: File Format
title: Image-correlation (ICS) files
description: This section describes how to load image data for image correlation spectroscopy — RICS, STICS, TICS and iMSD — from TTTR files and image stacks into ChiSurf using the Image correlation experiment.
tags: [reference, file-formats, imaging, correlation, tttr, photons]
---

(ics-image-correlation)=
# Image-correlation (ICS) files

This section describes how to load image data for **image correlation
spectroscopy** — RICS, STICS, TICS and iMSD — from TTTR files and image stacks
into ChiSurf using the **Image correlation** experiment.

Those four names are readings of one correlation carpet rather than four
analyses; the theory page {doc}`/concepts/image_correlation` explains why, and
this page covers only the loading side.

## Supported input formats

The reader supports two main input types:

- **TTTR files** handled by `tttrlib.TTTR`, typically PicoQuant PTU or similar
  time-tagged formats.
- **Image stacks** (TIFF): single-plane or multi-frame TIFF files that contain
  pre-binned intensity images. Multi-page and LZW-compressed stacks are read
  natively.

## Reader setup: Image correlation (RICS/STICS/TICS/iMSD)

In the **Read data** dock choose **Experiment** `Image correlation` and
**File type** `Image correlation (RICS/STICS/TICS/iMSD)`, then read a TTTR file
(e.g. `*.ptu`) or a TIFF stack (`*.tif`, `*.tiff`) with **Read**. A photon file that is already
listed in **Datasets** is read from there: right-click its row and choose **Read as… → Image
correlation · Image correlation (RICS/STICS/TICS/iMSD)**. A window opens with the settings of the
reader.

The reader:

1. For TIFF stacks
   - reads the image data,
   - brings the stack to the shape (frames, lines, pixels per line),
   - takes one colour channel of an image with several.
2. For photon files
   - fills the images from the photons and the scanner's markers
     (`tttrlib.CLSMImage`), through the channels and the micro-time ranges of
     the detector,
   - measures the time on a pixel, the line time and the frame time from the
     markers (see [Scan timing](#scan-timing)).
3. Correlates the stack into a carpet `G(xi, psi, Delta)`, one map per frame
   lag ({ref}`how it is computed <concept-image-correlation-carpet>`), with
   - the rectangle of pixels (**X range**, **Y range**; `x_range`, `y_range`),
   - the average that is subtracted (**Subtract avg**; `subtract_average`):
     **Mean of the whole stack** (`""`), **Mean of each frame** (`"frame"`, at
     first) or **Mean image** (`"stack"`),
   - a drift correction between the frames (**Drift correction**;
     `drift_correction` = `""`, `"first"`, `"previous"`, `"mean"`),
   - the largest frame lag (**Max frame lag Δ**; `max_frame_lag`),
   - the zero lag in the middle of the map (**Center zero lag**; `fftshift`).
4. Builds a dataset whose y axis is the flattened carpet. The error of a point
   is the standard error over the pairs of frames. The zero lag of frame lag 0
   and every lag for which the region has no pair of pixels get the error
   10⁹ and so have no weight in a fit. The carpet, its errors, the lags and
   the scan times are in `meta_data['ics']`; warnings of the read are in
   `meta_data['warnings']` and in the log.

The map is always divided by the square of the mean count, and every lag by
the number of pixel pairs that exist at it. No pixel is paired with the
opposite edge of the image.

## The setting that chooses the method

**Max frame lag Δ** is the only control that separates the named methods:

| Setting | What you get |
| --- | --- |
| `0` | the zero-lag slice only — a classic **RICS** map |
| `> 0` | the carpet extended along time, from which **STICS**, **TICS** and **iMSD** are all readable, and which the model fits jointly |

Cost grows linearly: each additional lag is another full correlation pass over
all frame pairs at that lag.

## Scan timing

The times convert the lags of the carpet into lag times through
`tau = |xi*t_pixel + psi*t_line - Delta*t_frame|`. The diffusion coefficient
and a flow velocity are proportional to them.

- **Pixel dur (µs)**, **Line dur (ms)**, **Frame dur (ms)**: left at `0`, the
  times of a photon file are measured from the scanner's markers. The time on
  a pixel is the median duration of a line divided by its pixels. The line
  time is the median time from the start of a line to the start of the next,
  the way back included. The frame time is the median time from the start of a
  frame to the start of the next. The header of the file is not used.
- An image file has no times. Left at `0`, 11.1 µs per pixel and 3.33 ms per
  line are assumed and the read warns: *The file has no scan times: 11.1 µs
  per pixel and 3.33 ms per line assumed. Enter the times of your scan, D and
  the flow depend on them.*
- A value that is entered is used and is kept for the next files.
- **Frame dur (ms)** matters only for a frame lag above 0. Left at `0` for an
  image file, or beside a line time that was entered, it is (lines per frame)
  × (line time), counted over all lines of the image. This holds only for a
  scanner without a pause between the frames.
- **Pixel size (nm)** converts lags into distances. When the file names a
  pixel size that differs by more than 1 %, the read warns.

## Typical workflow

1. Set the reader: detector, rectangle, average, largest frame lag, scan times.
2. Read a photon file or a TIFF stack recorded with a raster scan.
3. Add a fit with the model **Image correlation (RICS/STICS/TICS/iMSD)**. It
   opens as one diffusing species; release `alpha`, `aT` and `tauT`, `N_imm`
   or the velocities to add terms
   ({ref}`model and limits <concept-image-correlation-summary>`).
4. Fit and look at the residuals. The slider of the 2-D plot steps through the
   frame lags; its source list switches between residual, data and model.
