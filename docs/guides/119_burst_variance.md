---
type: Guide
title: Burst variance (BVA and SVA in one tool)
description: Run BVA and SVA on a burst run with one tool and one slicing engine — the FRET and stoichiometry variance tabs, the combined SD(Sapp)–SD(Proximity Ratio) map, the stored classifier columns, ndX cuts, headless csc and the Python API.
tags: [guides, smfret, bursts, bva, sva, alex, pie]
---

# Burst variance: BVA and SVA in one tool

**Spectroscopy → Single-Molecule → Burst Variance** runs both variance analyses on a burst run
of a measurement container (`m.pto/<run>`) and stores two columns per analysis beside the bursts:

| analysis | stored in | columns |
|---|---|---|
| FRET variance ([BVA](../concepts/bva.md)) | `<run>/bva` | `Proximity Ratio Mean`, `SD(Proximity Ratio)`, `BVA Class` |
| Stoichiometry variance ([SVA](../concepts/sva.md)) | `<run>/sva` | `SD(Sapp)`, `SVA Class` |

A class is 1 for a static burst (its SD within its own static bound), 0 for a dynamic one and
−1 for an untested one (fewer than two slices). The theory, including why the bound is per burst
and not the shot-noise line, is in [burst variance](../concepts/burst_variance.md).

## The tool

1. Pick a burst run in the **Input** section (or *Open in…* on a run in the Datasets view).
2. **FRET variance (BVA)** tab: `Photons per slice` (default 5) or, with *Slice by photons* off,
   a `Slice length` in ms; `Static bound` (default 0.95).
3. **Stoichiometry variance (SVA)** tab: `Window length` (default 1 ms, rounded up to whole
   alternation periods under µs-ALEX), `Min photons per window` (5), the φ₀ population
   (default every burst) and `Static bound` (0.95). SVA needs the acceptor-excitation detector
   (`R|R`). Without it SVA is skipped with a note and BVA still runs.
4. **Run variance analysis**. The summary line gives the tested and dynamic bursts of each.

```{figure} figures/119_burst_variance_bva.png
:alt: Burst variance tool: BVA settings, and SD(Proximity Ratio) against the mean proximity ratio with static bursts in blue and dynamic in red under the shot-noise line

The FRET variance tab on the simulated µs-ALEX demo (`alex_suite` demo, 275 bursts): 29 of 272
tested bursts are above their own 95 % bound (red). Blue bursts above the orange shot-noise line
are static: the line is the *mean* scatter of a static molecule, not the bound.
```

```{figure} figures/119_burst_variance_map.png
:alt: Combined map: SD(Sapp) against SD(Proximity Ratio), static in blue, FRET dynamics in green, photophysics in purple, both in red; SVA settings on the left

The combined map on the same run, with the SVA settings on the left. Green: dynamic in E only;
purple: dynamic in S only; red: both.
```

The **Guide** button walks through the controls on a real run.

## In ndX

The columns appear beside every other burst property. **Templates → BVA Static (== 1)** and
**SVA Static (== 1)** gate on the classes, and *Clean FRET (Combined)* includes the SVA cut.

## Headless

```bash
csc variance run m.pto/<run> --as-json            # both, stored
csc variance run m.pto/<run> --no-sva --photons-per-slice 10
csc sva run m.pto/<run>                            # SVA only
```

```python
from chisurf.plugins.burst.burst_variance.core import compute_variance

result = compute_variance("m.pto/<run>")   # setup: the one the container stores
result.summary()        # {"bva": {"tested", "static", "dynamic", "dynamic_fraction", ...}, "sva": {..., "phi0"}}
sd_e, sd_s, cls_e, cls_s = result.joint()  # the bursts both analyses tested
```

The engine on its own, for any two photon streams:

```python
import numpy as np
import tttrlib

bv = tttrlib.BurstVariance(tttr)
bv.set_stream_a([1])                 # acceptor channels: A of A / (A + B)
bv.set_stream_b([0])                 # donor channels
bv.compute(bursts, bv.PHOTONS, 5, 0.0, 0.0, 0.0, 1, 2, 0)   # (n, 2) inclusive ranges
bound = bv.static_bound(0.95, 300, 11, 1.0, 0)
classes = tttrlib.BurstVariance.classify(bv.sd, bound)   # 1 static, 0 dynamic, -1 untested
```

`compute` takes its arguments positionally: slice mode, photons per slice, window, alignment,
alignment offset (all in time-axis ticks), min photons per slice, min slices and ddof.
`set_masks` takes per-photon 0/1 masks instead of channels, and `set_time_axis` a per-photon
time axis (a folded µs-ALEX clock, or period indices with alignment 1).

## See also

- [Burst variance analysis](../concepts/burst_variance.md): slices, the static bound, the classes.
- [BVA guide](08_burst_variance_analysis.md) and [SVA guide](117_burst_sva.md): the single-analysis
  tools.
- Plugin `chisurf/plugins/burst/burst_variance/`; engine `chisurf/core/fluorescence/burst/variance.py`.
