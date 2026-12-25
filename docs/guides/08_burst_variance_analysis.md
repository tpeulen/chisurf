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
This page describes the stand-alone BVA tool, which works on whole burst folders:
`python -m chisurf.emtk --plugin burst_bva` opens it (it has no menu entry).

Point the plugin at a burst-analysis folder either with the **Folder** toolbar button or
by **dropping the folder anywhere on the BVA window**. BVA reads a whole folder,
so dropping a single file is reported in the status line rather than accepted.
With **Auto update** ticked the plot is recomputed as soon as a folder and a
setup are known; **Run** runs it and writes the `bv4/` output.

```{figure} figures/08_bva_tool.png
:name: fig-bva-tool
:width: 100%

The BVA tool on the burst folder Burst Selection wrote for the ten bundled
SPC-132 dsDNA measurements (1130 bursts, 1118 with enough photons for at least
one slice; 10 photons per slice), with the *Channel Definitions* tab open
(donor routing channels 0,8, acceptor 1,9). Blue: one point per burst; red: the
static (shot-noise) line; cyan: the mean slice standard deviation per
proximity-ratio column, with its error bars. The donor-only spot near 0 sits on
the line; the FRET population around 0.3–0.7 lies above it. The blue box is a
draggable E/σ region that can be dropped onto the other burst tools.
```

```{figure} figures/bva_native_primary_window.png
:name: fig-bva-native-primary-window
:width: 100%

The *BVA Settings* tab on a measured 152-burst folder: 135 bursts have a
positive slice standard deviation. The static line and the profile use the same
channels and slicing as the burst points.
```

| Control | Default | Meaning |
|---|---|---|
| **Min window length (s)** | 0.01 | Alternative slicing by a fixed time. |
| **Photons per slice** | 10 | $n$ of the slices and of the static line. |
| **Setup** (*Channel Definitions* tab) | Unsaved | Saved detector setup; its detectors fill the two pickers below. *Manual routing* shows the routing channels and micro-time ranges in use. The full shared detector editor is on the **Detectors** tab. |
| **Donor detector** / **Acceptor detector** (*Channel Definitions* tab) | first two detectors | Which detectors form $p = n_A/(n_D+n_A)$. |
| **Bins X** / **Bins Y** | 51 / 51 | Columns of the mean-σ profile (cyan) along E, and its σ resolution. |
| **Show static line** / **Auto update** | on / on | Overlay the shot-noise line; recompute on every change. |
| **Donor / Acceptor routing channels**, **microtime ranges**, **File type** (*Manual routing*) | 0,8 / 1,9, full range, SPC-130 | The routing actually used, editable when no saved setup applies. |

The status line (*Done – 1118 bursts with Std > 0 on 1130 total*) says how many
bursts had at least one full slice.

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

## Known defects

- *(none against the plot backend: the blank BVA plot an earlier emtk build gave — error-bar `set_data` ignoring `top`/`bottom` — is fixed, and pinned by `test_error_bars_can_be_updated_to_a_new_length`.)*
