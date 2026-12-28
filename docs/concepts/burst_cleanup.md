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
| $\lvert T_{GX} - T_{RR}\rvert$ — photon-weighted mean macro-time of the donor-excitation photons (DD + DA) minus that of the acceptor-excitation photons (AA) | the acceptor bleached or blinked during the burst ({cite}`kudryavtsev2012`) |
| ALEX-2CDE ([2CDE](burst_2cde.md), τ = 100 µs) | anti-correlated donor- and acceptor-excitation streams: acceptor photophysics ({cite}`tomov2012`) |
| photons per burst, fence on $\log N$ | aggregates, several molecules at once: a tail of bursts many times brighter than the median |
| burst duration | the same multi-molecule tail in time |
| [SVA](sva.md) static region | the burst's stoichiometry changed within the burst |

**FRET-2CDE is computed and stored, not cut**: under conformational dynamics it is the signal
the analysis is after.

A donor-only and an acceptor-only molecule that cross the focus together look like one doubly
labelled molecule. Such coincidences are rare: with a mean of $\bar N$ molecules in the focus,
the share of bursts that hold two or more is $P(\ge 2)/P(\ge 1) \approx \bar N/2$ (Poisson),
0.5 % for $\bar N$ = 0.01, and only the pairs of one donor-only and one acceptor-only molecule
fall into the S selection. The bright and long tails are what the photon and duration fences
remove.

## What it removes

The example of the ALEX Suite (**Load example**: a simulated µs-ALEX measurement with a low-FRET,
a high-FRET, a donor-only and an acceptor-only species, none of which bleaches, blinks or
changes its efficiency; 491 bursts, 363 of them in 0.3 ≤ S ≤ 0.75): |T_GX − T_RR| > 0.124 ms
removes 6, ALEX-2CDE > 9.9 removes 19, N > 895 photons none, duration > 1.64 ms 22, SVA 5 (the
cuts overlap); 327 bursts (90.1 %) are kept. A fence removes a tail also where no molecule
misbehaves: the 36 bursts removed here are the tails of the simulated distributions, not
molecules with photophysics. A share of this size is therefore no sign of photophysics by
itself; compare the thresholds, not only the number of bursts removed.
[Guide 117](../guides/117_burst_sva.md) has the same numbers under *Check your result*.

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

