---
type: Concept
title: 'Burst variance analysis: one engine for BVA, SVA and AVA'
description: The computation BVA, SVA and anisotropy variance (AVA) share — slicing a burst, the scatter of a two-stream photon statistic over its slices, a per-burst static bound from binomial simulations of the burst's own slices (optionally with the measured background), and the integer classifier (1 static, 0 dynamic, -1 untested) stored beside the bursts.
tags: [concepts, bursts, anisotropy, photons, corrections]
anchor: concept-burst-variance
---

(concept-burst-variance)=
# Burst variance analysis: one engine for BVA, SVA and AVA

[BVA](bva.md) {cite}`torella2011`, [SVA](sva.md) and anisotropy variance analysis (AVA) ask the
same question of a burst: does a statistic of two photon streams scatter over the burst's slices
more than shot noise allows? They differ only in the streams and the statistic.

| | stream A | stream B | statistic | excess scatter means |
|---|---|---|---|---|
| BVA | acceptor, donor excitation | donor, donor excitation | proximity ratio $n_A/N$ | FRET dynamics inside the burst |
| SVA | donor excitation (both detectors) | acceptor excitation | stoichiometry $n_A/N$ | bleaching, blinking, two molecules |
| AVA | VV of one detector | its VH | anisotropy $r$ (below) | the dye's rotational freedom or environment changed |

AVA runs per polarisation-resolved detector: `G|G` (the donor), `R|G` (the FRET-sensitised
acceptor) and `R|R` (the directly excited acceptor, PIE / ALEX). Its slice statistic is

$$
r = \frac{n_\parallel - G\,n_\perp}{(1 - 3l_2)\,n_\parallel + (2 - 3l_1)\,G\,n_\perp},
$$

with the detector's $G$ factor and the $l_1$, $l_2$ mixing of a high-NA objective
{cite}`koshioka1995`. Every statistic is a function of the slice fraction $n_A/N$, so all three
share one static simulation: binomial slices, transformed.

ChiSurf computes all three with one engine, `tttrlib.BurstVariance`
(`chisurf.core.fluorescence.burst.variance` drives it).

## Declaring an analysis

The analyses are data, not code. `chisurf/core/fluorescence/burst/variance_analyses.yaml`
declares each one: its two streams (setup detectors, or VV and VH
of one detector), the statistic (`ratio` or `anisotropy`), the slicing and clock, the ddof, the
quantile, the dispersion model, the plot axis, the stored run and operation type, and its columns.
One generic runner (`chisurf.core.fluorescence.burst.variance.analyse_run`) computes any entry;
the **Burst Variance** tool builds its settings tabs and plots from the same file, and
`csc burst-variance run <run> --analysis <name>` runs one. A new analysis of two photon streams, a FRET
variance of a second dye pair for instance, is a new entry and its columns' vocabulary terms.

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

with $\delta = 0$ for BVA (the population SD) and $\delta = 1$ for SVA
and AVA. Here $\delta$ is this correction of the divisor, not the direct excitation.
The binomial $\chi^2 = \sum_i (n_{A,i} - N_i p)^2 / (N_i p (1-p))$ with $k-1$ degrees of freedom
is SVA's dispersion statistic.

## The static bound

A static molecule's slices are binomial, $n_{A,i} \sim \mathrm{Bin}(N_i, p)$. The
root-mean-square scatter of many slices is the shot-noise line
$\sigma_\mathrm{sn} = \sqrt{p(1-p)/N}$. Static bursts lie above it too: in a simulation
with slices of five photons and $\delta = 0$ (BVA), 10 to 25 % of the bursts with three slices
and about 40 % of the bursts with thirty, for $p$ between 0.1 and 0.9. With $\delta = 1$ and
slices of ten photons it is 37 to 54 % and about 47 %. The line ignores how many slices a burst
has, and a burst with three slices scatters far more around it than one with thirty.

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

For AVA each simulated slice is transformed into an anisotropy before its SD is taken, and
$\varphi = 1$.

The simulations draw from tttrlib's counter-based generator, so the bound is the same for any
thread count. Without that engine, the NumPy implementation of the same definitions draws from
NumPy's generator instead.

### With the measured background

Background photons do not follow the molecule's ratio. With the run's background rates $b_A$
and $b_B$ (the ones ndX shows as `Bg_<detector>`), a fraction

$$
f_i = \frac{(b_A + b_B)\,d_i}{N_i}
$$

of slice $i$ (duration $d_i$; a photon slice spans $N_i - 1$ intervals, so $d_i$ is scaled by
$N_i/(N_i - 1)$) is background, in A with probability $p_b = b_A/(b_A + b_B)$. The rest is signal at
the ratio $p_s$ that keeps the burst's pooled ratio $p$. Each simulated slice is then binomial with
$p_i = f_i p_b + (1 - f_i)\,p_s$. Slices of different duration carry different background
fractions and scatter more, as they do in data. On a simulated static population with background
only in B, the plain binomial bound flags more bursts than 5 %. The background-aware bound brings
the rate back to 5 % (`test/core/test_burst_variance.py`). AVA takes the background as
unpolarised, half in each channel.

## The classifier

| value | meaning |
|---|---|
| 1 | static: $\mathrm{SD}(r) \le b$ |
| 0 | dynamic: $\mathrm{SD}(r) > b$ |
| −1 | untested: fewer than two counted slices |

The SD and the class of every analysis (for BVA also the mean proximity ratio of the
slices) are stored beside the bursts, one row per burst (untested ones included, so the
results stay aligned with the burst table):

| column | run | |
|---|---|---|
| `Proximity Ratio Mean` | `<run>/bva` | $\bar r$ of BVA, the x axis of the BVA plot |
| `SD(Proximity Ratio)` | `<run>/bva` | $\mathrm{SD}(E_\mathrm{PR})$ |
| `BVA Class` | `<run>/bva` | 1 / 0 / −1 |
| `SD(Sapp)` | `<run>/sva` | $\mathrm{SD}(S)$ |
| `SVA Class` | `<run>/sva` | 1 / 0 / −1 |
| `SD(r G\|G)`, `SD(r R\|G)`, `SD(r R\|R)` | `<run>/ava` | $\mathrm{SD}(r)$ per detector |
| `AVA Class G\|G`, `AVA Class R\|G`, `AVA Class R\|R` | `<run>/ava` | 1 / 0 / −1 per detector |

The diagnostics ($\chi^2$, $\varphi_0$, the quantile, the slice settings, the dynamic fraction,
which engine ran) are parameters of the stored operation, not per-burst columns.

## Reading them together

Plotted against each other, $\mathrm{SD}(S)$ and $\mathrm{SD}(E_\mathrm{PR})$ separate the
causes of excess scatter. A burst dynamic in $E$ only is conformational dynamics. A burst dynamic
in $S$ had a photophysical change or a second molecule, which a FRET population fit should leave
out. In ndX the *BVA Static*, *SVA Static* and *AVA Static* cut templates select `BVA Class == 1`,
`SVA Class == 1` and `AVA Class <detector> == 1` for every detector the run has; *Variance Static*
selects all of them at once. A dye whose anisotropy changes inside a burst (AVA) sticks to the molecule for
part of the transit, which changes its $\kappa^2$ and quantum yield too. The burst's apparent FRET
change is then photophysics, not distance.

## Assumptions and limits

- The bound models shot noise (with SVA's shared $\varphi_0$, and the measured background when
  given). Detector dead time and a gate that cuts a lifetime tail add scatter it does not model.
- Measured on the simulated µs-ALEX demo (static molecules, 275 bursts of a count-rate search): the doubly labelled
  population ($0.2 \le S \le 0.8$) is inside the 95 % BVA bound at the expected rate (5 of 96
  dynamic). The excess of the whole run (27 of 272) sits in the donor-only bursts (6 of 20) and
  in short bursts SVA cannot test. The demo's background (0.73 kHz per gated detector, about
  0.04 photons per 5-photon slice) does not explain it: the background-aware bound leaves the
  count unchanged. On the static dsDNA of the bundled SPC files, 6.0 % of 480 bursts are dynamic.
- AVA with polarisation-resolved simulated data (static molecules, $\rho$ = 1 ns): 4.2 % (G|G) and
  4.8 % (R|G) dynamic at the 95 % bound. An anisotropy of a few photons is noisy, so AVA slices
  default to 10 photons.
- Slices are counted after gating: a slice of $n$ photons has $n$ photons of A ∪ B, not $n$
  photons of the raw stream.
- Time windows drop the partial last window, so a burst shorter than two windows is untested.
  On the demo, searched with the defaults (462 bursts), SVA's default 1 ms windows test 53
  bursts, two alternation periods (0.2 ms) all of them. The dimmer, longer bursts of a
  count-rate search (275) show the other limit: 1 ms windows test 119, 0.2 ms only 58, because
  short windows rarely hold 5 photons. The tool says how many bursts it could not test.

## See also

- [Burst Variance Analysis (BVA)](bva.md): the method, its sensitivity and false positives.
- [Stoichiometry variance analysis (SVA)](sva.md): windows of whole periods and $\varphi_0$.
- [Guide: burst variance](../guides/119_burst_variance.md): the tool, the command line and Python.
- Engine `chisurf/core/fluorescence/burst/variance.py` (on `tttrlib.BurstVariance`); tool
  `chisurf/plugins/burst/burst_variance/`.
- {cite}`torella2011` — burst variance analysis: the statistic and the static line.
