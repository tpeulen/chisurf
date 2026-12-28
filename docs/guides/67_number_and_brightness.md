---
type: Guide
title: Number & Brightness
description: Map molecule number and brightness per pixel from a confocal image stack with the Number & Brightness tool — corrections, analog calibration, gating a brightness population back onto the image, cross N&B, and the same analysis from the command line and Python.
tags: [guides, imaging, calibration, python]
---

# Number & Brightness

:::{admonition} Theory
:class: seealso
The moments, the $-1$, analog detectors, cross N&B and what bleaching does are in
{ref}`concept-number-and-brightness`.
:::

## What it is

**2. Number & Brightness**, a step of **Spectroscopy → Imaging → Image Tools**, computes, for every
detector window of the imaging setup, the per-pixel apparent brightness $B$ and
number $N$, the molecular brightness $\varepsilon$ and the molecule number $n$
of a confocal photon stream with many frames. The maps go to the imaging HDF5
beside the other per-pixel results; a parameter plane with gate regions picks
out a brightness population and shows where it sits in the image.

:::{admonition} At a glance
:class: tip
**Aim.** The brightness $\varepsilon$ of a molecule and the number $n$ of
molecules in every pixel of a scan with many frames.

**Data.** A photon file of a scanning microscope with many frames of the
same field. Without a file of your own: **Load example** writes a simulated
scan and analyses it.

**Time.** About 10 minutes.

**Result.** For the example the numbers are given in
[Check your result](#check-your-result).
:::

## Try it on data whose answer is known

Press **Load example**. It writes a simulated scan as an ordinary PTU file —
monomers ($\varepsilon = 0.5$ counts per dwell, $n = 6$) on the left half, dimers
($\varepsilon = 1.0$, $n = 3$) on the right, both halves equally bright — and
runs the analysis. The **Guide** points at the real **Load example** button and waits
for your click, then walks the settings and results. The generated file and its
parameter sidecar live in `demos/img_pixel_nb` under the ChiSurf settings folder.

The intensity map is uniform. The **Brightness ε** map is not:

```{figure} figures/nb_brightness_map.png
:alt: Number & Brightness tool showing the molecular-brightness map of the demo, dim left half and bright right half
:width: 100%

Molecular brightness of the demo: about 0.5 on the monomer half, 1.0 on the dimer half, at the same intensity.
```

On the **Parameter plane** (intensity horizontally, $B$ vertically) the two
species are two clouds at the same intensity, $B \approx 1.5$ and $B \approx 2.0$.
Open **Analysis regions** under *Parameter plane / gates*, press **Add rectangle** and drag its handles round the upper cloud; **Gated pixels** then shows the right half, and the status box reports
the gated pixels' median $\varepsilon \approx 1.0$ and $n \approx 3$.

```{figure} figures/nb_parameter_plane.png
:alt: Parameter plane of intensity versus apparent brightness with a gate rectangle over the dimer population
:width: 100%

The parameter plane with a gate over the brighter population: 491 of 1024 pixels, median ε = 0.994, n = 3.01 (the *View* list brings any tab forward).
```

## Settings, in the order they matter

1. **Stack corrections.** Anything that fluctuates besides the molecule number
   inflates $\varepsilon$. *Detrend segments* removes photobleaching (a line per
   pixel per segment, the mean put back, the lost degrees of freedom accounted
   for). *Subtract* / *Add back* remove immobile structure and slow drifts —
   subtract the pixel mean or a moving average, then add the total or pixel mean
   back, because $B$ divides by it. A moving average over few frames also
   removes brightness: in a simulated image 39 % of it with *Box (frames)* 3,
   12 % with 10 and 4 % with 20. Set 20 or more when $\varepsilon$ is the
   result. *Background* is
   the count per pixel dwell of a region without sample; it is taken off the
   mean and its shot noise off the variance, so light that does not fluctuate
   stays at $\varepsilon$ = 0.
2. **Detector.** For bright samples set *Dead time (ns)* and *Pixel dwell
   (µs)*; both must be set, 0 in either switches the correction off. The
   correction acts on mean and variance and assumes a detector that is dead
   for a fixed time after each count. In simulations $\varepsilon$ came out within
   4 % while the mean count times dead time over dwell stayed below 0.24;
   above that, lower the laser power. The values differ from those of PAM, which corrects
   the single counts ({ref}`why <concept-number-and-brightness>`).
   For an analog detector load a static-gradient calibration file, **Run**, press
   **Calibrate analog** (it fills *Gain S* and *Offset*), then load the
   measurement. *Read variance* comes from a dark measurement. Give
   *Background* in the units of the detector then.
3. **Estimator.** *Shape factor γ* is 1 for the values as Digman et al. define
   them and 0.3536 for the γ-corrected values other packages report. *Moment
   smoothing* (average, disk or Gaussian of *Radius*) trades resolution for a
   less noisy map; *Median filter* removes single hot pixels from ε and n.
4. **Cross N&B.** Pick a second window in *Cross with* to get the cross
   brightness and number maps; $B_\text{cross} \approx 0$ means the two labels
   move independently.

**➕ Add N&B to HDF5** writes `N`, `B`, `epsilon`, `n`, `mean` and `variance`
per window; **🧭 ndX** explores them together with the other per-pixel columns.

## From a script and the command line

```bash
csc img-pixel-nb scan.ptu -c 0 --detrend 5 --gamma 0.3536 --smoothing average --radius 3 -o scan.imaging.h5
```

```python
import tttrlib
from chisurf.core.fluorescence.imaging import (
    build_clsm, nb_pipeline, ccnb_maps, nb_gate_mask, analog_calibration,
)
from chisurf.core.roi import RectangleROI

stack = build_clsm(tttrlib.TTTR("scan.ptu"), channels=(0,)).get_intensity()
maps = nb_pipeline(stack, {"detrend_segments": 5, "gamma": 1.0})
dimers = nb_gate_mask(maps["mean"], maps["B"], RectangleROI(0, 1.75, 100, 3))
```

On the demo file (**Load example** writes it; `make_demo()` in
`chisurf.plugins.microscopy.img_pixel_nb.demo` from Python) the gate keeps 496
of 1024 pixels with median ε = 0.99 and n = 3.00. The CLI line above, with
γ = 0.3536 and 3-pixel smoothing, prints `B mean=1.747 | epsilon median=2.120 |
n median=1.405` for the whole image — γ-corrected values, not comparable with the
γ = 1 ones.

`nb_maps` takes the detector (`gain`, `offset`, `read_variance`, `dead_time`,
`pixel_dwell`) and estimator (`gamma`, `smoothing`, `radius`, `median`, `ddof`)
settings directly; `ccnb_maps(stack_a, stack_b)` is cross N&B;
`analog_calibration(mean, variance)` fits the gain and offset.

## Check your result

**Load example** simulates 32 × 32 pixels and 300 frames with 3 counts per
pixel dwell everywhere. With the settings as they come the status box reads
*ch0: median ε = 0.732, n = 4.16, ⟨k⟩ = 3.01*: the median over both halves.
The two halves by themselves:

| Half | Simulated $\varepsilon$, $n$ | Median $\varepsilon$ | Median $n$ | Median $B$ |
|---|---|---|---|---|
| left (monomers) | 0.5, 6 | 0.50 | 5.99 | 1.50 |
| right (dimers) | 1.0, 3 | 0.98 | 3.03 | 1.98 |

A gate round the upper cloud of the parameter plane must give a median
$\varepsilon$ near 1.0 and $n$ near 3. The same intensity in both halves with
twice the brightness in one of them is what the method is for.

Tool: Number & Brightness (`chisurf/plugins/microscopy/img_pixel_nb/`).
