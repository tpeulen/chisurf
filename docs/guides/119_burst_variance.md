---
type: Guide
title: 'Burst variance: BVA, SVA and AVA in one tool'
description: Run BVA, SVA and anisotropy variance (green, FRET-sensitised, red) on a burst run with one tool and one slicing engine — as step 2.2 of Burst Analysis and the ALEX Suite or on its own; the variance tabs, the background-aware bound, the combined SD(Sapp)–SD(Proximity Ratio) map, the stored classifier columns, ndX cuts, the csc command line and the Python API.
tags: [guides, bursts, anisotropy, fret, corrections, headless, python, api]
---

# Burst variance: BVA, SVA and AVA in one tool

**Spectroscopy → Single-Molecule → Burst Variance** runs the variance analyses on a burst run of
a measurement container (`m.pto/<run>`) and stores two columns per analysis beside the bursts.
It is step **2.2** of **Burst Analysis** and **4.2** of the **ALEX Suite**. In Simple mode it runs
with its defaults on every burst run as soon as the bursts are there.

| analysis | stored in | columns |
|---|---|---|
| FRET variance ([BVA](../concepts/bva.md)) | `<run>/bva` | `Proximity Ratio Mean`, `SD(Proximity Ratio)`, `BVA Class` |
| Stoichiometry variance ([SVA](../concepts/sva.md)) | `<run>/sva` | `SD(Sapp)`, `SVA Class` |
| Anisotropy variance (AVA), per detector | `<run>/ava` | `SD(r G\|G)`, `AVA Class G\|G`, … `R\|G`, `R\|R` |

A class is 1 for a static burst (its SD within its own static bound), 0 for a dynamic one and
−1 for an untested one (fewer than two slices). The theory, including why the bound is per burst
and not the shot-noise line, is in [burst variance](../concepts/burst_variance.md).

:::{admonition} At a glance
:class: tip
**Aim.** Find the bursts in which the FRET efficiency, the stoichiometry or the anisotropy changes
during the burst.

**Data.** A burst run in a measurement container (`m.pto/<run>`). SVA needs the detector of the
acceptor excitation (`R|R`), AVA needs detectors with separate VV and VH channels.

**Time.** About 10 minutes.

**Result.** Per burst and analysis a standard deviation and a class (1 static, 0 dynamic,
−1 untested), stored beside the bursts. A static sample gives about 5 % dynamic bursts at the
*Static bound* 0.95; a worked example with numbers is in the
[BVA guide](08_burst_variance_analysis.md#check-your-result).
:::

## The tool

1. Pick a burst run in the **Input** section (or *Open in…* on a run in the Datasets view).
2. **FRET variance (BVA)** tab: `Photons per slice` (default 5) or, with *Slice by photons* off,
   a `Window length` in ms; `Static bound` (default 0.95).
3. **Stoichiometry variance (SVA)** tab: `Window length` (default 1 ms, rounded up to whole
   alternation periods under µs-ALEX), `Min photons per slice` (5), the stoichiometry range φ₀ is measured in (`Dispersion from … to`,
   default every burst) and `Static bound` (0.95). A burst needs two windows to be tested: for bursts
   of about 1 ms, choose 0.2 ms ([guide 117](117_burst_sva.md)). SVA needs the acceptor-excitation detector
   (`R|R`). Without it SVA is skipped with a note and BVA still runs.
4. **Anisotropy variance (AVA)** tab: tick `G|G` (donor), `R|G` (FRET-sensitised acceptor) and
   `R|R` (acceptor, PIE / ALEX); `Photons per slice` (default 10: the anisotropy of a few photons
   is noisy), `Static bound`. A detector without separate VV and VH channels is
   skipped with a note. The detector's `g_factor`, `l1` and `l2` from the setup are used.
5. **Background-aware bounds** (on by default): the run's stored background rates are mixed into
   every static simulation ([theory](../concepts/burst_variance.md)). Without a stored background
   the summary says the bounds are shot noise only.
6. **Run variance analysis**. The summary line gives the tested and dynamic bursts of each.

```{figure} figures/119_burst_variance_bva.png
:alt: Burst variance tool: BVA settings, and SD(Proximity Ratio) against the mean proximity ratio with static bursts in blue and dynamic in red under the shot-noise line

The FRET variance tab on the ALEX Suite's example (491 bursts): 36 of 451 tested bursts (8.0 %) are
above their own 95 % bound (red). Blue bursts above the orange shot-noise line
are static: the line is the *mean* scatter of a static molecule, not the bound.
```

```{figure} figures/119_burst_variance_map.png
:alt: Combined map: SD(Sapp) against SD(Proximity Ratio), static in blue, FRET dynamics in orange, photophysics in purple, both in brown; SVA settings on the left

The combined map of the same run, with 0.2 ms SVA windows. Blue: static; orange: dynamic in E only
(FRET dynamics); purple: dynamic in S only (photophysics); brown: both.
```

```{figure} figures/119_burst_variance_ava.png
:alt: Anisotropy variance tab: SD(r) against the burst anisotropy for G|G in green and R|G in orange, dynamic bursts in red; the settings and summary on the left

Anisotropy variance of simulated polarisation-resolved data (static molecules, ρ = 1 ns, 2105
bursts): 75 of 1796 tested bursts (4.2 %, `G|G`) and 65 of 1247 (5.2 %, `R|G`) are above their
95 % bound, the rate a static population gives.
```

The **Guide** button walks through the controls on a real run.

The standalone **BVA** tool shows the same classes: its scatter marks the bursts above their own
static bound in red, its status line gives the dynamic fraction, and its *Static bound* setting
is the quantile.

## In ndX

The columns appear beside every other burst property. **Templates → BVA Static (== 1)**,
**SVA Static (== 1)** and **AVA Static (== 1)** (every detector's `AVA Class`) gate on the classes,
**Variance Static (all == 1)** on all of them at once (a gate whose column the run lacks is skipped), and *Clean FRET (Combined)* includes the SVA cut.

## From a script and the command line

```bash
csc burst-variance list                                  # the analyses and what each needs
csc burst-variance run m.pto/<run> --as-json             # BVA, SVA, AVA; stored
csc burst-variance run m.pto/<run> --analysis bva --set bva.photons_per_slice=10
csc burst-variance run m.pto/<run> --analysis sva        # SVA only
```

```python
from chisurf.core.fluorescence.burst import variance

# every declared analysis the setup allows (setup: the one the container stores), stored
results, notes = variance.analyse_run("m.pto/<run>")
results["bva"][""].summary()               # tested / static / dynamic / dynamic_fraction
results["ava"]["G|G"].classes              # per burst: 1 static, 0 dynamic, -1 untested
# one analysis, other settings
variance.analyse_run("m.pto/<run>", analyses={"sva": {"window_ms": 0.5, "quantile": 0.99}})
```

The engine on its own, for any two photon streams:

```python
import numpy as np
import tttrlib

bv = tttrlib.BurstVariance(tttr)
bv.set_stream_a([1])                 # R|G: A of A / (A + B)
bv.set_stream_b([0])                 # G|G
bv.compute(bursts, bv.PHOTONS, 5, 0.0, 0.0, 0.0, 1, 2, 0)   # (n, 2) inclusive ranges
bound = bv.static_bound(0.95, 300, 11, 1.0, 0)
classes = tttrlib.BurstVariance.classify(bv.sd, bound)   # 1 static, 0 dynamic, -1 untested
```

The arguments of `compute` are, in this order or by name, `slice_mode`,
`photons_per_slice`, `window_ticks`, `align_ticks`, `align_offset`, `min_photons` (per
slice), `min_slices` and `ddof`. `set_masks` takes per-photon 0/1 masks instead of
channels, and `set_time_axis` a per-photon time axis (a folded µs-ALEX clock, or period
indices with alignment 1). For an anisotropy,
`bv.set_statistic(bv.ANISOTROPY, g_factor, l1, l2)` before `compute`, with A = parallel
and B = perpendicular.
`static_bound(q, n_mc, seed, dispersion, ddof, background_a, background_b)` takes
background rates in photons per time-axis tick.

## See also

- [Burst variance analysis](../concepts/burst_variance.md): slices, the static bound, the classes.
- [BVA guide](08_burst_variance_analysis.md) and [SVA guide](117_burst_sva.md): the single-analysis
  tools.
- Plugin `chisurf/plugins/burst/burst_variance/`; engine `chisurf/core/fluorescence/burst/variance.py`.
