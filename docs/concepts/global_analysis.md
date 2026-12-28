---
type: Concept
title: 'Global analysis: one value fitted against all the data'
description: Fitting measurements one at a time lets every fit invent its own value for every parameter — including quantities that are physically the same in all of them.
tags: [concepts, fitting, global-analysis]
anchor: concept-global-analysis
---

(concept-global-analysis)=
# Global analysis: one value fitted against all the data

Fitting measurements one at a time lets every fit invent its own value for every
parameter — including quantities that are physically the same in all of them.
Global analysis ties those together: **one value, determined by all the data at
once** ({cite}`knutson1983`). It is often the only way to pin a parameter that no
single dataset can constrain, and it is what ChiSurf is built around.

This page explains what linking does to the estimation problem and how to read
the result. The [global-analysis guide](../guides/60_global_analysis.md) shows
how to do it, in the window and from a script.

## The estimator

Suppose $M$ measurements $D_1 \dots D_M$, each with its own model
$m_k(\theta_k)$. Fitted separately, each minimises its own objective and the
total is

$$\chi^2_{\text{sep}} = \sum_{k=1}^{M} \sum_i
  \left(\frac{y_{ki} - m_k(\theta_k)_i}{\sigma_{ki}}\right)^2 ,$$

over $\sum_k \dim\theta_k$ free parameters. Nothing couples the terms, so
minimising the sum is exactly minimising each term — separate fits *are* the
global fit when nothing is shared.

Linking asserts that some components are one quantity. Partition each
$\theta_k = (\phi,\, \psi_k)$ into a **shared** block $\phi$, identical across
the measurements, and a **local** block $\psi_k$. The global objective is the
same sum, minimised over far fewer parameters:

$$\chi^2_{\text{glob}}(\phi, \psi_1 \dots \psi_M) = \sum_{k=1}^{M} \sum_i
  \left(\frac{y_{ki} - m_k(\phi, \psi_k)_i}{\sigma_{ki}}\right)^2 ,
\qquad
\nu = \sum_k n_k - \dim\phi - \sum_k \dim\psi_k .$$

Two consequences follow immediately, and they are the whole point:

- **The fit gets worse; the parameters get better.** $\chi^2_{\text{glob}} \ge
  \chi^2_{\text{sep}}$ always — a constrained minimum cannot beat an
  unconstrained one. What improves is the *precision* of $\phi$, which is now
  informed by every dataset.
- **Degeneracies can break.** A parameter pair that trades off within one
  measurement need not trade off the same way in another. Sharing one member
  across measurements whose local blocks differ turns a valley in one
  $\chi^2$ surface into a minimum in the sum. This is why a donor lifetime
  shared across a FRET series is identifiable when neither dataset alone
  determines it. Which parameters a whole surface can determine — and which
  stay unidentifiable no matter how many measurements are added — is a property
  of the model, answerable before any data are fitted ({cite}`ameloot1986`).

In ChiSurf a link is directional: the **follower** is removed from the free
parameter vector and evaluates to its **master**'s value. A chain of links
resolves to the master at its head; a cycle is refused, because it has no
value.

Internally the linked fit is not a dense parameter vector but an explicit
**factor graph**: the posterior above factorises into one likelihood factor per
dataset over the parameters that dataset's model actually reads, plus one factor
per prior ({cite}`kschischang2001`). That representation is what lets ChiSurf
recompute only the models a change touches, name the parameters the datasets
share, and state whether the fit couples them at all — see
{ref}`concept-factor-graphs`.

### Uncertainty

The shared parameter's covariance comes from the *joint* Jacobian. For a
Gaussian-error least-squares fit the information adds:

$$\mathcal{I}(\phi) = \sum_{k=1}^{M} \mathcal{I}_k(\phi),
\qquad
\sigma_\phi \;\sim\; \left(\textstyle\sum_k \mathcal{I}_k(\phi)\right)^{-1/2} ,$$

so $M$ equally informative measurements shrink the interval by roughly
$\sqrt{M}$. Where every single fit determines the parameter well, a weighted
average of the $M$ separately fitted values reaches the same precision. The
gain of the global fit is where a single fit does not: averaging weights by
each fit's own (possibly degenerate) uncertainty and cannot break a degeneracy
at all. Both cases are shown with numbers in the
{ref}`model summary <concept-global-analysis-summary>`. See
[parameter uncertainty](parameter_uncertainty.md) for how the interval itself is
computed.

## What to link, and what not to

Link a parameter when it is a property of the *system or the instrument* rather
than of the individual measurement ({cite}`beechem1992`):

- donor lifetimes across a FRET series measured with the same dye,
- an instrument response shift or colour shift within one session,
- a background or detection-correction factor belonging to one detector,
- a distance or rate the experiment is designed to hold constant.

Do **not** link what the experiment is varying — the concentration in a
titration, the efficiency you are measuring per sample, an amplitude that
reflects how much of each species is present. Linking those manufactures the
answer: the estimator will happily return a precise value for a quantity that
was never common.

### Linking is not fixing

Both remove a degree of freedom, and they say different things:

| | asserts | uses data | keeps its uncertainty |
| --- | --- | --- | --- |
| **fix** | "this value is known" | no | no — treated as exact |
| **link** | "this value is the same everywhere" | yes | yes |

When the reference measurement is itself part of the analysis, link rather than
fix: fixing discards the reference's own uncertainty and reports intervals that
are too narrow. A **prior** is the third option — "approximately known, with a
stated spread" — and is described in
[parameter uncertainty](parameter_uncertainty.md).

### Linking is not target analysis either

Linking says two numbers are the same number. It says nothing about *why*.
**Target analysis** goes one step further: instead of sharing fitted
phenomenological quantities, it fits the underlying physical model — a kinetic
scheme, a set of rate constants — and lets the decay parameters of every
measurement be *computed* from it ({cite}`beechem1985`). The amplitudes and
lifetimes then stop being free parameters at all.

That is a stronger claim and a much stronger constraint, and ChiSurf supports
it wherever a model exposes its underlying rates rather than its observables —
see {ref}`concept-photon-by-photon-kinetics` for the rate-matrix form. Reach
for linking when you know a quantity is shared; reach for target analysis when
you know the mechanism that produces it.

## Reading the result

- **The free-parameter count must drop.** If it did not, the link did not take
  effect and the numbers mean nothing. The
  {ref}`structure report <concept-factor-graphs>` says the same thing more
  sharply: a "global" fit whose datasets fall into more than one connected
  component is sharing nothing.
- **Re-run every fit.** A link changes the objective of *all* the measurements
  it touches, so results computed before it are stale.
- **A small rise in $\chi^2_r$ is expected** — it is the price of the
  constraint. A *large* rise means the parameter is not actually shared, and the
  honest conclusion is that the measurements disagree. Test it: unlink, refit,
  and compare. With $\nu_{\text{glob}} - \nu_{\text{sep}} = (M-1)\dim\phi$ extra
  constraints, an $F$-test on
  $\Delta\chi^2$ says whether the rise is more than noise.
- **State what was linked.** A globally fitted number is meaningless without the
  linking scheme it came from; ChiSurf can save that scheme alongside the
  result.

## Where the structure is visible

The linking scheme is a graph: parameters are nodes, links are directed edges,
and the connected components are the quantities the analysis actually estimates.
That is the same structure {ref}`the factor graph <concept-factor-graphs>`
exposes numerically — the picture and the report are two views of one object.
ChiSurf's **Tools → Views → Global View** (`chisurf/plugins/core/globalview/`)
draws exactly that graph and lets it be edited; the same information appears as
a link table, and both are views of one live state: a link made in either is a
link in the fit. Free, linked and fixed parameters have distinct colours, and
the layout never changes the fit.

Its **factor graph** view draws each dataset as a likelihood (square) joined to
the variables it reads, with links resolved, so a shared lifetime is one
variable joined to both squares. The status line counts likelihoods, variables,
shared variables and **independent blocks**; two blocks are two separate fits,
however many links were drawn. Networks save as GraphML and can be re-applied to
a new set of datasets.

For a catalogue model with selectable equations, the link-target menu offers
only the parameters the *active* equation reads (including fixed ones); the
model keeps every equation's parameters so switching equations preserves
identity and saved state. Controls: the [guide](../guides/60_global_analysis.md).

For the posterior's structure — which parameters the data actually constrains
*jointly*, whether or not they were linked — see
[parameter uncertainty](parameter_uncertainty.md).

(concept-global-analysis-summary)=
## Model summary

This is what the model **Global fit** (`GlobalFitModel`) computes for the fits
that are linked in the Global View.

**Assumptions.** The errors of all points of all curves are independent and
Gaussian with the given $\sigma_{ki}$. A linked parameter has the same true
value in every curve that reads it. Each local model is right for its curve.

**Fitted equation.** The weighted residuals of the member fits are joined to
one vector, each over the fit range of its own fit:

$$
\chi^2_\text{glob} = \sum_{k=1}^{M}\sum_{i} \left(\frac{y_{ki} - m_k(\phi,\psi_k)_i}{\sigma_{ki}}\right)^2,
\qquad
\chi^2_r = \frac{\chi^2_\text{glob}}{N - p - 1}.
$$

$N$ is the number of fitted points of all curves and $p$ the number of free
parameters, a linked parameter counted once. The program divides by
$N - p - 1$, one less than $\nu$ above.

**Names in the program.**

| Name | Meaning |
|---|---|
| **Link**, **Unlink** | make or remove a link from a master to a follower |
| master | the parameter that stays free; an element of $\phi$ |
| follower | takes the master's value and leaves the free parameters |
| **Link row** | column of the **Parameters** table: the row a follower follows |
| **Show → Factor graph** | one square per curve, joined to the variables it reads |
| independent blocks | groups of curves that share no variable |

**Objective and uncertainty.** The sum above is minimised over $\phi$ and all
$\psi_k$ at once. The standard error of a parameter comes from the covariance
matrix of the joint fit, so a shared parameter carries the information of all
curves. Other intervals: {ref}`concept-parameter-uncertainty`.

**Where it fails.** A parameter that is linked but not the same in the curves:
the fit returns one precise value that describes none of them, and
$\chi^2_r$ rises. Weights $\sigma_{ki}$ that are wrong for one curve: that
curve pulls the shared value too much or too little. A shared parameter that
no curve determines stays undetermined.

**Checked.** Decays $a_k\,e^{-x/\tau}$ with $\tau$ = 2.5 shared and amplitudes
from 1.0 to 0.35, 127 fitted points each, noise 0.01, 300 simulated sets for
each $M$:

| $M$ | $\tau$, mean ± standard deviation of 300 fits | from the summed information | error reported by the program | weighted average of single fits |
|---|---|---|---|---|
| 1 | 2.5004 ± 0.0115 | 0.0109 | 0.0108 | 0.0109 |
| 2 | 2.5001 ± 0.0096 | 0.0103 | 0.0102 | 0.0103 |
| 4 | 2.4999 ± 0.0081 | 0.0076 | 0.0076 | 0.0076 |
| 8 | 2.4993 ± 0.0053 | 0.0054 | 0.0054 | 0.0054 |

A standard deviation from 300 fits is itself uncertain by 4 %.
$\chi^2_\text{glob}$ was not below the sum of the separate fits in any of the
1200 sets; on average it was higher by 1.1, 3.0 and 6.9 for $M$ = 2, 4 and 8
(expected: $M - 1$). The $\chi^2_r$ of the program equals
$\chi^2_\text{glob}/(N - p - 1)$ to all digits.

Two lifetimes of 2 and 3 in two decays with amplitudes (0.8, 0.2) and
(0.2, 0.8), 256 fitted points from 0 to 12: one decay alone determines them
within 0.34 and 1.73 (first decay) or 1.35 and 0.43 (second decay), from the
information. With both lifetimes linked the information gives 0.060 and 0.077,
a gain of 5.6 where $\sqrt 2$ would be 1.4. The program returned 1.993 ± 0.063
and 3.000 ± 0.077 over 300 sets. Of 300 fits of the first decay alone, 79 ended
more than 1 (first lifetime) or 3 (second lifetime) away from the truth.

## See also

- Concepts: {ref}`concept-factor-graphs` (how ChiSurf represents a linked fit,
  and the structure report that says what it shares) ·
  {ref}`concept-parameter-uncertainty` (what the joint interval
  means) · {ref}`concept-photon-by-photon-kinetics` (fitting the mechanism
  rather than the observables) · {ref}`concept-mfd-fitting`.
- Guide: [global analysis](../guides/60_global_analysis.md) — the Global View,
  the link table, and the same from a script.
- Implementation: {src}`chisurf/core/models/global_model/globalfit.py#GlobalFitModel` ·
  {src}`chisurf/core/fitting/factorgraph.py`.
- Literature: {cite}`knutson1983` the original global fit of a decay surface;
  {cite}`beechem1985` global versus target analysis; {cite}`ameloot1986` which
  rate constants a decay surface can determine at all; {cite}`beechem1992` the
  method review — what to link, what not to, and how to test a link.
