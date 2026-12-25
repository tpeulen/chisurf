---
type: Guide
title: Burst Variance Analysis (BVA)
description: BVA (Torella et al., Biophys. J. 2011) is a model-free test for sub-burst FRET dynamics, complementary to 2CDE. Each burst is split into short slices of a few photons, the proximity ratio is computed for every slice…
tags: [guides, bursts, fret, dynamics]
---

# Burst Variance Analysis (BVA)

:::{admonition} Theory
:class: seealso
The shot-noise variance baseline $\sigma_\text{sn}=\sqrt{E(1-E)/n}$ and how
excess per-burst variance reveals sub-burst dynamics are explained in the concept
page {ref}`concept-bva`.
:::

## What it does

**BVA** {cite}`torella2011` is a model-free test for sub-burst
FRET dynamics, complementary to [2CDE](01_fret_2cde.md). Each burst is split into
short slices of a few photons, the proximity ratio is computed for every slice,
and the **standard deviation** of the slice proximity ratios is taken per burst.

For a genuinely **static** species the only source of slice-to-slice variation is
shot noise, so the standard deviation follows the analytic shot-noise line
$\sigma = \sqrt{p(1-p)/n}$ (for $n$ photons per slice at proximity ratio $p$). A
**dynamic** species that inter-converts within the burst scatters **above** that
line.

## In ChiSurf

BVA reads the `.bur` tables of a burst folder together with the companion
directories whose names end in `4`, or a `.pto` container.

The engine is `tttrlib.BurstVariance`, the slicing engine BVA shares with SVA (parallel
over bursts; see [burst variance](../concepts/burst_variance.md)); the `burst_bva`
plugin wraps it. Per burst it stores `Proximity Ratio Mean`, `SD(Proximity Ratio)` and
`BVA Class` (1 static: SD within the burst's own 95 % static bound, 0 dynamic, −1
untested: fewer than two slices). Photon slices are cut from the gated donor and
acceptor photons, without the trailing partial slice; time slices are a fixed grid from
the burst's first photon. The [Burst Variance](119_burst_variance.md) tool runs BVA, SVA
and the anisotropy variance together; it is step **2.2 Burst variance** of
**Spectroscopy → Single-Molecule → Burst Analysis**, and the one to use in a pipeline.
This page describes the stand-alone BVA tool:
`python -m chisurf.emtk --plugin burst_bva` opens it (it has no menu entry).

1. Drop the measurement container (`.pto`) with its burst run on the ChiSurf window, or run Burst Selection first. The
   **Input** list of the BVA window shows the burst runs of the workspace. Click the run. *Open in…* on a row of the
   Datasets view does the same.
2. On the **Detectors** tab choose the detector setup of the measurement.
3. Set **Photons per slice** and press **Run**. With **Auto update** ticked the plot follows every change.

**Run** also stores the result with the run, so that ndX and the burst browser can use its columns. **Restart** computes an
unchanged analysis again.

```{figure} figures/08_bva_tool.png
:name: fig-bva-tool
:width: 100%

The BVA tool on the burst run of one bundled SPC-132 dsDNA measurement (203 bursts, 118 with at least two slices of 10
photons). Squares: number of bursts per bin; red dots: dynamic bursts, above their own 95 % bound; red line: the mean
shot-noise scatter of static bursts; cyan: the mean slice standard deviation per column with its error bars. The
donor-only bursts are near 0. The blue box is a movable region to read off the axes.
```

| Control | Default | Meaning |
|---|---|---|
| **Slice by photons** | on | On: slices of a fixed number of photons; a partial slice at the end of a burst is dropped. Off: windows of a fixed time. |
| **Min window length** | 10 ms | Length of the windows when *Slice by photons* is off. Set it well below the burst duration: a burst with fewer than two windows is not tested. |
| **Photons per slice** | 10 | $n$ of the slices when *Slice by photons* is on. |
| **Static bound** | 0.95 | Quantile of the simulated static scatter of each burst; a burst above it is dynamic. |
| **Fold ALEX alternation** | on | µs-ALEX data with time windows: the windows count only the time in which the donor laser was on. No effect on photon slices or PIE data. |
| **Bins X** / **Bins Y** | 51 / 51 | Columns and rows of the histogram and of the mean profile. |
| **Show static line** / **Auto update** | on / on | Draw the shot-noise line; recompute on every change. |

About half of all static bursts lie above the line, because it is their *mean* scatter. Judge single bursts by the
red dots, and a population by its profile.

With *Advanced* on (the switch in Burst Analysis) there is a third tab, **Channel Definitions**: pick the **Donor detector**
and the **Acceptor detector** of the setup, or type the routing channels, micro-time ranges and file type by hand.

The static line belongs to the run that is shown: after you change a field it moves only with the next run. For slices
of a fixed photon number it uses that number. Windows of a fixed time hold different photon numbers, and the line is
drawn for their median.

The status line (*Done – 118 of 203 bursts tested, 10 dynamic (8.5 %) at the 95 % static bound*) says how many bursts had
at least two slices. By construction about 5 % of static bursts are above the 95 % bound.

### Headless

```python
import numpy as np
import tttrlib

tttr = tttrlib.TTTR("m000.spc", "SPC-130")
burst_bounds = tttr.burst_search(L=20, m=10, T=0.5e-3).reshape(-1, 2)  # (start, stop) rows

bv = tttrlib.BurstVariance(tttr)
bv.set_stream_a([1, 9])            # acceptor routing channels: the ratio is n_A / (n_A + n_D)
bv.set_stream_b([0, 8])            # donor routing channels
# photon slices of 5, alignment 0, offset 0, >= 1 photon per slice, >= 2 slices, ddof 0
bv.compute(burst_bounds, bv.PHOTONS, 5, 0.0, 0.0, 0.0, 1, 2, 0)

mean, sd = bv.mean, bv.sd          # per burst (NaN: fewer than two slices)
bound = bv.static_bound(0.95, 300, 11, 1.0, 0)
classes = tttrlib.BurstVariance.classify(sd, bound)   # 1 static, 0 dynamic, -1 untested

# the mean shot-noise line to overlay
grid = np.linspace(0.01, 0.99, 200)
shot_noise_sd = tttrlib.BurstVariance.shot_noise_sd(grid, [5.0])
```

`compute` takes the bounds as an `(n, 2)` array; a flat `burst_search` result raises
*"Array must have 2 dimensions"*. The other arguments go by position or by name
(`slice_mode`, `photons_per_slice`, `window_ticks`, `align_ticks`, `align_offset`,
`min_photons`, `min_slices`, `ddof`). `ddof` defaults to 1; BVA uses 0. On `m000.spc`
this gives 223 bursts, all tested, mean proximity ratio 0.277, mean slice standard
deviation 0.147 and 16 dynamic bursts at the 95 % bound; the shot-noise line at
$p = 0.5$, $n = 5$ is 0.2236 ($\sqrt{0.25/5}$).

From the guided workflow: `bursts.bva("G|G", "R|G", photons_per_slice=5)`
returns a `Bva` result with `.dynamic_fraction` and `.plot()`. The dynamic fraction is the
share of tested bursts with `BVA Class` 0: 0.060 for the static dsDNA of `m000`–`m002.spc`
searched with `min_photons=20` (480 bursts), close to the 5 % a 95 % bound gives for static
molecules; 31 % of the same bursts lie above the *mean* shot-noise line. `.plot()` returns a figure
panel that needs no GUI: `bursts.bva(...).plot().figure.save("bva.png")` writes
the PNG, and a notebook shows it inline.

## Result

Simulated static bursts (constant acceptor probability) fall on the shot-noise
limit, while dynamic bursts (alternating high/low FRET within each burst) sit
clearly above it.

```{figure} figures/bva.png
:name: fig-bva
:width: 90%

Burst Variance Analysis.
```

## See also

- Engine `tttrlib.BurstVariance` (base class `tttrlib.BurstFeature`); BVA is the `bva` entry of
  `chisurf/core/fluorescence/burst/variance_analyses.yaml`. Plugins `chisurf/plugins/burst/burst_bva/`
  and `chisurf/plugins/burst/burst_variance/`.
- [Burst variance analysis](../concepts/burst_variance.md): the shared engine, the per-burst
  bound and the classes.
- The kernel-density dynamics test: [FRET-2CDE](01_fret_2cde.md).
