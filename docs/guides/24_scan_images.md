---
type: Guide
title: Confocal scan images (CLSM)
description: A laser-scanning confocal microscope builds an image by rastering the focus across the sample while recording TTTR photons tagged with frame/line/pixel markers.
tags: [guides, imaging, tttr, photons]
---

# Confocal scan images (CLSM)

:::{admonition} Theory
:class: seealso
How CLSM images are reconstructed from a TTTR stream, per-pixel lifetime maps,
and the phasor approach to fit-free FLIM (the universal semicircle, the lever
rule) are explained in the concept page {ref}`concept-imaging-flim-phasor`.
:::

## What it does

A laser-scanning confocal microscope builds an **image** by rastering the focus
across the sample while recording TTTR photons tagged with frame/line/pixel
markers. From that stream ChiSurf reconstructs per-pixel data and computes
pixel-wise observables: intensity, **fluorescence lifetime** (FLIM), FRET,
phasors, and — for immobilised single molecules — per-pixel maximum-likelihood
lifetime fits. This is the imaging counterpart of the burst analyses.

:::{admonition} At a glance
:class: tip
**Aim.** Images from the photon file of a scanning microscope: the photon count,
the mean micro-time, the phasor and the fitted lifetime of every pixel.

**Data.** A photon file with the frame, line and pixel markers of the scanner;
for a fitted lifetime also an instrument response. Without a file of your own:
**Load example** in **6. Pixel-wise MLE** simulates a small scan.

**Time.** About 15 minutes.

**Result.** For the example the numbers are given in
[Check your result](#check-your-result).
:::

## In ChiSurf

The engine is `tttrlib.CLSMImage`; the `microscopy/` plugin group provides the
tools:

```python
import tttrlib

tttr = tttrlib.TTTR("test/data/clsm/Leica_SP8.ptu")
img = tttrlib.CLSMImage(tttr, channels=[0, 1])  # reconstruct from frame/line/pixel markers
stack = img.intensity                            # frames × lines × pixels: (93, 512, 512)
mean_mt = img.get_mean_micro_time(tttr, minimum_number_of_photons=1)
decays = img.get_fluorescence_decay(             # per-pixel micro-time histograms
    tttr, micro_time_coarsening=16, stack_frames=True)
```

The per-pixel histogram array is frames × lines × pixels × micro-time bins
(uint8), so coarsen the micro-time axis and stack the frames before asking for
it on a full image.

Pixel-wise analyses: `img_pixel_mle` (per-pixel `2I*` lifetime, the same fit as
[burst MLE](21_lifetime_from_bursts.md)), `img_pixel_phasor`, `img_pixel_intensity`,
`region_mle` (region-wise lifetime MLE), plus `psf_determination` and
`img_calibration`.

## Selecting pixels

A decay is built from the pixels you select. Paint them with the brush on the
image, type a **Region name** and press **Save painted region**: the region joins
the list in the **Analysis regions** fold (also **Add rectangle / ellipse /
polygon**, **Combine regions**, and per region **Enabled** / **Invert**).
Selecting a region shows its area and mean intensity (`13496 px; mean intensity
85.8`), so a real structure is told from a stray brush stroke at a glance.

**Save regions** writes `.json` (geometry, name, flags — the format to prefer)
or a `.tif` / `.npy` mask image for tools that read nothing else. **Load
regions** reads all of those back, plus a Cellpose `_seg.npy` segmentation, which
arrives as one region per detected object.

The tool is **CLSM Draw** in **Spectroscopy → Imaging → Image Tools**
(`chisurf/plugins/microscopy/clsm/`). Its left window holds the controls; the
image and the decay plot are two windows beside it. From a scan to the decay of
a region:

1. Click the row of your scan in the table at the top (a file dropped on the
   ChiSurf window is listed there), or press **Load example** for a small
   simulated scan.
2. Choose the **Setup preset** (PTU, Leica SP5, Leica SP8, MFIS Olympus) and
   the **Detector channels**. The fold **Acquisition** shows the markers read
   from the header and the pixels per line.
3. Press **Build CLSM**, then **Add representation**. *Image type* in the fold
   **Brush & Decay** chooses the image: Intensity or Mean micro time.
4. Paint pixels with the left mouse button. With **Live update** the decay
   follows the brush; without it press **Compute decay**. **Brush & Decay**
   also holds the brush size and width, select or deselect, *Min #Ph*, the
   micro-time *Coarsen* and the *Frames* mode.
5. **Add decay → ChiSurf** puts the decay into **Datasets** for a fit;
   **Export decay CSV** and **Export image** write files.

**Save settings** and **Load settings** keep the settings. Settings and named
regions are restored on reopening; the image is not: choose the scan again.
**Guide** walks through a first scan and **Help** is the reference.

```{figure} figures/24_clsm_draw_window.png
:name: fig-24-clsm-draw-window
:width: 100%

CLSM-Draw on `test/data/clsm/Leica_SP5.ptu` (preset *Leica SP5*, channel 0):
the 256 × 256 scan, a disc of pixels selected (cyan) and the decay of those
pixels.
```

```{figure} figures/24_clsm_draw.png
:name: fig-24-clsm-draw
:width: 100%

CLSM-Draw on `test/data/clsm/Leica_SP8.ptu` (preset *Leica SP8*, channels
0,1; 93 frames of 512 × 512 summed). The brightest 5 % of pixels — the
membranes — are the selection; the decay below holds their 1 157 701 photons.
```

```{figure} figures/24_clsm_draw_rois.png
:name: fig-24-clsm-draw-rois
:width: 90%

The selection saved as the region *bright patch* and selected in **Analysis
regions**: 13 496 px at a mean of 85.8 photons per pixel. **Combine regions** sets
how enabled regions merge (or / and / xor).
```

The same regions work from a script:

```python
from chisurf.plugins.microscopy.clsm.api import clsm

clsm.extract_decay("image.ptu", mask_path="cell.json")   # a stored region
clsm.extract_decay("test/data/clsm/Leica_SP8.ptu", threshold=0.2)   # brightest pixels
# -> {"time_ns", "counts", "noise", "n_photons", "output_path"}
```

A saved region is not only for decays. Point the **Region** field of the
per-pixel MLE tool at the same `.json` and the FLIM fit runs inside it only —
one cell instead of the empty field around it, which is most of the compute in
a typical frame. The pixels outside come back unfitted, exactly as if they were
below the photon threshold.

The theory — what a region is, and the measurements reported for it — is in
{ref}`concept-region-properties`.

## Result

The same photon stream yields two co-registered images: an intensity map and a
lifetime map. The lifetime map is the one that reports on environment and FRET —
here a quenched (FRET) region is indistinguishable from a dim one by intensity
alone, but separates cleanly by lifetime.

```{figure} figures/clsm.png
:name: fig-clsm
:width: 100%

Simulated confocal scan. **Left:** photons per pixel. **Middle:** the per-pixel
lifetime; photon-starved pixels are masked (dark). **Right:** the micro-time
decays of the two regions — 3.2 ns unquenched versus 1.6 ns under FRET.
```

Per-pixel lifetime precision is photon-limited ($\sigma_\tau \approx
\tau/\sqrt{N}$), which is why FLIM images need far more photons per pixel than
intensity images and why dim pixels are masked rather than fitted.

## The Intensity tool

**Intensity** (`img_pixel_intensity`) is the first per-pixel step: it counts the photons of every pixel for each detector window and writes the imaging HDF5 the
other per-pixel tools enrich.

1. Click the row of your scan in the table at the top of the settings. A PTU or HT3 file dropped on the ChiSurf window, or added with **File → Add data…**, is listed there. **TTTR file** shows the path of the chosen scan.
2. Optionally open the **Detectors** tab: it is the Setup tool's detector editor; without a window the channel-0 window is computed.
3. Press **Run**. **Cancel** stops a running calculation.
4. Read the **Intensity**, **Count rate (kHz)** and **Frames (movie)** tabs; **Detector window** chooses the window shown. Wheel zooms, drag pans.
5. **Create imaging HDF5** writes the table, **Save container** writes it beside the photon file, **ndX** explores it. In Image Tools, **Next** at the bottom of the window hands the file to the next step.

```{figure} figures/24_intensity_tool.png
:width: 90%

The Intensity tool on a simulated 32 x 32 scan (12 frames, brighter disc on a gradient): settings on the left, the summed photon counts on the right.
```

### Mean micro-time, phasor and pixel-wise MLE

The other per-pixel tools use the same shell as Intensity: the table of scans, **TTTR file**, **Detector window**, **Run** / **Cancel**, a button that adds
the maps to the imaging HDF5 (**Add mean micro-time to HDF5**, **Add phasor to HDF5**), **ndX** and the **Detectors** tab.

- **Mean Micro-Time** (`img_pixel_micro_time`) shows the photon-weighted arrival time per pixel in ns, with **Min. photons** discriminating dim pixels, and a
  per-frame movie. It is not a fitted lifetime.
- **Phasor-FLIM** (`img_pixel_phasor`) computes (g, s) per pixel at the **Frequency** (MHz, -1 reads the header) with the **IRF reference** of each window.
  On the **Phasor plot** add an ellipse, rectangle or polygon cursor under **Analysis regions** and drag its handles; the **Selected** tab shows the pixels
  it picks out.
- **Pixel-wise MLE** (`img_pixel_mle`) fits every pixel by Poisson maximum likelihood: choose the photon files and the IRF on the **Data** tab (or press **Load example**), name the **VV channels** and **VH channels**,
  set the fit window and the model, and press **Run**; the **Lifetime map** tab shows tau and each file's table is written beside it.
  At first every frame is fitted by itself and needs the minimum number of photons by itself; **Sum frames** adds up all frames of the scan and fits one image.

```{figure} figures/24_micro_time_tool.png
:width: 90%

Mean micro-time of a simulated scan whose left half decays in 1 ns and right half in 3 ns.
```

```{figure} figures/24_phasor_tool.png
:width: 90%

The phasor plot of the same scan (40 MHz) with an ellipse cursor round the 1 ns cluster; the universal semicircle is yellow. No **IRF reference** is set, so both clusters are rotated by the instrument delay — the 3 ns one lands above the semicircle. Set the reference to place them on it.
```

```{figure} figures/24_mle_tool.png
:width: 90%

Pixel-wise MLE after **Load example** and **Run**: the simulated image decays in 1.5 ns on the left and 3.5 ns on the right, and the fitted map recovers both halves (medians 1.50 and 3.53 ns).
```

## Check your result

In **6. Pixel-wise MLE** press **Load example**, then **Run**. The example is a
scan of 24 × 24 pixels and 6 frames with 250 photons per pixel and frame. The
left half decays with 1.5 ns, the right half with 3.5 ns. Every pixel of every
frame is fitted by itself, 3456 fits in all:

| Half | Simulated $\tau$ (ns) | Median of the fits (ns) | Standard deviation of the fits (ns) |
|---|---|---|---|
| left | 1.5 | 1.50 | 0.10 |
| right | 3.5 | 3.53 | 0.30 |

The scatter is that of 250 photons per fit: it cannot be smaller than about
$\tau/\sqrt{250}$, 0.09 and 0.22 ns. A map that shows two halves with these
medians means that the channels, the instrument response and the fit window
are read as intended.

## See also

- `tttrlib.CLSMImage`; plugins in `chisurf/plugins/microscopy/`.
- Fit-free lifetime imaging via phasors and the same MLE estimator per burst:
  {ref}`concept-imaging-flim-phasor`, [lifetime from bursts](21_lifetime_from_bursts.md).
- Tool: **Pixel-wise MLE** (`chisurf/plugins/microscopy/img_pixel_mle/`), **Phasor-FLIM** (`chisurf/plugins/microscopy/img_pixel_phasor/`) and **Mean Micro-Time** (`chisurf/plugins/microscopy/img_pixel_micro_time/`).
- Also for images: **Intensity** (`chisurf/plugins/microscopy/img_pixel_intensity/`) for the plain photon-count map, **IRF & BG** (`chisurf/plugins/microscopy/img_calibration/`) for the per-detector calibration the lifetime tools consume, **CLSM-Draw** (`chisurf/plugins/microscopy/clsm/`) to build an image from a stream by hand, **CLSM Simulator** (`chisurf/plugins/microscopy/clsm_generator/`) to simulate one whose answer is known, and the **Image Browser** (`chisurf/plugins/tttr/tttr_image_browser/`) to page through a folder ({doc}`86_image_browser`).
- Shared: the per-pixel tool shell (`chisurf/plugins/microscopy/imaging_common/`) and the shared maximum-likelihood base of the spot, region and pixel MLE tools (`chisurf/plugins/microscopy/mle_common/`).
