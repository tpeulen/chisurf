---
type: Concept
title: Lifetime distributions and maximum entropy
description: A multi-exponential fit answers "which two or three lifetimes?" — a question that presupposes there are two or three.
tags: [concepts, tcspc, lifetime, fitting]
anchor: concept-maximum-entropy
---

(concept-maximum-entropy)=
# Lifetime distributions and maximum entropy

A multi-exponential fit answers "which two or three lifetimes?" — a question
that presupposes there are two or three. Many samples do not have discrete
states: a dye sampling a continuum of environments, a quencher at a range of
distances, or a disordered chain produce a *distribution* of decay times, and
forcing a sum of exponentials onto one returns components that fit well and mean
nothing.

Maximum entropy fits the distribution instead. This page covers what it
regularizes, how the regularization weight is chosen, and — the part that
decides whether a result is publishable — what a MEM distribution can and cannot
claim. The decay model it sits on is {ref}`concept-tcspc-lifetime`; the
statistics are in {ref}`fundamentals-photon-statistics`.

## The problem: the inversion is ill-posed

Write the decay as a continuous superposition over a lifetime grid,

$$
I(t) = \int p(\tau)\, e^{-t/\tau}\, \mathrm{d}\tau ,
$$

reconvolved with the instrument response as usual. Recovering $p(\tau)$ from
$I(t)$ is an inverse Laplace transform, and it is **ill-posed**
{cite}`istratov1999`: arbitrarily
different $p(\tau)$ produce decays that differ by less than the photon noise.
Discretizing onto a grid does not fix this — it turns it into a linear system
whose least-squares solution is wildly oscillatory, with spikes and negative
excursions that shift when a single count changes.

Two responses are possible. Reduce the number of parameters until the problem is
determined, which is what a two- or three-exponential fit does at the cost of
assuming the answer's form. Or keep the grid and add a criterion that selects
one solution from the many that fit — which is regularization. MEM was brought
to fluorescence decays for exactly this reason {cite}`livesey1987`
{cite}`brochon1994`.

## Entropy as the criterion

MEM selects the distribution that fits the data *and* is otherwise as
uninformative as possible {cite}`jaynes1957`. "Uninformative" is made precise
by the Skilling–Gull entropy relative to a prior $m(\tau)$ {cite}`gull1984`:

$$
S = \sum_i \left[ p_i - m_i - p_i \ln\frac{p_i}{m_i} \right] .
$$

The $p_i$ in this entropy are the solver’s dimensionless amplitudes. Exported
values are coefficients of the unscaled decay basis, so they do not sum to one;
the **Amplitude** axis of the tool shows those coefficients, not probabilities.
The two differ by one factor for all grid points: the counts above background
and scatter in the fit range, times the number of grid points, divided by the
sum of all basis decays in the fit range. With this factor a uniform
distribution of amplitude $1/n$ carries the measured counts.

$S$ is maximal when $p = m$ and falls as $p$ develops structure. The fit
minimizes

$$
Q = \chi^2 - \tfrac{1}{2}\,\nu\,S ,
$$

so $\nu$ buys smoothness with goodness of fit. In the program $\chi^2$ is the
sum of the squared weighted residuals divided by the number of fitted channels
$M$, not by the degrees of freedom; the weight of a channel is
$1/\max(\text{counts}, 1)$. $Q$ is minimized by the
Skilling–Bryan iteration {cite}`skilling1984`
({src}`chisurf/plugins/fluorescence_decay/maxent_decay/core/solver.py#solve_lifetime_mem`).

Three properties follow, and they are the reason entropy is used rather than,
say, a curvature penalty:

- **Positivity is automatic.** $\ln(p_i/m_i)$ is undefined for $p_i \le 0$, so
  the solution cannot go negative. A negative amplitude in a decay distribution
  is unphysical and a curvature penalty does not forbid it.
- **Structure must be paid for.** Every peak costs entropy, so a feature appears
  only when the data insist on it. This is the sense in which MEM is the
  *least committal* answer consistent with the measurement.
- **The prior is explicit.** $m(\tau)$ is what you get where the data say
  nothing. A flat $m$ is the usual choice and means "no preference across the
  grid"; the grid itself is a prior too, and a logarithmically spaced grid says
  something different from a linear one.

To see what the regularization suppresses, run once with the smallest $\nu$
the field takes ($10^{-8}$). The result is not a better fit to compare against:
it breaks into narrow peaks whose positions change with the noise.

```{figure} /guides/figures/maxent_nu.png
:alt: MEM lifetime distributions at three regularization weights
:width: 100%

One broad distribution (dashed), recovered at three values of $\nu$ from the
decay on the right — which all three fit. The under-regularized solution
(orange) has the **best** $\chi^2_r$ of the three and splits the truth into two
sharp peaks that are not there. This is why $\nu$ cannot be chosen by goodness
of fit: the wrong answer fits better. Over-regularized (blue), $\chi^2_r$ has
risen to 2.98 and the distribution is visibly too wide. Computed with
{src}`chisurf/plugins/fluorescence_decay/maxent_decay/core/solver.py#solve_lifetime_mem`.
```

## Choosing ν: the L-curve

$\nu$ is not a nuisance parameter to fit; it is a choice about how much
structure to believe. Too small and the solution oscillates; too large and every
distribution comes back as a single broad hump centred on the prior.

Plotting the residual norm against the solution norm as $\nu$ is swept gives the
**L-curve**, and its corner is the standard compromise: the point past which
buying more smoothness starts costing real fit quality {cite}`hansen1992`
{cite}`hansen1993`.

The tool solves at 16 values of $\nu$, two decades to each side of the current
one (**Decades below ν**, **Decades above ν**), and plots $\chi^2$ against the
Euclidean norm of the exported amplitudes, both logarithmic. Every inner point
gets two scores: the curvature of the polyline at that point, and its distance
from the straight line between the two end points. Each score is divided by
its largest value, and the point with the largest sum is the corner
({src}`chisurf/core/math/regularization.py#discrete_lcurve_corner`). The fit
models offer the same sweep as `compute_l_curve`.

The corner therefore depends on the span of the sweep. On a simulated broad
distribution (2.5 ± 0.5 ns, 1.5 million photons, the grid of the tool) the
first sweep from $\nu = 10^{-3}$ marks $\nu$ = 0.054, a second sweep from
there marks 0.25, a third 0.054 again. When $\chi^2$ hardly changes over the
sweep, there is no corner in it: raise $\nu$ and sweep again until $\chi^2$
rises clearly at the right end.

:::{warning}
The corner is a heuristic, not a criterion with a confidence level, and it can
mis-select {cite}`hanke1996`. Two things
to do rather than trust it blindly: check that the recovered features survive a
factor of a few either side of the corner, and check that $\chi^2_r$ at the
chosen $\nu$ is still acceptable ({ref}`fundamentals-photon-statistics`). A
feature that appears only within a narrow window of $\nu$ is a regularization
artefact.
:::

## The two models

A result is fixed by the selected data and response, the grid, the nuisance
parameters, the prior and the regularization weight; compare those when
reproducing one. The application workflow is in {doc}`/guides/62_maxent_decay`.

**Lifetime: MaxEnt** (`tcspc_maxent_lifetime`) recovers $p(\tau)$ on a lifetime
grid. Use it when the question is whether the sample has discrete states at all.

**FRET: MaxEnt distances** (`tcspc_maxent_fret`) recovers $p(R)$ directly on a
distance grid: each grid distance quenches the donor through the same transfer
rates the parametric FRET models use, and the same solver distributes the
amplitude.
This is the model-free counterpart to the parametric distance distributions in
{ref}`concept-distance-distributions`: no Gaussian, no chain model, no assumed
shape. That freedom is exactly why it needs more photons and more care — a
parametric model with two parameters is far better conditioned than a
hundred-bin grid, *when the model is right*.

Both run in IMP.bff: the grid's decays are the instrument's own basis (the
same response preparation and convolution as every other lifetime fit), and
the entropy-regularised programme is IMP.bff's Skilling–Bryan engine
{cite}`skilling1984`. Both
carry the usual TCSPC nuisances — time shift, background, scatter, IRF
background — and fit them alongside the distribution. The result of the solver carries a second $\chi^2$ (`chisq_pearson`,
in a script only), weighted by the model rather than by the data. It was never
optimised against and so can disagree: 1.053 against 1.047 for the simulated
distribution of the model summary at $\nu$ = 0.1.

## Reading a MEM result

The failure mode is over-reading. A MEM distribution is a *smoothed, positive
estimate* of a quantity the data determine only loosely, and peak positions are
much better determined than peak widths, which are better determined than the
number of peaks.

Before claiming a feature:

1. **Vary $\nu$** around the corner by a factor of a few. Features that move,
   split or vanish are not features.
2. **Vary the grid.** Change the range and the spacing. A peak that sits at the
   grid edge is the solver putting mass where it cannot be constrained.
3. **Vary the prior.** Structure that follows $m(\tau)$ is the prior showing
   through.
4. **Check the photon budget.** Resolving a distribution costs far more photons
   than resolving a mean ({ref}`fundamentals-photon-statistics`)
   {cite}`istratov1999`. In simulated decays, at the corner of the L-curve, two
   lifetimes of 1 and 3 ns came out as two peaks with 1.5 million photons and
   as one peak with 150 000. Lifetimes of 1.5 and 3 ns, and of 2 and 3 ns, came
   out as one peak with 1.5 million photons. At a $\nu$ a hundred times smaller
   every one of these decays gave two peaks, and so did a single broad
   distribution of 2.5 ± 0.5 ns (peaks at 1.75 and 2.85 ns). Two peaks at a
   small $\nu$ are therefore no evidence for two states.
5. **Check against a parametric fit.** If two exponentials fit with an
   acceptable $\chi^2_r$ and MEM returns two narrow peaks at the same lifetimes,
   they agree and the discrete reading is safe. If MEM returns one broad hump
   where the exponentials returned two components, the two "states" were a
   parameterization of a continuum.

Point 5 is the honest use of MEM even when a discrete model is what you intend
to report: it is the check on whether the discreteness was in the sample or in
the model.

## Error bars

MEM returns one distribution, the maximum-entropy one at the chosen $\nu$. Its
single points are strongly correlated: the decay does not say how much
amplitude one grid point has, only how much a group of neighbours has together.
What a decay determines are the mean, the width and the share and position of a
peak. Every run therefore lists these with one standard deviation in the table
**Result** / **Value ± error**:

| Row | Meaning |
|---|---|
| **Mean lifetime** (or **Mean distance**) | $\sum_j p_j x_j / \sum_j p_j$ |
| **Mean lifetime, weighted by intensity** | $\sum_j p_j \tau_j^2 / \sum_j p_j \tau_j$ |
| **Width (standard deviation)** | square root of the second central moment |
| **Peak n: mean**, **Peak n: share of the amplitude** | listed when no distribution with one maximum fits the decay as well ($\chi^2$ rises by more than 4) |

The errors come from the curvature of the objective at the solution. With the
amplitudes $p$ in the solver's dimensionless units, $P = \mathrm{diag}(p)$, $F$
the basis decays divided by the standard deviation of each channel and
$\alpha = M\nu/4$,

$$
C = P^{1/2}\left(P^{1/2} F^{\mathsf T} F\, P^{1/2} + \alpha\,\mathbf 1\right)^{-1} P^{1/2}
$$

is the covariance of the amplitudes {cite}`skilling1989`, and the variance of a
quantity $f(p)$ is $\nabla f^{\mathsf T} C\, \nabla f$. Instrument values that were
fitted beside the distribution (time shift, backgrounds) widen the errors by
what they can take over from it. The shaded band **± 1 σ** in the plot of the
distribution is the square root of the diagonal of $C$; because of the
correlations it must not be read point by point.

**What the errors hold, and what not.** They hold the photon noise. In 40
simulated decays each (two lifetimes of 1 and 4 ns, and one Gaussian of 2.5 ±
0.5 ns; $10^5$ and $10^6$ photons; $\nu = 10^{-3}$ and $10^{-5}$) the listed errors
of the two means and of the width were 0.7 to 1.4 times the scatter between the
decays, those of a peak's mean and share 0.8 to 1.3 times.

The errors of a single peak depend on $\nu$. For two peaks with a width
(lifetimes of 1.2 ± 0.15 and 4.0 ± 0.3 ns, and distances of 40 ± 3 and 60 ± 3 Å;
40 decays each) the listed errors of a peak's mean and share were, in units of
the scatter between the decays:

| $\nu$ | $1.5 \cdot 10^6$ photons | $10^5$ photons |
| --- | --- | --- |
| $10^{-2}$ | 1.4 to 2.1 | 1.7 to 2.7 |
| $10^{-3}$ | 1.0 to 1.4 | 0.9 to 1.7 |
| $10^{-5}$ | 0.6 to 0.8 | 0.7 to 1.4 |

A large $\nu$ gives errors that are too large, a small $\nu$ errors that are too
small. (At $10^5$ photons both peaks were listed in 23 to 27 of the 40 decays;
the numbers are from these.)

The errors do not hold systematic shifts:

- A change of $\nu$ moves the values. Compare runs at other $\nu$.
- With few photons the weights $1/\max(y_i, 1)$ favour low values in channels
  with few counts. For the two lifetimes at $10^5$ photons in 961 channels the
  mean lifetime came out as 2.454 ns for 2.500 ns (1.6 of its listed errors too
  low) and the mean weighted by intensity as 3.309 ns for 3.400 ns (seven of its
  listed errors), nearly the same for both values of $\nu$. At $10^6$ photons
  they were 2.492 and 3.391 ns.
- When $\chi^2$ is well above 1 the tool says that the errors do not hold: check
  the IRF, its shift, the background and $\nu$.

(concept-maximum-entropy-summary)=
## Model summary

This is what **Run MEM** of the MaxEnt tool and the fit models
**Lifetime: MaxEnt** and **FRET: MaxEnt distances** compute. The solver is
IMP.bff's.

**Assumptions.** The decay is a sum of exponentials with non-negative
amplitudes on a fixed, evenly spaced grid of lifetimes (or of distances, each
with the lifetimes of the donor shortened by its transfer rate). The IRF, its
shift, the background and the scatter are known or fitted beside the
distribution. The counts are independent with variance $\max(y_i, 1)$.

**Fitted equation.** With the basis decays $F_{ij}$ (grid point $j$ convolved
with the IRF, in channel $i$), the additive part $a_i$ (background and scatter)
and the $M$ channels of the fit range:

$$
\chi^2(p) = \frac{1}{M}\sum_{i=1}^{M}\frac{\big(y_i - a_i - \sum_j F_{ij}\,p_j\big)^2}{\max(y_i, 1)},
\qquad
Q(p) = \chi^2(p) - \frac{\nu}{2}\,S(p/c),
$$

with $S$ the entropy above, the prior $m_j = 1/n$ for $n$ grid points unless
one is given, and $c$ the common factor between exported and dimensionless
amplitudes. $Q$ is minimized over $p_j \ge 0$.

**Names in the program** (MaxEnt tool).

| Name | Unit | At first | Meaning |
|---|---|---|---|
| **Entropy weight ν** | 1 | 0.001 | $\nu$ |
| **MEM iterations** | | 200 | largest number of iterations of the solver |
| **τ min (ns)**, **τ max (ns)**, **τ points** | ns | 0.01, 6, 192 | the lifetime grid |
| **R/R0 min**, **R/R0 max**, **R points** | 1 | 0.1, 3, 96 | the distance grid, in units of **R0 (Å)** |
| **Time shift (channels)** | channels | 0 | shift of the IRF |
| **Background (counts)** | counts | 0 | constant in every channel |
| **IRF background (counts)** | counts | from the IRF | constant subtracted from the IRF |
| **Lamp scatter** | 1 | 0 | share of the IRF added to the decay |
| **Fit time shift and backgrounds** | | off | fit these three beside the distribution |
| **Decades below ν**, **Decades above ν** | decades | 2, 2 | span of the L-curve sweep |
| **Amplitude** (axis) | counts | | the exported $p_j$ |

The fit models show the same quantities as rows of their box: `log₁₀(ν)`
(−3 at first), `τ_min`, `τ_max` and `τ bins` (0.01 ns, 6 ns, 192) in
**Lifetime: MaxEnt**; `log₁₀(ν)`, `r_min`, `r_max` and `r bins` (5 Å, 156 Å,
96) in **FRET: MaxEnt distances**, which has the box **FRET parameters** of the
other FRET models as well.

**Objective and uncertainty.** $Q$ is convex, so its minimum is unique for a
given $\nu$, grid, prior and instrument values. The tool reports $\chi^2$ as
defined above; a good fit is near 1. Mean, width and peaks are listed with one
standard deviation from the photon noise; see [Error bars](#error-bars).

**Where it fails.** A $\nu$ below the corner: peaks that are not in the sample.
A $\nu$ above it: every distribution is one broad hump. A grid that ends
inside the distribution: amplitude piles up at the end. A wrong IRF, shift or
background: the misfit is turned into amplitude at short or long lifetimes. A
donor reference that is itself wrong, for the distance grid.

**Checked.** For $\nu$ from $10^{-1}$ to $10^{-6}$ the $\chi^2$ and the $S$ of
the tool equal the equations above to six digits. The gradient of $Q$ at the
amplitudes of the tool is below $10^{-11}$ for all six values, and a Newton
minimisation written for this page, started from the prior, gives the same
amplitudes within $10^{-9}$ at $\nu$ = 0.1. A simulated distribution of
2.5 ± 0.5 ns (1.5 million photons, 56 grid points, $\nu = 10^{-3}$) comes back
with a mean of 2.493 ns and a width of 0.497 ns at $\chi^2$ = 1.04. On 157 grid
points the corner of a sweep over eight decades lies at $\nu$ = 0.22: one peak,
mean 2.495 ns, width 0.503 ns, $\chi^2$ = 1.12. At $\nu = 10^{-7}$ the same
decay gives two peaks at 1.8 and 2.85 ns with a lower $\chi^2$ of 1.11.

## See also

- Fundamentals: {ref}`fundamentals-lifetime-quantum-yield` (why decays are
  multi-exponential, and the difference between a distribution and discrete
  states) · {ref}`fundamentals-photon-statistics`.
- Guide: {doc}`/guides/62_maxent_decay`.
- Related concepts: {ref}`concept-tcspc-lifetime` (the forward model and its
  nuisance terms) · {ref}`concept-distance-distributions` (the parametric
  alternative) · {ref}`concept-parameter-uncertainty`.
- Implementation: IMP.bff `MaxEntSpectrum` and the `tcspc_maxent_lifetime` /
  `tcspc_maxent_fret` descriptions, shown by `chisurf.core.models.description` ·
  {src}`chisurf/plugins/fluorescence_decay/maxent_decay/core/solver.py#solve_lifetime_mem`
  · {src}`chisurf/core/math/regularization.py#sample_lcurve`; plugin
  `chisurf/plugins/fluorescence_decay/maxent_decay/`.
- Literature: {cite}`lakowicz2006`, the time-domain chapter, for lifetime
  distributions; {cite}`livesey1987` and {cite}`brochon1994` for MEM on
  fluorescence decays; {cite}`vinogradov2000`, the lifetime-distribution MEM the
  tool was first built on; {cite}`skilling1984` and {cite}`gull1984` for the
  algorithm and the entropy; {cite}`hansen1992` for the L-curve.
