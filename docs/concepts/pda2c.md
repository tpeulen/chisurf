---
type: Concept
title: Two-colour PDA (PDA2c)
description: Photon Distribution Analysis (PDA) explains the shape of a single-molecule FRET histogram from first principles.
tags: [concepts, pda, photons, fret]
anchor: concept-pda2c
---

(concept-pda2c)=
# Two-colour PDA (PDA2c)

Photon Distribution Analysis (PDA) explains the **shape of a single-molecule
FRET histogram** from first principles {cite}`antonik2006`. When freely diffusing molecules are
observed one burst at a time, the FRET-efficiency (or proximity-ratio) histogram
is never a set of sharp lines: even a perfectly rigid molecule at a single
donor–acceptor distance produces a *broad* peak. PDA forward-models that width
photon-by-photon, so a fitted histogram tells you whether a broad peak is just
counting noise around one distance, a genuine mixture of states, or the
signature of conformational dynamics.

For the step-by-step workflow in ChiSurf, see the guide {doc}`/guides/11_pda2c`.

## Why an E-histogram is broad: shot noise

Each burst carries only a finite number of fluorescence photons
$F = F_G + F_R$, split between the green detector of the donor ($F_G$) and the
red detector of the acceptor ($F_R$). Leave the background and the corrections
out for the moment. The proximity ratio of one burst,

$$
E_\mathrm{PR} = \frac{F_R}{F_G + F_R},
$$

is a *ratio of two small integers*. Even if the true probability of a red
photon is a fixed $p_R = E$, the actual split fluctuates from burst to burst
because photon emission is a Bernoulli process. A burst of $F$ photons therefore
draws $F_R$ from a **binomial distribution**,

$$
P(F_R \mid F, E) = \binom{F}{F_R}\, E^{F_R}\,(1-E)^{\,F-F_R}.
$$

This is *shot noise*: for $F = 20$ photons the binomial standard deviation of
$E_\mathrm{PR}$ is already $\sqrt{E(1-E)/F}\approx 0.11$ at $E=0.5$. Small bursts
are broad, large bursts are narrow — the observed width is a property of the
photon statistics, not of the molecule. PDA turns this liability into
information: since the broadening is *known exactly*, any excess width beyond
shot noise is real heterogeneity or dynamics {cite}`antonik2006`.

## Forward-modelling the full count distribution

The measured object PDA fits is not a smooth $E$ curve but the joint
distribution of the green and red photon counts of an observation,
$P(S_G, S_R)$, accumulated over all bursts. $S_G$ and $S_R$ are the counted
photons, fluorescence and background together. Building the distribution
requires two ingredients.

**The burst-size distribution $P(F)$.** Real bursts do not all contain the same
number of photons; the experiment supplies an empirical distribution $P(F)$ of
photons per time window (or per burst). The predicted distribution of the
fluorescence photons is the average of the per-burst binomials weighted by how
often each burst size occurs:

$$
P(F_G, F_R) = \sum_{F} P(F)\; P(F_R \mid F, E)\,\big[\,F = F_G + F_R\,\big].
$$

Fixing the burst-size distribution to the measured one is essential — it is what
makes the shot-noise width quantitative rather than a free parameter.

**Background, crosstalk, direct excitation and $\gamma$.** The clean binomial
above assumes every photon is a signal photon and every acceptor photon comes
from FRET. Real detectors see more:

- **Background** adds uncorrelated counts in each channel. Their means per
  observation, $\bar b_G$ and $\bar b_R$, are the background count rates
  $B_{DD}$, $B_{DA}$ times the duration of the observation. Per burst the
  counts are (near-)Poisson, so the binomial of the fluorescence is
  **convolved** with a background distribution channel by channel,

  $$
  P(S_G, S_R) = \sum_{F_G + b_G = S_G}\ \sum_{F_R + b_R = S_R}
      P(F_G, F_R)\; \mathrm{Pois}(b_G \mid \bar b_G)\;
      \mathrm{Pois}(b_R \mid \bar b_R).
  $$

- **Crosstalk / spectral leakage** ($\alpha$): a fraction of donor photons is
  detected in the red channel.
- **Direct acceptor excitation** ($\delta$): the laser excites the acceptor
  directly, adding red photons that are not reporting on distance.
- **Detection-correction $\gamma$**: unequal detection efficiency and quantum
  yield of the two dyes, $\gamma = (g_R\,Q_A)/(g_G\,Q_D)$.

In ChiSurf these enter through a single per-photon *green probability*
$p_G(E)$ that folds excitation ($\mathrm{Ex}_{DG}$, $\mathrm{Ex}_{AG}$),
detection efficiencies ($g_G$, $g_R$), the emission/detection crosstalk matrix
($c_{GD}, c_{GA}, c_{RD}, c_{RA}$) and quantum yields ($Q_D$, $Q_A$) into the
probability that a detected photon lands in the green channel. The distance
enters only through $E$; the corrections turn the ideal binomial with parameter
$E$ into a realistic one with parameter $p_G(E)$.

## From a distance to a histogram

A donor–acceptor distance $R$ maps to efficiency through the Förster relation

$$
E(R) = \frac{1}{1 + (R/R_0)^6},
$$

with Förster radius $R_0$. PDA models therefore come in a hierarchy of
increasing realism:

- **Single / few discrete distances.** Each species is one $(E, \text{amplitude})$
  pair; the histogram is a mixture of shot-noise-broadened peaks. This is the
  minimal test of "one state vs. two".
- **Gaussian-distributed distances.** Flexible linkers and conformational softness make
  $R$ itself a distribution. A Gaussian $p(R)$ with mean $\bar R$ and width $\sigma$
  broadens the peak *beyond* shot noise; PDA separates the two contributions because it
  already accounts for the shot-noise part exactly (for the weights on ChiSurf's default
  logarithmic distance axis see {ref}`concept-distance-distributions`):

  $$
  P(S_G, S_R) = \int p(R)\; P\big(S_G, S_R \mid E(R)\big)\, \mathrm{d}R .
  $$

- **Polymer distance distributions.** For unfolded / intrinsically disordered
  chains the Gaussian is replaced by a self-avoiding-walk (SAW-$\nu$) $p(R)$
  parameterized by a root-mean-square distance and the Flory exponent $\nu$
  (see {doc}`/guides/03_polymer_distance_distributions`).

## Dynamic PDA: dynamics inside the integration time

If a molecule interconverts between states *during* the burst, no single $E$ describes
it. What matters is how the total transfer accumulated over the observation window
compares with the exchange time. PDA handles this by modelling the **fraction of the
window** $f$ that the molecule spends in state 1 of a two-state (telegraph) process
{cite}`kalinin2010`. For a stationary two-state Markov system $f$ has a known law $w(f)$
with two boundary masses (the molecule stayed in one state the whole window) and an
interior density expressed through modified Bessel functions, governed by a single
dimensionless exchange parameter $K = (k_1 + k_2)\,T$ — the window length in units of
the relaxation time $1/(k_1+k_2)$. The mean number of transitions per window is
$2x_1x_2K$, or $K/2$ for equal populations. For states that are equally bright (the same
total detected count rate, which the ChiSurf models assume), the time-averaged
per-photon green probability is then

$$
p_G(f) = f\,p_{G,1} + (1 - f)\,p_{G,2},
$$

and the count distribution is averaged over $w(f)$. The two limits are the
diagnostic:

- **Slow exchange** ($K\to 0$): only the boundary masses survive — two static
  populations at $E_1$ and $E_2$. This is the static two-state result.
- **Fast exchange** ($K\to\infty$): $w(f)$ collapses onto $f = x_1$ — a single
  averaged population at $E = x_1 E_1 + x_2 E_2$, sitting *between* the states.

The intermediate case — a characteristic "bridge" of counts filling the valley
between the two static peaks — is the fingerprint of dynamics on the burst
timescale, and its shape yields the interconversion rates. ChiSurf provides an
exact two-state model, a general N-state model with a free rate matrix, and a
polarization-resolved variant for anisotropy PDA.

**One histogram measures $K$, not $k$.** Exchange enters only through
$K = (k_1+k_2)T$, so a single dataset cannot separate a fast rate watched briefly
from a slow one watched for longer — the two give an identical histogram. Given
the observation time the rate follows, but the more important consequence is that
one time window cannot *test* the kinetic model: some $K$ fits it either way.

Cutting the same measurement into several fixed-width time bins and fitting them
with one shared rate turns that into a constraint the data can fail. Windows that
imply different rates each fit alone and are rejected jointly. This requires the
bins to have a known, constant duration, which is why the reader offers
fixed-width segmentation alongside the burst search — under a burst search the
durations vary with the local photon flux and $T$ is only a lower bound.

**Any number of states, any scheme.** The dynamic N-state model carries a free
$n \times n$ transition-rate matrix in which every off-diagonal $k_{ij}$ is an
ordinary fitting parameter. Nothing about the connectivity is built in: a linear
chain is the fully-connected scheme with $k_{13}$ and $k_{31}$ held at zero, and
two rates that share a value can be linked. Because the model reads
the observation time from its dataset, the rates are absolute (Hz).

**Two states have a closed form; more do not.** The two-state occupation-time
distribution above is exact, boundary atoms included. Beyond two states the N-state
model offers a choice. The default keeps the first two moments of the time average —
exact for any rate matrix — and matches a single beta distribution to them. This is
simpler than the sum of Gaussians of {cite}`gopich2010`, which keeps a separate peak for
every state that did not switch during the window. It is deterministic, which matters
because a stochastic objective makes the optimiser chase sampling scatter. Where that is
not enough, because slow exchange makes the distribution multi-modal and no
two-parameter shape has three peaks, the occupation times can be **sampled** instead.

The choice between them is not a matter of taste, and the boundary is
measurable — it is set by the number of states, not by the exchange rate. What
makes the moment match work is that the shape is matched on the interval the
time average can actually *reach*. A time average of a piecewise-constant
observable is a convex combination of the state values, so it lives on
$[\min_i p_{G,i}, \max_i p_{G,i}]$ and not on $[0, 1]$; matched there, the
$\text{concentration} \to 0$ limit of the bounded shape is exactly two atoms at
the extreme state values, which is the static mixture. Checked at $N = 2$, where
the exact law is available, the total-variation error of the moment match stays
within 0.02 across the whole range — 0.010 in slow exchange, where a molecule
that never switched puts 82% of the distribution on the point masses at $f = 0$
and $f = 1$, and 0.000 in fast exchange — as does the sampled route. (Matched on
$[0, 1]$ instead, the same two moments give 0.24 in slow exchange, with 30% of
the weight on green probabilities no mixture of the two states can produce.) So:
sample when three or more states are slow enough to be resolved, because then the
time average is genuinely multi-modal and no two-parameter shape has three peaks.

That sampling runs in the photon simulator's kinetics rather than in ChiSurf.
The simulator records a *state trajectory* — every transition with the time it
occurred — so the fraction of each observation window spent in each state comes
out exactly; a periodic snapshot could not, since it cannot see a state entered
and left between two samples. Each window is one immobile, non-emitting molecule
started from the equilibrium populations, so windows are independent draws, and
the seed is fixed so repeated evaluations of the same parameters agree.

## How much heterogeneity can PDA actually detect?

The shot-noise floor is set entirely by burst size. At $E = 0.5$, where it is
widest, $\sigma_\text{shot} = \sqrt{E(1-E)/N}$ gives

| $N$ (photons/burst) | 20 | 50 | 100 | 200 | 500 |
|---|---|---|---|---|---|
| $\sigma_\text{shot}$ | 0.112 | 0.071 | 0.050 | 0.035 | 0.022 |

Real width adds in quadrature, $\sigma_\text{obs}^2 = \sigma_\text{shot}^2 +
\sigma_\text{het}^2$, so heterogeneity is detectable only once it is comparable
to the floor. With $N = 50$ bursts, a genuine $\sigma_\text{het} = 0.05$ widens
the peak from 0.071 to 0.087 — a 23 % change that is easy to miss if the
background or $\gamma$ is even slightly off. The same heterogeneity at $N = 200$
widens 0.035 to 0.061, a 73 % change that is unmistakable. **Photon budget, not
fit quality, sets what PDA can resolve.** Resolving several states at once, and
deciding how many the data actually support, is the subject of
{cite}`kalinin2008`.

:::{tip}
This yields a model-free diagnostic that costs nothing. Split the bursts into
size classes and re-measure the width: pure shot noise shrinks as $1/\sqrt{N}$,
while genuine distance heterogeneity does not shrink at all.

| $\sigma_\text{het}$ | $\sigma_\text{obs}$ at $N=50$ | at $N=200$ | ratio |
|---|---|---|---|
| 0 (pure shot noise) | 0.071 | 0.035 | **2.00** |
| 0.05 | 0.087 | 0.061 | 1.41 |
| 0.10 | 0.122 | 0.106 | 1.15 |

A four-fold increase in burst size must narrow a shot-noise-limited peak by
exactly $\sqrt{4} = 2$. Anything less is real width, and you have established
that before fitting a single model.
:::

**Reading the dynamic parameter.** $K = (k_1+k_2)T$ is the observation window in units
of the relaxation time, so it is fixed by the experiment as much as by the molecule.
With a $T = 1$ ms window, $K = 1$ corresponds to $k_1 + k_2 = 10^3\ \mathrm{s^{-1}}$.
Sensitivity is limited to roughly $0.1 \lesssim K \lesssim 10$: below that the boundary
masses dominate and the result is indistinguishable from two static states; above it
$w(f)$ has already collapsed onto the average and only the mixing fraction is
recoverable, not the rates. Because $K$ scales with $T$, changing the burst-size (i.e.
time) window shifts the accessible rate range — analysing two windows is the way to
confirm that a fitted $K$ is real.

## Pitfalls

**The burst-size distribution is data, not a parameter.** $P(F)$ must be taken
from the measurement. Letting it float, or borrowing it from another dataset,
silently converts the shot-noise prediction into a free width and destroys the
entire basis of the method.

**Correction factors propagate straight into the fitted distance.** $\alpha$,
$\delta$ and especially $\gamma$ enter through $p_G(E)$, so an error there
shifts the peak position and is absorbed by the fit as a distance change.
Determine them independently ({ref}`concept-smfret-bursts`) rather than fitting
them alongside the model.

**Background rates must be measured, not assumed.** The background convolution uses
$\bar b_G$, $\bar b_R$ as fixed Poisson means; underestimating them makes the predicted peak
narrower than the measured one, and the fit makes up the difference with extra width or
an extra state. Overestimating them hides real heterogeneity.

**A wide peak has more than one explanation.** A static Gaussian $p(R)$, a
two-state mixture, and slow exchange can all reproduce a broadened peak. Prefer
the burst-size diagnostic above and, for dynamics, the characteristic valley
*bridge* — a width alone does not identify its cause.

## Reading a PDA fit

- A histogram that is well described by a **single distance** with no extra
  width means the population is static and homogeneous within counting noise.
- A peak **wider than shot noise** implies a distance distribution (linker
  dynamics, disorder) — fit a Gaussian or SAW-$\nu$ $p(R)$.
- **Counts between two peaks** that a static two-state mixture cannot reproduce
  imply exchange during the burst — fit a dynamic model and read off $K$.
- The photon-number window ($N_\min$, $N_\max$) selects which
  bursts enter the analysis; raising $N_\min$ sharpens all peaks at the
  cost of statistics.

## Where the S1S2 histogram comes from

An S1S2 histogram is a choice of *observations* before it is data: which bursts (a population
gated on S, cleaned of photophysics), how each is cut (variable-duration bursts or fixed time
bins of length $T$), which photons count (each colour's routing channels inside its micro-time
window — under PIE or µs-ALEX the donor-excitation gate) and which photon numbers are kept
($N_\min \le S_G + S_R \le N_\max$). Every one of these enters the forward model: $P(F)$ is measured on
the kept observations, and a dynamic model needs a constant $T$. ChiSurf therefore makes the
histograms in one place, the **PDA histograms** tool, from photon streams or from the exported
**Burst IDs** of a gated population, one dataset per time window
({doc}`/guides/120_pda_histograms`).

(concept-pda2c-summary)=
## Model summary

This is what the fit models **PDA2c-discrete**, **PDA2c-Gaussian-distance**,
**PDA2c-SAW-ν-distance**, **PDA2c-dynamic-2-state** and
**PDA2c-dynamic-N-state** compute (`chisurf/core/models/pda2c/`; the count
matrix is that of `tttrlib.Pda`).

**Assumptions.** An observation (a burst or a time window) holds one molecule.
Every signal photon is green with the probability $p_G$ of the molecule,
independently of the others. The background of each channel is Poisson with a
constant mean per observation. In the dynamic models the states are equally
bright and the exchange is a Markov process.

**Fitted equation.** For species $i$ with amplitudes $a_i$,

$$
P(S_G, S_R) = \sum_{F} P(F) \sum_i a_i \sum_{F_G = 0}^{F}
\mathrm{Bin}(F_G \mid F, p_{G,i})\;
\mathrm{Pois}(S_G - F_G \mid \bar b_G)\;
\mathrm{Pois}(S_R - F + F_G \mid \bar b_R),
$$

$$
p_G = \frac{G}{G + R},
$$

$$
\begin{aligned}
G &= g_G\,[\,c_{GD}\,Q_D\,\mathrm{Ex}_{DG}(1-E) + c_{GA}\,Q_A(\mathrm{Ex}_{DG}E + \mathrm{Ex}_{AG})\,],\\
R &= g_R\,[\,c_{RD}\,Q_D\,\mathrm{Ex}_{DG}(1-E) + c_{RA}\,Q_A(\mathrm{Ex}_{DG}E + \mathrm{Ex}_{AG})\,],
\end{aligned}
$$

with $E = 1/(1 + (R_{DA}/R_0)^6)$. The fit compares a histogram of one ratio
of $S_G$ and $S_R$, taken over the observations with
$N_\min \le S_G + S_R \le N_\max$. A dynamic model averages $P(S_G, S_R)$ over
the fraction $f$ of the window spent in state 1, with
$p_G(f) = f\,p_{G,1} + (1-f)\,p_{G,2}$.

**Parameters as the program shows them** (PDA2c-Gaussian-distance).

| Name | Symbol | Unit | Meaning |
|---|---|---|---|
| `R(P,1)`, `s(P,1)`, `x(P,1)` | $\bar R$, $\sigma$, $a$ | Å, Å, 1 | mean, width and amplitude of a distance component |
| `xDOnly` | | 1 | share of molecules without acceptor |
| `R0` | $R_0$ | Å | Förster radius |
| `BG`, `BR` | $\bar b_G$, $\bar b_R$ | photons | mean background per observation, green and red (count rate times duration); 0 at first |
| `QYD`, `QYA` | $Q_D$, $Q_A$ | 1 | quantum yields; 0.8 and 0.3 at first |
| `gG`, `gR` | $g_G$, $g_R$ | 1 | detection efficiencies; 1 at first |
| `ExDG`, `ExAG` | $\mathrm{Ex}_{DG}$, $\mathrm{Ex}_{AG}$ | 1 | excitation of donor and acceptor by the green laser; 1 and 0 at first |
| `cGD`, `cGA`, `cRD`, `cRA` | $c_{GD}$ … | 1 | share of donor (D) and acceptor (A) emission in the green (G) and red (R) channel; 1, 0, 0.02, 1 at first |
| `alpha`, `alpha_A`, `gamma`, `delta` | | 1 | computed, not fitted: $g_Rc_{RD}/(g_Gc_{GD} + g_Rc_{RD})$, $g_Gc_{GA}/(g_Rc_{RA} + g_Gc_{GA})$, $g_Rc_{RA}Q_A/(g_Gc_{GD}Q_D)$, $\mathrm{Ex}_{AG}/\mathrm{Ex}_{DG}$ |
| **Axis** | | | the fitted ratio: *Proximity ratio S1/(S0+S1)* (at first), *FRET efficiency E (γ-corrected)*, *Intensity ratio S0/S1 (log)* or *Distance R [Å]* |
| **Bins**, **N<sub>min</sub> photons**, **N<sub>max</sub> photons (0: all)** | | | 81 bins; 10 photons; all |
| **Statistic** | | | *Poisson deviance (MLE)* (at first), *Neyman χ² (data-weighted)* or *Pearson χ² (model-weighted)* |

**The four axes.** $S_G$ and $S_R$ are the green and the red photons of an
observation ($S_0$ and $S_1$ in the names of the axes).

| **Axis** | Value |
|---|---|
| *Proximity ratio S1/(S0+S1)* | $E_\mathrm{PR} = S_R/(S_G + S_R)$ |
| *Intensity ratio S0/S1 (log)* | $S_G/S_R$; $S_G$ where $S_R = 0$ |
| *FRET efficiency E (γ-corrected)* | $E_\mathrm{PR}/[E_\mathrm{PR} + \gamma\,(1 - E_\mathrm{PR})]$ with `gamma` |
| *Distance R [Å]* | $R_0\,(1/E - 1)^{1/6}$ of that $E$ |

The last two axes correct for `gamma` only. Background, leakage and direct
excitation stay in the counts, so a species stands at its efficiency and its
distance only where these are zero. Data and model are drawn on the same axis,
so the fit does not depend on the choice beyond the binning.

`alpha` is a share of the donor photons, $R/(G+R)$. The leakage $\alpha$ of
{ref}`accurate FRET <concept-accurate-fret-summary>` is the ratio $R/G$, which
is `alpha`/(1 − `alpha`). With $c_{GA} = 0$ the two descriptions agree:
$R/G = \alpha/(1-\alpha) + \gamma\,(E + \delta)/(1 - E)$.

**Objective.** The model histogram is scaled to the number of observations.
The fit minimises the Poisson deviance
$2\sum_k [\,m_k - d_k + d_k\ln(d_k/m_k)\,]$ over the bins $k$ with data $d_k$
and model $m_k$.

**Uncertainty.** As for every fit: from the curvature of the objective at the
minimum, from a scan of one parameter or from sampling
({ref}`concept-parameter-uncertainty`). **🎲 Consistency check** draws
histograms from the fitted model and says how often they fit worse than the
data.

**Where it fails.** $P(F)$ is the measured distribution of $S_G + S_R$; the
background is added to it and not first taken out of it, so with a mean
background of $b$ photons per observation the model observations hold $b$
photons more than the measured ones. One histogram fixes $K = (k_1 + k_2)T$
and not the rates. Windows of a burst search have no common $T$.

**Checked.** The count matrix of the program equals the first equation,
computed with numpy for two species with background, within $3 \times
10^{-18}$. $p_G$ of the program equals $G/(G+R)$, and the identity for $R/G$
holds within $3 \times 10^{-15}$. The two-state law of the program agrees with
the closed form with Bessel functions (sum of absolute differences over 20
bins: 0.0004 to 0.0065 for $K$ = 0.2 to 40) and with 400 000 simulated
windows; its boundary masses are $x_1e^{-k_1T}$ and $x_2e^{-k_2T}$, the mean
of $f$ is $x_1$ and a window holds $2x_1x_2K$ transitions. The sum of the
squared residuals is the deviance. A simulated photon file with one species
($E$ = 0.2, 313 441 photons, 80.1 % of them green) was read in time bins of
1 ms and as bursts. The deviance with the model at the true distance of 65.5 Å
is 112 and 111; at 41.3 Å, the distance of $E$ = 0.8, it is 154 057 and
173 092.

## See also

- µs-ALEX: burst-wise windows run on the [folded clock](alternation_fold.md) by default, from the
  first complete alternation period, so every window holds the same donor-excitation time.

- Guides: {doc}`/guides/11_pda2c` (fitting), {doc}`/guides/120_pda_histograms` (building the histograms).
- Models: `chisurf/core/models/pda2c/` — discrete (`simple.py`),
  Gaussian-distance (`pdagauss.py`), dynamic two-state and N-state (`dynamic.py`,
  `dynamic_mc.py`), anisotropy (`anisotropy.py`), SAW-$\nu$ polymer
  (`saw_nu.py`); nuisance/background and correction factors in `nusiance.py`;
  the histogram engine is `tttrlib.Pda` (S1S2 matrix).
- Literature: {cite}`antonik2006` introduces PDA and separates structural
  heterogeneity from shot noise; {cite}`kalinin2007` extends the same treatment
  to anisotropy; {cite}`kalinin2008` characterises several molecular states at
  once; {cite}`kalinin2010` adds dynamics during the burst, which is the
  dynamic-PDA model above.
