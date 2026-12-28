---
type: Concept
title: Burst cleanup before a population analysis
description: Removing photophysics and multi-molecule outliers from a stoichiometry-selected FRET population before PDA — Tukey upper fences on |T_GX − T_RR|, ALEX-2CDE, photons and duration, and the SVA static region.
tags: [concepts, bursts, fret, pda]
anchor: concept-burst-cleanup
---

(concept-burst-cleanup)=
# Burst cleanup before a population analysis

Selecting bursts by stoichiometry (0.3 ≤ S ≤ 0.75) picks the doubly labelled molecules on
average, not burst by burst. A FRET-histogram fit ([PDA](pda2c.md)) of that selection fits
whatever is in it, so the events that are not one doubly labelled molecule with working dyes
are removed first. Each cut is a **Tukey upper fence** of its quantity, measured inside the S
selection:

$$ x > Q_3 + k\,(Q_3 - Q_1), \qquad k = 1.5 . $$

A fence adapts to each measurement (count rate, burst search, dye pair) and removes a tail, not
a fixed fraction.

| quantity | what a high value means |
|---|---|
| $\lvert T_{GX} - T_{RR}\rvert$ — photon-weighted mean macro time of the donor-excitation photons (DD + DA) minus that of the acceptor-excitation photons (AA) | the acceptor bleached or blinked during the burst ({cite}`kudryavtsev2012`) |
| ALEX-2CDE ([2CDE](burst_2cde.md), τ = 100 µs) | anti-correlated donor- and acceptor-excitation streams: acceptor photophysics ({cite}`tomov2012`) |
| photons per burst, fence on $\log N$ | aggregates, several molecules at once — the bright tail is 7–20× the median |
| burst duration | the same multi-molecule tail in time |
| [SVA](sva.md) static region | the burst's stoichiometry changed within the burst |

**FRET-2CDE is computed and stored, not cut**: under conformational dynamics it is the signal
the analysis is after.

Random donor-only + acceptor-only coincidences are rare at ~1 % occupancy (0.2–0.8 % of the
selection); the bright and long tails are what the photon and duration fences remove.

## What it removes

BmrA C436A-L62C (µs-ALEX, 15 263 bursts in 0.3 ≤ S ≤ 0.75): |T_GX − T_RR| > 0.185 ms removes 717,
ALEX-2CDE > 27.7 removes 550, N > 569 photons 283, duration > 4.38 ms 871, SVA 309 (the cuts
overlap); 13 275 bursts (87.0 %) are kept. With the photon and duration cuts the 3-state PDA χ²r
of this construct went from 1.27–1.96 to 1.01–1.99.

## In ChiSurf

Core: `chisurf.core.fluorescence.burst.cleanup` (`compute_cleanup`, `cleanup_mask`,
`tukey_upper`, `tgx_trr_ms`); the cut quantities and stored columns are declared in
`cleanup_columns.yaml`. The keep mask is stored beside the bursts as `<run>/cleanup`
(**Cleanup keep**, **Cleanup selected**, **|TGX-TRR| (ms)**; the thresholds in its parameters),
so the burst table and ndX read the same selection. **Cleanup keep** is 1 for every burst that
passes the cuts, also for a burst outside the S range; **Cleanup selected** is 1 inside the S
range. The cleaned population is the bursts with both: gate on both in ndX and send the
population to the [PDA histograms](../guides/120_pda_histograms.md) tool. In the example of the
ALEX Suite 328 of 491 bursts pass the cuts, and 327 of them are among the 363 bursts of the S
range. Window: the **Burst cleanup**
step of Burst Analysis and of the ALEX Suite (`chisurf/plugins/burst/burst_cleanup/`, parameters:
{ref}`plugin-burst_cleanup`); command `csc burst-cleanup cleanup`. All five cuts are on at first,
with 0.3 ≤ S ≤ 0.75 and $k$ = 1.5. Workflow:
[guide 117](../guides/117_burst_sva.md).

