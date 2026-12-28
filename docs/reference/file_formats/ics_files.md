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
   - Read the image data through `chisurf.plugins.core.formats.image`.
   - Normalize the stack to shape `(n_frames, ny, nx)`.
   - Optionally select a single colour channel for multi-channel images.
2. For TTTR files
   - Load the TTTR container using `tttrlib.TTTR`.
   - Pass the TTTR data (and selected routing channels) to
     `tttrlib.CLSMImage` to reconstruct a confocal image stack.
   - Measure the times of the scan (pixel, line, frame) from the scanner's markers.
3. Correlate the stack into a carpet `G(xi, psi, Delta)` — one spatial
   correlation map per frame lag — with options for:
   - ROI selection (`x_range`, `y_range`),
   - what the fluctuations are measured from (**Subtract avg**): the *Mean of the whole
     stack*, the *Mean of each frame*, which removes slow changes of the brightness, or the
     *Mean image*, which also removes everything that does not move,
   - inter-frame drift correction (`drift_correction` = first/previous/mean
     frame),
   - the **maximum frame lag** (`max_frame_lag`), and
   - optional FFT centring of the zero lag (`fftshift`).
4. Build a ChiSurf `DataCurve` whose y-axis is the flattened carpet, with
   uncertainties from the standard error over the frame pairs averaged at each
   lag. The zero lag within a frame has no weight in a fit: there every photon is
   correlated with itself, which no model describes. The carpet, the lag grids and the scan timing are stored under
   `meta_data['ics']`.

## The setting that chooses the method

**Max frame lag Δ** is the only control that separates the named methods:

| Setting | What you get |
| --- | --- |
| `0` | the zero-lag slice only — a classic **RICS** map |
| `> 0` | the carpet extended along time, from which **STICS**, **TICS** and **iMSD** are all readable, and which the model fits jointly |

Cost grows linearly: each additional lag is another full correlation pass over
all frame pairs at that lag.

## Scan timing

The timing fields convert carpet lags into lag times through
`tau = |xi*t_pixel + psi*t_line - Delta*t_frame|`, so they set the physical
meaning of the whole measurement:

- **Pixel dur (µs)** and **Line dur (ms)** — leave both at `0` for a photon file: they are
  then measured from the scanner's markers, and the line time includes the way back of the
  beam. A value you enter is used instead and is kept for the next files. An image file has
  no markers: enter both. Left at `0` there, 11.1 µs per pixel and 3.33 ms per line are
  assumed, and a warning in the log says so. The diffusion coefficient and the velocities are
  inversely proportional to these times.
- **Frame dur (ms)** — only matters once `max_frame_lag > 0`. Left at `0` it is measured
  from the markers too. For an image file, or when you enter a line time, it is (lines per
  frame) × (line time), without the time between two frames.
- **Pixel size (nm)** — converts lags into distances. It is not taken from the file; when a
  photon file names another size, a warning in the log says so.

## Typical workflow

1. Configure the reader (channel, ROI, average subtraction, max frame lag, scan
   timing).
2. Load a TTTR file or TIFF stack recorded with raster scanning.
3. Inspect the intensity image and the correlation carpet in the controller
   preview; with more than one frame lag the preview pages through Δ.
4. Add the **Image correlation** model. It opens as one-component diffusion;
   release `alpha`, `a_T`, `N_imm` or the velocities to add terms.
5. Fit and inspect the residuals. The 2D plot's Δ slider steps through the
   frame lags and its source selector switches between residual, data and model.
