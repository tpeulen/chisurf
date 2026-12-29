---
type: Concept
title: The orientation factor κ² and what it costs
description: The Förster radius contains κ², the mutual orientation of the donor emission dipole and the acceptor absorption dipole; this page shows when κ² = 2/3 holds and how measured anisotropies bound the distance error.
tags: [concepts, fret, kappa2, orientation, anisotropy, uncertainty]
anchor: concept-kappa2-orientation
---

(concept-kappa2-orientation)=
# The orientation factor κ² and what it costs

The Förster radius contains $\kappa^2$, the mutual orientation of the donor
emission dipole and the acceptor absorption dipole. Every tabulated $R_0$ assumes
$\kappa^2 = 2/3$, and every distance derived from it inherits that assumption.
This page is about when the assumption holds, what to do when it does not, and
how ChiSurf turns measured anisotropies into a *bounded* distance error rather
than an unbounded one.

The physics of the transfer itself is in {ref}`fundamentals-energy-transfer`;
the anisotropy measurement that feeds this page is in {ref}`concept-anisotropy`.
For the calculator, see {doc}`/guides/61_kappa2_distribution`.

## The geometry

With $\theta_T$ the angle between the two dipoles and $\theta_D$, $\theta_A$ the
angles each makes with the donor–acceptor vector,

$$
\kappa^2 = \left(\cos\theta_T - 3\cos\theta_D\cos\theta_A\right)^2
         = \left(\sin\theta_D\sin\theta_A\cos\varphi
                 - 2\cos\theta_D\cos\theta_A\right)^2,
$$

where $\varphi$ is the angle between the two planes. The range is $0 \le
\kappa^2 \le 4$: collinear head-to-tail dipoles give 4, parallel dipoles give 1,
and perpendicular dipoles give 0 — as do several non-perpendicular
arrangements, which is the case that actually causes trouble.

Because $R \propto (\kappa^2)^{1/6}$ at fixed efficiency, the sixth root damps
most of this. The whole range from $\kappa^2 = 1$ to $4$ is a 26% change in
distance; relative to the $2/3$ assumption the error is bounded by about 35% on
the high side. The failure is entirely at the bottom: as $\kappa^2 \to 0$ the
inferred distance diverges.

## Which average applies

$\kappa^2$ is not a constant to be measured once. What enters $R_0$ is an
average, and *which* average depends on how fast the dipoles reorient relative to
the donor lifetime.

**Dynamic (isotropic) averaging.** Both dyes explore all orientations within
$\tau_{D(0)}$. Then $\langle\kappa^2\rangle = 2/3$ and every molecule has the
same transfer rate. This is the standard assumption, and it is what a long
flexible linker is for.

**Static isotropic distribution.** The dyes are randomly oriented but frozen on
the lifetime timescale. The mean of $\kappa^2$ is still $2/3$, but each molecule
has its *own* $\kappa^2$ and therefore its own transfer rate, and the
efficiencies average, not the rates. The single $\kappa^2$ that would give the
mean efficiency is smaller than $2/3$ and depends on the distance: 0.41 at
$R = R_0$ (the mean efficiency is 0.38 instead of 0.50) and 0.52 at $1.2\,R_0$.
For acceptors spread at random in a rigid solution the decay follows the
effective value $\langle|\kappa|\rangle^2 = 0.476$ {cite}`steinberg1971`
({ref}`concept-distributed-acceptors`). The observable is a distribution, not a
shifted mean. The probability density for
this case is closed-form and ChiSurf provides it
({src}`chisurf/core/fluorescence/anisotropy/kappa2.py#p_isotropic_orientation_factor`):
it is sharply peaked near zero and has a long tail, which is exactly the shape
that makes a static ensemble dangerous.

On an E–lifetime plot the two averages are different FRET lines, not one line
with a shifted label. A static ensemble at one distance is a mixture of rates
$k_i = (\kappa_i^2/\tfrac{2}{3})\,(R_0/R)^6/\tau_0$, so its fluorescence-weighted
lifetime $\langle\tau\rangle_F$ is pulled towards the slowly transferring
(small-$\kappa^2$) molecules. For a Gaussian distance distribution
($R_0 = 52$ Å, $\sigma = 6$ Å, $\tau_{D(0)} = 4$ ns) the static-isotropic line lies
up to $\Delta E = 0.17$ below the dynamic one at the same mean distance; at $R = 20$ Å the exact average gives $\langle\tau\rangle_F \approx 2$ ns, half of $\tau_{D(0)}$, because the molecules with $\kappa^2 \approx 0$ still emit; dynamic averaging gives 0.1 ns. The FRET
Line Generator's editor switches the regime per component
({doc}`/guides/82_fret_lines`).

**Static, any distribution.** The isotropic density is only the default. A
static ensemble with a restricted orientation distribution $p(\kappa^2)$ — what
**compute κ²** derives from the dyes' anisotropies or accessible-volume
orientations — is averaged the same way, molecule by molecule:

$$
k(\kappa^2, R) = \frac{1}{\tau_0}\,\frac{3}{2}\,\kappa^2\left(\frac{R_0}{R}\right)^6,
\qquad
f_D(t) = \int p(R)\int p(\kappa^2)\,e^{-t/\tau_D}\,e^{-k(\kappa^2,R)\,t}\,d\kappa^2\,dR ,
$$

with $R_0$ defined at $\kappa^2 = 2/3$. In the TCSPC FRET models the static mode
averages the distribution **compute κ²** left on the model (a histogram or
weighted samples, any normalisation) and the isotropic one when none was
computed; **show κ²** draws the one in use. The compiled kernel
({src}`chisurf/core/models/tcspc/kappa2_controls.py#used_kappa2_pairs` holds the
rule on the ChiSurf side) passes three checks: with no distribution the static
line is the isotropic one; a static delta at $2/3$ is the
dynamic line at $2/3$ exactly ($\Delta E = 0$); and $\kappa^2$ uniform on
$[0, a]$ reproduces the closed form
$f_D(t) = e^{-t/\tau_D}\,(1 - e^{-c a t})/(c a t)$, $c = \tfrac{3}{2}(R_0/R)^6/\tau_0$,
to $5\times10^{-7}$. A narrow distribution around $\kappa^2 = 0.1$ moves the
standard Gaussian line by up to $\Delta E = 0.24$ from the isotropic static line.

**Time-resolved.** Between the two limits the dyes reorient while the donor is
excited. A donor that is still excited at the time $t$ has averaged $\kappa^2$
over the time from 0 to $t$ only, so the average differs at every time of the
decay:

$$
\bar\kappa^2(t) = \frac{1}{t}\int_0^t \kappa^2(t')\,dt',
\qquad
f_D(t) = e^{-t/\tau_D}\sum_R p(R)\,
\Big\langle \exp\Big[-\frac{3}{2}\Big(\frac{R_0}{R}\Big)^6
\frac{t\,\bar\kappa^2(t)}{\tau_0}\Big]\Big\rangle_{p(\bar\kappa^2(t))} .
$$

The distribution of $\bar\kappa^2(t)$ follows from the motion of the two dyes.
Each dye has a rotational diffusion coefficient $D$ (ns⁻¹) and an order parameter
$S^{(2)}$ between 0 and 0.9, with $r_\infty/r_0 = (S^{(2)})^2$. In the TCSPC
FRET models these are the rows `d_donor`, `d_acceptor`, `s_donor` and
`s_acceptor` of the box **FRET parameters**. They act only with
**time-resolved κ²**. **dye motion** sets them from typed values, from the
residual and the steady-state anisotropy, or from a fitted $r(t)$. A free dye
($S^{(2)} = 0$) has the rotational correlation time $1/(6D)$, so the start
value $D = 1/3$ ns⁻¹ stands for 0.5 ns. Fast motion gives the dynamic average
and slow motion the static one. For one distance $R = R_0$ and
$\tau_0 = \tau_{D(0)} = 4$ ns the efficiency is 0.500 with **dynamic κ²**,
0.379 with **static κ²** and 0.481 with **time-resolved κ²** at the start
values; $D = 1000$ ns⁻¹ gives 0.501 and $D = 10^{-4}$ ns⁻¹ gives 0.382.

**Restricted.** The realistic case. Each dye reorients, but only within a cone
set by its linker and its local environment. This is what the models below
describe.

The distinction matters more than the numbers: a shifted mean biases a distance,
whereas a distribution of $\kappa^2$ *broadens the measured efficiency
histogram*. Width attributed to conformational heterogeneity may be orientational
heterogeneity instead.

```{figure} /guides/figures/kappa2_models.png
:alt: kappa-squared distributions and the distance error each implies
:width: 100%

All three distributions have a mean of $2/3$ — and imply distance errors of 2%,
8% and 24%. **A correct mean is not a safe assumption**; it is the spread that
moves distances. Mobile dyes (green) are sharply peaked, restricted dyes
(orange) are broad, and the static isotropic case (grey) piles up near zero
where the inferred distance diverges. Computed with
{src}`chisurf/plugins/calculator/kappa2_dist/core/algorithms.py#compute_kappa2_dist`.
```

## Reading mobility off the anisotropy

The experimental handle is the residual anisotropy. A dye that reorients freely
depolarizes completely; one that is restricted retains anisotropy at long times.
The second-rank order parameter $S^{(2)} = \langle P_2(\cos\theta)\rangle$ (the
"(2)" is the rank, not an exponent) follows from it as

$$
\bigl(S^{(2)}\bigr)^2 = \frac{r_\infty}{r_0},
\qquad
\bigl|S^{(2)}\bigr| = \sqrt{\frac{r_\infty}{r_0}} .
$$

It is 0 for a freely reorienting dye and 1 for a dye fixed along its axis. ChiSurf uses
$S^{(2)}_D = -\sqrt{r_{\infty,D}/r_0}$ for the donor and
$S^{(2)}_A = +\sqrt{r_{\infty,A}/r_0}$ for the acceptor, obtained from the residual
anisotropies of the donor and of the *directly excited* acceptor. An order parameter
cannot be smaller than $-\tfrac{1}{2}$, so the negative sign is possible only up to
$r_{\infty,D}/r_0 = 0.25$; above it ChiSurf takes the positive root for the donor too
({src}`chisurf/core/fluorescence/anisotropy/kappa2.py#order_parameters`).

A third measurement adds the piece the first two cannot supply. $S^{(2)}_D$ and
$S^{(2)}_A$ describe how much each dye moves, but not how the two are oriented
*relative to each other*. The residual anisotropy of the **FRET-sensitized**
acceptor, $r_\infty^{AD}$, does, because the sensitized acceptor inherits its
orientation from the donor. From it,

$$
S^{(2)}_\delta = \frac{r_\infty^{AD}}{r_0\,S^{(2)}_D\,S^{(2)}_A},
\qquad
\delta = \arccos\sqrt{\frac{2S^{(2)}_\delta + 1}{3}},
$$

with $\delta$ the angle between the two dyes' symmetry axes
({src}`chisurf/core/fluorescence/anisotropy/kappa2.py#s2delta`). This is the
difference between "both dyes are somewhat restricted" — which bounds $\kappa^2$
loosely — and a specific mutual geometry, which bounds it tightly.

:::{warning}
$r_\infty^{AD}$ is the hardest of the three to measure: it needs the sensitized
acceptor emission separated from directly excited acceptor emission and from
donor leakage. If it is not available, run the calculator with
**r_AD known (use δ)** switched off, which drops $\delta$ and returns the wider bound rather than a
falsely tight one.
:::

## Two models, two questions

ChiSurf implements two distributions, and they answer different questions.
In the calculator **Kappa2 Distribution** they are the choices *cone* and
*diffusion* of **Model**; the third choice, *isotropic*, is the static
isotropic density from above.

**Wobbling-in-a-cone (WIC).** Each dye reorients freely within a cone whose
half-angle follows from its order parameter, and the two cone axes are separated
by $\delta$. The distribution is built by sampling the remaining free angles —
$\beta_1$ over $(0, \pi/2)$ weighted by $\sin\beta_1$, and $\varphi$ over
$(0, 2\pi)$ — and evaluating

$$
\begin{aligned}
\kappa^2 = \tfrac{2}{3}\Bigl[&1 + S^{(2)}_D\,\Sigma_{\beta_1}
  + S^{(2)}_A\,\Sigma_{\beta_2} \\
  &+ S^{(2)}_D S^{(2)}_A\bigl(\Sigma_\delta + 6\Sigma_{\beta_1}\Sigma_{\beta_2} + 1 \\
  &+ 2\Sigma_{\beta_1} + 2\Sigma_{\beta_2}
  - 9\cos\beta_1\cos\beta_2\cos\delta\bigr)\Bigr],
\end{aligned}
$$

writing $\Sigma_x = (3\cos^2 x - 1)/2$ for the second-rank term of each angle
({cite}`sindbert2011`, eq. 9;
{src}`chisurf/core/fluorescence/anisotropy/kappa2.py#kappasq_all_delta`). Setting
both order parameters to zero recovers $\kappa^2 = 2/3$ exactly, which is the
check to run when the numbers look wrong.

Use WIC when you have the anisotropies and want the range of $\kappa^2$ that is
*geometrically consistent* with them.

**Diffusion with traps (DWT).** A different physical picture: a fraction of the
molecules has the dye trapped in a fixed orientation while the rest reorients freely. The trapped fractions are $x_D = r_{\infty,D}/r_0$ and $x_A = r_{\infty,A}/r_0$: a trapped dye keeps $r_0$, a free one depolarizes completely.
Four sub-populations follow — both free, donor trapped, acceptor trapped, both
trapped — each with its own transfer rate. The observable efficiency is their
weighted sum, and the reported $\kappa^2$ is the single value that would
reproduce that efficiency
({src}`chisurf/core/fluorescence/anisotropy/kappa2.py#kappasq_dwt`).

This is why DWT needs the efficiency (**FRET E**) as an input and WIC does not: DWT
averages *efficiencies*, which is non-linear in distance, so it has to know where
on the $E(R)$ curve the molecule sits. Averaging rates and averaging efficiencies
give different answers, and the difference is largest at mid-range $E$ — exactly
where most experiments are run.

Use DWT when the suspicion is sticking or a distinct immobile sub-population
rather than a uniformly restricted linker.

## From a κ² distribution to a distance error

The output that matters is not $\langle\kappa^2\rangle$ but the spread of distances
consistent with the data. For each sampled $\kappa^2$ the true distance is related to
the apparent one, which was computed with the assumed $\kappa^2$, by

$$
\frac{R_{DA}}{R_{\text{app}}}
  = \left(\frac{\kappa^2}{\kappa^2_{\text{assumed}}}\right)^{1/6},
$$

so the $\kappa^2$ histogram converts directly into a distribution of relative
distance error ({src}`chisurf/core/fluorescence/general.py#kappa2_to_distance_ratio`).
That distribution is the number to quote — a distance with a stated systematic
range, rather than a distance with an unstated assumption.

Typical outcomes: dyes on long flexible linkers with $r_\infty/r_0 \lesssim 0.2$ give
distance errors under about 10% (95% of the WIC distribution), which is smaller than
most people expect and is the empirical reason $\kappa^2 = 2/3$ has survived. Values of
$r_\infty/r_0$ above roughly 0.5 in either dye widen the bound quickly, and a large
$r_\infty^{AD}$ with small $\delta$ is the worst case, because it means the dyes are
both restricted *and* mutually aligned.

The $\kappa^2$ distribution can also be propagated into a fitted distance
distribution rather than reported alongside it, which is what
{src}`chisurf/core/fluorescence/general.py#convolve_distance_with_k2_ratio` does
for the TCSPC FRET models ({ref}`concept-distance-distributions`).

## What to do about it

In order of cost:

1. **Measure the donor and acceptor anisotropy decays** on the donor-only and
   acceptor-only samples. This is not optional in quantitative FRET, and it is
   the input to everything above.
2. **Use longer or more flexible linkers.** Reducing $S^2$ shrinks the bound at
   the source, at the price of a larger positional uncertainty that the
   accessible-volume model then has to carry
   ({ref}`concept-accessible-volume`).
3. **Measure $r_\infty^{AD}$** if the bound is still too wide, and use $\delta$.
4. **Report the bound.** A distance quoted with a $\kappa^2$-derived systematic
   range is a result; the same distance quoted bare is an assumption.

Two things that do *not* help: assuming $\kappa^2 = 2/3$ harder, and averaging
over many labelling positions in the hope that orientation errors cancel — they
do not, because $E(R)$ is non-linear.

## See also

- Fundamentals: {ref}`fundamentals-energy-transfer` (where $\kappa^2$ enters
  $R_0$) · {ref}`fundamentals-polarization` (photoselection, $r_\infty$, and the
  cone).
- Guide: {doc}`/guides/61_kappa2_distribution`.
- Related concepts: {ref}`concept-fret` · {ref}`concept-anisotropy` ·
  {ref}`concept-accessible-volume` · {ref}`concept-accurate-fret`.
- Implementation: {src}`chisurf/core/fluorescence/anisotropy/kappa2.py#kappasq`
  (the WIC expression) ·
  {src}`chisurf/core/fluorescence/anisotropy/kappa2.py#kappasq_all_delta` ·
  {src}`chisurf/core/fluorescence/anisotropy/kappa2.py#kappasq_dwt` ·
  {src}`chisurf/core/fluorescence/anisotropy/kappa2.py#s2delta` ·
  {src}`chisurf/core/fluorescence/anisotropy/kappa2.py#p_isotropic_orientation_factor`;
  plugin `chisurf/plugins/calculator/kappa2_dist/`.
- Literature: {cite}`dale1979` established that measured depolarization bounds
  $\kappa^2$; {cite}`sindbert2011` gives the order-parameter form used here and
  the linker-length measurements behind it; {cite}`peulen2017` carries dye
  mobility and the $\kappa^2$ uncertainty into time-resolved FRET analysis;
  {cite}`lakowicz2006`,
  energy-transfer chapters, for the geometry and the averaging regimes.
