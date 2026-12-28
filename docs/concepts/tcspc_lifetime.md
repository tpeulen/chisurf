---
type: Concept
title: 'TCSPC: fluorescence-lifetime fitting'
description: Time-correlated single-photon counting (TCSPC) measures the fluorescence lifetime — the mean time a fluorophore spends in the excited state before emitting a photon.
tags: [concepts, tcspc, lifetime, fitting, photons]
anchor: concept-tcspc-lifetime
---

(concept-tcspc-lifetime)=
# TCSPC: fluorescence-lifetime fitting

Time-correlated single-photon counting (TCSPC) measures the **fluorescence
lifetime** — the mean time a fluorophore spends in the excited state before
emitting a photon. Because the lifetime is set by the sum of all excited-state
decay rates, it reports on the fluorophore's environment (quenching, solvent,
FRET, conformation) *independently of concentration or excitation intensity*.
This page explains what the measured decay histogram is, why the model has to be
**reconvolved** with the instrument response before it can be fit, which
instrument/sample nuisances sit around the decay, and how the fitted amplitudes
and lifetimes turn into physical numbers.

For the step-by-step workflows in ChiSurf, see the guides
{doc}`/guides/10_lifetime_anisotropy_fitting`,
{doc}`/guides/21_lifetime_from_bursts` and {doc}`/guides/32_nsalex_lifetime`;
building the decay from a photon file is
{doc}`/guides/73_tttr_decay_and_correlation`; the decay tools, Lazy
Lifetime Analysis and the Synthetic Decay Generator are
{doc}`/guides/76_decay_analysis_tools`.

## The measurement

A pulsed laser excites the sample every period $T$ (typically 12.5–50 ns). For
each pulse the electronics record the arrival time of **at most one** detected
photon relative to the pulse — the *micro-time*. Over millions of pulses this
builds a histogram $y(t)$ whose shape, in the ideal limit, is the intensity
decay $I(t)$. The one-photon-per-cycle limit is also the source of the *pile-up*
artifact (below), so the detected rate is kept to a few percent of the pulse
rate.

Each channel is Poisson-distributed: its variance equals its mean. Hence the
correct least-squares weight is $\sigma_i=\sqrt{y_i}$, and at low counts the
statistically correct objective is the Poisson likelihood, not Gaussian
$\chi^2$.

(concept-tcspc-histogramming)=
## From a photon stream to a decay histogram

Time-tagging electronics store no histogram. Each photon carries a micro-time
$\mu$ (an integer TAC/ADC channel, width $\Delta t$), a macro-time and a routing
channel ({ref}`fundamentals-photon-counting`), and the decay is built afterwards
from the photons a selection keeps:

$$
y_k = \#\{\,j \in S : \lfloor \mu_j / b \rfloor = k \,\}, \qquad
\Delta t_b = b\,\Delta t ,
$$

with $S$ the selected photons and $b$ an integer **binning factor** (**Binning**
in **Histogram-Microtime**). The histogram then has $n_\text{TAC}/b$
channels, rounded up.

- **Binning keeps the statistics Poisson.** A coarse channel is a sum of Poisson
  channels, so $\sigma_k=\sqrt{y_k}$ still holds and no weighting changes.
  It costs time resolution only once $\Delta t_b$ approaches the IRF width;
  electronics with a few-ps channel width against a 100–300 ps IRF can be binned
  8–32-fold for free, and the fit gets fewer, better-filled channels.
- **The selection is part of the measurement.** Routing channels separate
  detectors, and therefore polarizations and colours. Parallel and perpendicular
  decays for anisotropy, and the prompt and delayed windows of PIE, are separate
  histograms of one file. A micro-time cut (`TAC < 3000`) drops the end of the
  converter range, where the TAC is least linear and, in reverse start-stop
  mode, where the next laser pulse arrives {cite}`wahl2015`.
- **Macro-time filters select photons by context.** Keeping only photons whose
  next photon follows within $\Delta T_\text{min}$ enriches photons from inside
  single-molecule bursts; the inverse keeps the sparse photons between bursts,
  which is a background or scatter decay taken from the same measurement.

A non-burst (background or IRF) selection is the complement of the bursts.
The burst search returns inclusive `[start, stop]` photon indices, so both end
photons belong to the burst, and a half-open array slice must end at
`stop + 1`; overlapping bursts are removed as one union. Routing and micro-time
gates then apply to the photons that remain.

### What distorts the histogram

The histogram is not the decay if the electronics could not record every photon
with equal probability at every micro-time. Three effects are routine; ChiSurf's
fit applies the first two to the *model* (*The nuisance terms*, below, and
{ref}`fundamentals-photon-counting`):

- **Differential non-linearity.** Converter channels differ in width, so a flat
  input gives a rippled histogram. It is measured with light uncorrelated with the
  laser and corrected by a per-channel table {cite}`becker2005,wahl2015`. Binning
  by $b$ averages the ripple down roughly as $1/\sqrt{b}$ when channel errors are
  independent, but a periodic pattern survives binning by its own period.
- **Pile-up.** In start-stop timing only the first photon per excitation period is recorded, so
  early photons are over-represented and the decay looks too short. The effect scales with the
  detected photons per pulse $P$: the lifetime shifts by about $P/4$ (0.25 % at the classical limit
  of 1 %, 1 % at 4 %, 2.5 % at 10 %), and the correction of {cite}`coates1968` recovers it
  {cite}`oconnor1984,becker2005`.
- **Dead time.** After each detection the detector and the timing channel are
  blind for a dead time $t_d$ (typically tens of ns up to ~100 ns, detector and
  electronics together). With $t_d$ longer than the laser period
  this is the same as pile-up. When $t_d$ is shorter than the period, a photon
  late in the period is lost only if a photon arrived within $t_d$ before it, so
  the loss depends on the micro-time and on the previous period. That is not the
  Coates model, and at high count rates in FLIM it biases lifetimes noticeably;
  {cite}`isbaner2016` derive the distortion and a correction applied to the
  histogram. Reverse start-stop, which starts the converter on the photon rather
  than the laser, reduces converter dead time; it does not remove detector dead
  time {cite}`wahl2015`.

A histogram built from a subset of photons carries these distortions as they
were at the full count rate: selecting one detector, or only burst photons, does
not undo pile-up or dead-time losses caused by photons the selection discarded.

## The multi-exponential decay

Each excited-state species depopulates exponentially, so the decay is a sum of
exponentials,

$$
I(t) = \sum_{i} a_i \, e^{-t/\tau_i}, \qquad a_i \ge 0,
$$

with amplitude $a_i$ (proportional to the ground-state population of species $i$)
and lifetime $\tau_i$. One fluorophore in a uniform environment gives one
exponential; mixtures, quenched sub-populations and FRET give several. ChiSurf
stores this as an interleaved *lifetime spectrum* $[a_1,\tau_1,a_2,\tau_2,\dots]$.

## Reconvolution: fitting in convolved space

The excitation pulse, detector and timing electronics are not instantaneous;
their combined blur is the **instrument response function** (IRF),
$\mathrm{IRF}(t)$, measured from scattered light or a short-lifetime reference
dye. The observed noise-free decay is the *convolution* of the true decay with
the IRF:

$$
M(t) = (\mathrm{IRF} \otimes I)(t)
     = \int_{0}^{t} \mathrm{IRF}(t')\, I(t-t')\, \mathrm{d}t'.
$$

Fitting therefore happens **in convolved space**. One does *not* deconvolve the
data — that is ill-posed and amplifies noise. Instead, at every optimizer step
the trial decay is *reconvolved* with the measured IRF and the result $M(t)$ is
compared to the raw histogram (iterative reconvolution). This is what lets TCSPC
resolve lifetimes shorter than the IRF width: the *shape* of the tail, not just
its position, carries the lifetime.

Two practical points:

- **Periodicity.** At high repetition rates the previous pulse's tail has not
  decayed before the next pulse, so it wraps into the early channels of the next
  period. The convolution is then done periodically over $T$.
- **IRF shift (colour shift).** The detector transit time is slightly
  wavelength-dependent, so the fluorescence IRF is offset by a fraction of a
  channel from a scatter measurement. A fitted sub-channel time shift absorbs it;
  getting it wrong biases short lifetimes most.

### Where the IRF comes from

The best IRF is a **scatter measurement** (water, Ludox) with the buffer's
background subtracted. Without one, a **reference dye** of a single known
lifetime $\tau_r$ (Rh110, Alexa647) gives it exactly. Its decay on bins of width
$\Delta t$ is $D_i = \sum_{j \le i} \mathrm{IRF}_j\, a^{\,i-j}$ with
$a = e^{-\Delta t/\tau_r}$, which is the recursion
$D_i = \mathrm{IRF}_i + a\, D_{i-1}$, so

$$
\mathrm{IRF}_i = D_i - e^{-\Delta t/\tau_r}\, D_{i-1}
$$

after the flat floor is removed. This is not an ill-posed deconvolution: one
known exponential is undone exactly, and only the bins where the difference
stands above its noise are kept. A wrong $\tau_r$ leaves part of the dye's decay
in the IRF, so $\tau_r$ is fitted to the reference's own tail (on
$VV + 2\,VH$, so rotation does not bend it); the listed lifetime is only the
fallback. In the Burst MLE tool the last resort is the photons outside the
bursts. Those are mostly fluorescence of dim molecules, so a skewed Gaussian is
fitted to their prompt and their tail is dropped. See
[Lifetime from bursts](../guides/21_lifetime_from_bursts.md) for the order the
tool applies.

## The nuisance terms

The count in channel $i$ is not $M_i$ alone. The forward model layers several
instrument/sample nuisances on the reconvolved decay:

$$
y_i^{\text{model}} = L_i \cdot \Big\{ n_0\,\big[\, sc\cdot\mathrm{IRF}_i
        + \Delta t\,(\mathrm{IRF}\otimes I)_i \,\big] \cdot P_i \;+\; bg \Big\},
$$

with the IRF normalised to area 1, the amplitudes of $I(t)$ normalised to
$\sum_i x_i = 1$, and the channel width $\Delta t$.

- **Scale $n_0$** — the photons per nanosecond at time zero. The decay holds
  $n_0\langle\tau\rangle_x$ fluorescence photons when all of it lies in the window.
- **Scatter $sc$** — elastic/Raman scatter arrives with the IRF shape; a scaled
  IRF absorbs it instead of the fit inventing a spurious ultra-short lifetime.
  The scattered photons are $n_0\,sc$.
- **Background $bg$** — dark counts and ambient light add a constant offset per
  channel (measured from a buffer run or fitted).
- **Pile-up $P_i$** — high count rates preferentially drop *late* photons,
  shortening the apparent lifetime. The correction of {cite}`coates1968` is
  applied to the model, so the measured counts keep their Poisson statistics.
  With the measured counts $y_j$ the number of excitation pulses that have not
  yet given a photon when channel $i$ is reached is

  $$
  S_i = \frac{y_i}{-\ln\!\big[1 - y_i/(N_p - C_i)\big]} \approx N_p - C_i,
  \qquad C_i = \sum_{j \le i} y_j, \qquad
  N_p = (t_\text{Meas} - N_\text{det}\,t_\text{Dead})\cdot rep ,
  $$

  where $N_\text{det}$ is the number of photons of the curve and $N_p$ the
  number of pulses in the live time. The model is multiplied by
  $P_i = S_i/\langle S\rangle$, with the mean taken over all channels. The
  factor changes the shape of the model and not its scale. It needs the
  *measurement time* (`tMeas`), the *repetition rate* (`rep`) and the dead time
  (`tDead`). Photon files, Becker & Hickl `.sdt` files and TimeHarp `.thd`
  files record the measurement time, and the fit takes it from there. A text
  file does not: then `tMeas` is 1 s, and a note under the fit result in the
  **Analysis** dock asks for it. If `tMeas` allows fewer pulses than there are
  photons, the correction is left out, and the note says so.
- **Differential non-linearity $L_i$** — channel-width variations of the
  time converter, flattened with a linearization table from uncorrelated light
  (building the table: {doc}`/guides/37_tttr_microtime_lut`).

These are always applied to the *model*, never by pre-correcting the noisy data,
so the residuals stay Poisson.

## Least squares vs Poisson MLE

- **Weighted least squares** minimizes $\chi^2=\sum_i (y_i-y_i^{\text{model}})^2/y_i$
  — accurate when every fitted channel has many counts (cuvette decays).
- **Poisson maximum likelihood** is required when counts per channel are small —
  per-burst and per-pixel fits, where a whole decay may hold only tens to
  hundreds of photons. There the Gaussian approximation biases the lifetime.
  ChiSurf routes these through the tttrlib $\mathrm{Fit23/24/25}$ estimators (the
  $2I^*$ statistic of {cite}`maus2001`); see {doc}`/guides/21_lifetime_from_bursts`.

Both fit in convolved space; they differ in the statistic and in how many
parameters a given photon budget can support.

## Burst-wise estimators

Burst MLE offers the tttrlib estimators Fit23 (one lifetime, with
polarization), Fit24 (two lifetimes) and Fit25 (the best of four fixed
candidate lifetimes — it returns which one, the candidates are inputs, not
fitted). With tens of photons a two-lifetime split is often not identifiable;
check the fitted decay and residuals rather than adding components. See
{doc}`/guides/21_lifetime_from_bursts`.

Fit23's model of a burst decay is

$$
M_i = S\left[(1-\gamma)\,\frac{F_i}{\sum_j F_j} + \gamma\,\frac{B_i}{\sum_j B_j}\right],
$$

$F$ the IRF convolved with $e^{-t/\tau}(1 + (2-3l_1)r_0e^{-t/\rho})$ (VV) and
$G^{-1}e^{-t/\tau}(1 - (1-3l_2)r_0e^{-t/\rho})$ (VH), $S$ the photons in the
window, $B$ the background pattern and $\gamma$ its share (the name of the
estimator's parameter; it is not the detection ratio $\gamma$ of the FRET corrections). So the constant floor
of a decay -- detector dark counts, the afterpulsing of the detected photons and
uncorrelated light -- enters only through $B$: Burst MLE takes its flat part from
the burst decay itself (the gate before the prompt), because a rate measured
outside the bursts misses the afterpulsing of the burst photons. $\rho$ is not
searched: free, it follows from the decay's steady-state anisotropy $r$
(background-corrected with $\gamma$) by Perrin, $\rho = \tau/(r_0/r-1)$. The
score is $2I^*$ of the VV and VH channels as two Poisson channels, or
(**2I\*: P+2S**) the exact likelihood of the rotation-free sum $C_p + 2C_s$
{cite}`maus2001`; on simulated bursts both, with or without the soft-BIFL
background term, give the same lifetime bias and spread
({ref}`fig-21-mle-objectives-simulated`).

## Average lifetimes and fractions

A multi-exponential decay has **two inequivalent averages**. The
species-weighted lifetime (weighted by the amplitudes),

$$
\langle\tau\rangle_x = \frac{\sum_i a_i\tau_i}{\sum_i a_i},
$$

scales with the area/quantum yield and is the correct quantity for FRET
efficiency, $E = 1-\langle\tau\rangle_x^{DA}/\langle\tau\rangle_x^{D}$. The
intensity- (fluorescence-) weighted lifetime,

$$
\langle\tau\rangle_F = \frac{\sum_i a_i\tau_i^{2}}{\sum_i a_i\tau_i}
\;\ge\; \langle\tau\rangle_x,
$$

weights each species by the photons it emits and is what a tail fit or a
phasor/mean-arrival-time estimate returns.

The same weighting governs component fractions: the **species (mole) fraction**
is $x_i=a_i/\sum_j a_j$, while the **intensity fraction** is
$f_i=a_i\tau_i/\sum_j a_j\tau_j$. A dim, short-lifetime species can be a large
mole fraction yet a small intensity fraction — always state which you mean.

To see how far apart the two averages can be, take equal amplitudes
($a_1=a_2$) of a 0.5 ns and a 4.0 ns species:

$$
\langle\tau\rangle_x = \frac{0.5+4.0}{2} = 2.25\;\text{ns},
\qquad
\langle\tau\rangle_F = \frac{0.5^2+4.0^2}{0.5+4.0} = \frac{16.25}{4.5}
= 3.61\;\text{ns}.
$$

Half the *molecules* are short-lived, but they contribute only
$f_1 = 0.5/4.5 = 11\%$ of the *photons*. Quoting $\langle\tau\rangle_F = 3.61$ ns
where the FRET formula needs $\langle\tau\rangle_x = 2.25$ ns would understate the
efficiency badly — with a 4.0 ns donor, $E = 1-2.25/4.0 = 0.44$ against a
spurious $E = 1-3.61/4.0 = 0.10$. This single confusion is the most common
error in reported lifetime-based FRET efficiencies.

```{figure} figures/lifetime_averages.png
:name: fig-lifetime-averages
:width: 100%

**Two averages of one decay.** *Left:* equal amplitudes of a 0.5 ns and a 4.0 ns species, reconvolved with a 90 ps IRF by {src}`chisurf/core/fluorescence/tcspc/convolve.py#convolve_lifetime_spectrum`, with the two averages marked. *Right:* the same two species weighted the two ways — half the *molecules* are short-lived, but they contribute 11 % of the *photons*. Quoting $\langle\tau\rangle_F$ where the FRET formula wants $\langle\tau\rangle_x$ turns $E = 0.44$ into $E = 0.10$.
```

```{note}
Multi-exponential fits are only weakly identifiable: lifetimes closer than
~2× are strongly correlated, and discrete components can trade off against a
continuous distribution. Adding exponentials always lowers $\chi^2$ without
necessarily adding physics. Distinguish real states from a distribution with
orthogonal evidence — global fitting, a maximum-entropy model, or anisotropy/
spectral channels — not goodness-of-fit alone.
```

(concept-tcspc-model-selection)=
## How many components?

Models with $n$ and $n+1$ exponentials are **nested**: setting one amplitude to
zero turns the larger into the smaller, so its minimum $\chi^2$ can only be
lower. Whether the drop is more than noise is a test, not a reading of
$\chi^2_r$. With $\nu_n = N - p_n$ degrees of freedom and $\Delta p = p_{n+1}-p_n$
(two per exponential), the **extra-sum-of-squares F-test** is

$$
F = \frac{(\chi^2_n - \chi^2_{n+1})/\Delta p}{\chi^2_{n+1}/\nu_{n+1}}
\;\sim\; F(\Delta p,\, \nu_{n+1}),
$$

exact for linear models and approximate for a non-linear fit
{cite}`motulsky1987`. Written in the ratio of reduced chi-squares that lifetime
software usually reports, $R = \chi^2_{r,n}/\chi^2_{r,n+1} = (\nu_{n+1}+\Delta p\,F)/\nu_n
\approx 1 + \Delta p\,(F-1)/\nu$. The threshold a given ratio must beat depends
strongly on which distribution it is referred to. For $\nu = 3500$ channels and
$\Delta p = 2$:

| Rule | Referred to | $R$ needed at 68 % | at 95 % |
|---|---|---|---|
| extra-sum-of-squares | $F(\Delta p, \nu_{n+1})$ | 1.0001 | 1.0011 |
| ratio of reduced $\chi^2$ (the **F-Test** tool) | $F(\nu_n, \nu_{n+1})$ | 1.016 | 1.057 |

The first is the textbook test, and the one **Lazy Lifetime Analysis** uses for
its component-count scan (a larger fit that does not improve gets confidence
0); the second treats the two $\chi^2$ as independent, which they are not, and
is correspondingly conservative. For exponential mixtures even the first is
approximate — under the null the added amplitude sits at its bound and its
lifetime is unidentified — so read it as a diagnostic, not a probability
({doc}`/guides/76_decay_analysis_tools`).

Three cautions apply whichever rule is used.

- **Significance is not physics.** At $10^6$ photons the extra-sum test accepts
  a component that lowers $\chi^2_r$ by 0.1 %. An IRF that is slightly wrong in
  shape or position produces exactly such residual structure, and an extra
  exponential absorbs it. A component is established when it survives a change of
  IRF, of fit range and of starting values, and when a distribution model
  ({ref}`concept-maximum-entropy`) or a global fit finds it too.
- **Close lifetimes are poorly separable.** Exponentials are far from
  orthogonal: two lifetimes within a factor of about two are strongly correlated
  with each other and with their amplitudes, and the separation that a given
  photon budget allows falls off steeply with their ratio
  {cite}`grinvald1974,istratov1999`.
- **The test assumes both fits reached their minimum.** A multi-exponential fit
  started from poor values can end *above* the fit with one component fewer; a
  selection rule applied to such a sequence counts optimizer failures, not
  components. Start the $n+1$ fit from the $n$ solution plus one new component,
  and check that $\chi^2$ is monotone in $n$ before testing anything.

Information criteria make the same trade without a threshold. For a
least-squares fit with Gaussian errors, up to a constant,
$\mathrm{AIC} = \chi^2 + 2p$ {cite}`akaike1974` and
$\mathrm{BIC} = \chi^2 + p\ln N$ {cite}`schwarz1978`; the model with the smaller
value wins. Adding an exponential costs 4 in AIC and $2\ln N$ in BIC (16 at
3500 channels), so on well-filled decays AIC accepts components BIC rejects
{cite}`burnham2004`.

(concept-tcspc-synthetic-decays)=
## Synthetic decays

A decay generated from known parameters is the only data on which a fitted
lifetime can be called right or wrong. ChiSurf builds one as the measurement
does: the ideal decay on the channel grid, convolved with a normalized IRF, then
sampled,

$$
p_k = \frac{(\mathrm{IRF}\otimes I)_k}{\sum_j (\mathrm{IRF}\otimes I)_j},\qquad
y_k \sim \mathrm{Poisson}(N\,p_k).
$$

Independent Poisson channels are a multinomial draw of $N'$ photons with
$N' \sim \mathrm{Poisson}(N)$, so the total itself scatters: a request for
$10^4$ photons returned 9883 for one seed. Without the sampling step the result
is the exact expectation $N p_k$ — the right input for checking that code
reproduces a function, and the wrong one for anything about uncertainty, since
$\chi^2$ against noise-free data has no distribution.

The photon budget sets a floor on the precision of any lifetime estimate,
$\sigma_\tau/\tau = F/\sqrt{N}$, with $F = 1$ for a single exponential recorded
without IRF blur, background or truncation, and $F > 1$ once any of those enter
{cite}`kollner1992`. 400 generated 4 ns decays of $10^4$ photons in a 65 ns
window, estimated by their mean arrival time, gave $F = 1.03$. A window shorter
than a few times the longest lifetime truncates the tail that carries the
evidence for it, and $F$ grows accordingly.

Two generator options model effects a real instrument has and the simple
recipe above omits: a finite laser **period**, which wraps the unrelaxed tail of
earlier pulses into the window through the periodic kernel (*Reconvolution*,
above), and a sub-channel **time shift** of the IRF. Both are arguments of
{src}`chisurf/core/fluorescence/decay.py#synthetic_decay`, not of the GUI. An
IRF read from a file takes its last count column, whose sample spacing must
match the requested channel width ({doc}`/guides/76_decay_analysis_tools`).

## Global fitting

Fitting several decays together — donor-only vs donor-acceptor, a titration, or
VV/VH polarization channels — with **shared (linked) lifetimes**
but independent amplitudes breaks the amplitude/lifetime degeneracy. This is how
FRET distance distributions and anisotropy decays are resolved; see
{doc}`/guides/10_lifetime_anisotropy_fitting` and
{doc}`/guides/32_nsalex_lifetime`.

(concept-tcspc-lifetime-summary)=
## Model summary

This is what the fit model `Lifetime` of the experiment TCSPC computes. The
other decay models (`Lifetime mixture`, the `FRET: …` models, `PDDEM`) replace
only $I(t)$; everything around it is the same.

**Assumptions.** Each species decays exponentially. The excitation repeats with
the period $T = 1/$`rep`. The detector counts independent photons, so the
counts of a channel follow a Poisson distribution. The IRF is the same for
scatter and for fluorescence except for a shift in time.

**Fitted equation.** For time channel $k$ of width $\Delta t$ (`dt`):

$$
I(t) = \sum_i x_i\,e^{-t/\tau_i},\qquad \sum_i x_i = 1,
$$

$$
m_k = L_k\,\Big\{\,P_k\Big[\,n_0\big(\Delta t\,(r \otimes_T I)_k + sc\cdot r_k\big)
      + B_k\,\Big] + bg\,\Big\}.
$$

$r$ is the measured IRF after subtraction of its constant background `lb`, cut
to the range `IRF_start`…`IRF_stop`, shifted by `ts` channels and then
normalised to area 1. The symbol ⊗ with the index $T$ is the convolution over all earlier pulses
(**Excitation** *Periodic*) up to the time `stop`. $B_k$ is the measured
background curve scaled by `tMeas`/`tBg`, if one is chosen. $P_k$ is the
pile-up factor {cite}`coates1968` and $L_k$ the linearization table; both are 1
unless switched on in the box **Corrections**.

**Parameters as the program shows them.**

| Box | Name | Symbol | Unit | Meaning |
|---|---|---|---|---|
| Lifetimes | `x_L,i` | $x_i$ | 1 | fraction of species $i$; the program normalises the sum to 1 |
| Lifetimes | `τ_L,i` | $\tau_i$ | ns | lifetime of species $i$ |
| Convolution | `n_0` | $n_0$ | photons/ns | scale; $n_0\langle\tau\rangle_x$ fluorescence photons |
| Convolution | `dt` | $\Delta t$ | ns | width of a time channel (from the data) |
| Convolution | `rep` | $1/T$ | MHz | repetition rate of the laser |
| Convolution | `stop` | | ns | end of the convolution |
| Convolution | `IRF_start`, `IRF_stop` | | ns | part of the IRF that is used |
| Convolution | `lb` | | photons | constant background subtracted from the IRF |
| Convolution | `ts` | | channels | shift of the IRF against the decay |
| Convolution | `IRF_w`, `IRF_k`, `IRF_pos` | | ns, 1, ns | width, skewness and position of the synthetic IRF that is used while no measured IRF is chosen |
| Generic | `sc` | $sc$ | ns | scatter; $n_0\,sc$ scattered photons |
| Generic | `bg` | $bg$ | photons | constant background per channel |
| Generic | `tBg`, `tMeas` | | s | measurement times of the background curve and of the decay; taken from the files that record them, else 1 s |
| Generic | `#Ph_B`, `#Ph_F` | | photons | computed: photons of the background (the scaled background curve plus `bg` in every channel) and the rest, the fluorescence |
| Corrections | `tDead` | | ns | dead time, for the pile-up factor |
| Corrections | `win-size` | | channels | smoothing window of the linearization table |
| (result) | `<tau>x`, `<tau>F` | $\langle\tau\rangle_x$, $\langle\tau\rangle_F$ | ns | the two average lifetimes |

**Objective.** By default the sum of squared weighted residuals,
$\chi^2 = \sum_k (y_k - m_k)^2/\sigma_k^2$ over the fit range, with
$\sigma_k = \sqrt{y_k}$ and $\sigma_k = 1$ for empty channels. The setting
`tcspc.noise_model: poisson` replaces it by the Poisson deviance $2I^*$
{cite}`maus2001` ({ref}`concept-fitting-objectives`).

**Uncertainty.** The column *Error* of the parameter table comes from the
curvature of $\chi^2$ at the optimum. It is a first hint only. For numbers to
publish use **Sample…** or a parameter scan
({ref}`concept-parameter-uncertainty`).

**Corrections and their order.** (1) IRF: background `lb`, range, shift `ts`,
normalisation. (2) Convolution with $I(t)$. (3) Scatter added. (4) Scale $n_0$.
(5) Background curve added. (6) Pile-up. (7) Constant background `bg` added.
(8) Linearization table multiplied. The order matters: the constant background
is not piled up, and the linearization acts on everything.

**Where the model fails.** Lifetimes closer than a factor of about two cannot
be told apart; a distribution of lifetimes is fitted as two or three
exponentials that mean nothing by themselves. A wrong `ts` or an IRF taken at
another wavelength biases lifetimes below the IRF width. At count rates above
a few per cent of the repetition rate pile-up shortens all lifetimes unless it
is corrected. A decay longer than the period needs **Excitation** *Periodic*
and the right `rep`. With the default weights, which are taken from the data,
channels with few counts pull the model down: in the check below a constant
background of 3 photons per channel was fitted as 1.6, and as 2.7 with the
Poisson objective.

**Checked.** A simulated decay (0.6 × 4 ns + 0.4 × 1 ns, 2048 channels of
16 ps, 31.25 MHz, 357 529 photons) was evaluated in the program at the true
parameters and compared with the equation above computed separately: mean
deviation −0.02 %, largest 0.22 % (at the rising edge, from the integration
rule of the convolution). The fit returned 3.97 ns and 0.95 ns with fractions
0.60 and 0.40, $\chi^2_r$ = 1.08.

Pile-up: the factor of the program equals the equation in *The nuisance
terms* within 10⁻¹⁰ (0.23 and 0.57 photons per pulse, with and without a dead
time of 50 ns). Decays of the same two lifetimes (truth 4 ns with the fraction
0.60) were then simulated so that only the first photon of a pulse is kept, with
about 300 000 photons each. At 0.01 photons per pulse, where pile-up is
negligible, the fit returned 3.88 ns and 0.62. At higher rates the long lifetime
and its fraction came out as follows:

| Detected photons per pulse | **Pile-up** off | **Pile-up** on, `tMeas` given |
|---|---|---|
| 0.05 | 3.91 ns, 0.59 | 3.93 ns, 0.61 |
| 0.18 | 3.79 ns, 0.55 | 3.91 ns, 0.61 |
| 0.39 | 3.66 ns, 0.46 | 3.91 ns, 0.61 |

**Module.** The curve is computed by the node `TCSPCDecay` of IMP.bff from the
description `tcspc_lifetime`; ChiSurf's side is
{src}`chisurf/core/models/description.py` and
{src}`chisurf/core/models/tcspc/classic_editor.py`.

**References.** {cite}`oconnor1984`, {cite}`becker2005`, {cite}`coates1968`,
{cite}`maus2001`.

## See also

- Introduction: {ref}`intro-decays`. Symbols: {ref}`symbols-and-units`.
- Fundamentals: {ref}`fundamentals-photon-counting` (the measurement and its
  limits) · {ref}`fundamentals-photon-statistics` (weighting, $\chi^2_r$,
  residuals) · {ref}`fundamentals-lifetime-quantum-yield` (the rate picture and
  the two averages).
- Guides: {doc}`/guides/10_lifetime_anisotropy_fitting` ·
  {doc}`/guides/21_lifetime_from_bursts` · {doc}`/guides/32_nsalex_lifetime` ·
  {doc}`/guides/73_tttr_decay_and_correlation` (histogramming a photon file) ·
  {doc}`/guides/76_decay_analysis_tools` (the decay tools, Lazy Lifetime
  Analysis, Synthetic Decay Generator).
- Implementation: convolution kernels
  {src}`chisurf/core/fluorescence/tcspc/convolve.py`; nuisances (pile-up, DNL)
  {src}`chisurf/core/fluorescence/tcspc/corrections.py`; IRF helpers
  {src}`chisurf/core/fluorescence/tcspc/irf.py`; lifetime model view
  {src}`chisurf/core/models/views/tcspc_lifetime.view.json`; Poisson-MLE functions
  {src}`chisurf/core/fluorescence/mle/__init__.py`.
- Key literature: {cite}`oconnor1984` is the standard treatment of reconvolution
  and the nuisance terms; {cite}`becker2005` the instrumentation, pile-up and
  differential non-linearity; {cite}`lakowicz2006` (lifetime chapters) the two
  averages and their correct use; {cite}`coates1968` the pile-up correction
  applied above; {cite}`maus2001` the $2I^*$ statistic used for burst- and
  pixel-wise fits; {cite}`wahl2015` the timing electronics and acquisition
  modes; {cite}`isbaner2016` dead-time distortion and its correction.
- Tools in ChiSurf: *Spectroscopy → Decay* holds the decay tools — IRF estimation (`chisurf/plugins/fluorescence_decay/irf_estimator/`), **MaxEnt MEM** (`chisurf/plugins/fluorescence_decay/maxent_decay/`) for a lifetime *distribution*, **Lazy Lifetime Analysis** (`chisurf/plugins/fluorescence_decay/lltf/`) for an automated discrete-exponential fit of one decay file, and the **Synthetic Decay Generator** (`chisurf/plugins/fluorescence_decay/synthetic_decay/`) for a decay whose answer you know.
Tool: Burst MLE (`chisurf/plugins/burst/burst_mle_analysis/`).
