---
type: Concept
title: 'Single-molecule FRET: burst analysis (E, S, corrections)'
description: Confocal single-molecule FRET watches one labelled molecule at a time as it diffuses through a tiny detection volume.
tags: [concepts, fret, smfret, bursts]
anchor: concept-smfret-bursts
---

(concept-smfret-bursts)=
# Single-molecule FRET: burst analysis (E, S, corrections)

Confocal single-molecule FRET watches one labelled molecule at a time as it
diffuses through a tiny detection volume. Each transit produces a short, bright
**burst** of photons. Burst analysis finds those bursts and turns each one's
photon counts into two per-molecule numbers: the **FRET efficiency** $E$
(a distance proxy) and, when the acceptor is directly excited, the
**stoichiometry** $S$ (the donor:acceptor labelling ratio). The catch is that the
counts as detected are biased by the optics and the dyes — four **correction
factors** remove those biases so $E$ becomes *accurate* and comparable across
instruments.

This page is the theory. For the step-by-step ChiSurf workflow see the guides
{doc}`/guides/13_burst_identification`, {doc}`/guides/14_multiparameter_es`,
{doc}`/guides/15_background_rates`, and the end-to-end
{doc}`/guides/27_alex_smfret_workflow`. Population gating and table selection
are described in {doc}`/guides/28_selecting_fret_populations`.

## One acquisition definition across the burst workflow

Detector routing, polarization, PIE windows, calibration and TAC corrections
describe the acquisition, not an analysis. The Burst Analysis hub keeps that
definition in its first step and shares it with Burst Selection, both MLE
steps, Background, IRF & Background, H2MM, Accurate FRET and Burst FCS; inside
the hub each of them shows it as a summary with a link back, and a tool opened
on its own keeps its own editor. A running analysis uses the definition it
started with; a change applies on the next run. See
{doc}`/guides/27_alex_smfret_workflow`.

## Finding bursts

A measurement is a long timestamp stream that is mostly background with
occasional bright bursts. The **sliding-window** search runs a window of $m$
consecutive photons along the stream and opens a burst where those $m$ photons
fall inside a time $T$, i.e. where the local count rate exceeds the threshold
$m/T$; it closes when the rate falls back {cite}`fries1998,nir2006`. The defaults are $m=10$, $T=0.5$ ms
(2 × 10⁴ s⁻¹) and a minimum burst size $L=20$. The threshold is one global rate,
so it should sit well above the background rate (estimated in
{doc}`/guides/15_background_rates`); a threshold defined as a multiple of the
background ($\approx 6\times$ in FRETBursts) is set by choosing $T$ accordingly.
Other searches (CUSUM, Kalman, BOCPD, max-tree, Bayesian blocks) are listed in
{doc}`/guides/13_burst_identification`.

The search can run on **all photons** (most sensitive) or demand a coincident
rate rise in several detector groups (the coincident search, which rejects
singly-labelled species early). A found burst is kept only if its total
size exceeds a minimum $L$; best practice is to search permissively ($L=m$) and
impose the real size cut afterward on the background-corrected size, as an
unbiased selection step. See {doc}`/guides/13_burst_identification`.

## The photon channels

Each burst's photons are sorted by **which laser was on** × **which detector**.
The general convention is $I_{ij}$ = photons from chromophore $j$ while
chromophore $i$ is excited. For a two-colour donor/acceptor pair, three counts
matter:

- $I_{DD}$ (detector `G|G`) — donor emission under donor excitation,
- $I_{DA}$ (detector `R|G`) — acceptor emission under donor excitation (the FRET signal),
- $I_{AA}$ (detector `R|R`) — acceptor emission under acceptor excitation.

ChiSurf names a detector `E|X`, emission colour | excitation colour (B, G, Y, R): `G|G` is
green emission under green excitation, `R|G` red emission under green excitation, `R|R` red
emission under red excitation. The burst-table columns carry these names, e.g.
`Number of Photons (G|G)`, `Tau (G|G)`, `S prompt R|G (kHz)`, `S delayed R|R (kHz)`; see
[Channel definition](../guides/87_channel_definition.md).

Single-laser FRET has only $I_{DD}$ and $I_{DA}$. The third channel needs
**alternating excitation** — µs-ALEX (acceptor laser switched on a microsecond
schedule) or **PIE** (pulsed interleaved excitation, separated by the TCSPC
micro-time). $I_{AA}$ is what makes $S$ measurable. See
{doc}`/guides/27_alex_smfret_workflow`.

## Raw observables

From the photon numbers of a burst, the two **uncorrected** quantities are

$$
E_\mathrm{PR} = \frac{I_{DA}}{I_{DD}+I_{DA}},
\qquad
S_\mathrm{PR} = \frac{I_{DD}+I_{DA}}{I_{DD}+I_{DA}+I_{AA}} .
$$

$E_\mathrm{PR}$ is the **proximity ratio** — it tracks distance but its value is
instrument-specific. $S_\mathrm{PR}$ is the fraction of photons from donor
excitation: FRET species sit near $S\approx0.5$, donor-only at $S\to1$,
acceptor-only at $S\to0$.

The first correction takes the background off each detector,
$F_{DD}=I_{DD}-B_{DD}\,t_b$ and $F_{AA}=I_{AA}-B_{AA}\,t_b$, with $t_b$ the duration
of the burst and $B$ the background count rate of the detector.
The backgrounds $B$ are estimated from the per-detector inter-photon times:
the exponential tail of their distribution is the background rate. The total
count divided by the measurement duration also includes the molecules and is
not the same quantity. The [background workflow](../guides/15_background_rates.md) shows
how to inspect the interval distribution and choose the fit window.

## The four correction factors

- **Leakage $\alpha$** — donor photons detected in the acceptor channel (spectral
  tail). Measured on a **donor-only** sample as
  $\alpha=(I_{DA}-B_{DA}\,t_b)/F_{DD}$; a few percent.
- **Direct excitation $\delta$** — the donor laser also excites the acceptor
  directly. Measured on an **acceptor-only** sample as
  $\delta=(I_{DA}-B_{DA}\,t_b)/F_{AA}$.

  Together these give the FRET-sensitized emission of the acceptor

  $$
  F_{DA} = (I_{DA}-B_{DA}\,t_b) - \alpha\,F_{DD} - \delta\,F_{AA}.
  $$

- **Detection factor $\gamma$** — donor and acceptor photons are not detected
  equally: different detection efficiencies $g_D,g_A$ and quantum yields
  $Q_D,Q_A$ of the dyes,

  $$
  \gamma = \frac{g_A\,Q_A}{g_D\,Q_D}.
  $$

  It balances a donor photon lost against an acceptor photon gained, giving the
  **accurate efficiency**

  $$
  \boxed{\;E = \frac{F_{DA}}{F_{DA} + \gamma\,F_{DD}}\;}
  $$

- **Excitation factor $\beta$** — the two lasers do not excite their dyes at
  the same rate. With $L_D$, $L_A$ the intensities of the donor and of the
  acceptor laser, and $\sigma_D$, $\sigma_A$ the absorption cross-sections of
  donor and acceptor at the wavelength of their own laser,
  $\beta = \dfrac{L_A\,\sigma_A}{L_D\,\sigma_D}$. It rescales
  the acceptor-excited channel in the **accurate stoichiometry**

  $$
  \boxed{\;S = \frac{\gamma F_{DD}+F_{DA}}{\gamma F_{DD}+F_{DA} + F_{AA}/\beta}\;}
  $$

  $\beta$ shifts only $S$; $\gamma$ shifts both.

Background subtraction and corrections can give burst-level estimates outside
$0\le E,S\le1$, particularly for small bursts. They are estimates, not
efficiencies to put into the Förster relation; the Burst Browser keeps them
unclipped and its gate ranges include them, so set population gates explicitly
({doc}`/guides/28_selecting_fret_populations`).

*Apply the full expression in one step.* Chaining single-factor corrections
(γ-only, then leakage-only, …) is **not** equal to the combined formula — it is
only approximate. See {doc}`/guides/14_multiparameter_es`.

## The E–S histogram and straightening the FRET line

Plotting every burst at its $(E, S)$ gives the 2-D **E–S histogram**. FRET
species form a horizontal band near $S\approx0.5$ (spread along $E$ resolving
conformational states); donor-only contamination sits at $S\to1$, acceptor-only
at $S\to0$. Gating the FRET band removes the singly-labelled corners.

Before the $\gamma$ and $\beta$ corrections the FRET species do **not** lie on a
horizontal line — $S$ drifts with $E$ because the detection imbalance changes the photon
budget as FRET moves photons from donor to acceptor. Take the signals after background,
leakage and direct excitation, and set $\gamma = \beta = 1$:
$E' = F_{DA}/(F_{DD}+F_{DA})$ and $S' = (F_{DD}+F_{DA})/(F_{DD}+F_{DA}+F_{AA})$.
The population centres then follow a straight line

$$
\frac{1}{S'} = \Omega + \Sigma\,E',
\qquad \Omega = 1+\beta\gamma, \quad \Sigma = \beta\,(1-\gamma),
$$

and fitting it across several FRET standards recovers the factors from the data,

$$
\gamma = \frac{\Omega-1}{\Omega+\Sigma-1},
\qquad
\beta = \Omega + \Sigma - 1
$$

({cite}`lee2005,hellenkamp2018`). Applying $\gamma$ and $\beta$ **straightens the
FRET line**: every species falls on the same horizontal $S\approx0.5$, and $E$ is
now accurate. It then maps to distance through Förster,
$E = 1/[1+(R/R_0)^6]$, i.e. $R = R_0\,(1/E - 1)^{1/6}$.

## How precise is one burst?

A burst is a *small* photon sample, so even a perfectly static molecule gives a
distribution of $E$, not a value. Treating the acceptor count as binomial, the
shot-noise standard deviation of a single burst's efficiency is

$$
\sigma_E = \sqrt{\frac{E\,(1-E)}{N}},
$$

with $N = I_{DD}+I_{DA}$ the burst size. For a typical $N = 50$ photons at
$E = 0.5$ that is $\sigma_E = 0.071$ — so a **single burst** locates $E$ only to
about $\pm0.07$, and a FRET histogram peak has an intrinsic width of roughly that
even with no heterogeneity at all. Two states are therefore only resolvable as
separate peaks when they differ by more than ~$2\sigma_E$; closer states merge
into one broadened peak, which is exactly the situation that
{doc}`BVA </guides/08_burst_variance_analysis>`,
{doc}`PDA </guides/11_pda2c>` and {doc}`H2MM </guides/19_h2mm_hidden_markov>` exist
to resolve. The *mean* of a population is far better determined — it improves as
$\sigma_E/\sqrt{n_\text{bursts}}$ — which is why population centres are quoted,
not individual bursts.

The distance conversion is steeply non-linear, and that cuts both ways. From
$R = R_0 (1/E - 1)^{1/6}$,

$$
\frac{\mathrm{d}R}{R} = -\frac{1}{6}\,\frac{\mathrm{d}E}{E\,(1-E)} .
$$

Near $E = 0.5$ the prefactor is smallest, so precision in $R$ is best there: a $\pm0.07$
uncertainty in $E$ maps to about $\pm5\%$ in distance. Near the ends it degrades sharply
— at $E = 0.95$ the same $\pm0.07$ in $E$ is, to first order, $\pm25\%$ in $R$, and its
upper end, $E = 1.02$, has no distance at all. In practice
smFRET reports distances reliably only over roughly $0.6\,R_0$ to $1.6\,R_0$
{cite}`hellenkamp2018`; with a typical $R_0 \approx 50$ Å that is about 30–80 Å. Outside
that window the measurement says "much closer than $R_0$" or "much further", and no
amount of averaging fixes it.

## Accuracy: what limits the absolute numbers

Precision (above) and accuracy are different problems. The corrections make $E$
comparable between instruments, but several systematic terms remain:

- **$\gamma$ dominates the error budget.** It multiplies the donor channel directly, so
  a 10 % error in $\gamma$ shifts $E$ by up to 0.025 (at $E = 0.5$) — more than the
  statistical error on a well-sampled population. It also depends on the *acceptor*
  quantum yield, which can change with conformation, so a $\gamma$ determined on one
  state is not automatically right for another.
- **$R_0$ carries its own uncertainty**, chiefly through the donor quantum yield,
  the spectral overlap integral, and the orientation factor $\kappa^2$.
  The usual $\kappa^2 = 2/3$ assumes both dyes rotate freely and isotropically on
  the fluorescence timescale — check it with the dyes' anisotropies
  ({ref}`concept-anisotropy`) rather than assuming it. Because $R \propto
  R_0$, an error in $R_0$ scales *every* distance.
- **Dye artefacts.** A dye that sticks to the biomolecule has a reduced,
  position-dependent quantum yield and restricted mobility, violating both the
  $\gamma$ and $\kappa^2$ assumptions at once. Acceptor blinking creates
  apparent low-FRET states.
- **What is actually measured is a dye-to-dye distance**, not a residue-to-residue
  one — the linkers are long enough that the difference matters. Converting to a
  structural restraint needs the accessible-volume treatment
  ({ref}`concept-accessible-volume`).
- **Averaging is non-linear.** A molecule exchanging between states during a burst
  reports (for $\gamma = 1$) the time-weighted mean of the states' efficiencies,
  and because $E$ is a steep function of $R$ that mean does not convert to the
  mean distance. Reading a mid-range $E$ as "one conformation at an intermediate
  distance" is the classic misinterpretation — this is why the static/dynamic
  tests matter before any structural interpretation.

The multi-laboratory benchmark study {cite}`hellenkamp2018` puts numbers on this: with a
carefully executed protocol the laboratories agree on $E$ with a standard deviation of
0.02–0.05, an uncertainty of the distance below 5 % (a few ångström) — but that is the
*best* case, on standards chosen to avoid the dye artefacts above.

(concept-smfret-bursts-summary)=
## Model summary

This is what the burst search and the burst table compute: tttrlib's
`sliding_window` search, called from **Burst Selection**, and the columns the
E–S plots read.

**Assumptions.** A burst is one molecule. The background is constant in time.
The state of the molecule does not change during the burst. The factors
$\alpha$, $\beta$, $\gamma$, $\delta$ are the same for all bursts.

**Equations as computed.**

1. Search. Photon $i$ opens a window of $m$ photons. The window passes when
   $t_{i+m-1} - t_i \le T$. A burst is a run of passing windows, from the first
   photon of its first window to the last photon of its last window. It is kept
   when it has at least $L$ photons.
2. Uncorrected values, from the photon numbers of the burst:
   $E_\mathrm{PR} = I_{DA}/(I_{DD} + I_{DA})$ and
   $S_\mathrm{PR} = (I_{DD} + I_{DA})/(I_{DD} + I_{DA} + I_{AA})$.
3. Corrected values: background, then $\alpha$ and $\delta$, then $\gamma$ and
   $\beta$, as in the {ref}`summary of accurate FRET <concept-accurate-fret-summary>`.
4. Shot noise of one burst: $\sigma_E = \sqrt{E(1-E)/N}$ with
   $N = I_{DD} + I_{DA}$.

**Names in the program.**

| Name | Symbol | Unit | Meaning |
|---|---|---|---|
| **Min photons (L)** | $L$ | photons | smallest burst kept; 20 at first |
| **Photons per window** | $m$ | photons | photons of one window; 10 at first |
| **Window duration (T)** | $T$ | ms | longest time the $m$ photons may take; 0.5 at first (the command line takes it in seconds) |
| `First Photon`, `Last Photon` | | index | first and last photon of the burst in the stream |
| `Duration (ms)`, `Number of Photons`, `Count Rate (KHz)` | | ms, photons, kHz | of all photons of the burst |
| `Number of Photons (G\|G)`, `(R\|G)`, `(R\|R)` | $I_{DD}$, $I_{DA}$, $I_{AA}$ | photons | per detector `E\|X` |
| `Proximity Ratio`, `Stoichiometry` | $E_\mathrm{PR}$, $S_\mathrm{PR}$ | 1 | uncorrected |
| `FRET efficiency (accurate)`, `Stoichiometry (accurate)` | $E$, $S$ | 1 | corrected |

**Objective and uncertainty.** Nothing is fitted. The search is a threshold on
the count rate, $m/T$. The uncertainty of one burst is its shot noise; the
uncertainty of the mean of a population is the standard deviation of its
bursts divided by $\sqrt{n_\text{bursts}}$.

**Where it fails.** One threshold for the whole measurement does not separate a
dim from a bright species. Two bursts found one after the other can share up
to $m - 2$ photons, because a new run of windows may begin before the last
photon of the previous burst; bursts that follow each other closely are joined
by **Burst Fusion** ({doc}`/guides/58_burst_fusion`). Two molecules
in the focus at the same time give one burst with a mixed ratio
({ref}`concept-burst-cleanup`). The shot-noise formula leaves out the
background.

**Checked.** A simulated ALEX measurement of 20 s (190 089 photons): the rule
above gives the same bursts as the program for four settings of $L$, $m$, $T$
(491 bursts at 20, 10, 0.5 ms). At these settings 3 of the 491 bursts share
photons with the burst before, 9 photons of 132 979. The proximity ratio of the
program equals $I_{DA}/(I_{DD} + I_{DA})$ for every burst. For the two
static species ($E$ = 0.25 and 0.75; 179 and 170 bursts of 149 and 137 photons
on average) the ratio scatters by 1.06 and 0.97 times $\sigma_E$ when the 18
and 7 bursts further than 3 $\sigma_E$ from the median are left out, and by 2.4
and 1.9 times with them: these are the bursts with two molecules. A binomial
sample of $N$ = 50 at $E$ = 0.5 has a standard deviation of 0.0708; the formula
gives 0.0707.

## References

- {cite}`foerster1948` — the mechanism the efficiency is a measure of.
- {cite}`kapanidis2004` — alternating excitation, which is what makes $S$ (and
  therefore the sorting above) possible at all.
- {cite}`lee2005` — the correction algebra on this page, and the E-S line whose
  slope and intercept give $\gamma$ and $\beta$.
- {cite}`hellenkamp2018` — the multi-laboratory benchmark: the reference
  protocol, the correction conventions ChiSurf follows, and how accurate an
  inter-laboratory $E$ actually is.
- {cite}`eggeling2001` — burst selection and the multiparameter analysis the
  E-S histogram sits inside.
- {cite}`fries1998` — bursts found in the photon stream from the times between
  the photons, the origin of the sliding-window search.
- {cite}`nir2006` — the search with $m$ photons within a time $T$ and a smallest
  burst size $L$, on all photons or on two channels together; the shot-noise
  width of a proximity-ratio histogram.

## See also

- Fundamentals: {ref}`fundamentals-photon-statistics` (the shot-noise width of a
  per-burst efficiency) · {ref}`fundamentals-quenching` (bleaching and blinking
  inside a burst).
- Guides: {doc}`/guides/13_burst_identification` · {doc}`/guides/14_multiparameter_es`
  · {doc}`/guides/15_background_rates` · {doc}`/guides/27_alex_smfret_workflow`.
- Implementation: per-burst E/S in tttrlib (`tttrlib.corrected_es`, the accurate-FRET kernels shared with ndX);
  three-cube correction forwarded in
  {src}`chisurf/core/fluorescence/crosstalk.py`; calibration
  factors {src}`chisurf/core/fluorescence/fret/calibration.py`; burst search
  {src}`chisurf/core/fluorescence/burst/tttrlib_search.py#search`; background
  estimation
  {src}`chisurf/core/fluorescence/burst/background.py#estimate_background_from_interphoton_times`; burst plugins
  `chisurf/plugins/burst/`.
- Tools in ChiSurf: **Burst Background Estimation** (`chisurf/plugins/burst/burst_background/`) for the rates the corrections subtract, **Burst IRF & Background** (`chisurf/plugins/burst/burst_irf_bg/`) for the per-detector IRF taken from the same file, and the **Burst Browser** (`chisurf/plugins/burst/burst_browser/`) for gating what comes out.

Tools: Burst Selection (`chisurf/plugins/burst/burst_selection/`), BID→Analysis
(`chisurf/plugins/burst/bid_to_analysis/`).
