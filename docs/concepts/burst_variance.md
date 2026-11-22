---
type: Concept
title: Burst variance analysis (BVA and SVA on one engine)
description: The computation BVA and SVA share — slicing a burst, the scatter of a two-stream photon ratio over its slices, a per-burst static bound from binomial simulations of the burst's own slices, and the integer classifier (1 static, 0 dynamic, -1 untested) stored beside the bursts.
tags: [concepts, bursts, bva, sva, variance-analysis, smfret]
anchor: concept-burst-variance
---

(concept-burst-variance)=
# Burst variance analysis: one engine for BVA and SVA

[BVA](bva.md) {cite}`torella2011` and [SVA](sva.md) ask the same question of a burst: does a
photon ratio scatter over the burst's slices more than shot noise allows? They differ only in the
ratio.

| | stream A | stream B | ratio $r = n_A/(n_A+n_B)$ | excess scatter means |
|---|---|---|---|---|
| BVA | acceptor, donor excitation | donor, donor excitation | proximity ratio $E_\mathrm{PR}$ | FRET dynamics inside the burst |
| SVA | donor excitation (both detectors) | acceptor excitation | stoichiometry $S$ | bleaching, blinking, two molecules |

ChiSurf computes both with one engine, `tttrlib.BurstVariance`
(`chisurf.core.fluorescence.burst.variance` drives it).

## Slices

The photons of A ∪ B inside a burst are cut into slices. Photons in neither stream (outside the
gates) are not counted and do not move the slice grid.

- **Photon slices** (BVA default): consecutive chunks of $n$ photons. The trailing partial chunk
  is dropped, so every slice has exactly $n$ photons.
- **Time windows**: abutting windows of length $\Delta t$ from the burst's earliest photon,
  without the trailing partial window. Under µs-ALEX the time axis is the
  [folded clock](alternation_fold.md). With an alignment period $P$, the first window starts at
  the first whole period after the earliest photon and the last one ends at the last whole
  period before the latest photon. SVA's windows are whole periods, so every window samples both
  lasers equally.

A slice counts when it holds at least $N_\mathrm{min}$ photons. A burst is **tested** when it
has at least two counted slices.

## The statistics of a burst

For the $k$ counted slices with $n_{A,i}$ and $N_i = n_{A,i} + n_{B,i}$ photons:

$$
r_i = \frac{n_{A,i}}{N_i}, \qquad
\mathrm{SD}(r) = \sqrt{\frac{1}{k - \delta}\sum_i (r_i - \bar r)^2}, \qquad
p = \frac{\sum_i n_{A,i}}{\sum_i N_i},
$$

with $\delta = 0$ for BVA (the population SD it has always reported) and $\delta = 1$ for SVA.
The binomial $\chi^2 = \sum_i (n_{A,i} - N_i p)^2 / (N_i p (1-p))$ with $k-1$ degrees of freedom
is SVA's dispersion statistic.

## The static bound

A static molecule's slices are binomial, $n_{A,i} \sim \mathrm{Bin}(N_i, p)$. Their mean scatter
is the shot-noise line $\sigma_\mathrm{sn} = \sqrt{p(1-p)/N}$. That is a *mean*, and about half
of all static bursts lie above it. It also ignores how many slices a burst has, and a burst with
three slices scatters far more around it than one with thirty.

The bound is therefore per burst. Each tested burst is simulated $n_\mathrm{MC}$ times (default
300) with its own slice photon numbers $N_i$ and its own $p$. The SD of every simulation is taken
with the same $\delta$, and the bound is the quantile $q$ (default 0.95) of the simulated SDs,
scaled by $\sqrt{\varphi}$:

$$
b = \sqrt{\varphi}\; Q_q\!\left[\mathrm{SD}\big(\mathrm{Bin}(N_i, p)/N_i\big)\right].
$$

$\varphi$ is the dispersion a population shares. It is 1 for BVA. For SVA it is the
quasi-binomial $\varphi_0$ (focus mismatch of the two lasers, background and fast blinking widen
every molecule's S scatter, see [SVA](sva.md)). Whatever its size, a static burst is then inside
its bound with probability $q$.

The simulations draw from tttrlib's counter-based generator, so the bound is the same for any
thread count. Without that engine, the NumPy implementation of the same definitions draws from
NumPy's generator instead.

## The classifier

| value | meaning |
|---|---|
| 1 | static: $\mathrm{SD}(r) \le b$ |
| 0 | dynamic: $\mathrm{SD}(r) > b$ |
| −1 | untested: fewer than two counted slices |

Two columns per analysis are stored beside the bursts, one row per burst (untested ones
included, so the results stay aligned with the burst table):

| column | run | |
|---|---|---|
| `Proximity Ratio Mean` | `<run>/bva` | $\bar r$ of BVA, the x axis of the BVA plot |
| `SD(Proximity Ratio)` | `<run>/bva` | $\mathrm{SD}(E_\mathrm{PR})$ |
| `BVA Class` | `<run>/bva` | 1 / 0 / −1 |
| `SD(Sapp)` | `<run>/sva` | $\mathrm{SD}(S)$ |
| `SVA Class` | `<run>/sva` | 1 / 0 / −1 |

The diagnostics ($\chi^2$, $\varphi_0$, the quantile, the slice settings, the dynamic fraction,
which engine ran) are parameters of the stored operation, not per-burst columns. Containers
written before the columns were unified carry `Proximity Ratio Std` (BVA) and `SVA chi2` …
`SVA windows` (SVA). Readers fall back to `Proximity Ratio Std`, and a legacy `.bv4` export
keeps that header.

## Reading both together

Plotted against each other, $\mathrm{SD}(S)$ and $\mathrm{SD}(E_\mathrm{PR})$ separate the
causes of excess scatter. A burst dynamic in $E$ only is conformational dynamics. A burst dynamic
in $S$ had a photophysical change or a second molecule, which a FRET population fit should leave
out. In ndX the *BVA Static* and *SVA Static* cut templates select `BVA Class == 1` and
`SVA Class == 1`.

## Assumptions and limits

- The bound models shot noise (with SVA's shared $\varphi_0$). Background photons, detector dead
  time and a gate that cuts a lifetime tail add scatter that BVA's bound does not model. On the
  simulated µs-ALEX demo (static molecules), 10.7 % of BVA-tested bursts lie above their 95 %
  bound, against the 5 % shot noise alone would give.
- Slices are counted after gating: a slice of $n$ photons has $n$ photons of A ∪ B, not $n$
  photons of the raw stream.
- Time windows drop the partial last window, so a burst shorter than two windows is untested.
  At the SVA default of 1 ms, short bursts are untested: on the demo, SVA tests 117 of 275
  bursts where BVA's 5-photon slices test 272.

## See also

- [Burst Variance Analysis (BVA)](bva.md): the method, its sensitivity and false positives.
- [Stoichiometry variance analysis (SVA)](sva.md): windows of whole periods and $\varphi_0$.
- [Guide: burst variance](../guides/119_burst_variance.md): the tool, headless and Python.
- Engine `chisurf/core/fluorescence/burst/variance.py` (on `tttrlib.BurstVariance`); tool
  `chisurf/plugins/burst/burst_variance/`.
- Torella et al., Biophys. J. 100, 1568 (2011):
  [10.1016/j.bpj.2011.01.066](https://doi.org/10.1016/j.bpj.2011.01.066)
