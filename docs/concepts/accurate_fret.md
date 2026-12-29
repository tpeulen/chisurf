---
type: Concept
title: 'Accurate FRET: correction factors, FRET lines, and where they come from'
description: 'Turning photon ratios into a FRET efficiency: the correction factors (alpha, beta, gamma, delta), where each comes from, and the static and dynamic FRET lines they place on the plot.'
tags: [concepts, fret, corrections, photons]
anchor: concept-accurate-fret
---

(concept-accurate-fret)=
# Accurate FRET: correction factors, FRET lines, and where they come from

A single-molecule FRET histogram is a histogram of *photon ratios*. Turning it
into a number another laboratory can reproduce — an **accurate** efficiency, and
from it a distance — requires four correction factors. The multi-laboratory
benchmark {cite}`hellenkamp2018` showed that once these
are applied consistently, twenty laboratories find the efficiency of the same
duplex with a standard deviation of 0.02 to 0.05; without them they do not. The systematics, not the counting
statistics, are what separate laboratories.

This page explains what each factor is, which measurement identifies it, why the
**optics predict them before any data is taken**, and how the donor lifetime adds
an independent route through the *FRET lines*. For the step-by-step workflow see
the {doc}`guide </guides/41_accurate_fret>`; for the Förster mechanism itself,
{ref}`concept-fret`; for burst selection, {ref}`concept-smfret-bursts`.

## The four factors

Write a measured channel as $I_{ij}$ — photons emitted by chromophore $j$ under
excitation of chromophore $i$. For a donor/acceptor pair with alternating
excitation (ALEX/PIE) there are three:

| channel | alias | what it holds |
|---|---|---|
| $I_{11}$ | `i_dd` | donor emission under donor excitation (detector `G\|G`) |
| $I_{12}$ | `i_da` | acceptor emission under donor excitation (detector `R\|G`, FRET) |
| $I_{22}$ | `i_aa` | acceptor emission under acceptor excitation (detector `R\|R`) |

The FRET channel is contaminated twice over: some donor photons land in the
acceptor detector (**leakage** $\alpha$), and the donor laser excites the
acceptor directly (**direct excitation** $\delta$). What remains still has to be
compared against the donor channel on a common scale, which the two dyes do not
share — they differ in quantum yield and in detection efficiency (**detection
factor** $\gamma$). Finally the two lasers do not deliver the same photon flux
per absorbing molecule, which shifts the stoichiometry axis (**excitation-flux
ratio** $\beta$):

$$
F_{11} = I_{11}-B_{11}, \qquad F_{22} = I_{22}-B_{22},
$$
$$
F_{12} = (I_{12}-B_{12}) - \alpha F_{11} - \delta F_{22},
$$
$$
E = \frac{F_{12}}{F_{12} + \gamma F_{11}}, \qquad
S = \frac{\gamma F_{11} + F_{12}}{\gamma F_{11} + F_{12} + F_{22}/\beta} .
$$

$\alpha$, $\delta$ and $\gamma$ change the efficiency; $\beta$ only moves the
stoichiometry, which is why a 1:1 labelled species is conventionally placed at
$S = 0.5$.

The four scalars are the **two-colour reduction** of a more general statement.
Physically, leakage and detection live in the emission crosstalk matrix and
direct excitation in the excitation crosstalk matrix; correcting straight from
those matrices also handles three or more chromophores and acceptor↔acceptor
bleed that no scalar can express (see the
{doc}`calibration how-to </guides/fret_calibration>`).

## Where the factors come from

Three independent sources, in increasing order of how much they depend on the
sample:

### 1. The optics (the prior)

$\gamma$, $\alpha$ and $\delta$ are not free parameters of a fit — they are
consequences of the light path. With $c_{jm}$ the probability that a photon from
dye $j$ reaches detector $m$ (spectra × filters × detector response) and
$x_{lj}$ the probability that laser $l$ excites dye $j$ (absorption spectrum at
the laser wavelength),

$$
\gamma = \frac{g_R\,c_{A,\mathrm{red}}\,Q_A}{g_G\,c_{D,\mathrm{green}}\,Q_D},
\qquad
\alpha = \frac{g_R\,c_{D,\mathrm{red}}}{g_G\,c_{D,\mathrm{green}}},
\qquad
\delta = \frac{x_{G,A}}{x_{R,A}} .
$$

$Q_D$ and $Q_A$ are the fluorescence quantum yields of donor and acceptor
(**Phi_D** and **Phi_A** in the window), $g_G$ and $g_R$ the detection
efficiencies of the green and the red detector.

ChiSurf's light-path calculator computes those matrices from the actual spectra,
filters and detectors. The result is a genuine *prediction* — but one carrying
the uncertainty of the optical model (spectra of the dye in its real
environment, filter tolerances, detector curves). It is therefore used as a
**Gaussian prior**, not as truth.

### 2. The reference populations (the data)

A measurement usually contains its own references. A donor-only molecule emits
nothing under acceptor excitation, so it sits at $S \approx 1$; an acceptor-only
molecule at $S \approx 0$; doubly labelled molecules in between. From those,

$$
\alpha = \frac{\langle F_{12}\rangle_{\text{donor-only}}}{\langle F_{11}\rangle_{\text{donor-only}}},
\qquad
\delta = \frac{\langle F_{12}\rangle_{\text{acceptor-only}}}{\langle F_{22}\rangle_{\text{acceptor-only}}} .
$$

Bursts that belong to no reference class (invalid, unassigned, or noise of
the mixture fit) keep their row in the burst table but are labelled
*unassigned*; they never enter a reference. Rows that only pad a legacy burst
table are dropped by the reader before calibration.

$\gamma$ and $\beta$ need populations of *different* efficiency. After leakage
and direct excitation are removed, the apparent stoichiometry and efficiency of
doubly labelled molecules obey a straight line {cite}`lee2005`

$$
\frac{1}{S} = \Omega + \Sigma\,E,
\qquad
\gamma = \frac{\Omega-1}{\Omega+\Sigma-1},
\qquad
\beta = \Omega+\Sigma-1,
$$

so two or more FRET populations calibrate each other. A sample with a single
population does not identify $\gamma$ this way at all.

### 3. The donor lifetime and the static FRET line

This is where lifetime information earns its keep. Plot each burst's efficiency
against its **fluorescence-weighted** donor lifetime in the presence of the
acceptor, $\langle\tau_{D(A)}\rangle_F$ — the lifetime a mono-exponential fit of
the burst returns. A structurally homogeneous population cannot sit anywhere in
that plane: it must lie on the **static FRET line**
{cite}`sisamakis2010,kalinin2010`.

```{figure} ../guides/figures/accurate_fret_lines.png
:alt: static and dynamic FRET lines, and a population displaced by a wrong gamma
:width: 100%

Left: the static FRET line for a 6 Å linker distribution, the no-linker
diagonal, and the dynamic line between two limiting distances. Right: the same
static population corrected with a 40 % too large $\gamma$ falls below its own
line — the residual the lifetime route removes.
```

Why the line is *not* the diagonal $E = 1 - \tau/\tau_{D(0)}$: the efficiency is
weighted by the amplitudes and therefore follows the **species-weighted**
lifetime, while the measured axis is the fluorescence-weighted one,

$$
\langle\tau\rangle_x = \frac{\sum_i a_i\tau_i}{\sum_i a_i},
\qquad
\langle\tau\rangle_F = \frac{\sum_i a_i\tau_i^2}{\sum_i a_i\tau_i},
\qquad
E = 1 - \frac{\langle\tau\rangle_x}{\tau_{D(0)}} .
$$

Any distribution of distances — even the fast linker jitter around a single mean
distance — makes $\langle\tau\rangle_F > \langle\tau\rangle_x$ and bends the line
upwards. The line is generated by sweeping the mean distance of a Gaussian
distribution of width $\sigma$ (the linker width) and averaging
$\tau(R) = \tau_{D(0)}/(1+(R_0/R)^6)$ over it and over the donor's own decay.

Reading it backwards makes it a calibration. If a population is static, its
lifetime already fixes its efficiency, and the detection factor is whatever makes
the intensity-based efficiency agree:

$$
\gamma = \frac{F_{12}}{F_{11}} \cdot \frac{1 - E_\text{line}}{E_\text{line}},
\qquad E_\text{line} = \text{line}\big(\langle\tau_{D(A)}\rangle_F\big) .
$$

One population is enough, and no acceptor-excitation channel is needed. Because
$E = F_{12}/(F_{12}+\gamma F_{11})$ *falls* with $\gamma$, a systematically
too-large $\gamma$ shows up as a population below its own static line — the
right-hand panel above.

### The dynamic line

If a molecule interconverts between two states faster than the burst lasts, the
two lifetime spectra add as *species* while the plotted lifetime stays
fluorescence-weighted. The population then leaves the static line and lands on
the **dynamic line** connecting the two limiting states, bowing towards longer
lifetimes {cite}`barth2022`. This is the standard sub-burst-dynamics diagnostic,
and it is also the reason the lifetime route to $\gamma$ must be run on a sample
believed to be static: a dynamic population would be mistaken for a
mis-calibration and vice versa. Independent confirmation comes from
{ref}`concept-bva` or {ref}`concept-burst-2cde`.

### The lines in closed form

Every FRET line comes from one relation, $E = 1 - \langle\tau\rangle_x/\tau_{D(0)}$,
plotted against $\langle\tau\rangle_F$. The lines differ only in which lifetime
spectrum is averaged. Write the moments of the donor lifetime over a
distance distribution $p(R)$ as

$$
m_k = \int p(R)\,\tau(R)^k\,dR,
\qquad \tau(R) = \frac{\tau_{D(0)}}{1 + (R_0/R)^6},
\qquad \langle\tau\rangle_x = m_1,\quad \langle\tau\rangle_F = \frac{m_2}{m_1}.
$$

**Static line.** For a single sharp distance, $m_2 = m_1^2$ and the line is the
diagonal $E = 1 - \langle\tau\rangle_F/\tau_{D(0)}$. The **linker correction**
replaces the sharp distance with a Gaussian of width $\sigma$ around each mean
distance and sweeps the mean. This lifts the line above the diagonal. With
$\tau_{D(0)}$ = 4 ns, $R_0$ = 52 Å and $\sigma$ = 6 Å, the line passes through
$E = 0.558$ at $\langle\tau\rangle_F$ = 2.0 ns, where the diagonal gives 0.500.
Because $m_1$ and $m_2$ come from the same sweep, the line is often reported
as a polynomial $\langle\tau\rangle_x = f(\langle\tau\rangle_F)$, which turns
a burst's fitted lifetime into its species-weighted lifetime. A
multi-exponential donor is handled the same way, with each donor component
averaged over $p(R)$ and then over its amplitudes.

**Dynamic line, sharp states.** Two states with lifetimes $\tau_1$, $\tau_2$
mixed with species fraction $x$ give
$\langle\tau\rangle_x = x\tau_1 + (1-x)\tau_2$ and
$\langle\tau\rangle_x\langle\tau\rangle_F = x\tau_1^2 + (1-x)\tau_2^2$.
Eliminating $x$ gives the dynamic line {cite}`barth2022`

$$
E = 1 - \frac{1}{\tau_{D(0)}}\,\frac{\tau_1\tau_2}{\tau_1 + \tau_2 - \langle\tau\rangle_F}.
$$

**Dynamic line with linkers.** When each state carries its own linker
distribution, the same elimination with moments $m_k^{(1)}$, $m_k^{(2)}$ gives

$$
\langle\tau\rangle_x =
\frac{m_1^{(1)} m_2^{(2)} - m_1^{(2)} m_2^{(1)}}
     {\big(m_1^{(1)} - m_1^{(2)}\big)\langle\tau\rangle_F - \big(m_2^{(1)} - m_2^{(2)}\big)},
$$

which reduces to the sharp-state line when $m_2 = m_1^2$. Putting the
linker-averaged lifetimes $m_1^{(i)}$ into the sharp-state formula instead is a
common shortcut and is wrong. For states at 40 and 70 Å with $\sigma$ = 6 Å,
it misplaces the line by up to 0.035 in $E$. ChiSurf's
{src}`chisurf/core/fluorescence/fret/lines.py` builds both lines from the
mixed lifetime spectra and agrees with the moment formula to four decimals.

**More than two states, or other shapes.** A mixture of any lifetime models
gives the same construction: the spectra add as species and the plotted
lifetime stays fluorescence-weighted. The **FRET Line Generator**
({doc}`guide </guides/82_fret_lines>`) sweeps a parameter of any registered
FRET model (a Gaussian or worm-like-chain distance distribution, a discrete
distance, a plain lifetime), or the fraction of one component of a mixture.
Three exchanging states do not give a line. They fill an area bounded by
the three pairwise dynamic lines, and every population exchanging among them
lies inside it {cite}`barth2022`.

**Checked.** With $\tau_{D(0)}$ = 4 ns, $R_0$ = 52 Å and $\sigma$ = 6 Å the static
line of the program passes through $E$ = 0.937, 0.829, 0.558, 0.267 and 0.129 at
$\langle\tau\rangle_F$ = 0.5, 1, 2, 3 and 3.5 ns. A numpy evaluation of the moments
on a fine grid gives the same within 0.0005. The dynamic line between 40 and 70 Å
equals the mixture of the two lifetime spectra at 49 fractions, and the moment
formula reproduces that mixture within $10^{-15}$. The **FRET Line Generator**
computes with the fit models on their distance axis, where a Gaussian has the
weights $G(R)/R$
({ref}`the weights on the distance axis <concept-distance-distributions-summary>`).
Its static line lies 0.001 to 0.002 in $E$ above the one here for $\sigma$ = 6 Å
and up to 0.014 for $\sigma$ = 12 Å.

**Off the line is not the same as dynamic.** Excess width beyond shot noise
can come from acceptor photophysics rather than conformational exchange
{cite}`kalinin2010b`. A population off the static line has to be checked
against a correctly measured $\tau_{D(0)}$, $\gamma$ and linker width before
it is read as dynamics.

## Self-consistency: the factors and the gates depend on each other

The reference populations are identified by their stoichiometry — which is
computed with $\gamma$ and $\beta$, which are estimated from the populations. The
resolution is to iterate: classify, estimate, re-classify, until the factors stop
moving (two or three passes in practice). ChiSurf does the classification with a
Gaussian mixture over the stoichiometry rather than with fixed cuts, so the
boundary follows the actual populations and no one has to defend where a box was
drawn.

## Gating on every dimension

The stoichiometry separates donor-only, acceptor-only and doubly labelled
molecules, but not everything a measurement can tell apart. Two FRET species at
the same efficiency differ in their donor lifetime when one of them is dynamic;
a donor-only population is recognised by its lifetime $\tau_{D(0)}$ even
without ALEX. When donor lifetimes ($\tau_D$), acceptor lifetimes ($\tau_A$)
or anisotropies are available, the calibration can gate on all of them: the
columns taking part are *declared* (`dimensions`: `S`, `E`, `tau_d`, `tau_a`,
`r_d`, `r_a`), and HDBSCAN, or a diagonal-covariance Gaussian mixture over the
standardised columns, replaces the mixture over $S$. A value a burst cannot have
(the acceptor lifetime of a donor-only burst) is treated as missing and
marginalised. The donor-only class then supplies $\tau_{D(0)}$ for the
lifetime route, and the acceptor-only class $\tau_A$, a check on acceptor
photophysics. Without a static FRET line the no-linker line
$E = 1 - \tau_{D(A)}/\tau_{D(0)}$ is used.

## Species-specific γ

$\gamma$ contains the quantum yields $Q_A$ and $Q_D$, and a local
environment can change them for one species only. With donor lifetimes, each
FRET population carries two observations — its corrected $S$ must be 0.5
(1:1 labelling, which defines $\beta$) and its intensity efficiency must lie on
the static FRET line at its mean lifetime — so a $\gamma$ per population is
identifiable. The calibration fits a shared $\gamma$ and one $\gamma$ per
population (with $\beta$ shared: $Q_A$ cancels from $S$) and adopts the
species model only when its BIC, $\chi^2 + k\ln N_\text{obs}$, is lower; each
residual is weighted by the standard error of its population mean plus a small
model floor. Without lifetimes the species model has more unknowns than
equations and is never selected. $\alpha$ and $\delta$ need a reference
population of the species and stay pooled. Per burst, $E$ and $S$ are then
corrected with the burst's population $\gamma$, weighted by its assignment
probabilities; in ndX the per-population values become vector constants
(`gamma[FRET 1]`, …) evaluated on the `Population` and `P(FRET n)` columns.

The static-line caveat matters here: a *dynamic* population also lies off the
static line, and the lifetime route would read it as a different $\gamma$.
A species-specific $\gamma$ from the acceptor side shows in the acceptor
lifetime as well (it tracks $Q_A$), which dynamics does not; the result
reports $\tau_A$ per population for that check.

## From estimates to a posterior

Each route yields a number and an uncertainty: the optics give a prior
$\mathcal{N}(\mu_\text{optics}, \sigma_\text{optics})$, the data a bootstrap
estimate $\mathcal{N}(x_\text{data}, \sigma_\text{data})$. The reported factor is
their precision-weighted combination

$$
x_\text{post} = \frac{x_\text{data}/\sigma_\text{data}^2 + \mu_\text{optics}/\sigma_\text{optics}^2}
                     {1/\sigma_\text{data}^2 + 1/\sigma_\text{optics}^2},
\qquad
\sigma_\text{post} = \left(\frac{1}{\sigma_\text{data}^2}+\frac{1}{\sigma_\text{optics}^2}\right)^{-1/2},
$$

which behaves correctly at both extremes: an informative dataset overrides an
uncertain optical model, and a factor the data cannot identify at all (no
donor-only bursts in the file) falls back to the optical value *with the optical
uncertainty* instead of to a fitted illusion.

A number in the factor table is not proof that the data determined it. Each
factor states its origin: *data estimate*, *optics prior*, *data + optics
prior*, *stoichiometry assumption (1:1 labelling)* for $\beta$, *not identified;
retained value* when the estimator declares it could not identify the factor,
and *source not reported* when the input carries no such record. A retained
$\gamma = 1$ is a usable number, not evidence that $\gamma$ is 1.

Because the factors are ordinary
[fitting parameters](../reference/user_models.md) in ChiSurf, the same priors also
regularize them when they are optimized inside a larger model.

## Error bars

Propagating the factor uncertainties into the efficiency gives

$$
\frac{\partial E}{\partial \gamma} = -\frac{E(1-E)}{\gamma},
\qquad
\frac{\partial E}{\partial \alpha} = -\frac{(1-E)^2}{\gamma},
\qquad
\frac{\partial E}{\partial \delta} = -\frac{(1-E)^2 F_{22}}{\gamma F_{11}} .
$$

The $\gamma$ term peaks at mid-range efficiency, the leakage and
direct-excitation terms at low efficiency — the reason inter-laboratory spread is
worst for intermediate distances. Converting to a distance,
$R = R_0\,(1/E - 1)^{1/6}$, the sixth root is forgiving in the middle and
merciless at the ends:

$$
\frac{\sigma_R}{R} = \sqrt{\left(\frac{\sigma_{R_0}}{R_0}\right)^2
                    + \left(\frac{\sigma_E}{6E(1-E)}\right)^2 } .
$$

The relative error is smallest at $E = 0.5$ and doubles by $E \approx 0.15$ and $0.85$;
in the multi-laboratory benchmark distances between $0.6\,R_0$ and $1.6\,R_0$ were found
to within 6 Å {cite}`hellenkamp2018`. Note also that $R_0$ itself is
calibration-dependent — it scales with the donor quantum yield and with the orientation
factor $\kappa^2$ ({ref}`concept-fret`), and its uncertainty enters every distance
directly.

## How well it can work

Simulating the whole experiment from declared parameters — diffusing molecules,
alternating lasers, per-photon micro-times — and running the automatic
calibration on the resulting photon stream puts numbers on the accuracy. At
≈1500 bursts of ≈70 photons the factors come back to a few per cent and the
efficiencies to ≈0.01 (see the {doc}`guide </guides/41_accurate_fret>` for the
table). Two lessons from that exercise generalize:

* **The population finder matters more than the estimators.** By default a
  one-dimensional Gaussian mixture in S separates the classes; HDBSCAN is used with more
  dimensions. A mixture fit that
  lets a small reference population be swallowed by a broad component puts the
  class boundary in the wrong place, and a few per cent of doubly labelled
  bursts leaking into the acceptor-only class inflates $\delta$ by tens of per
  cent. The reference classes are therefore cut to the *core* of their own
  component (purity), while the FRET class keeps the mid-point cut
  (completeness) — the two classes have different jobs.
* **Splitting a burst cloud finer than the physics does not help.** Shot noise
  smears two states into a continuum, and a mixture will happily place an extra
  component in the valley between them. That component is a selection on noise,
  not a species; its centre does not lie on the $1/S$-vs-$E$ line, and fitting it
  biases $\gamma$. Sub-populations that hold only a small fraction of the bursts
  are therefore merged, and population centres enter the fit weighted by how many
  bursts they hold.

## Where the dye numbers come from

$Q_D$, $Q_A$ and $R_0$ are properties of the **dye pair**, and the same
pair should not acquire a different $R_0$ in every analysis. ChiSurf therefore
reads them from the curated fluorophore database rather than from a typed-in
constant: the donor's emission spectrum, the acceptor's absorption spectrum
scaled by its molar extinction coefficient, and the donor's quantum yield give

$$
J = \int F_D(\lambda)\,\varepsilon_A(\lambda)\,\lambda^4\,d\lambda,
\qquad
R_0 = 0.211\,\big(\kappa^2\,n^{-4}\,Q_D\,J\big)^{1/6}\ \text{(Å, }J\text{ in M}^{-1}\text{cm}^{-1}\text{nm}^4).
$$

Computed this way from the database's own entries the results reproduce the
literature (EGFP→mCherry 52 Å, ATTO 550→ATTO 643 65 Å), which is the check that
the stored spectra, the extinction coefficients and the overlap integral are
consistent with each other.

The [Light Path Simulator](../guides/104_lightpath_simulator.md) (`chisurf/plugins/core/lightpath_simulator/`) evaluates
this expression with the donor emission normalised to unit area and the acceptor absorption scaled by its
$\varepsilon_\mathrm{max}$, for every donor/acceptor pair of a simulated optical path, and propagates the lasers, dichroics,
filters and detector efficiencies to the leakage and direct-excitation crosstalk.

Two caveats are worth keeping in view. $\kappa^2 = 2/3$ is an *average over
orientations*, justified when both dyes rotate freely on their linkers within the
fluorescence lifetime; it enters only as $\kappa^{2\,1/6}$, so it is forgiving,
but a genuinely immobilized dye breaks the assumption rather than blurring it.
And the quantum yield of a dye **on a molecule** is not the catalogue value of
the free dye — local quenching is exactly what a donor-only lifetime measurement
reveals — so a curated $Q_D$ is a starting point, and the measured
$\tau_{D(0)}$ is the check on it.

Because the catalogue is incomplete, every quantity carries its provenance:
computed from spectra, read from a stored property, or absent. A quantity the
database cannot supply is left as the user set it rather than defaulted — a
calibration resting on a guessed quantum yield is worse than one that says it
does not know.

(concept-accurate-fret-summary)=
## Model summary

This is what **Accurate FRET** computes when **Calibrate** is pressed
(`chisurf/plugins/burst/accurate_fret/core.py`, `calibrate`; the estimators are
those of tttrlib).

**Assumptions.** Each burst is one molecule with a donor, an acceptor or both.
The four factors are the same for all bursts (or, with donor lifetimes, $\gamma$
is one number per FRET population). A doubly labelled molecule has one donor and
one acceptor. The further assumptions are listed under
[Assumptions worth stating](#assumptions-worth-stating).

**Equations as computed, in this order.**

1. Background: $F_{11} = I_{11} - b_{11}T$, $F_{22} = I_{22} - b_{22}T$,
   $I_{12} - b_{12}T$, with the rates $b$ in kHz and the duration $T$ of the
   burst in ms.
2. Leakage and direct excitation:
   $F_{12} = (I_{12} - b_{12}T) - \alpha F_{11} - \delta F_{22}$.
3. Detection: $E = F_{12}/(F_{12} + \gamma F_{11})$.
4. Excitation: $S = (\gamma F_{11} + F_{12})/(\gamma F_{11} + F_{12} + F_{22}/\beta)$.

$\alpha$ and $\delta$ are the ratios of the summed signals of the donor-only and
of the acceptor-only bursts. $\gamma$ and $\beta$ follow from the straight line
$1/S = \Omega + \Sigma E$ through the FRET populations, taken with $\gamma =
\beta = 1$: $\Omega = 1 + \beta\gamma$ and $\Sigma = \beta(1-\gamma)$, hence
$\gamma = (\Omega - 1)/(\Omega + \Sigma - 1)$ and $\beta = \Omega + \Sigma - 1$.
With donor lifetimes $\gamma$ can instead be the value that puts the populations
on the static FRET line. Classes and factors are computed in turn until the
factors stop changing.

**Names in the program.**

| Box | Name | Symbol | Unit | Meaning |
|---|---|---|---|---|
| **Channels** | **I_DD (donor)**, **I_DA (FRET)**, **I_AA (acceptor)** | $I_{11}$, $I_{12}$, $I_{22}$ | photons | columns of the burst table |
| | **Donor lifetime** | $\tau_{D(A)}$ | ns | column of the burst table, optional |
| **Photophysics** | **τ_D(0) (ns)**, **R_0 (Å)**, **Linker width (Å)** | $\tau_{D(0)}$, $R_0$, $\sigma$ | ns, Å, Å | for the FRET lines and the distances |
| **Background** | **Bg_G\|G (kHz)**, **Bg_R\|G (kHz)**, **Bg_R\|R (kHz)** | $b_{11}$, $b_{12}$, $b_{22}$ | kHz | rates of the three signals |
| **Procedure** | **Gamma from** | | | `es`: the line $1/S$ against $E$; `lifetime`: the static FRET line; `combined`: the mean of both; `auto`: the program chooses |
| | **Max FRET populations**, **Min bursts per population**, **Bootstrap resamples** | | 1 | 3, 20 and 50 at first |
| table of factors | **Factor** α, β, γ, δ with **Value**, **±**, **Determined by** | $\alpha$, $\beta$, $\gamma$, $\delta$ | 1 | the result |

**Objective.** The classes are a Gaussian mixture over $S$ (or over the declared
columns). No likelihood of the photons is maximised; the factors are moments of
the classes and a straight-line fit.

**Uncertainty.** The column **±** is the standard deviation of the factor over
the bootstrap resamples of the bursts. With an optics prior, value and
uncertainty are the precision-weighted combination given under
[From estimates to a posterior](#from-estimates-to-a-posterior). The error of
$E$ follows from the derivatives under [Error bars](#error-bars).

**Where it fails.** One FRET population does not determine $\gamma$ from the
line. A class with fewer bursts than **Min bursts per population** gives no
factor; the table then says *not identified; retained value*. $E$ has no
meaning for a burst without donor signal ($F_{11} \le 0$ and $F_{12} \le 0$);
the program writes 0 there.

**Checked.** 1800 simulated bursts (two FRET populations with $E$ = 0.25 and
0.75, 300 donor-only and 300 acceptor-only bursts, 80 to 300 photons each,
Poisson noise) with $\alpha$ = 0.08, $\beta$ = 0.8, $\gamma$ = 1.3, $\delta$ =
0.05. Mean of 12 simulations: $\alpha$ = 0.0800, $\beta$ = 0.802, $\gamma$ =
1.294, $\delta$ = 0.0493. The scatter between the simulations (0.0010, 0.0053,
0.0125, 0.0009) is what the column **±** states (0.0011, 0.0054, 0.0163,
0.0009). $\delta$ is 1.4 % low, 2.6 standard errors of its mean: 6 to 12 of
the 300 acceptor-only bursts are not assigned to their class. The populations
come out at $E$ = 0.250 and 0.748 with $S$ = 0.500. Per burst, $E$ and $S$ of
the program equal the equations above with the reported factors exactly.

## Assumptions worth stating

* **The reference populations are what they claim to be.** A donor-only gate
  contaminated by bleached acceptors inflates $\alpha$.
* **$\beta$ from $S = 0.5$ assumes 1:1 labelling.** It is a definition, not a
  measurement, and it never touches $E$.
* **The lifetime route assumes static populations** and a correct $\tau_{D(0)}$
  measured on a donor-only sample.
* **The linker width shapes the static line.** A wrong $\sigma$ tilts the
  lifetime-derived $\gamma$; 6 Å is typical for common dye linkers.
* **Backgrounds must be subtracted first** — they bias the low-efficiency
  populations most.
* **With PIE, the emission after the donor pulse has ended before the acceptor
  pulse.** At 40 MHz the acceptor pulse follows 12.5 ns after the donor pulse.
  Of a decay of 4 ns, $e^{-12.5/4}$ = 4.4 % of the photons arrive later. Those
  that the acceptor detector registers (sensitised acceptor emission, donor
  leakage) fall into the delayed window and are counted as $I_{AA}$, which
  lowers $S$ of the FRET populations and moves $\gamma$. At 20 MHz (25 ns) the
  share is 0.2 %.
* **Species-specific γ assumes static species.** A population off the static
  line because it is dynamic is indistinguishable, by the donor lifetime alone,
  from one with its own γ; compare the acceptor lifetimes.

The algorithms behind this page — the corrected E/S, the gating, the
estimators, the self-consistent iteration, the bootstrap, the propagated
errors and the species model — are tttrlib's (`tttrlib.auto_calibrate`,
`tttrlib.accurate_fret`), one implementation shared by ChiSurf and ndX.

## See also

- Fundamentals: {ref}`fundamentals-energy-transfer` (why a tabulated $R_0$ is not
  a constant of the dye pair) · {ref}`fundamentals-conventions` (the
  correction-factor letters, and how other papers assign them) ·
  {ref}`fundamentals-fluorophores` (the donor-only controls the corrections
  assume).
- Tools in ChiSurf: **Accurate FRET** (`chisurf/plugins/burst/accurate_fret/`) derives α, β, γ and δ from the burst populations themselves; **Burst Browser** (`chisurf/plugins/burst/burst_browser/`) is where the corrected columns are gated and inspected.

## References

- {cite}`hellenkamp2018` — the multi-laboratory benchmark.
- {cite}`lee2005` — the ALEX correction scheme and the 1/S-versus-E construction used here.
- {cite}`sisamakis2010` — the multiparameter detection scheme and the correction factors it rests on.
- {cite}`kalinin2010` — photon distribution analysis combined with lifetime, and what each adds.
- {cite}`barth2022` — the theory of FRET lines.
- {cite}`kalinin2010b` — excess E-distribution width from acceptor photophysics, not dynamics.
