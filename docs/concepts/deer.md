---
type: Concept
title: "DEER: distances between spin labels"
description: What a four-pulse DEER trace measures, the equation ChiSurf fits to it, and how the four DEER models obtain the distance distribution between two spin labels.
tags: [concepts, deer, epr, distances]
anchor: concept-deer
---

(concept-deer)=
# DEER: distances between spin labels

DEER (double electron–electron resonance, also called PELDOR) measures the
distance between two electron spins, usually two nitroxide labels on one
molecule in frozen solution. The typical range is 15 to 60 Å
{cite}`schiemann2021`. ChiSurf fits DEER traces because a distance distribution
from DEER and one from FRET restrain the same structural model
({ref}`concept-accessible-volume`); both are in ångström here.

This page gives the equation that is fitted, the four models, and what the
numbers mean. It does not cover the pulse experiment itself; for that see
{cite}`pannier2000` and the guidelines of the field {cite}`schiemann2021`.

## What is measured

The four-pulse experiment {cite}`pannier2000` records the echo of one spin
(A) while a pump pulse at time $t$ inverts its partner (B). The dipolar
coupling between the two spins changes the phase of the echo, so the echo
amplitude $V(t)$ oscillates with the dipolar frequency

$$
\omega_{dd}(r) = \frac{\mu_0}{4\pi}\,\frac{g^2 \mu_B^2}{\hbar}\,\frac{1}{r^3}
               = \frac{2\pi \cdot 52.04\ \text{MHz nm}^3}{r^3}
$$

for two spins with $g = 2.0023$ at the distance $r$. At 40 Å the frequency is
0.81 MHz and one period lasts 1.23 µs; at 20 Å it lasts 0.15 µs. Because of the
$r^{-3}$ a long distance needs a long trace.

In a frozen solution all orientations of the spin–spin vector to the magnetic
field are equally probable. With $\xi = \cos\theta$ the signal of one pair is
the average

$$
K(t, r) = \int_0^1 \cos\!\big[(1 - 3\xi^2)\,\omega_{dd}(r)\,t\big]\,\mathrm{d}\xi
        = \sqrt{\frac{\pi}{6\,\omega_{dd} t}}\,
          \big[\cos(\omega_{dd} t)\,C(z) + \sin(\omega_{dd} t)\,S(z)\big],
\qquad z = \sqrt{\frac{6\,\omega_{dd} t}{\pi}},
$$

where $C$ and $S$ are the Fresnel integrals. The second form follows from the
first with the substitution $u = \xi z$.

## The fitted equation

A pump pulse inverts only a fraction $\lambda$ of the partner spins, the
modulation depth. Spins of other molecules add a slow decay $B(t)$. With the
distance distribution $P(r)$, normalised to area 1:

$$
V(t) = V_0\,\Big[(1 - \lambda) + \lambda \int K(t - t_0, r)\,P(r)\,\mathrm{d}r\Big]\,B(t - t_0).
$$

The bracket is the intramolecular part, called the form factor; $B$ is the
intermolecular background {cite}`schiemann2021`:

$$
B(t) = e^{-k|t|} \quad\text{(hom3d, exp)}, \qquad
B(t) = e^{-(k|t|)^{d/3}} \quad\text{(strexp)}.
$$

For molecules distributed homogeneously in three dimensions the decay is
exponential with $k = c\,\lambda / (1.0027\ \text{mmol L}^{-1}\,\text{µs})$,
where $c$ is the concentration of spins {cite}`schiemann2021`: 100 µM spins
and $\lambda = 0.35$ give $k = 0.035$ µs⁻¹. A dimension $d$ near 2 describes
molecules in a membrane.

## Four models for $P(r)$

| Model | $P(r)$ | Fitted |
|---|---|---|
| `DEER Gaussian(s)` | sum of Gaussians, each with centre $r_i$, standard deviation $\sigma_i$ and weight $a_i$ | $r_i$, $\sigma_i$, $a_i$ |
| `DEER Rice` | distance between two points in space whose mean positions are $\nu$ apart and whose difference vector has the spread $\sigma$ along each axis | $\nu$, $\sigma$ |
| `DEER model-free (Tikhonov)` | any non-negative, smooth $P(r)$ on the distance grid | nothing of $P(r)$; $\alpha$ sets the smoothness |
| `DEER model-free (MaxEnt)` | any non-negative $P(r)$ of maximal entropy on the distance grid | nothing of $P(r)$; $\alpha$ sets the weight of the entropy |

In all four models $\lambda$, the background and, if released, $t_0$ and
$V_0$ are fitted by the optimiser.

The two model-free models compute $P(r)$ anew for every set of these
parameters. They first form the measured form factor

$$
F(t) = \frac{1}{\lambda}\Big[\frac{V(t)}{V_0\,B(t - t_0)} - (1 - \lambda)\Big]
$$

and then solve $K P = F$ for $P \ge 0$:

- **Tikhonov** {cite}`chiang2005a` minimises
  $\lVert K P - F\rVert^2 + \alpha^2 \lVert L P\rVert^2$, where $L$ is the
  second difference of neighbouring grid points. A large $\alpha$ gives a
  smooth, broad $P(r)$. With $\alpha$ = 0 in the table the program chooses
  $\alpha$ at every step, by generalised cross-validation (*gcv*) or at the
  corner of the L-curve (*lcurve*); a value above 0 is used as typed.
  Cross-validation can do better than the L-curve when white noise is the
  only error {cite}`fabregasibanez2020`.
- **MaxEnt** {cite}`chiang2005b` minimises
  $\tfrac12\lVert K P - F\rVert^2 - \alpha S$ with the entropy
  $S = -\sum_i p_i \ln(p_i/m_i)$ against a flat $m$
  ({ref}`concept-maximum-entropy`). With $\alpha$ = 0 the program tries 20
  values between 0.001 and 20 and takes the largest whose misfit is within
  2 % of the smallest. It chooses when the fit is added, at the start values
  of $\lambda$ and the background, and holds that $\alpha$ while the
  optimiser runs, so that the objective stays smooth. At the solution it
  chooses again. If $\alpha$ moved, the fit repeats, at most six times. A
  wrong background at the start calls for a large $\alpha$; kept to the end,
  it would broaden $P(r)$. A typed `α` above 0 is not changed.

The distribution of `DEER Rice` is the three-dimensional Rice distribution,

$$
P(r) \propto \frac{r}{\nu}\,\Big[e^{-(r-\nu)^2/2\sigma^2} - e^{-(r+\nu)^2/2\sigma^2}\Big],
\qquad \langle r^2\rangle = \nu^2 + 3\sigma^2 .
$$

Its mean is larger than $\nu$: 35.26 Å for $\nu$ = 35 Å and $\sigma$ = 3 Å,
33.3 Å for $\nu$ = 30 Å and $\sigma$ = 10 Å. For $\sigma \ll \nu$ it
approaches a Gaussian at $\nu$ with the standard deviation $\sigma$.

```{note}
Development versions before release 26.1 computed the two-dimensional Rice
distribution in this model. Fit their results again: $\nu$ came out too large, by 0.1 Å for a
distribution at 40 Å with $\sigma$ = 3 Å and by 1.7 Å at 30 Å with
$\sigma$ = 10 Å, and $\sigma$ slightly too small (9.8 instead of 10 Å).
```

## Reading a trace

Choose **Experiment** *DEER* in the **Read data** dock. The reader
*DEER (BES3T/CSV)* reads a Bruker pair of `.DSC` and `.DTA` files, or a text
file with the columns time, real part and, if there, imaginary part. The time
unit is taken from the header of the text file. Without a unit the time is
read as microseconds, or as nanoseconds if it spans more than 50.

On reading, the trace is prepared in this order:

1. **Phase correction**: a complex trace is rotated so that the signal is in
   the real part.
2. The time of the largest value becomes the start value of $t_0$.
3. **Normalise**: the trace is divided by its largest value.
4. The noise is estimated: from the imaginary part if there is one, otherwise
   from the second differences of the real part (both with the median absolute
   deviation). This one number is the error of every point, and with it a
   good fit has χ²ᵣ near 1. The guidelines name both estimates
   {cite}`schiemann2021`.

(concept-deer-summary)=
## Model summary

**Assumptions.** Each molecule carries exactly two spins. All orientations
are equally probable and the pulses excite them alike. The noise is the same
at every point and not correlated. The background is one of the two
forms above.

**Fitted equation.** $V(t)$ as given above; $P(r)$ on a grid of equal steps.

**Parameters as the program shows them.**

| Box | Name | Symbol | Unit | Meaning |
|---|---|---|---|---|
| **Distance (Gaussians)** | `r_1[Å]`, `σ_1[Å]`, `a_1` | $r_i$, $\sigma_i$, $a_i$ | Å, Å, 1 | centre, standard deviation and weight of a Gaussian; start 35 Å, 3 Å, 1 |
| **Distance (Rice)** | `ν[Å]`, `σ[Å]` | $\nu$, $\sigma$ | Å | distance of the mean positions and spread along each axis; start 35 Å, 3 Å |
| **Regularisation**, **Entropy regularisation** | `α` | $\alpha$ | 1 | weight of the smoothness or of the entropy; 0 = chosen by the program |
| **Regularisation** | **Auto-α** | | | *gcv* or *lcurve* |
| **Modulation** | `λ` | $\lambda$ | 1 | modulation depth, 0…1; starts at 1 minus the median of the last quarter of the trace |
| | `t_0[µs]` | $t_0$ | µs | time of the pump pulse at which the dipolar evolution starts; fixed at the value of the reader |
| | `scale` | $V_0$ | 1 | amplitude; fixed at 1, because the trace is normalised |
| **Background** | **Model** | | | *hom3d* and *exp* (the same function), *strexp* |
| | `k[µs^-1]` | $k$ | µs⁻¹ | decay rate of the background; starts at 0.05 |
| | `d` | $d$ | 1 | dimension, used by *strexp* only; fixed at 3 |
| **Distance grid** | `r_min[Å]` | | Å | first grid point; 15 Å |
| | `r_max[Å] (0=auto)` | | Å | last grid point; 0 means $50\,(t_\text{max}/2\,\text{µs})^{1/3}$ Å, between 30 and 300 Å |
| | `n_points` | | 1 | number of grid points; 100 |

**Objective.** Weighted least squares with the noise of the reader as the
error of every point ({ref}`concept-fitting-objectives`).

**Uncertainty.** For the fitted parameters as for every fit
({ref}`concept-parameter-uncertainty`). For $P(r)$ the tab **P(r) 95% CI**
shows a band: noise of the size found by the reader is added 120 times to the
fitted trace, $P(r)$ is determined again each time with $\lambda$ and the
background held, and the band holds 95 % of the results at every distance.
The band does not contain the uncertainty of the background or of the model
that was chosen. The guidelines ask for 95 % intervals and make the same
reservation {cite}`schiemann2021`. The tab **L-Curve** of the model-free
models shows the residual against the roughness for the values of $\alpha$
that were tried.

**Order of the calculation.** (1) Time axis minus $t_0$. (2) Distance grid.
(3) $P(r)$ from the parameters, or by inversion of $F(t)$. (4) Form factor.
(5) Modulation depth. (6) Background. (7) Amplitude.

**Where the model fails.**

- *The trace is too short.* A mean distance needs at least one period of its
  oscillation in the trace, a width two periods: $r \le 37\,(t_\text{max}/\text{µs})^{1/3}$ Å
  for the mean and $r \le 30\,(t_\text{max}/\text{µs})^{1/3}$ Å for the width
  {cite}`schiemann2021`. A trace of 3 µs gives 54 Å and 43 Å. The automatic
  distance grid reaches further than both (57 Å for 3 µs); what the fit puts
  there is not determined by the data.
- *Background and long distances.* A slow oscillation and the background
  decay look alike. If possible record until the oscillation has died out at
  two thirds of the trace {cite}`schiemann2021`.
- *More than two spins.* The equation for a pair then gives peaks that are not
  there, and a modulation depth higher than expected is the sign
  {cite}`schiemann2021`.
- *Orientation selection.* The kernel assumes that all orientations are
  excited alike {cite}`fabregasibanez2020`.
- *Model-free results are broadened.* In the check below the true standard
  deviation of 3.0 Å came back as 3.6 Å (Tikhonov) and 3.9 Å (MaxEnt) with the
  weights the program chose.

**Checked.** The dipolar constant computed from the physical constants is
52.041 MHz nm³. The kernel agrees with the numerical integral over the
orientations within 4 × 10⁻¹⁰. A trace computed with a Gaussian at 40 Å with
$\sigma$ = 3 Å, $\lambda$ = 0.35, $k$ = 0.08 µs⁻¹, 3 µs long in steps of 8 ns,
with noise of 0.005, was written to a text file and read: the reader found a
noise of 0.0046. `DEER Gaussian(s)` returned 40.08 Å, 3.06 Å, $\lambda$ =
0.351, $k$ = 0.080 µs⁻¹ (χ²ᵣ 1.14); `DEER Rice` $\nu$ = 39.85 Å and $\sigma$
= 3.07 Å, which is a mean of 40.08 Å (χ²ᵣ 1.14);
`DEER model-free (Tikhonov)` a mean of 40.03 Å with a
standard deviation of 3.6 Å (χ²ᵣ 1.11); `DEER model-free (MaxEnt)` a mean of
39.95 Å with 3.9 Å (χ²ᵣ 1.11) at the $\alpha$ of 0.023 that it chose at the
solution; at the start values it had chosen 0.31, which gives 39.7 Å with
5.4 Å (χ²ᵣ 2.28) when it is kept. At the maximum of $P(r)$ the
95 % band of the Gaussian model is ±2 % wide.

**Module.** {src}`chisurf/core/models/deer/kernel.py` (kernel, background,
distributions), {src}`chisurf/core/models/deer/tikhonov.py`,
{src}`chisurf/core/models/deer/maxent.py`,
{src}`chisurf/core/models/deer/deer.py` (the four models and the band),
{src}`chisurf/core/experiments/deer/reader.py` (reading and noise).

## References

- {cite}`pannier2000` — the four-pulse experiment.
- {cite}`schiemann2021` — guidelines of the field: the equations used here,
  how long a trace must be, what to report.
- {cite}`fabregasibanez2020` — the kernel, the one-step fit of background and
  distribution, the choice of the regularisation weight.
- {cite}`chiang2005a`, {cite}`chiang2005b` — Tikhonov regularisation and
  maximum entropy for distance distributions from pulsed EPR.

## See also

- Workflow: {doc}`../guides/121_deer_distance_distribution` (a simulated trace
  with known answer, step by step).
- Theory: {ref}`concept-distance-distributions` (the same question asked of a
  fluorescence decay) · {ref}`concept-maximum-entropy` ·
  {ref}`concept-accessible-volume` (from a label distance to a structure).
- Fitting: {ref}`concept-fitting-objectives` ·
  {ref}`concept-parameter-uncertainty`.
