---
type: Concept
title: Three-colour PDA (PDA3c)
description: 'Three-colour photon distribution analysis: the forward model for two simultaneous FRET pairs, and what a third label buys over a two-colour measurement.'
tags: [concepts, pda, photons, fret]
anchor: concept-pda3c
---

(concept-pda3c)=
# Three-colour PDA (PDA3c)

:::{note}
The literature calls the method **tcPDA** {cite}`barth2019`. ChiSurf names it
`PDA3c`, as it names the two-colour method `PDA2c`, so the colour count reads
the same way in every spelling — module (`pda3c`), class (`Pda3cModel`) and
prose.
:::

Two-colour FRET measures one distance per molecule. Label three sites and you
measure three — **in the same molecule, at the same moment**. That is the only
way to distinguish a protein that breathes along one coordinate from one whose
three regions move independently: three separate two-colour experiments give
three *marginal* distributions and can never say whether the distances move
together, because the joint distribution was never observed.

Three-colour photon distribution analysis extracts those distances, and their
**correlations**, from the shot-noise-broadened photon statistics of individual
bursts. It is the three-colour counterpart of {doc}`PDA <pda2c>`, and it shares
that page's central idea — the noise is computed, not fitted — but almost
nothing of its machinery.

For the workflow in ChiSurf, see the guide {doc}`/guides/42_pda3c`.

## Three dyes, three distances, coupled pathways

Call the dyes blue (B), green (G) and red (R) in order of increasing wavelength,
with inter-dye distances $R_{BG}$, $R_{BR}$, $R_{GR}$ and their own Förster
radii. Two things make this more than three two-colour experiments stacked.

**The pathways compete.** An excited blue dye can transfer to green *or* to red,
and both are rates out of the same excited state, so they share a denominator.
With $x_{ij} = (R_{0,ij}/R_{ij})^6$,

$$
E_{BG} = \frac{x_{BG}}{1 + x_{BG} + x_{BR}},
\qquad
E_{BR} = \frac{x_{BR}}{1 + x_{BG} + x_{BR}}.
$$

Opening a B→R pathway therefore *reduces* transfer to green even though
$R_{BG}$ has not moved. This is the standard trap: reading an ordinary
two-colour formula off the blue–green pair of a three-colour construct
overestimates that distance, and it does so in the direction that mimics the
molecule getting longer.

**The pathways cascade.** Energy delivered to green may continue to red, so the
dye that finally emits is

$$
P(B) = 1 - E_{BG} - E_{BR},
\quad
P(G) = E_{BG}(1 - E_{GR}),
\quad
P(R) = E_{BR} + E_{BG}E_{GR}.
$$

The red channel is fed by **two distinguishable routes** — direct $B \to R$
transfer and the two-step $B \to G \to R$ relay. That redundancy is exactly why
three distances are identifiable from count statistics at all: without it, the
red counts could be explained by either distance alone.

Under green (PIE/ALEX) excitation the blue dye is a spectator and the system is
ordinary two-colour, $P(G) = 1 - E_{GR}$, $P(R) = E_{GR}$. Because $R_{GR}$
appears in *both* excitation periods, the two halves of a burst constrain each
other.

## What a burst looks like

A burst under alternating excitation carries five photon counts (the counted
photons, background included):

| symbol | excitation → detection |
| --- | --- |
| $S_{BB}$ | blue → blue |
| $S_{BG}$ | blue → green |
| $S_{BR}$ | blue → red |
| $S_{GG}$ | green → green |
| $S_{GR}$ | green → red |

Under blue excitation a photon lands in one of three channels, so the counts
follow a **trinomial** distribution; under green excitation only two channels
are open, so a **binomial** one. Each channel additionally collects
uncorrelated Poisson background, and the burst likelihood is the product of the
two partitions, marginalised over how many of the observed counts were
background:

$$
L(S \mid p, B) = \sum_{b \le S}
   \Big[\prod_c \mathrm{Pois}(b_c; B_c)\Big]\,
   \mathrm{Multinom}(S - b;\, p).
$$

Here $S$ stands for the counts of the channels $c$, $b_c$ for the background
photons among them and $B_c$ for the mean background of a channel per burst.

This is where PDA3c departs from two-colour PDA in kind, not degree. Two-colour
PDA builds an **S1S2 count matrix** and fits a one-dimensional projection of it;
PDA3c fits the **per-burst likelihood** directly. There is no histogram to
convolve, and correspondingly no photon-number distribution to supply — the
likelihood conditions on each burst's own size.

## Excitation, transfer, emission

ChiSurf expresses the instrument as three matrices, composed left to right:

$$
p(\text{laser }\ell) \;\propto\;
   \underbrace{X_{\ell,\cdot}}_{\text{excitation}}\;
   \underbrace{T(R)}_{\text{transfer}}\;
   \underbrace{M}_{\text{emission}}
$$

| matrix | shape | meaning |
| --- | --- | --- |
| excitation | (lasers, dyes) | how a laser pulse distributes its excitation. **Rows sum to one** |
| transfer | (dyes, dyes) | excitation on dye *i* finally emitted by dye *j*; from the distances |
| emission | (dyes, channels) | photon from dye *d* counted in channel *c* |

The row-normalisation of the excitation matrix is not cosmetic. A laser pulse
excites **exactly one** dye, so direct excitation of the redder dyes
*partitions* the excitation rather than adding to it. Treating it as extra
weight leaves the donor's share at one, and because the channel probabilities
are normalised afterwards the error is invisible at zero direct excitation and
grows with it — a silent bias in precisely the correction meant to remove one.

The excitation and emission matrices are the same two objects ChiSurf's
light-path simulator produces, so a simulated optical path can be used directly
instead of hand-entered correction factors. The familiar scalars
($\gamma$, crosstalk, direct excitation) are the same information in a
lower-triangular form.

## Correlated distance distributions

A species is a **trivariate Gaussian** over $(R_{GR}, R_{BG}, R_{BR})$ with a
full covariance matrix. The off-diagonal entries are the point of the method: a
positive $\rho(R_{GR}, R_{BG})$ says the two distances grow and shrink together,
which is what a single conformational coordinate looks like; independent widths
say they do not.

Two practical notes. The covariance is parameterised internally by a Cholesky
factor, so a fit cannot step outside the positive-definite cone — an invalid
covariance is not a distribution, and an optimiser will find one within a step
or two if allowed. And the species is integrated by **Gauss–Hermite
quadrature** on the transformed coordinates rather than a uniform grid, because
the species *is* Gaussian.

**Nodes / axis** (panel **Quadrature**) is 11 at first, which makes 1331 points
per species. A saved project keeps the number it was saved with; older projects
have 5. Five nodes lie 1.4 widths apart. For narrow distributions that is
enough: with widths of 3 Å and about 100 photons per burst, $\chi^2_r$ at the
true values is the same to three digits for 5, 7, 11, 15 and 21 nodes. For
widths of 6 Å it is 2.301 with 5 nodes, 2.276 with 7 and 2.271 from 11 on, and
the width with the lowest $\chi^2_r$ is 5.4 Å with 5 nodes and 5.7 Å with 11.
For widths of 8 Å and 250 photons per burst 11 nodes are not enough:
$\chi^2_r$ at the true values still falls from 3.52 with 11 nodes to 3.41 with
15 and 3.34 with 21, and the width with the lowest $\chi^2_r$ is 6.0 Å with 5
nodes and 6.8 Å with 11. For bright bursts or wide distributions raise
**Nodes / axis** until the result no longer changes.
The price is time: a fit of 2000 bursts with six free parameters took about ten
minutes on one processor core with 11 nodes.

## Corrections that change what a species contributes

**Stochastic labelling** is a permutation, not a dropout. When the two labelling
sites are chemically equivalent, green and red land on either one, so a fraction
of molecules carries the mirror geometry: $R_{BG}$ and $R_{BR}$ exchanged, with
$R_{GR}$ untouched — it is the distance *between* the two swapped dyes. The
correlations with $R_{GR}$ trade places for the same reason.

Being a permutation and not a state has a consequence for the dynamics below: a
molecule keeps its labels for its lifetime, so the mirror populations are the
same states seen under the other labelling rather than states of their own. The
exchange is therefore evaluated once per labelling — over the intended species,
and over their mirrors — and the two are mixed by the labelling fraction. That
is exact, since labelling and conformation are independent.

**Brightness** follows from the optics. Energy transfer moves photons between channels
whose detection efficiencies differ, so a high-FRET species can be genuinely dimmer and
produce smaller bursts. Ignoring that over-weights it — it is credited the same
amplitude while contributing fewer photons — so with **Correct for species
brightness** on (it is off at first) each species gets its own burst-size
distribution, stretched by a brightness derived from its distances rather than
fitted. The correction for the mirror geometry above is the switch **Correct for
swapped labels**, also off at first.

## Dynamics

If a molecule interconverts *during* the burst, what is observed is a **time
average**. For two states the distribution of the time fraction spent in state 1
is available exactly, including the two boundary atoms — molecules that never
switched, which are finite-probability events rather than density and which
carry the entire static limit.

Beyond two states there is no closed form. The two-colour models keep the first two
moments of the time-averaged observable, which *are* exact for any rate matrix
{cite}`gopich2010`, and match a shape to them. The variance carries the physics,

$$
\sigma^2_{\bar x}(T) = \frac{2}{T^2}\int_0^T (T-t)\,C(t)\,dt,
$$

whose per-mode factor $\frac{2}{(\lambda T)^2}(e^{\lambda T} - 1 - \lambda T)$
is 1 in the slow limit (states resolved, full static heterogeneity) and falls as
$2/|\lambda|T$ in the fast one (motional narrowing). The intermediate regime —
counts filling in *between* the static peaks, where neither limit puts anything
— is the dynamic signal.

The approximation agrees with exact sampling to about 1% once there is more
than a transition or two per observation window. It degrades as exchange slows,
because well-separated states give a multi-modal distribution that a
two-moment match cannot follow — but slow exchange means the states are
*resolved*, and a static multi-species fit describes that case directly.

**Three colours do not use it.** A two-moment match is enough for a *scalar* observable,
which is what a two-colour burst averages: its two moments are exact and only the shape
is approximated. A three-colour burst needs a whole probability vector, and building one
from independently matched per-channel marginals imposes a dependence the moments say
nothing about: pairing the channels by quantile makes them perfectly correlated, whereas
they are physically *anti*-correlated — time spent in a high-FRET state raises one
channel and lowers another. The two routes then agree on the mean vector to $10^{-4}$
and disagree on the likelihood by 5%, which is the joint being wrong rather than the
marginals.

**Two states** take the exact law of the occupation time. A molecule that never
switches during the window (weight $\pi_i e^{-k_i T}$) is a static molecule of its
state. One that switches spends the share $f$ of the window in state 1, and its
photons follow $f\,p(R_1) + (1-f)\,p(R_2)$. This is averaged over the law of $f$
and over the distances of both states, with 4096 points that each keep their
distances and their quantile of $f$, so $\chi^2$ is smooth in the rates. With all
rates at zero the result is the static mixture.

**Three and more states** have no closed law. Their occupation times are sampled:
600 windows from a continuous-time Markov chain that starts from the equilibrium
populations, with a fixed seed so that the objective is deterministic. The time
spent in each state is accumulated, not sampled at intervals, so a state that is
entered and left within the window is counted. Before the mixing each state is
reduced to its mean channel probabilities; the width of its distances is then
missing in the switching bursts (see below). Above 500 transitions per window the
equilibrium populations are used.

## Fitting a scheme, and what a fitted rate is worth

The exchange scheme is a matrix of ordinary fitting parameters, one state per
distance population: $k_{ij}$ is the rate from state $i$ to state $j$ in Hz, and
every off-diagonal entry can be freed, fixed or linked. The *topology* is
therefore data rather than a mode — a linear chain is the fully connected scheme
with the long-range rates fixed at zero, rates that share a value are a link between two
parameters, and leaving every rate at zero means "no scheme", which keeps the
static mixture. Because the rates are absolute, $T_{\text{window}}$ must match
how the data was segmented.

**Two exchanging states give rates within their error bars.** On bursts of 60 and
50 photons simulated by an independent route (distances of every state drawn for
each burst, occupation times sampled, photons split multinomially), rates of 200
and 300 s⁻¹ in a window of 2 ms come back as 204 ± 11 and 304 ± 17 s⁻¹.

**With three or more states a fitted rate is an exchange timescale, not a rate
measurement.** Each state is reduced to its distance-averaged probability vector
before the occupation times mix them, so the spread of the distances within a
state adds to the predicted width differently than it does in real bursts. The
rates come out too fast by some tens of percent, whatever the number of sampled
windows. Orders of magnitude and comparisons between conditions are sound; the
absolute value is biased high.

## Reading a fit

A single species with small widths and correlations near zero: three rigid,
independent distances. Large widths with a strong positive correlation: one
coordinate along which the whole construct expands and contracts. Two species
that a dynamic fit prefers over a static mixture: interconversion, with the
exchange rate readable from the fill-in between the peaks.

Because the objective is a likelihood rather than a histogram $\chi^2$, the
reported $\chi^2_r$ here is a **relative** measure. For the true parameters it is
above one — the saturated reference has three free cells per burst and the
per-cell counts are far too small for the usual deviance asymptotics — and it
grows with the photons per burst and with the widths of the distances: 1.33, 1.60
and 1.91 for 50, 105 and 210 photons per burst at widths of 3 Å, and 2.27 for 105
photons at widths of 6 Å. It does not depend on the number of bursts. Use it to
compare fits of the same data, not to decide in absolute terms whether a model is
adequate; for that, use the error surfaces or a parametric bootstrap.

(concept-pda3c-summary)=
## Model summary

The fit model **PDA3c (three-colour)** scores every burst by its five photon
counts. It is computed by {src}`chisurf/core/models/pda3c/pda3c.py` with the
functions of `chisurf/core/fluorescence/pda3c/`.

**Assumptions.**

1. A burst has $N_B = S_{BB}+S_{BG}+S_{BR}$ photons after blue excitation and
   $N_G = S_{GG}+S_{GR}$ after green excitation. Both numbers are taken as
   given; only the split over the channels is modelled.
2. Every photon chooses its channel independently with probabilities that
   depend on the three distances of the molecule during the burst.
3. The distances of a species follow a trivariate normal distribution and do
   not change during a burst, unless **Two exchanging states** or a rate scheme
   is used.
4. Each channel holds a Poisson distributed number of background photons with
   one mean for all bursts (`BG(bb)`, ..., `BG(gr)`, photons per burst).

**Equations as computed.** With $x_{ij} = (R_{0,ij}/R_{ij})^6$ and the
efficiencies and emission probabilities of the first section, the transfer matrix
$T(R)$ has the rows $(1-E_{BG}-E_{BR},\; E_{BG}(1-E_{GR}),\; E_{BR}+E_{BG}E_{GR})$,
$(0,\; 1-E_{GR},\; E_{GR})$ and $(0, 0, 1)$. The channel probabilities after
laser $\ell$ are the normalised row $X_\ell\,T(R)\,M$ with

$$
X = \begin{pmatrix} 1-de_{BG}-de_{BR} & de_{BG} & de_{BR} \\ 0 & 1-de_{GR} & de_{GR} \end{pmatrix},
\qquad
M = \begin{pmatrix} 1 & ct_{BG} & ct_{BR} \\ 0 & \gamma_{BG} & \gamma_{BG}\,ct_{GR} \\ 0 & 0 & \gamma_{BR} \end{pmatrix};
$$

after green excitation only the green and the red channel count. The likelihood
of a burst is the background sum of the section *What a burst looks like* for
both lasers, averaged over the distances of each species with **Nodes / axis**
Gauss–Hermite nodes per distance, and summed over the species with their
amplitudes.

**Names in the program.**

| Shown | Panel | Unit | Meaning |
| --- | --- | --- | --- |
| `A(1)` | **Distance populations** | 1 | amplitude of species 1 |
| `RGR(1)`, `RBG(1)`, `RBR(1)` | **Distance populations** | Å | mean distances |
| `sGR(1)`, `sBG(1)`, `sBR(1)` | **Distance populations** | Å | widths (standard deviations) |
| `rhoGR-BG(1)`, `rhoGR-BR(1)`, `rhoBG-BR(1)` | **Distance correlations** | 1 | correlation coefficients, fixed at 0 at first |
| `R0(BG)`, `R0(BR)`, `R0(GR)` | **Instrument / corrections** | Å | Förster radii |
| `ct(BG)`, `ct(BR)`, `ct(GR)` | **Instrument / corrections** | 1 | crosstalk |
| `gamma(BG)`, `gamma(BR)` | **Instrument / corrections** | 1 | detection efficiency times quantum yield, relative to blue |
| `de(BG)`, `de(BR)`, `de(GR)` | **Instrument / corrections** | 1 | direct excitation |
| `BG(bb)`, `BG(bg)`, `BG(br)`, `BG(gg)`, `BG(gr)` | **Instrument / corrections** | photons per burst | mean background |
| `F(labeling)` | **Instrument / corrections** | 1 | share of molecules with the intended labelling |
| `T(window)` | **Exchange (dynamic)** | s | duration of a burst, 0.002 at first |
| `K(ex)` | **Exchange (dynamic)** | 1 | $(k_{12}+k_{21})\,T$ for **Two exchanging states** without a rate scheme |
| `k1_2`, `k2_1`, ... | **Exchange (dynamic)** | s⁻¹ | rate from state 1 to state 2, and so on |
| **Nodes / axis**, **Weight cutoff** | **Quadrature** | | nodes per distance (11); nodes of lower weight are left out (10⁻⁶) |

**Objective and uncertainty.** The fit minimises the deviance $2\sum_b
[\ln L_b^{\text{sat}} - \ln L_b]$, where $L_b^{\text{sat}}$ is the multinomial
likelihood of burst $b$ with its own count ratios as probabilities. $\chi^2_r$
is the deviance divided by three times the number of bursts minus the number of
free parameters. Intervals come from the support-plane scan with the
likelihood-ratio level ($\Delta$ = 6.63 for 99 %) or from sampling; see
{doc}`parameter_uncertainty`.

**Where it fails.**

- One mean background per channel stands for all bursts. Bursts of very
  different duration have different background; long bursts are then
  under-corrected.
- One window `T(window)` stands for all bursts in an exchange fit.
- Three and more exchanging states: rates too fast by some tens of percent.
- $R_{BR}$ is the least determined distance, because blue-to-red transfer is the
  weakest pathway and the relay over green also feeds the red channel.
- $\chi^2_r$ is not near one for a right model (see *Reading a fit*).

**Checked.** With bursts simulated for this page from the equations above (60
blue and 45 green photons on average, crosstalk, $\gamma$, direct excitation and
background all different from their neutral values): the channel probabilities of
the program equal $X\,T\,M$ within $10^{-16}$, and the likelihood of single
bursts with background equals the sum over the background counts written out,
within $10^{-13}$. For distances of 55, 45 and 60 Å
with widths of 3 Å, 2000 bursts and 11 nodes the fit returns 55.01, 44.88 and
59.90 Å and widths of 2.88, 2.83 and 2.59 Å. The same bursts fitted with all
backgrounds set to 0, where the true means were 0.3 to 0.8 photons per burst,
give 54.95, 44.95 and 60.33 Å. The worked run of the guide returns 51.99, 46.11
and 67.24 Å for 52, 46 and 68 Å, a correlation of +0.793 for 0.8 and of +0.037
for a sample without correlation.

## References

- {cite}`gopich2010` — the moments of the time-averaged efficiency used for dynamics.
- {cite}`antonik2006` — two-colour PDA, the foundation.
- {cite}`kalinin2008` — several molecular states in one PDA fit.
- {cite}`kalinin2010` — dynamic PDA: exchange during a burst, and how the histogram reports it.
- {cite}`barth2019` — three-colour PDA, the extension this page describes.

## See also

- {doc}`PDA <pda2c>` — the two-colour method this generalises.
- {doc}`Accurate FRET <accurate_fret>` — the correction factors.
- {doc}`Parameter uncertainty <parameter_uncertainty>` — error surfaces.
- Guide: {doc}`/guides/42_pda3c`.
