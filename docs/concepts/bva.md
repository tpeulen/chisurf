---
type: Concept
title: Burst Variance Analysis (BVA)
description: Burst Variance Analysis (BVA) is a model-free test for sub-burst FRET dynamics in single-molecule confocal experiments.
tags: [concepts, bursts, fret, dynamics]
anchor: concept-bva
---

(concept-bva)=
# Burst Variance Analysis (BVA)

Burst Variance Analysis (BVA) is a **model-free test for sub-burst FRET
dynamics** in single-molecule confocal experiments. It asks a simple question of
each detected burst: *is the FRET efficiency constant while the molecule crosses
the confocal volume, or does it change?* A genuinely static molecule can only
vary its apparent efficiency because of **shot noise** — the finite, random way a
fixed number of photons partitions into donor and acceptor counts. A molecule
that interconverts between conformations *during* the burst adds **excess**
variance on top of that shot-noise floor. BVA makes that excess visible
{cite}`torella2011`.

For the step-by-step workflow in ChiSurf, see the guide
{doc}`/guides/08_burst_variance_analysis`.

The result depends on four things: which detector a photon belongs to, the
micro-time gates, the first and last photon of every burst, and the slicing
settings. Every burst keeps its row in the table, also when its value is zero
or cannot be computed.

## The idea: split each burst and measure the scatter

A burst is a stream of photons collected while one molecule is in the focus.
Instead of collapsing the whole burst to a single efficiency, BVA **slices** the
burst into short consecutive sub-windows of $n$ photons each. For every slice it
computes the proximity ratio (apparent FRET efficiency)

$$
E_i = \frac{n_A^{(i)}}{n_A^{(i)} + n_D^{(i)}} = \frac{n_A^{(i)}}{n},
$$

where $n_A^{(i)}$ and $n_D^{(i)}$ are the acceptor and donor photon counts in
slice $i$. The BVA statistic for that burst is the **standard deviation of the
per-slice efficiencies**,

$$
s_E = \sqrt{\frac{1}{m}\sum_{i=1}^{m}\bigl(E_i - \bar{E}\bigr)^2},
$$

taken over the $m$ slices of the burst. Each burst therefore contributes a single point
$(\bar{E},\, s_E)$ to a two-dimensional plot {cite}`torella2011`. ChiSurf uses the
population ($1/m$) form above and drops the final, incomplete slice of each burst, so
every slice holds exactly $n$ photons.

## The shot-noise floor: a static molecule's expected scatter

If the molecule is static during the burst, every slice draws its $n_A$ acceptor
photons from the *same* underlying efficiency $E$. The acceptor count is then a
**binomial** random variable, $n_A \sim \mathrm{Binomial}(n, E)$, so the per-slice
efficiency $E_i = n_A/n$ has variance $E(1-E)/n$ {cite}`nir2006`. The expected
standard deviation is the shot-noise limit {cite}`torella2011`

$$
\boxed{\;\sigma_\text{sn}(E) = \sqrt{\dfrac{E\,(1-E)}{n}}\;}
$$

To put a number on it: with the common slice size $n = 5$ photons, a *perfectly
static* molecule at $E = 0.5$ still shows
$\sigma_\text{sn} = \sqrt{0.25/5} = 0.224$ — a scatter of more than $\pm0.2$ in
apparent efficiency, from shot noise alone. At $n = 20$ it falls to $0.112$. This
is the reason BVA compares against a computed floor instead of against zero: at
realistic photon budgets the shot-noise scatter is *large*, and eyeballing
"how much do the sub-efficiencies vary" is meaningless without it.

Plotted against $E$ this is a **semicircle-like curve** — zero at $E=0$ and $E=1$
(where the outcome is nearly deterministic) and largest at $E=\tfrac12$ — that
narrows as the slice size $n$ grows. It is the **static line** (also "BVA line"):
the scatter you *must* observe from shot noise alone, with no dynamics
whatsoever. ChiSurf evaluates the static line in closed form
(`chisurf.core.fluorescence.burst.variance.shot_noise_sd`). It is the scatter of a static molecule with many slices: a burst is classified against its own static bound instead (see [burst variance](burst_variance.md)).

```{figure} figures/bva_static_line.png
:name: fig-bva-static-line
:width: 100%

**The floor a static molecule cannot go below.** Static lines from {src}`chisurf/core/fluorescence/burst/variance.py#shot_noise_sd` for slice sizes $n$ = 5, 10 and 20 photons — the scatter shot noise alone produces, largest at $E = 0.5$ and shrinking as $1/\sqrt{n}$. The grey points are bursts carrying sub-burst exchange: they sit *above* the line for their own slice size, which is the whole of the BVA test.
```

## Reading the 2-D (E, s_E) plot

The BVA plot shows every burst as a point $(\bar{E}, s_E)$, usually as a 2-D
density (KDE or histogram) with the static line $\sigma_\text{sn}(E)$ overlaid:

- **On the line.** A population whose density sits *on* the static semicircle is
  **static** on the burst timescale: its only variance is shot noise. A folded
  protein, a rigid dye-labeled duplex, or a donor-only species all land here.
- **Above the line.** A population that sits **clearly above** the static line
  carries **excess variance** — the molecules interconvert between at least two
  FRET states *within* a single burst (millisecond and faster dynamics). The
  vertical displacement above the line grows with the amplitude of the FRET
  change and with the exchange rate relative to the burst duration.
- **Bridge between states.** Dynamic exchange between a low-$E$ and a high-$E$
  state produces a characteristic arch of elevated $s_E$ at intermediate $\bar{E}$,
  connecting the two static sub-populations — a signature of two-state kinetics
  even when the time-averaged FRET histogram shows only a single smeared peak.

BVA is deliberately **model-free**: it flags the *presence* of sub-burst dynamics
without assuming a kinetic scheme. It pairs naturally with methods that quantify
those dynamics — FRET-line analysis {cite}`barth2022`, dynamic PDA
{cite}`kalinin2010`, or {doc}`FRET-2CDE </guides/01_fret_2cde>`
{cite}`tomov2012`, which tests the same hypothesis from a photon kernel-density
viewpoint.

## Choosing the slice size n

The slice size $n$ trades statistical stability against time resolution. Small
$n$ (few photons) gives many slices per burst and sensitivity to fast exchange,
but a noisier $s_E$ per burst and a taller static line. Large $n$ smooths $s_E$
and lowers the static line, but fewer slices per burst and blindness to the
fastest dynamics. Typical values are $n \approx 5\text{–}10$ photons per slice;
the same $n$ must be used for the data points and for the static line so the two
are directly comparable. ChiSurf can alternatively slice by a fixed **time
window** instead of a fixed photon count, useful when the count rate varies
strongly across the burst.

## What else lifts bursts above the line

"Above the static line" means *excess variance*, which is not the same as
*conformational dynamics*. Everything below adds variance to the sub-burst
efficiencies and will be read as dynamics if it is not excluded first:

- **Acceptor blinking or bleaching.** A dye that goes dark partway through the
  burst produces exactly the two-level signal BVA is designed to detect. This is
  the single most common false positive {cite}`torella2011`. Bleaching is
  irreversible, so it biases the *late* slices; a photon-by-photon check
  ({doc}`H2MM </guides/19_h2mm_hidden_markov>`, {cite}`pirchi2016`) or an ALEX
  stoichiometry filter {cite}`kapanidis2004` separates it from genuine exchange.
- **Donor–acceptor distance changes that are not the process of interest** —
  linker dynamics, dye sticking to the biomolecule and releasing, or rotational
  states with different quantum yields.
- **Background** shifts the mean toward the background ratio. Its share is larger
  at the dim edges of a burst, which adds a little variance: 0.4–2.5 % of the
  standard deviation at 2–5 kHz background, 40–100 kHz peak rate and $E = 0.25$.
  It is more in dimmer bursts and where the ratio of the molecule is far from
  that of the background (up to 9 % at $E = 0.05$).
- **Spectral crosstalk and direct excitation** shift and compress the axis. The
  slices stay binomial with the new probability, so a static population moves
  *along* the static line, not off it.
- **Too few slices.** $s_E$ estimated from $m$ slices is itself a random
  variable with relative uncertainty of order $1/\sqrt{2m}$; short bursts
  (few slices) therefore scatter widely in *both* directions. Apply a minimum
  photon count per burst, and read the population density rather than individual
  points.
- **Mixtures masquerading as dynamics.** Two static species of different $E$
  that are *not* interconverting produce two separate spots on the line, not an
  arch. An arch that connects them requires exchange within the burst — but a
  slow drift in instrument alignment across a long measurement can imitate it.

The practical consequence is that BVA is a **screen**, not a proof: it says
"something here varies more than shot noise", and the photophysical explanations
have to be excluded before the conformational one is accepted.

## Sensitivity: which timescales BVA can see

BVA is sensitive to exchange that happens **within a burst** — roughly between
the slice duration and the burst duration. A typical burst lasts ~1 ms and a
5-photon slice at 50 kHz spans ~100 µs, so the accessible window is roughly
$10^{-4}$–$10^{-3}$ s. Exchange much *faster* than a slice averages inside every
slice, so all slices look alike and the population returns to the static line;
exchange much *slower* than a burst means each molecule is caught in one state,
giving two static spots. Both limits look "static" in BVA, which is why a
negative BVA result never rules out dynamics — it rules out dynamics *in that
window* {cite}`torella2011`. Filtered FCS {cite}`felekyan2012` and ns-FCS
{cite}`nettels2007` cover the faster decades; recurrence analysis
{cite}`hoffmann2011` and binned-trace HMMs cover the slower ones.

## Per-burst classification

The static line is the root-mean-square scatter of a static molecule with many slices. A
fifth to a third (bursts of 4 slices, depending on $E$) to two fifths (40 slices) of all
static bursts lie above it, and the fewer slices a burst has the further. ChiSurf therefore
classifies each burst
against its own **static bound**: the 95 % quantile of the SD of binomial simulations
with the burst's slice photon numbers and proximity ratio. `BVA Class` is 1 (static), 0
(dynamic) or −1 (untested), stored beside `SD(Proximity Ratio)`; see
[burst variance](burst_variance.md) for the engine BVA shares with [SVA](sva.md).

(concept-bva-summary)=
## Model summary

This is what **Burst Variance** computes for the analysis *FRET variance
(BVA)* ({src}`chisurf/core/fluorescence/burst/variance.py`; the slices are cut
by `tttrlib.BurstVariance`).

**Assumptions.** Under the hypothesis that is tested, the molecule has one
proximity ratio $E$ during the burst, and every photon of the two streams is
an acceptor photon with probability $E$, independently of the others.

**Equations as computed.**

1. The photons of `R|G` (acceptor) and `G|G` (donor) of a burst are cut, in the
   order of their arrival, into $m$ slices of $n$ photons. The photons left
   over at the end are not used.
2. $E_i = n_A^{(i)}/n$, $\bar{E} = \frac{1}{m}\sum_i E_i$ and
   $s_E = \sqrt{\frac{1}{m}\sum_i (E_i - \bar{E})^2}$.
3. Static line of the plot: $\sigma_\text{sn}(E) = \sqrt{E(1-E)/n}$.
4. Static bound of a burst: the burst is simulated 300 times with its own $m$,
   $n$ and its pooled ratio (binomial); the bound is the 95 % quantile of the
   simulated $s_E$.
5. Class: 1 (static) when $s_E$ is not above the bound, 0 (dynamic) when it
   is, −1 (untested) when the burst has fewer than two slices.

**Names in the program.**

| Name | Symbol | Unit | Meaning |
|---|---|---|---|
| **Slice by photons** | | | on: slices of a fixed number of photons; off: time windows |
| **Photons per slice** | $n$ | photons | 5 at first |
| **Window length** | | ms | length of a time window; 1 ms at first |
| **Min photons per slice** | | photons | slices with fewer photons do not count; 1 at first |
| **Static bound** | | 1 | the quantile of step 4; 0.95 at first |
| `Proximity Ratio Mean` | $\bar{E}$ | 1 | column of the burst table |
| `SD(Proximity Ratio)` | $s_E$ | 1 | column of the burst table |
| `BVA Class` | | | 1, 0 or −1 |

**Objective and uncertainty.** Nothing is fitted. The test is a comparison of
$s_E$ with the bound. By construction 5 % of all static bursts are called
dynamic. $s_E$ of a burst with $m$ slices has a relative scatter of about
$1/\sqrt{2m}$.

**Where it fails.** Exchange faster than a slice or slower than a burst is
called static. Blinking, bleaching and two molecules in one burst are called
dynamic. The bound uses no background unless **Background-aware bounds** is on.
With a detector setup that has no donor detector or no FRET acceptor detector
(`R|G`), **Run** is grey and its tooltip gives the reason; a setup with only `G|G`
and `R|R` is not enough.

**Checked.** For 2000 simulated bursts of 22 to 300 photons, mean, $s_E$ and
number of slices of the program equal steps 1 and 2 (largest difference
$3 \times 10^{-16}$); on the simulated ALEX measurement the two engines
(tttrlib, numpy) agree for all 436 tested bursts, and the stored
`SD(Proximity Ratio)` is their value. `shot_noise_sd` gives 0.2236 ($n$ = 5)
and 0.1118 ($n$ = 20) at $E$ = 0.5. Of static bursts ($E$ = 0.4) with 4, 10
and 40 slices, 4.7 %, 5.0 % and 5.6 % are called dynamic; 28 %, 36 % and 44 %
lie above the static line. With exchange between $E$ = 0.2 and 0.8 and 200
photons per burst, 98 % are called dynamic when a state lasts 25 photons, 80 %
at 100 photons, 6 % at 2 photons and 6 % at 5000 photons. On the simulated
measurement, whose species are static, 46 of 436 tested bursts (10.6 %) are
called dynamic: the 5 % of the test and the bursts with two molecules.

## See also

- µs-ALEX: time windows run on the [folded clock](alternation_fold.md) by default.

- Guide: {doc}`/guides/08_burst_variance_analysis` — the ChiSurf workflow, API,
  and figures. Complementary dynamics test:
  {doc}`FRET-2CDE </guides/01_fret_2cde>`.
- ChiSurf source: BVA is the `bva` entry of
  `chisurf/core/fluorescence/burst/variance_analyses.yaml`, computed by the generic engine
  {src}`chisurf/core/fluorescence/burst/variance.py` on `tttrlib.BurstVariance`; the tools are
  `burst_variance` and `burst_bva` (`chisurf/plugins/burst/`).
- Primary literature: {cite}`torella2011` is burst variance analysis itself —
  the statistic, the static line, and the false positives it warns about.
