---
type: Concept
title: Distance distributions from the donor decay
description: A single donor–acceptor distance gives a single transfer rate and therefore a single-exponential quenched donor decay.
tags: [concepts, fret, tcspc, decay]
anchor: concept-distance-distributions
---

(concept-distance-distributions)=
# Distance distributions from the donor decay

A single donor–acceptor distance gives a single transfer rate and therefore a
single-exponential quenched donor decay. Real molecules almost never do that:
the linkers are flexible, the molecule is conformationally heterogeneous, or
both. The donor decay in the presence of acceptor then carries information a
steady-state efficiency cannot — not only the *mean* distance but the **width**
of the distribution.

This page covers what that information is, what limits it, and which of
ChiSurf's models to fit. The transfer physics is in
{ref}`fundamentals-energy-transfer`; the decay machinery — reconvolution,
nuisance terms, statistics — is in {ref}`concept-tcspc-lifetime`.

## Why an efficiency is not enough

A steady-state efficiency is one number, so it yields one distance. Since $E(R)$
is steep and non-linear, that distance is not the mean of the underlying
distribution:

$$
\langle E \rangle = \int p(R)\,\frac{R_0^6}{R_0^6 + R^6}\,\mathrm{d}R
\;\neq\; E(\langle R \rangle).
$$

$E(R)$ changes curvature at $R = (5/7)^{1/6}R_0 \approx 0.95\,R_0$: it is
concave below and convex above. So a symmetric $p(R)$ centred beyond
$\approx 0.95\,R_0$ gives $\langle E\rangle > E(\langle R\rangle)$ and
$E^{-1}(\langle E\rangle)$ returns a distance that is too short; centred inside,
the bias reverses and the distance comes back too long. For $R_0 = 50$ Å and a
Gaussian of $\sigma = 8$ Å, $\langle R\rangle = 40$ Å returns 41.4 Å and
$\langle R\rangle = 65$ Å returns 62.9 Å. Nothing in the measurement announces
either.

The time-resolved donor decay does not have this problem. Each sub-population
contributes its own exponential, so the decay is the distribution, weighted
{cite}`grinvald1972`:

$$
I_{DA}(t) = I_{D(0)}(t) \int p(R)\,
            \exp\!\left[-\frac{t}{\tau_{D(0)}}\left(\frac{R_0}{R}\right)^{6}\right]
            \mathrm{d}R .
$$

Fitting this — rather than a sum of free exponentials — is what turns a decay
into a distance distribution, first done for flexible oligopeptides
{cite}`haas1975`.

## What the decay can and cannot resolve

The kernel above is a Laplace-like transform, and inverting it is
ill-conditioned {cite}`istratov1999`. The practical limits, which matter more
than the formalism {cite}`peulen2017`:

- **The mean is easy, the width is not.** Recovering $\langle R\rangle$ needs a
  few thousand photons; recovering the width needs one to two orders of
  magnitude more, and recovering a *shape* (bimodal versus broad-unimodal)
  more again.
- **Distances outside $0.5R_0$–$2R_0$ contribute almost nothing.** A
  sub-population beyond $2R_0$ transfers so little that it is indistinguishable
  from donor-only; one below $0.5R_0$ is quenched so completely that it barely
  emits. A wide distribution is therefore *clipped* by the window, and its
  recovered width is a lower bound.
- **The donor-only decay must be known.** $I_{D(0)}(t)$ enters as a factor, so a
  multi-exponential donor-only decay must be measured on the same construct and
  carried through — not assumed single-exponential. This is the single most
  common way a distance distribution goes wrong.
- **A broad distribution and a distribution of $\kappa^2$ look alike.** Both
  broaden the decay. Bounding $\kappa^2$ from anisotropy
  ({ref}`concept-kappa2-orientation`, {cite}`dale1979`) is what separates them, and ChiSurf can
  fold the $\kappa^2$ spread into the distance distribution explicitly
  ({src}`chisurf/core/fluorescence/general.py#convolve_distance_with_k2_ratio`).

(concept-distance-distributions-models)=
## Choosing what $p(R)$ to fit

The choice is a modelling decision, not a technical one, and it is where the
physics enters. ChiSurf ships four distribution models, roughly in increasing
amount of assumed structure, plus a discrete one.

**Gaussian** (`FRET: Gaussian distances`). One or more Gaussians in $R$, each with a
mean and a width. Assumes nothing about the polymer, which makes it the default when the
question is "how broad is this?" rather than "which chain model applies?". Several
Gaussians describe discrete conformational states, and the usual caution applies — two
Gaussians will fit a broad unimodal distribution convincingly. The Gaussian is the form
used since the first decay-based distance distributions {cite}`haas1975`. On the default distance axis
the weights are those of $G(R)/R$ rather than $G(R)$, see
[the weights on the distance axis](#the-weights-on-the-distance-axis).

(concept-wlc)=
**Worm-like chain** (`FRET: worm-like chain`). A chain with the contour length $l$ and the persistence length $l_p$, the standard model for a semi-flexible chain such as duplex DNA or an unfolded but stiff peptide. Two physical parameters instead of a free shape, so it is far better conditioned — when the model is right. With **Use dye linker** the two linkers together add a Gaussian vector to the end-to-end vector, with the standard deviation `w` along each axis; the mean square distance grows by $3w^2$.

The distribution of the end-to-end vector of a worm-like chain has no closed
form. ChiSurf uses the interpolation formula of Becker, Rosa and Everaers
{cite}`becker2010` as it is written in Supplementary Note 6 of
{cite}`barth2022`. With the reduced distance $r = R_{DA}/l$ and the stiffness
$\kappa = l_p/l$,

$$
q(r) \propto \Big(\frac{1 - c\,r^2}{1 - r^2}\Big)^{5/2}
\exp\!\Big[\frac{\sum_{i=-1}^{0}\sum_{j=1}^{3} c_{ij}\,\kappa^{i}\,r^{2j}}{1 - r^2}\Big]\,
\exp\!\Big[-\frac{d\,\kappa\,a\,b\,(1+b)\,r^2}{1 - b^2 r^2}\Big]\,
I_0\!\Big[-\frac{d\,\kappa\,a\,(1+b)\,r}{1 - b^2 r^2}\Big]
$$

for $0 \le r < 1$, with the modified Bessel function $I_0$,

$$
a = 14.054,\quad b = 0.473,\quad
c = 1 - \big[1 + (0.38\,\kappa^{-0.95})^{-5}\big]^{-1/5},
$$

$d = 1$ for $\kappa < 1/8$, and for $\kappa \ge 1/8$

$$
d = 1 - \Big[\frac{0.177}{\kappa - 0.111} + 6.40\,(\kappa - 0.111)^{0.783}\Big]^{-1},
$$

$$
\begin{pmatrix} c_{-1,1} & c_{-1,2} & c_{-1,3} \\ c_{0,1} & c_{0,2} & c_{0,3} \end{pmatrix}
= \begin{pmatrix} -3/4 & 23/64 & -7/64 \\ -1/2 & 17/16 & -9/16 \end{pmatrix}.
$$

The six coefficients $c_{ij}$ are also those of eq. 89 of {cite}`everaers2021`.
$q$ is the density of the end-to-end *vector*. All directions of the vector
belong to one distance, so the distribution of the distance is

$$
p(R_{DA}) \propto R_{DA}^2\; q(R_{DA}/l).
$$

The second moment of this $p(R_{DA})$ can be compared with the exact value
for a worm-like chain, $\langle R^2\rangle = 2\,l_p\,l\,[1 - \kappa\,(1 - e^{-1/\kappa})]$:
for $\kappa$ from 0.02 to 2 the formula gives between 96.5 % and 100 % of it.

(concept-wlc-weights)=
*Weights in the fit model.* The model `FRET: worm-like chain` weights each
distance of its axis by this $p(R_{DA})$, that is by $q$ with the factor
$R_{DA}^2$. For $l$ = 100 Å and $l_p$ = 30 Å the mean distance is 62.5 Å and
the root mean square distance 64.5 Å on a linear axis (exact: 65.3 Å; 60 000
simulated chains: 63.4 and 65.3 Å). With $R_0$ = 52 Å the efficiency is 0.326
(simulated chains: 0.310). On the logarithmic axis that the model has at first,
the weights are those of $p(R_{DA})/R_{DA}$
([the weights on the distance axis](#the-weights-on-the-distance-axis)): mean
55.9 Å, efficiency 0.438. A persistence length that is to be compared with
another method needs **Linear distance axis**.

```{note}
Versions before release 26.1 used $c_{-1,2} = -23/64$ and weighted the
distances by $q$ without the factor $R_{DA}^2$. Short distances weighed too
much, and a fitted persistence length came out two to three times too long on
a linear axis and up to nearly five times on the logarithmic axis. For
$l$ = 100 Å and $R_0$ = 52 Å those versions reached $E$ = 0.678 at
$l_p$ = 37 Å, where the chain has 12 Å. The factor depends on the chain, so an
old value cannot be converted. Fit such data again. The numbers are in the
changelog of release 26.1 under *Results that change*.
```

**SAW-ν** (`FRET: self-avoiding chain (SAW-ν)`). A self-avoiding walk parameterized by the RMS
end-to-end distance and the Flory scaling exponent $\nu$
{cite}`flory1949`, in the des Cloizeaux form
$p(R) \propto R^{2+(\gamma-1)/\nu}\exp[-(R/r_0)^{1/(1-\nu)}]$
{cite}`descloizeaux1974` {cite}`zheng2018` with $\gamma = 1.1615$
{cite}`leguillou1980`. This is the model for an intrinsically disordered or
unfolded protein {cite}`obrien2009`, and $\nu$ is the observable worth having:
$\nu \approx 0.59$ is a good solvent (expanded), $\nu \to 1/3$ a poor one
(collapsed globule), $\nu = 0.5$ the theta state
{cite}`hofmann2012` {cite}`schuler2016`. Fitting $\nu$ rather than assuming it
is what makes the measurement a statement about chain–solvent interaction.

**Ising chain** (`FRET: Ising two-state chain`). A two-state chain in which a field drives
folded (compact) against unfolded (expanded) segments, with a nearest-neighbour
coupling for cooperativity — the helix–coil model of {cite}`zimm1959` with a
Gaussian bond per residue state, solved by a transfer-matrix product. It gives a
distance distribution that changes shape with the field rather than merely
shifting.

```{note}
Versions before release 26.1 did not normalise the weights of the SAW-ν chain
and of the Ising chain. With the start values of the models on the logarithmic
axis the weights summed to 0.46 (SAW-ν) and 0.72 (Ising chain), so the molecules
with acceptor counted less than those without. A fitted `x_D,0` of 0.30 stood
for a real fraction of 0.48 (SAW-ν) and 0.37 (Ising chain); a real fraction of
0.30 came out as 0.16 and 0.24. The sum depends on the parameters of the chain,
so an old value cannot be converted. Fit such data again.
```

**Discrete distances** (`FRET: discrete distances`) is the degenerate case: a
few donor–acceptor distances, each with an amplitude and no width. Useful when
the distribution is genuinely a small number of states and you would rather not
impose a shape on it.

For the workflow and worked parameter sweeps, see
{doc}`/guides/03_polymer_distance_distributions`.

## The weights on the distance axis

The models are evaluated on a grid of distances, by default 96 points from 1 to 130 Å spaced
**logarithmically**. The rows `Rmin [Å]`, `Rmax [Å]` and `Points` of the distance box of the model
set the grid. The value of $p(R)$ at each grid point is used as the weight of that point, and
the weights are normalised to sum 1. Points on a logarithmic axis lie closer together at short
distances, so the distribution actually used is

$$
p(R) \propto \frac{G(R)}{R} \quad\text{(logarithmic axis)}, \qquad
p(R) \propto G(R) \quad\text{(linear axis)}.
$$

This holds for the Gaussian, worm-like chain, SAW-ν and Ising models of TCSPC and for the Gaussian
and SAW-ν models of PDA. It shifts the mean to about $\mu - \sigma^2/\mu$: a fitted centre of 50 Å with a width of
6 Å stands for a distribution with a mean of 49.3 Å, with a width of 12 Å for one of 46.6 Å. The
transfer efficiency and the mean lifetime change accordingly. With $R_0 = 52$ Å and
$\tau_{D(0)} = 4$ ns:

| $\mu$, $\sigma$ | mean lifetime, log axis | mean lifetime, linear axis | $E$, log axis | $E$, linear axis |
|---|---|---|---|---|
| 50 Å, 6 Å | 1.680 ns | 1.759 ns | 0.580 | 0.560 |
| 50 Å, 12 Å | 1.490 ns | 1.764 ns | 0.628 | 0.559 |

More grid points do not change this. What it means for a result: on the logarithmic axis the fitted
`R_DA` and `w` describe $G(R)/R$, not a Gaussian in $R$. The same decay fitted on the linear axis
returns a shorter centre and, for a broad distribution, another width. Neither axis is wrong, but
the two sets of numbers are not the same quantity. For a Gaussian in $R$, switch on
**Linear distance axis** in the distance box of the decay model (**Gaussian distances**, **Chain**,
**SAW chain** or **Ising chain**), or set **Scale** to *lin* on the
**FRET distance axis** page of **File → Setup → Settings** for PDA. When you report a mean and a
width, say which axis was used, and compare only results obtained on the same axis.

## The dye is not at the attachment point

Every distance above is between the *dyes*, not between the labelled residues. A
linker places each fluorophore in a cloud of accessible positions several
ångström across, so a measured $\langle R_{DA}\rangle$ and a structural
$C_\alpha$–$C_\alpha$ distance are different quantities and can differ by
nanometres.

This is not a correction to apply afterwards — the cloud has to be modelled, and
its width adds to the measured distribution width. The accessible-volume
treatment {cite}`sindbert2011` {cite}`kalinin2012` and the three distinct
distance measures it produces are in {ref}`concept-accessible-volume`.

## Reading a result

Before believing a recovered width, check in this order:

1. **Is the donor-only reference right?** Fit $I_{D(0)}(t)$ on the same
   construct. A donor whose own decay is multi-exponential and modelled as
   single-exponential puts that heterogeneity into $p(R)$.
2. **Is the width above the $\kappa^2$ floor?** Compute the orientational
   contribution ({ref}`concept-kappa2-orientation`) and compare. A width at or
   below it is not a distance distribution.
3. **Does the fit survive a model change?** If a Gaussian and a worm-like chain
   fit equally well and disagree about the width, the data do not determine the
   width — report that rather than the model that gave the prettier number.
4. **Is the distribution inside the window?** Mass near $2R_0$ is
   unconstrained; the fit will place it wherever the prior or the parameter
   bound allows.
5. **Are the uncertainties from a profile or a chain, not a diagonal?**
   Distribution parameters are strongly correlated with each other and with the
   nuisance terms ({ref}`concept-parameter-uncertainty`).

(concept-distance-distributions-summary)=
## Model summary

This is what the models `FRET: Gaussian distances`, `FRET: discrete distances`,
`FRET: worm-like chain`, `FRET: self-avoiding chain (SAW-ν)` and
`FRET: Ising two-state chain` of the experiment TCSPC compute.

**Assumptions.** The distance does not change while the donor is excited
(a static distribution). Every donor lifetime is quenched by every distance in
the same way. One $R_0$ holds for all distances. A fraction $x_{D(0)}$ of the
molecules has no acceptor.

**Fitted equation.** A distance $R$ adds the transfer rate

$$
k_\mathrm{RET}(R) = \frac{1}{\tau_0}\,\frac{\kappa^2}{2/3}
                    \left(\frac{R_0}{R}\right)^{6}
$$

to every decay rate of the donor. With the donor lifetimes $\tau_{D(0),i}$
(fractions $x_i$) and the weights $p_j$ of the distances $R_j$ (sum 1) the decay
is

$$
I(t) = \big(1 - x_{D(0)}\big) \sum_i x_i \sum_j p_j\,
       \exp\!\Big[-t\Big(\frac{1}{\tau_{D(0),i}} + k_\mathrm{RET}(R_j)\Big)\Big]
       \;+\; x_{D(0)} \sum_i x_i\, e^{-t/\tau_{D(0),i}} .
$$

$I(t)$ then takes the place of the sum of exponentials in the equation of
{ref}`concept-tcspc-lifetime-summary`: convolution with the IRF, scatter,
background, and the polarization if one is chosen.

$\tau_0$ is the donor lifetime that belongs to the quantum yield used for
$R_0$. It is a number of its own and does not follow the fitted donor
lifetimes. $R_0$ is given for $\kappa^2 = 2/3$; another `κ^2` scales the rate.

**The weights $p_j$.** The distances $R_j$ are the points of the distance axis
(1 to 130 Å, 96 points, logarithmic; see
[the weights on the distance axis](#the-weights-on-the-distance-axis)).

- *Gaussian distances.* Component $c$ has the weights
  $g_c(R_j) \propto \exp[-z_j^2/2]$ with $z_j = (R_j - R_{DA,c})/w_c$, so `w` is
  the standard deviation, not the full width at half maximum. Each component is
  normalised to sum 1 and the components are added with their fractions $x_c$.
  A shape `k` other than 0 skews the component:
  $z_j = -\ln[1 - k_c (R_j - R_{DA,c})/w_c]/k_c$. A positive `k` gives a tail to
  short distances and no weight beyond $R_{DA,c} + w_c/k_c$; a negative `k` the
  reverse.
- *Distance between gaussians* (the switch of the same box). The donor and the
  acceptor each have a Gaussian cloud of positions around a mean position; the
  mean positions are $R_{DA,c}$ apart and the difference vector has the width
  $w_c$ in each direction. Integrating that three-dimensional Gaussian over the
  sphere of radius $R$ gives

  $$
  p(R) \propto \frac{R}{R_{DA,c}}
       \Big[e^{-(R-R_{DA,c})^2/2w_c^2} - e^{-(R+R_{DA,c})^2/2w_c^2}\Big].
  $$

  Here `R_DA` is the distance between the mean positions ($R_{mp}$), which is
  shorter than the mean distance.
- *Discrete distances.* Each distance $R_{DA,c}$ itself with its fraction
  $x_c$; no axis.
- *Worm-like chain, SAW-ν, Ising chain.* The chain's distribution on the
  distance axis, see {ref}`above <concept-distance-distributions-models>`.

**Parameters as the program shows them.**

| Box | Name | Symbol | Unit | Meaning |
|---|---|---|---|---|
| **Donor** | `x_L,i`, `τ_L,i` | $x_i$, $\tau_{D(0),i}$ | 1, ns | decay of the donor without acceptor; fixed at first, take them from the donor-only sample |
| **FRET parameters** | `τ_0` | $\tau_0$ | ns | lifetime that belongs to $R_0$; fixed, 4 ns at first |
| | `R_0` | $R_0$ | Å | Förster radius for $\kappa^2 = 2/3$; fixed, 52 Å at first |
| | `κ^2` | $\kappa^2$ | 1 | orientation factor; fixed, 2/3 at first ({ref}`concept-kappa2-orientation`) |
| | `x_D,0` | $x_{D(0)}$ | 1 | fraction of molecules without acceptor, 0…1; free at first |
| | `E_FRET` | $E$ | 1 | computed, not fitted: $1 - \langle\tau\rangle_x / \langle\tau_{D(0)}\rangle_x$ of the whole sample, the molecules without acceptor included |
| **Gaussian distances** | `R_DA,c` | $R_{DA,c}$ | Å | centre of component $c$, inside the distance axis |
| | `w_c` | $w_c$ | Å | standard deviation; fixed, 6 Å at first |
| | `k_c` | $k_c$ | 1 | skew, −10…10; fixed, 0 at first |
| | `x_c` | $x_c$ | 1 | fraction of the component; the program normalises the sum to 1 |
| | **Linear distance axis** | | | off: grid points evenly spaced in $\ln R$, which weights $p(R)$ by $1/R$; on: evenly spaced in $R$. Also in the boxes **Chain**, **SAW chain** and **Ising chain** |
| | `Rmin [Å]`, `Rmax [Å]`, `Points` | | Å, Å, 1 | the distance axis: 1 Å, 130 Å, 96 points at first. Also in the three chain boxes |
| **Discrete distances** | `R_DA,c`, `x_c` | $R_{DA,c}$, $x_c$ | Å, 1 | distance and its fraction |
| **Chain** | `l`, `lp`, `w` | | Å | contour length, persistence length, width of the dye linker; `w` acts only with **Use dye linker** |
| **SAW chain** | `Rrms`, `nu` | $\langle R^2\rangle^{1/2}$, $\nu$ | Å, 1 | root-mean-square end-to-end distance, scaling exponent (0.3…0.95) |
| **Ising chain** | `N`, `bS`, `bU`, `J`, `h` | | 1, Å, Å, 1, 1 | residues (fixed), bond length of the folded and of the unfolded state, coupling, field |

Because `E_FRET` counts the molecules without acceptor, it is
$(1 - x_{D(0)})$ times the efficiency of the molecules that have one. The
rows of the boxes **Convolution**, **Generic**, **Corrections** and
**Anisotropy** are those of {ref}`concept-tcspc-lifetime-summary` and
{ref}`concept-anisotropy-summary`.

**Objective and uncertainty.** As for every decay fit:
{ref}`concept-tcspc-lifetime-summary`, {ref}`concept-fitting-objectives`,
{ref}`concept-parameter-uncertainty`. The parameters of a distribution are correlated with each other and with
`x_D,0`; read their uncertainty from a parameter scan or a sampled
posterior, not from the column *Error* alone.

**Order of the calculation.** (1) Donor lifetimes. (2) Distances and their
weights. (3) Each donor lifetime with each transfer rate. (4) The molecules
without acceptor are added. (5) Polarization, if chosen. (6) Everything of the
lifetime model: IRF, scatter, background, pile-up, linearization.

**Where the model fails.** Distances that change within the donor lifetime
(nanoseconds) do not give this decay: motion brings more donors close to an
acceptor before they emit, and the fit returns distances that are too short. Distances below $0.5 R_0$ or above $2 R_0$ are not resolved. A wrong
donor-only decay goes into $p(R)$. A width and a distribution of $\kappa^2$
cannot be told apart from the decay alone. The fitted centre and width belong
to the axis in use: see
[the weights on the distance axis](#the-weights-on-the-distance-axis).

**Checked.** Model `FRET: Gaussian distances`, one donor lifetime of 4 ns,
$\tau_0$ = 4 ns, $R_0$ = 52 Å, $R_{DA}$ = 50 Å, $w$ = 6 Å, without convolution,
against the equations above computed separately: the decays agree in all of
the first 1500 channels within 5 × 10⁻⁵, and `E_FRET` is 0.5799 in both. Read
as a full width at half maximum, $w$ would give 0.5628. With `x_D,0` = 0.3 the
decay is 0.7 of the first plus 0.3 of the donor decay (difference below
10⁻¹⁵) and `E_FRET` is 0.4059. $\kappa^2$ = 1 gives 0.6652, $\tau_0$ = 2 ns
0.7206, a donor lifetime of 2 ns 0.4269, $R_0$ = 60 Å 0.7500; `k` = 0.5 gives
0.7257 and `k` = −0.5 0.4677; **Distance between gaussians** gives 0.5602 with
$w$ = 6 Å and 0.5566 with $w$ = 15 Å; one discrete distance of 50 Å gives
0.5586: each as the equation says, to four digits. With
**Linear distance axis** the Gaussian gives 0.5602, with 48, 96 and 512
`Points` alike and for an axis from 20 to 100 Å as well; an axis that ends at
60 Å cuts the distribution and gives 0.5743. For the worm-like chain the
equation was computed separately and compared with the exact second moment
({ref}`above <concept-wlc>`).

**Module.** The distributions are the nodes `GaussianDistances`,
`DiscreteDistances` and the chain nodes of IMP.bff; the transfer rates and the
donor-only fraction the node `FRETSpectrumNode`. ChiSurf's side is
{src}`chisurf/core/models/description.py` and the editor
{src}`chisurf/core/models/tcspc/classic_editor.py`.

## See also

- Fundamentals: {ref}`fundamentals-energy-transfer` (the $1/R^6$ kernel and the
  usable window) · {ref}`fundamentals-photon-statistics` (why the width costs so
  many more photons than the mean).
- Guide: {doc}`/guides/03_polymer_distance_distributions`.
- Related concepts: {ref}`concept-tcspc-lifetime` ·
  {ref}`concept-kappa2-orientation` · {ref}`concept-accessible-volume` ·
  {ref}`concept-fret` · {ref}`concept-mfd-fitting`.
- Implementation: IMP.bff model descriptions `tcspc_fret_gaussian`,
  `tcspc_fret_worm_like_chain`, `tcspc_fret_saw_nu`, `tcspc_fret_ising_chain`,
  `tcspc_fret_discrete`, with their editor layouts in
  `chisurf/core/models/views/tcspc_fret_*.view.json`; the $p(R)$ kernels
  {src}`chisurf/core/math/functions/rdf.py`;
  distance/rate conversions
  {src}`chisurf/core/fluorescence/general.py#distribution2rates` and
  {src}`chisurf/core/fluorescence/general.py#gaussian2rates`.
- Literature: {cite}`lakowicz2006`, the chapter on time-resolved energy transfer
  and conformational distributions of biopolymers; {cite}`grinvald1972` and
  {cite}`haas1975` for the method; {cite}`peulen2017` for what a decay can
  resolve; {cite}`schuler2016` and {cite}`obrien2009` for the polymer models;
  {cite}`sindbert2011` for what the linker contributes to the measured width.
