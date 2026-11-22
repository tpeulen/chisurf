---
type: Guide
title: SVA, burst cleanup and burst-wise PDA
description: Stoichiometry variance analysis (bursts whose S changes inside the burst), the burst cleanup before a population fit (Tukey fences, the SVA static region), and the burst-wise PDA of the cleaned FRET population — as steps of Burst Analysis and the ALEX Suite, headless with csc, and from Python.
tags: [guides, smfret, bursts, alex, pie, pda]
---

# SVA, burst cleanup and burst-wise PDA

Three steps that take a stoichiometry-selected FRET population from "inside the S window" to
"one doubly labelled molecule with working dyes", and fit it:

| step | plugin | stores beside the bursts | theory |
|---|---|---|---|
| **SVA** — does a burst's S change inside the burst? | `burst/burst_variance` (the declared `sva` analysis) | `<run>/sva` | [SVA](../concepts/sva.md) |
| **Burst cleanup** — photophysics and multi-molecule outliers | `burst/burst_pda` | `<run>/cleanup` | [Burst cleanup](../concepts/burst_cleanup.md) |
| **Burst PDA** — Gaussian distance states of what is left | `burst/burst_pda` | `<stem>_pda.cs.pto` session | [PDA2c](../concepts/pda2c.md) |

All three read a **burst run** of a measurement container (`m.pto/<run>`), as every burst
step does, and need the acceptor-excitation detector (`R|R`: PIE or µs-ALEX). The cleanup
computes 2CDE and SVA itself when the run has none; PDA needs the accurate-FRET calibration
([Accurate FRET](41_accurate_fret.md)) stored with the run.

## Where they are

- **ALEX Suite** ([guide 66](66_alex_suite.md)): in *Simple* mode they run by themselves after
  the files arrive (2. Results lists their choices); in *Advanced* they are steps 4.4 SVA,
  7. Burst cleanup and 8. Burst PDA.
- **Burst Analysis** (PIE): 2.4 Burst SVA runs with its defaults once the bursts are there
  (Simple; visible in Advanced), 3.2 Burst cleanup and 3.3 Burst PDA are optional Advanced steps
  (Accurate FRET, a side tool there, first).
- Standalone: the SVA and Burst PDA windows open on a burst run picked in their **Input**
  section (or *Open in…* on a run in the Datasets view).

## 1. SVA

```{figure} figures/117_sva_bmra.png
:alt: SVA of BmrA C436A-L62C: S variance plot with shot-noise and phi0 curves, flagged bursts in red; flat p-value histogram

SVA of a real µs-ALEX measurement (BmrA C436A-L62C, 39 356 bursts, run `cusum_All 0.1500#60`).
Top: the SD of the window S against the burst's S; orange the shot noise, dashed φ₀ = 1.54 times
it; red the 309 bursts of the 0.3–0.75 population above their own 99 % static bound. Bottom: the
quasi-binomial p-values of the population — flat, with an excess near 0.
```

| setting | default | meaning |
|---|---|---|
| Periods per window | 2 | µs-ALEX: whole alternation periods per window (200 µs at 100 µs) |
| Window length | 1 ms | a time; µs-ALEX rounds it up to whole periods (0 = use the periods; PIE then 0.2 ms) |
| Min photons per window | 5 | fewer: the window is not counted |
| S from … to | −0.2 – 1.2 (every burst) | the population φ₀ is measured on |
| Static region | 0.95 | quantile of the per-burst static simulations that flags a burst |
| Report p below | 0.01 | also counted in the summary (reported, not used to flag) |

Stored columns: **SD(Sapp)** (the scatter of the window S) and **SVA Class** (1 static, 0
dynamic, −1 untested). ndX shows them beside every other burst property; its *SVA Static* cut
template gates on *SVA Class* = 1. φ₀, the quantile and the window settings are stored with the
operation. The figure above was made with the earlier defaults (population 0.3–0.75, 99 %
region). The [burst variance](119_burst_variance.md) tool runs SVA together with BVA on the same
engine ([theory](../concepts/burst_variance.md)).

## 2. Burst cleanup

```{figure} figures/117_cleanup_bmra.png
:alt: Burst cleanup: four histograms of the cut quantities inside the S selection with their Tukey fences

The cleanup of the same run: |T_GX − T_RR|, ALEX-2CDE, log photons and duration inside
0.3 ≤ S ≤ 0.75, each with its Tukey upper fence (red). With the SVA static region it keeps
13 275 of 15 263 bursts.
```

Each cut can be switched off; the fence factor *k* (1.5) is shared. The keep mask goes into
`<run>/cleanup` with the thresholds, and the PDA step reads it.

## 3. Burst PDA

```{figure} figures/117_pda_bmra.png
:alt: Burst-wise PDA: proximity-ratio histogram of 1 ms windows of the cleaned population with 1, 2, 3 state fits

PDA of the cleaned population: 17 373 windows of 1 ms (10–120 photons) from 13 275 bursts, 1, 2
and 3 Gaussian distance states with the accurate-FRET corrections fixed (χ²r 10.5, 2.4, 1.1),
R0 49.3 Å. The data and the fits are saved as `…_pda.cs.pto`.
```

R0 is the one the accurate-FRET calibration was made with unless *R0* is set. *Only the bursts
the cleanup kept* uses `<run>/cleanup`; without it every burst of the S window is fitted.

## Headless

```bash
csc variance run "m_alex.pto/cusum_All 0.1500#60" --analysis sva   # stored as <run>/sva
csc burst-pda cleanup "m_alex.pto/cusum_All 0.1500#60"      # fences + SVA, stored as <run>/cleanup
csc burst-pda fit "m_alex.pto/cusum_All 0.1500#60" --r0 49.3 # PDA of the kept bursts -> m_pda.cs.pto
```

`csc alex-suite pda` is the same as `csc burst-pda fit`. `csc variance run` prints, per analysis,
the tested and dynamic bursts (`--as-json` adds the dispersion φ₀); its settings are those of
`variance_analyses.yaml`, changed with `--set sva.window_ms=0.2 --set sva.quantile=0.99`. With
those settings, the old defaults, the BmrA run above had 309 of the 15 263 bursts of
0.3 ≤ S ≤ 0.75 outside the 99 % region (2.0 %), φ₀ = 1.54.

## Python

```python
from chisurf.core.fluorescence.burst import cleanup, variance
from chisurf.plugins.burst.burst_pda.core import run_pda

run = "m_alex.pto/cusum_All 0.1500#60"
results, notes = variance.analyse_run(run, analyses={"sva": None})   # stores <run>/sva
sva = results["sva"][""]                      # sva.sd, sva.classes, sva.p, sva.dispersion (phi0)
kept = cleanup.compute_cleanup(run)          # reads SVA Class, 2CDE (computed if missing)
cleanup.write_cleanup(run, kept)
pda = run_pda(run, r0=49.3)                  # selection -> windows -> 1, 2, 3 states -> session
print([f["chi2r"] for f in pda.summaries], pda.session)
```

The ALEX Suite's Simple mode is `chisurf.plugins.burst.alex_suite.api.auto.run_auto(files)`:
the same steps after the alternation, burst search, background and accurate FRET.
