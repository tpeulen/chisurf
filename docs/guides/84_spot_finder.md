---
type: Guide
title: Finding spots and objects in an image
description: Detecting molecules, puncta, beads or cells in a confocal or camera image with the Spot Finder — watershed, threshold, Laplacian- or difference-of-Gaussian — and writing the regions, with their pixels, into the measurement's container for Region MLE to fit.
tags: [guides, imaging, fitting]
---

# Finding spots and objects in an image

**What you get:** a label image and a table of regions — centroid, area, shape,
intensity, and for the blob detectors each spot's own width — written into
the measurement's container, where **Region MLE** fits a lifetime per region.
The Spot Finder decides *which pixels are an object*. It fits nothing.

Theory: the detectors, why a LoG threshold is in image units, and what limits
a centroid's precision are in {ref}`concept-particle-tracking`
("Scale-space detectors"). The region measurements are
{ref}`concept-region-properties`; localisation precision is
{ref}`concept-super-resolution`.

## 1. Open the tool

**Spectroscopy → Imaging → Image Tools**, then **Spot Finder** in the left list, between
*CLSM Draw* and *Region MLE*. The Spot Finder has no menu entry of its own
(its manifest is `menu_hidden`): it is a step of the Image Tools pipeline,
which hands it the Setup's detectors, and Image Tools is the only way in from
the menu bar.

```{figure} figures/spot_finder_hub.png
:name: fig-spot-finder-hub
:width: 100%

The Spot Finder in the Image Tools window with its built-in known-field demo
detected (**Load example**, then **Detect**): **Detection and analysis
regions** holds the files, workflow, detector settings and the action buttons;
**Regions** shows what was found (the selected region's measurements and the
image with the region outlines); below, the **Run** table (one row per input
file) and the **Region measurements** table.
```

## 2. Settings

Select the files in the table at the top and press **Use selected**; a file
dropped on the ChiSurf window, or added with **File → Add data…**, is listed
there. The chosen files appear under **Imaging files** (**Remove file** and
**Clear files** take them out again). TIFF stacks are read as they are; PTU/HT3
imaging files are reconstructed into an intensity image over all routing
channels, summed over frames. Then choose a **Workflow**. Picking a workflow replaces
every setting below it with that recipe's; edit them afterwards to deviate.

| workflow | method | for |
|---|---|---|
| `single_molecule` (standard) | watershed, σ 1, Otsu, footprint 6, clear border | confocal single molecules; what Region MLE has always been fitted on |
| `camera_spots` | LoG, threshold 0.05, σ 1–4 px, 12 scales, min area 2 | diffraction-limited spots of unknown width, hot pixels |
| `objects` | threshold, σ 2, Otsu, min area 25 | cells, nuclei, vesicles; no splitting |

**Detection name** is the stem the regions are stored under; two names on one
field keep two detections side by side. A region under **Analysis regions**
confines the search, and the Otsu level is then computed from those pixels only.

| control | meaning |
|---|---|
| **Method** | `watershed` splits touching objects; `threshold` does not; `log`/`dog` find spots and their widths |
| **Threshold** | watershed/threshold: intensity level, < 0 = Otsu. log/dog: minimum of $-\sigma^2\nabla^2 G_\sigma * I$, **in image units** (see below) |
| **Smoothing σ** | Gaussian blur before thresholding (watershed/threshold only) |
| **Peak footprint** | side of the square in which watershed seeds must be maxima; larger merges seeds |
| **Smallest σ (px) / Largest σ (px) / Scales / Overlap** | the scale ladder of log/dog in pixels (DoG ignores Scales); blobs overlapping by more than **Overlap** are merged |
| **Min area (px) / Max area (px)** | drop regions outside this range; max 0 disables |
| **Clear border** | drop regions touching the frame edge |
| **Fit window (px)** | the square a click-pick fits a Gaussian in (**Pick by clicking**) |

**Preview** detects in the first file and writes nothing. **Detect** runs
every file and writes each result into its own container. **Export** writes
the combined region table to TSV/CSV. **Load example** simulates a PTU with four
objects of known lifetimes.

## 3. A real image

The data: a confocal HT3 image (256 × 256, PicoQuant HydraHarp, Seidel lab)
of a MEF cell expressing GFP-mGBP7 and mCherry-mGBP6, where the proteins
gather in puncta. All channels summed: 9.8 × 10⁶ photons, a median of 108
photons per pixel.

The three shipped workflows, as they are, in `--dry-run`:

| workflow | regions |
|---|---|
| `single_molecule` | 11 |
| `camera_spots` | 2296 |
| `objects` | 2 |

Neither extreme is right, and the reasons are instructive:

* **Otsu picks the wrong two classes.** Its level (186 photons after
  smoothing) separates the *cell* from the dark surround, not the puncta from
  the cytoplasm: 34 % of the frame is foreground. The cell touches the frame
  edge, **Clear border** removes it, and 11 fragments (109 px in total)
  remain. With Clear border off the same level gives 47 regions, the largest
  4006 px of cytoplasm.
* **`camera_spots` has a threshold of 0.05 in image units.** On an image in
  photons per pixel that admits every noise bump. Its threshold was chosen for
  images scaled to about one.

The LoG threshold must be read off the image. Scanning it on this field
(σ 1–4 px, min area 2):

| threshold | 0.05 | 5 | 20 | 50 | 100 |
|---|---|---|---|---|---|
| regions | 2296 | 1716 | 779 | **151** | 29 |
| same, image × 10 | 2296 | 2334 | 2048 | 1716 | 1318 |

The second row is the same image multiplied by ten: the count at threshold 50
on it equals the count at 5 on the original. The threshold scales with the
image. At 50, the regions sit on the puncta and none on the nucleus:

```{figure} figures/spot_finder_detection.png
:name: fig-spot-finder-detection
:width: 100%

**Detection and analysis regions** after a **Preview**: workflow
`camera_spots`, **Threshold** raised to 50, **Largest σ (px)** 4. 151 regions
in 1 file.
```

```{figure} figures/spot_finder_regions.png
:name: fig-spot-finder-regions
:width: 100%

**Regions**: every detected region outlined on the intensity image;
**Selected region** picks one (with its area) and the line under it gives its
measurements. The larger circles are spots whose best scale was near the largest σ.
```

The widths: median σ 1.27 px, and 12 of 151 at the largest σ of 4. Spots at
the top of the ladder are larger than the ladder allows; raise
**Largest σ (px)** until none sit there, or accept that their width is a floor. DoG at the same threshold finds
72, because its response is a different normalisation.

## 4. Reading the result

Per region the table carries `region.centroid_*` (the shape's centre),
`region.centroid_weighted_*` (intensity-weighted, where the molecule is),
bounding box, area, perimeter, circularity, eccentricity, solidity, axis
lengths, orientation, `region.intensity_sum/mean/min/max/std` and, for
log/dog, `spot.sigma`. On this image the two centroids differ by a median
0.08 px.

**How precise is a position?** For the median spot here, 2660 net photons
($N$, background-subtracted), σ = 1.27 px, and a background of 128 photons per pixel,
the mean over pixels away from any region (`background_rate()`). $b$ is the background
*noise*, here $\sqrt{128}$ = 11.3 photons. Thompson's
estimate {cite}`thompson2002` with pixel $a$ = 1:

$$
\sigma_{xy}^2 \approx \frac{s^2 + a^2/12}{N} + \frac{8\pi s^4 b^2}{a^2 N^2}
\quad\Rightarrow\quad \sigma_{xy} \approx 0.043\ \text{px},
$$

of which photon counting alone is 0.025 px. This is a lower limit: a structured
cytoplasm scatters more from pixel to pixel than photon noise. Measure $b$ as the standard
deviation of background pixels. The weighted centroid and least-squares fits
used here are not efficient estimators; a maximum-likelihood fit with the
right noise model reaches the Cramér–Rao bound {cite}`mortensen2010`.

**Picks.** With **Pick by clicking** ticked, a click on the **Regions** image fits a 2-D Gaussian (least squares)
in a **Fit window** square around the click. Clicked 1.8 px off 40 detected
spots, 34 fits converged and landed a median 0.38 px from the weighted
centroid. The fit undoes the click offset. The remaining 0.38 px is about ten times the photon
limit; it comes from the uneven background and from the different ways the two positions are computed. **Add picks** adds them only where nothing was found.

## 5. Where the result goes

**Detect** writes an `image_data` label raster and a `region_table` joined
by `label` into each measurement's container, one row per region.
**Region MLE**, the next entry in the Image Tools list, fits a lifetime per region from its
pixels' photons. The table can also be exported, or read by any tool that reads
regions.

## 6. From a script and the command line

```bash
csc spot-finder workflows
csc spot-finder detect --dry-run --workflow camera_spots --threshold 50 FILE
csc spot-finder detect --workflow single_molecule --name spots FILE…   # writes
csc spot-finder run recipe.json FILE…                                   # your own recipe
```

An option you do not type does not override the workflow.

```python
from chisurf.plugins.microscopy.spot_finder.core.spots import (
    SpotFinderSettings, detect, load_intensity)

image = load_intensity(path)                      # all channels, summed over frames
settings = SpotFinderSettings(method="log", threshold=50.0,
                              min_sigma=1.0, max_sigma=4.0, num_sigma=12, min_area=2)
result = detect(image, settings)
print(result.n_regions, "regions; background", round(result.background_rate(), 1), "per pixel")
# 151 regions; background 128.4 per pixel
result.write(path, name="puncta")   # label raster + region table, into the container
```

Over RPC: `spot_finder.detect.run` with `files`, `workflow` and `settings`
overrides (an unknown key is refused).

The same known field can be generated from Python:

```python
from chisurf.plugins.microscopy.spot_finder.demo import IRF_FILENAME, make_demo

sample = make_demo()
irf = sample.parent / IRF_FILENAME
# make_demo(overwrite=True) regenerates the sample and matching IRF.
```

The primary sample, matching IRF and JSON parameters live in
`demos/spot_finder` under the ChiSurf settings folder. **Guide** waits for your
**Load example** click and a separate **Detect** action; generation does not
detect regions. The four input spots are synthetic references for the workflow.

## Using it well

* **Scan the LoG/DoG threshold on every new kind of image**, and keep it only
  for images of the same brightness scale. Photon counts, camera ADU and a
  normalised TIFF need thresholds orders of magnitude apart.
* **Check what Otsu separated.** Otsu splits the histogram into two classes;
  on a cell with puncta those classes are cell and surround. If the standard
  workflow finds a handful of regions on an obviously crowded field, set a
  fixed threshold, or draw a region under **Analysis regions** inside the cell
  so the level is computed from cytoplasm and puncta only.
* **Set the smallest and the largest σ from the optics**: σ ≈ 0.21 λ/NA, in pixels.
* **Leave Clear border on** for anything that is fitted; a cut-off object has
  a biased centroid and area.
* **Name each detection.** Re-running under the same name replaces it.

## Known defects

* **`camera_spots` ships threshold 0.05**, which only makes sense for an image
  scaled to about one; on photon counts it returns every noise maximum (2296
  regions here).

## See also

- {doc}`48_regions` — drawing, combining and reusing regions.
- {doc}`50_particle_tracking` — the same detection problem, in time.
- {ref}`concept-region-properties` — what each column measures.
- Tool: Spot Finder (`chisurf/plugins/microscopy/spot_finder/`).

## Window and bright pixels

The standalone Spot Finder opens at 1100 × 720; a saved layout takes
precedence. The measurements table scrolls horizontally to reach all columns.
Preview and Detect count photons in 32 bits, so a pixel brighter than 65 535
photons is not wrapped. A simulated raster (such as the demo) carries its
scanner layout beside the photon file, and Preview and Detect use it.

```{figure} figures/spot_finder_native_wide_counts.png
:width: 100%

The standalone Spot Finder at its initial size after **Load example** and
**Preview**: 4 regions.
```
