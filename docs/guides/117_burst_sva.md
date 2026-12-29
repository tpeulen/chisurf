---
type: Guide
title: SVA and burst cleanup
description: Stoichiometry variance analysis (bursts whose S changes inside the burst), and the burst cleanup before a population analysis (Tukey fences, the SVA class) — as steps of Burst Analysis and the ALEX Suite, from the command line with csc, and from Python.
tags: [guides, smfret, bursts, alex, pie, pda]
---

# SVA and burst cleanup

Two steps that take a stoichiometry-selected FRET population from "inside the S window" to
"one doubly labelled molecule with working dyes". The cleaned population is then gated in ndX
and sent to the [PDA histograms](120_pda_histograms.md) tool:

| step | plugin | stores beside the bursts | theory |
|---|---|---|---|
| **SVA** — does a burst's S change inside the burst? | `burst/burst_variance` (the declared `sva` analysis) | `<run>/sva` | [SVA](../concepts/sva.md) |
| **Burst cleanup** — photophysics and multi-molecule outliers | `chisurf/plugins/burst/burst_cleanup/` | `<run>/cleanup` | [Burst cleanup](../concepts/burst_cleanup.md) |

Both read a **burst run** of a measurement container (`m.pto/<run>`), as every burst
step does, and need the acceptor-excitation detector (`R|R`: PIE or µs-ALEX). The cleanup
computes 2CDE and SVA itself when the run has none and uses the accurate S when the
[Accurate FRET](41_accurate_fret.md) calibration is stored with the run.

:::{admonition} At a glance
:class: tip
**Aim.** Remove from a FRET population the bursts whose stoichiometry changes during the burst
(blinking, bleaching) and the bursts of more than one molecule.

**Data.** A burst run in a measurement container (`m.pto/<run>`) of a PIE or µs-ALEX measurement,
with the detector of the acceptor excitation (`R|R`). Without one: **Load example** in the
ALEX Suite.

**Time.** About 10 minutes.

**Result.** Per burst the columns `SD(Sapp)`, `SVA Class` and `Cleanup keep`, stored beside the
bursts. The numbers of the example are in [Check your result](#check-your-result).
:::

## Where they are

- **ALEX Suite** ([guide 66](66_alex_suite.md)): in *Simple* mode they run by themselves after
  the files arrive (2. Results lists their choices); in *Advanced* they are the steps 4.2 Burst
  variance and 7. Burst cleanup.
- **Burst Analysis** (PIE): 2.2 Burst variance runs with its defaults once the bursts are there
  (Simple; visible in Advanced), 3.2 Burst cleanup is an optional Advanced step
  (Accurate FRET, a side tool there, first).
- On its own: **Spectroscopy → Single-Molecule → Burst Variance** opens on a burst run picked in its **Input**
  section (or *Open in…* on a run in the Datasets view).

## 1. SVA

Open the **Stoichiometry variance (SVA)** tab of the burst variance tool.

```{figure} figures/117_sva.png
:alt: SVA tab on the ALEX Suite example: SD of the window S against the burst's S, static bursts blue, dynamic bursts red, with the shot-noise curve and the phi0 curve
:width: 100%

SVA of the ALEX Suite's example (**Load example**; run `cusum_All 0.1500#60`, 491 bursts) with
windows of 0.2 ms, two alternation periods. Blue: static bursts; red: the 26 bursts (5.3 %) above
their own 95 % static bound. Orange: the mean scatter from shot noise; dashed: φ₀ = 1.24 times it.
Blue bursts above the curves are no contradiction: the bound belongs to each burst and is wider for
a burst with few windows.
```

| setting | default | meaning |
|---|---|---|
| Run SVA | on | |
| Slice by photons | off | slices of a fixed photon number (**Photons per slice**, 10) instead of time windows |
| Window length | 1 ms | under µs-ALEX rounded up to whole alternation periods |
| Min photons per slice | 5 | a window with fewer photons is not counted |
| Fold ALEX alternation | on | windows start at the first complete period ([the fold](118_alternation_fold.md)) |
| Static bound | 0.95 | quantile of the simulated static bursts above which a burst is dynamic |
| Dispersion from … to | −0.2 … 1.2 (every burst) | the range of S in which φ₀ is measured |
| Background-aware bounds | on | the stored background rates enter the static simulation |

A burst needs at least two windows. **Set the window to the bursts you have**: with the default 1 ms,
only 17 of the 491 bursts above (about 1.2 ms long) are tested; with 0.2 ms, all of them.

Stored columns: **SD(Sapp)** (the scatter of the window S) and **SVA Class** (1 static, 0
dynamic, −1 untested). ndX shows them beside every other burst property; its *SVA Static* cut
template gates on *SVA Class* = 1. φ₀, the quantile and the window settings are stored with the
operation. The [burst variance](119_burst_variance.md) guide covers the other two tabs, BVA and
anisotropy.

## 2. Burst cleanup

```{figure} figures/117_cleanup.png
:alt: Burst cleanup on the ALEX Suite example: histograms of |TGX-TRR|, ALEX-2CDE, log photons and duration, each with a red upper fence
:width: 100%

**Clean up** on the same run: 363 bursts have 0.3 ≤ S ≤ 0.75 and 315 (86.8 %) are kept. Red: the
upper Tukey fence of each quantity. Bursts above 0.124 ms in |T_GX − T_RR| (6), 9.9 in ALEX-2CDE
(19) and 1.64 ms in duration (22) go, and the 22 of SVA class 0 (windows of 0.2 ms, as in the figure above); the photon fence (895) removes
none. A burst can fail more than one cut.
```

Each cut can be switched off; the fence factor *k* (1.5) is shared. The keep mask goes into
`<run>/cleanup` with the thresholds; ndX shows it as a burst column, so the kept population
can be gated and sent to the [PDA histograms](120_pda_histograms.md) tool.

## Check your result

On the example of the ALEX Suite (**Load example**, Simple mode; run `cusum_All 0.1500#60`,
491 bursts):

| Quantity | Value |
|---|---|
| SVA with the default window of 1 ms | 17 bursts tested, 8 dynamic |
| SVA with a window of 0.2 ms | 491 bursts tested, 26 dynamic (5.3 %), φ₀ = 1.24 |
| bursts with 0.3 ≤ S ≤ 0.75 | 363 |
| fences | \|T_GX − T_RR\| 0.124 ms, ALEX-2CDE 9.9, photons 895, duration 1.64 ms |
| removed by each cut | 6, 19, 0 and 22 bursts; 5 of SVA class 0 |
| kept | 327 (90.1 %) |

The example holds static molecules: the 5.3 % dynamic bursts are what the 95 % bound gives by
construction. After SVA with 0.2 ms windows and a new cleanup, SVA removes 22 bursts of the
selection instead of 5, because every burst is tested then.

## From the command line

```bash
csc burst-variance run "m_alex.pto/cusum_All 0.1500#60" --analysis sva   # stored as <run>/sva
csc burst-cleanup cleanup "m_alex.pto/cusum_All 0.1500#60"  # fences + SVA, stored as <run>/cleanup
```

`csc burst-variance run` prints, per analysis,
the tested and dynamic bursts (`--as-json` adds the dispersion φ₀). Change a setting with `--set`,
for example `--set sva.window_ms=0.2 --set sva.quantile=0.99`.

## Python

```python
from chisurf.core.fluorescence.burst import cleanup, variance

run = "m_alex.pto/cusum_All 0.1500#60"
results, notes = variance.analyse_run(run, analyses={"sva": None})   # stores <run>/sva
sva = results["sva"][""]                      # sva.sd, sva.classes, sva.p, sva.dispersion (phi0)
kept = cleanup.compute_cleanup(run)          # reads SVA Class, 2CDE (computed if missing)
cleanup.write_cleanup(run, kept)
```

The ALEX Suite's Simple mode is `chisurf.plugins.burst.alex_suite.api.auto.run_auto(files)`:
the same steps after the alternation, burst search, background and accurate FRET.
