---
type: Concept
title: Stoichiometry variance analysis (SVA)
description: Burst variance analysis with the stoichiometry S instead of E — tests whether a burst's S changes inside the burst (two molecules, acceptor bleaching), with fixed-time windows of whole alternation periods, a quasi-binomial null and a BVA-style static region.
tags: [concepts, bursts, alex, pie, photophysics]
anchor: concept-sva
---

(concept-sva)=
# Stoichiometry variance analysis (SVA)

A doubly labelled molecule keeps its stoichiometry *S* while it crosses the focus. A burst
whose *S* changes **inside** the burst is a different kind of event: a donor-only and an
acceptor-only molecule in the focus at the same time, two labelled species, an acceptor that
bleaches or blinks more slowly than the analysis window. SVA finds those bursts the way
burst variance analysis ([BVA](bva.md), {cite}`torella2011`) finds conformational dynamics —
by comparing the scatter of a sub-burst statistic with the scatter shot noise alone gives —
with *S* in place of *E*.

## Windows of whole alternation periods

BVA cuts a burst into segments of *n* consecutive photons. Under µs-ALEX
({cite}`kapanidis2004`, [µs-ALEX](us_alex.md)) that is wrong for *S*: with a 100 µs
alternation and a few hundred kHz count rate, five photons fall inside **one** laser
half-period, and *S* of the segment jumps between 0 and 1 by the alternation alone. SVA cuts
every burst into abutting windows of a fixed **time**, aligned to the burst's first photon:

- **µs-ALEX**: whole alternation periods, so every window samples donor and acceptor
  excitation equally; the default window length of 1 ms is rounded up to whole periods
  (10 at 100 µs);
- **PIE**: any fixed time (default 1 ms) — both lasers fire every few ns.

The trailing partial window is dropped. Under µs-ALEX the windows are cut on the
[folded clock](alternation_fold.md) by default: a window is a number of whole periods counted
from the burst's first *complete* period, so the partial first and last period (cut by the burst
search at an arbitrary phase) do not enter a window. Per window $i$:
$n_{G,i}$ = donor-excitation photons of both detectors (DD + DA), $n_{R,i}$ = acceptor-excitation
photons (AA), $N_i = n_{G,i} + n_{R,i}$. Windows with $N_i < n_\mathrm{min}$ (default 5) are
dropped; a burst needs two windows to be tested.

## The statistic

For one molecule of constant stoichiometry $n_{G,i} \mid N_i$ is binomial with the burst's own
$p$:

$$
\chi^2 = \sum_{i=1}^{k} \frac{(n_{G,i} - N_i p)^2}{N_i\, p (1-p)}, \qquad
p = \frac{\sum_i n_{G,i}}{\sum_i N_i}, \qquad \mathrm{dof} = k - 1 .
$$

### Quasi-binomial null

The plain binomial **over-flags** on real data: the two lasers' foci do not overlap perfectly,
background adds photons of the other colour, and fast blinking adds variance — so every
molecule shows some excess dispersion. On BmrA µs-ALEX data 7–13 % of the donor-only bursts
fall below $p = 0.01$. The dispersion shared by the population is taken out:

$$
\varphi_0 = \frac{\operatorname{median}(\chi^2/\mathrm{dof})}{\operatorname{median}_d\!\left(\chi^2_{d,\,0.5}/d\right)},
\qquad p = \chi^2_\mathrm{sf}\!\left(\chi^2/\varphi_0,\ \mathrm{dof}\right),
$$

measured on the bursts of the S selection (default every burst, −0.2 ≤ S ≤ 1.2, on the accurate S when
[Accurate FRET](accurate_fret.md) stored one). The p-value histogram of the population is then
flat, with an excess near 0.

## The static region (the keep rule)

Which bursts are removed is decided as in BVA — by a **static confidence region**, not a
p-value threshold. Every tested burst is simulated 300 times as a static molecule with its own
window photon numbers $N_i$ and its own $S$ (binomial), the window-$S$ standard deviation of the
simulations scaled by $\sqrt{\varphi_0}$, and its 95 % quantile (the default) is the burst's **bound**. A burst
whose window-$S$ SD is above its bound changed its stoichiometry within the burst. The bound
takes the burst's own window photon numbers into account, which a single shot-noise curve
$\sqrt{S(1-S)/\langle N\rangle}$ (drawn in the plot for orientation) cannot.

## What is stored

`SD(Sapp)`, the window-$S$ SD, and `SVA Class`: 1 inside the bound, 0 above it, −1 untested
(fewer than two windows). The windows, the counts and the bound come from the engine BVA uses
too ([burst variance](burst_variance.md)). $\varphi_0$ and the settings are stored with the
operation.

## What it finds

BmrA C436A-L62C, µs-ALEX, φ₀ population 0.3 ≤ S ≤ 0.75, 99 % region (15 263 bursts): $\varphi_0 = 1.54$, 2.0 % of the
tested bursts are outside the 99 % static region (309; 2.5 % have $p < 0.01$). The flagged
bursts have a low median E (0.15 against 0.50 for the rest): FRET bursts with a donor-only
partner, not a different conformation — which is why the [burst cleanup](burst_cleanup.md)
removes them before [PDA](pda2c.md).

## Assumptions and limits

- The two excitation streams are separated (PIE gates or µs-ALEX phases folded into the micro
  time): SVA needs the `G|G`, `R|G` and `R|R` detectors of the setup.
- A window must hold whole alternation periods; a period count is the setting under µs-ALEX.
- Short or dim bursts are not tested (fewer than two windows of $n_\mathrm{min}$ photons); they
  keep their row (NaN) and are never removed.
- $\varphi_0$ is a property of the population: measure it on one species (the S window), not on
  a mixture of donor-only, acceptor-only and FRET bursts.

## In ChiSurf

SVA is the `sva` entry of `chisurf/core/fluorescence/burst/variance_analyses.yaml`: its streams,
windows of whole periods, quasi-binomial dispersion and columns are declared there, and the
generic engine `chisurf.core.fluorescence.burst.variance` (`analyse_run`, `quasi_binomial`,
`static_bound`) computes it; stored beside the bursts as `<run>/sva`. Window: the **Burst
variance** tool, step 2.2 of Burst Analysis and of the ALEX Suite. Command:
`csc burst-variance run m.pto/<run> --analysis sva`.
Workflow: [guide 117](../guides/117_burst_sva.md).

