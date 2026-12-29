---
type: Plugin Reference
title: Burst Variance
description: 'Burst variance analysis: FRET (BVA), stoichiometry (SVA) and anisotropy (AVA: green, FRET-sensitised, red) variance of every burst on one slicing engine, with SD and an integer class (1 static, 0 dynamic, -1 untested) per analysis stored beside the bursts.'
resource: chisurf/plugins/burst/burst_variance/
tags: [reference, plugins, burst-variance, spectroscopy, single-molecule]
anchor: plugin-burst_variance
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-burst_variance)=
# Burst Variance

**In ChiSurf:** [Spectroscopy → Single-Molecule → Burst Variance](chisurf:tool/burst_variance) · [load the example](chisurf:example/burst_variance) · [guided tour](chisurf:guide/burst_variance)

Find out whether molecules change while they cross the focus, and whether the change is one of the distance (FRET), of the dyes (stoichiometry) or of their mobility (anisotropy).

## What goes in

A burst run of the Datasets, with PIE or ALEX data for the stoichiometry and separate VV and VH channels for the anisotropy. [Load example](chisurf:example/burst_variance) brings one.

## Steps

1. Click the [burst run](chisurf:tool/burst_variance#workspace_input_rows) in the **Input** section.
2. Set the [photons per slice](chisurf:tool/burst_variance#bva__photons_per_slice).
3. Press [Run variance analysis](chisurf:tool/burst_variance#run).
4. Read the [FRET plot](chisurf:tool/burst_variance#bva_plot) first, then the [combined map](chisurf:tool/burst_variance#tab_3), which separates a change of distance from bleaching.

## How it works

A static molecule keeps its FRET efficiency, its stoichiometry and its anisotropy while it crosses
the focus. This tool tests them for every burst of a burst run: it cuts each burst into slices,
computes a photon statistic per slice and compares its scatter with the scatter shot noise alone
gives.

| Analysis | Ratio per slice | Excess scatter means |
|---|---|---|
| **BVA** (FRET variance) | proximity ratio n_A / (n_A + n_D) under donor excitation | FRET dynamics: the molecule changes conformation inside the burst |
| **SVA** (stoichiometry variance) | stoichiometry n_G / (n_G + n_R) | bleaching, blinking, two molecules in the focus |
| **AVA** (anisotropy variance), per detector G\|G, R\|G, R\|R | anisotropy (n_VV − G n_VH) / ((1 − 3l₂) n_VV + (2 − 3l₁) G n_VH) | a dye that sticks, unsticks or changes its environment |

## Slices

- **BVA** slices consecutive donor-excitation photons, `Photons per slice` at a time (the
  trailing partial slice is dropped), or fixed-length time slices (`Slice by photons` off).
- **SVA** uses windows of whole alternation periods under µs-ALEX, or of `Window length` under
  PIE, so every window samples both lasers equally. Windows with fewer than
  `Min photons per slice` photons do not count.
- **AVA** slices the VV and VH photons of one detector, `Photons per slice`
  (default 10) at a time; it needs separate VV and VH channels.

A burst with fewer than two counted slices is *untested* (class -1).

## The static bound

Every tested burst is simulated as a static molecule: binomial slices with its own slice photon
numbers and its own ratio. The `Static bound` quantile (default 0.95) of the simulated scatter is
the burst's bound. For SVA it is scaled by √φ₀, the dispersion the population shares (φ₀ is
measured on the bursts inside `Dispersion from … to`, default: every burst). A burst above its bound is
**dynamic** (class 0), one within it **static** (class 1). Because the bound uses the burst's own
slices, a static burst is classified static with probability equal to the quantile, whatever its
size. With **Background-aware bounds** the run's stored background rates are mixed into every
simulated slice (slices of different duration carry different background fractions).
The orange shot-noise line in the plots is the *mean* scatter of a static molecule, and static
bursts lie above it too. In simulations of static bursts the share is 10 to 25 % for three slices
and about 40 % for thirty in BVA (slices of five photons, ratio 0.1 to 0.9). With the standard
deviation of SVA and AVA, which divides by the number of slices less one, it is 37 to 54 % for
three slices and about 47 % for thirty (a ratio in slices of ten photons). The line is shown for
orientation only.

## Stored columns

Beside the bursts, one row per burst (untested ones included):

| Column | Run | Meaning |
|---|---|---|
| `Proximity Ratio Mean` | `<run>/bva` | mean slice proximity ratio (the BVA x axis) |
| `SD(Proximity Ratio)` | `<run>/bva` | scatter of the slice proximity ratio |
| `BVA Class` | `<run>/bva` | 1 static, 0 dynamic, -1 untested |
| `SD(Sapp)` | `<run>/sva` | scatter of the window stoichiometry |
| `SVA Class` | `<run>/sva` | 1 static, 0 dynamic, -1 untested |
| `SD(r G\|G)` … `SD(r R\|R)` | `<run>/ava` | scatter of the slice anisotropy per detector |
| `AVA Class G\|G` … `AVA Class R\|R` | `<run>/ava` | 1 static, 0 dynamic, -1 untested |

The diagnostics (dynamic fraction, φ₀, quantile, slice settings, engine) are stored with the
operations, not as columns. In ndX the *static BVA* and *static SVA* cut templates select
`BVA Class == 1` and `SVA Class == 1`.

## Results

- **FRET variance (BVA)**: SD(Proximity Ratio) against the mean proximity ratio; red = dynamic.
- **Stoichiometry variance (SVA)**: SD(Sapp) against S, with the shot-noise curve and √φ₀ times it.
- **Anisotropy variance (AVA)**: SD(r) against the burst's anisotropy, one colour per detector;
  the dynamic bursts highlighted.
- **Combined map**: SD(Sapp) against SD(Proximity Ratio). Static bursts are blue. Bursts dynamic in E only (orange) are
  conformational dynamics; bursts dynamic in S (purple; brown when E changes too) are photophysics or coincidences.

## Problems

- Many bursts are *untested*: they have too few photons for two slices. Use smaller slices or longer bursts.
- No burst is dynamic although the molecule switches: a switch faster than the time of a slice averages out. Use smaller slices, or [2CDE](chisurf:tool/burst_2cde).
- Everything is dynamic: the background is missing, or its rate changes. Tick **Background-aware bounds**.

## Scripts

```bash
csc burst-variance run m.pto/<run> --setup setup.json --as-json
```

```python
from chisurf.core.fluorescence.burst import variance

results, notes = variance.analyse_run("m.pto/<run>")  # every declared analysis; stored
results["sva"][""].summary()  # tested / static / dynamic
```

## Learn more

- Introduction: [Introduction to single-molecule burst analysis](/getting_started/intro_bursts.md)
- Theory: [Burst variance analysis: one engine for BVA, SVA and AVA](/concepts/burst_variance.md)
- Theory: [Stoichiometry variance analysis (SVA)](/concepts/sva.md)
- Guide: [Burst variance: BVA, SVA and AVA in one tool](/guides/119_burst_variance.md)
- Guide: [Burst Variance Analysis (BVA)](/guides/08_burst_variance_analysis.md)
- Literature: {cite}`torella2011`

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `burst_variance` |
| Menu path | Spectroscopy → Single-Molecule → **Burst Variance** |
| Categories | Spectroscopy, Single-Molecule |
| Version | 1.0.0 |
| Surfaces | cli, emtk |
| State namespace | `burst_variance` |

## Parameters

This plugin's window is an EMTK app without declarative parameter sections: its controls are described in the plugin's guide. Any fit/model parameter it edits is defined in the [parameter glossary](../parameters.md).

## Source

- Plugin package: `chisurf/plugins/burst/burst_variance/`
- Manifest: {src}`chisurf/plugins/burst/burst_variance/manifest.json`
