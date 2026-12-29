---
type: Concept
title: Transfer to an acceptor density, and dimensionality
description: Donor decays quenched by acceptors spread at random in a volume, a plane or a line, the characteristic density C0, why the decay shape reveals the dimensionality, and how to fit it.
tags: [concepts, fret, tcspc, decay, fitting]
anchor: concept-distributed-acceptors
---

(concept-distributed-acceptors)=
# Transfer to an acceptor density, and dimensionality

Every expression in {ref}`concept-fret` assumes one donor and one acceptor at
one distance. That assumption fails whenever the acceptors are *not placed* but
*spread*: dye molecules dissolved in solution, lipid-attached probes across a
membrane, intercalators along a double helix. The donor is then surrounded by
many acceptors at many distances, and the quantity the experiment determines is
an acceptor **density**, not a distance.

The useful surprise is that the donor decay still has a closed form, and that
its shape depends on the **dimensionality** of the acceptor distribution. A
volume, a plane and a line give three different decay laws, distinguishable in
practice.

## The three decay laws

A donor transfers to an acceptor at the distance $R$ with the rate
$k(R) = \tau_0^{-1}\,(R_0/R)^6$. $\tau_0$ is the lifetime of the donor for which
$R_0$ was calculated. For acceptors placed at random, without diffusion and
without a distance of closest approach, the average over all placements is
{cite}`foerster1949` {cite}`wolber1979` {cite}`blumen1979`

$$
I_{DA}(t) = I_D(t)\,
  \exp\!\left[-\Gamma\!\left(1 - \tfrac{d}{6}\right)\frac{C}{C_0}
  \left(\frac{t}{\tau_0}\right)^{d/6}\right],
\qquad
I_D(t) = \sum_i x_i\,e^{-t/\tau_i} ,
$$

with $d = 3, 2, 1$ for a volume, a plane and a line: Förster's $t^{1/2}$ law
{cite}`foerster1949`, its two-dimensional counterpart {cite}`wolber1979`, and
the general $d$-dimensional form {cite}`blumen1979`. $I_D(t)$ is the decay of
the donor without acceptors. The exponent $d/6$ of the time (a half, a third,
a sixth) is the signature of the dimensionality.

The literature writes the law for a donor with one lifetime
$\tau_{D(0)} = \tau_0$ and with the reduced density
$\eta_d = \tfrac12\Gamma(1 - d/6)\,C/C_0$:

$$
I_{DA}(t) = I_D^0\,\exp\!\left[-\frac{t}{\tau_{D(0)}}
  - 2\eta_d\left(\frac{t}{\tau_{D(0)}}\right)^{d/6}\right] .
$$

| Dimensionality | Physical case | Exponent | $C_0$ | $\eta_d$ at $C=C_0$ |
|---|---|---|---|---|
| 3 | dyes in solution | $t^{1/2}$ | $\left(\tfrac{4}{3}\pi R_0^3\right)^{-1}$ | $\sqrt\pi/2 = 0.886$ |
| 2 | probes in a membrane | $t^{1/3}$ | $\left(\pi R_0^2\right)^{-1}$ | $0.677$ |
| 1 | intercalators along DNA | $t^{1/6}$ | $\left(2R_0\right)^{-1}$ | $0.564$ |

$C_0$ is defined so that $C/C_0$ is *the mean number of acceptors within $R_0$
of the donor*: in a sphere of radius $R_0$, a circle of radius $R_0$, or a
segment of half-length $R_0$. For $R_0$ = 52 Å this is 2.82 mM in solution
($396/R_0^3$ mol/L with $R_0$ in Å), one acceptor per 85 nm² in a membrane
(about one per 130 lipids of 0.65 nm²), and one per 104 Å along a line (one
per 31 base pairs).

:::{note}
Some texts use another reference concentration for three dimensions,
$A_0 = 447/R_0^3$ mol/L, and write the exponent as $-2\,(A/A_0)\,(t/\tau)^{1/2}$
{cite}`lakowicz2006`. It is the same law: $A_0 = (2/\sqrt\pi)\,C_0$. A density given in units of
$A_0$ is 1.13 times smaller than $C/C_0$ here.
:::

```{figure} /guides/figures/acceptor_density.png
:alt: donor decays and transfer efficiencies for 1-, 2- and 3-dimensional acceptor distributions
:width: 100%

Left, on log time: at the same $C/C_0$ and the same $\tau_{D(0)}$, the curves
**cross**. Lower dimensionality quenches harder at short times — the $t^{1/6}$
term rises fastest — and less overall, because there are fewer directions from
which an acceptor can be close. Right: transfer efficiency against density, with
$C = C_0$ marked. Computed with
{src}`chisurf/core/fluorescence/fret/acceptor_density.py#donor_decay`.
```

At $C = C_0$ and $\tau_{D(0)} = \tau_0$ the transfer efficiencies are
**72.4 %, 67.2 % and 64.2 %** in three, two and one dimensions. They come from
the integral $E = 1 - \int I_{DA}\,dt / \int I_D\,dt$, evaluated by adaptive
quadrature and by a dense trapezoid rule, which agree to four digits. For
three dimensions the closed form
$E = \sqrt\pi\,g\,e^{g^2}\,\mathrm{erfc}(g)$ with $g = \eta_3$ gives the same
72.4 % {cite}`foerster1949`.

## What this changes about the experiment

**Concentrations must be high.** $C_0$ corresponds to a few to tens of
millimolar for typical Förster radii. That is orders of magnitude above the
concentrations used in single-molecule work — which is exactly why distributed
transfer is a non-issue there, and why it is unavoidable in a labelled membrane
where the *local* two-dimensional density is high even though the bulk
concentration is not.

**The observable is a density, not a distance.** Fitting a single distance to a
acceptor population spread at random returns a number with no physical referent.
Conversely, a measured $C/C_0$ combined with a known $R_0$ gives the surface
density of acceptors, which for a membrane is a real structural quantity.

**The decay is non-exponential by construction.** A stretched exponential with
$t^{1/6}$ has infinite slope at the origin and no characteristic time. A sum of
exponentials will fit it, and the components will not be species — the same trap
as in {ref}`concept-maximum-entropy`, reached from a different direction. If a
multi-exponential fit of a membrane donor returns three lifetimes, ask whether
the model should have been this one instead.

**Dimensionality can be measured, with the donor's decay known.** The three
laws differ in shape, so the decay is a probe of the *geometry* the acceptors
occupy, not only of how many there are {cite}`baumann1986`. In a fit the
difference is clear only when the decay of the donor without acceptors is
known from a second sample; with the donor lifetime left free, a neighbouring
dimensionality fits almost as well
([Choosing the geometry](#choosing-the-geometry-fit-all-three-with-the-donor-fixed)).

## Assumptions, and when they break

- **No diffusion.** Donor–acceptor diffusion during the excited-state lifetime
  brings fresh acceptors into range and increases transfer above these
  expressions {cite}`thomas1978`. In fluid membranes at room temperature this is not negligible;
  the frozen-solution case is where the closed forms are exact.
- **No excluded volume.** Acceptors are allowed arbitrarily close to the donor.
  A real molecule has a distance of closest approach, which reduces the
  early-time quenching most — the same region where the dimensionality
  signature lives. {cite}`wolber1979` treats the excluded area in two
  dimensions; the model here does not.
- **Random distribution.** Clustering, phase separation or binding all break it,
  and they do so by producing a *local* density that is not the mean density.
  This is a feature if clustering is the question and a systematic error if it
  is not.
- **$\kappa^2 = 2/3$**, folded into $R_0$ as always. A rotationally frozen
  three-dimensional solution averages to an effective $\kappa^2 = 0.476$
  instead — the decay depends on $\langle|\kappa|\rangle^2$, not on
  $\langle\kappa^2\rangle$ {cite}`steinberg1971` — and needs
  $(0.667/0.476)^{1/2} = 1.18$-fold more acceptor for the same transfer
  ({ref}`concept-kappa2-orientation`).
- **One donor population.** Homo-transfer between donors is assumed absent,
  which requires the donor concentration to be low even when the acceptor
  concentration is high ({ref}`concept-energy-migration`).

## Fitting it

The model is **FRET: acceptor density (1, 2 or 3 dimensions)** of the
experiment TCSPC. Its form has the boxes **Convolution**, **Generic** and
**Corrections** of every decay model ({ref}`concept-tcspc-lifetime-summary`),
the box **Lifetimes** with the decay of the donor, and the box **Distributed
acceptors**:

| In **Distributed acceptors** | Name in a script | At first | Meaning |
|---|---|---|---|
| **Dimensionality** | `dimension` | **2-D (membrane)** | **3-D (solution)**, **2-D (membrane)** or **1-D (helix)**; a choice, not a fitted parameter |
| `C/C₀` | `C/C0` | 1, free | acceptors within $R_0$ of a donor |
| `τ_D(0) [ns]` | `tau0` | 4, fixed | $\tau_0$: the lifetime of the donor for which $R_0$ holds |
| `R₀ [Å]` | `R0` | 52, fixed | Förster radius; used for the density only |
| **E** | `E` | computed | $1 - \int I_{DA}\,dt/\int I_D\,dt$ of the fitted decay |
| **density** | `density [Å^-d]` | computed | $(C/C_0)\cdot C_0$ in Å⁻³, Å⁻² or Å⁻¹ |

The lifetimes `τ_L,i` and fractions `x_L,i` in **Lifetimes** are those of the
donor without acceptors, $I_D(t)$. One lifetime is there at first, and it is
free.

Before you fit:

- **Measure the donor without acceptors and fit it with the model
  `Lifetime`.** Enter its lifetimes and fractions in **Lifetimes** and fix
  them. Why this matters is shown below.
- **Set `τ_D(0) [ns]`.** It is not tied to the lifetimes in **Lifetimes**. For
  an $R_0$ that was calculated with the quantum yield of this donor, it is the
  donor's lifetime. Left at 4 ns for a donor of 2.5 ns, `C/C₀` comes out too
  large by $(4/2.5)^{d/6}$: 1.26, 1.17 and 1.08 times in three, two and one
  dimensions (fits of simulated decays gave 1.268, 1.173 and 1.085).
- **`R₀ [Å]` does not change the fit.** It converts `C/C₀` into the density.

Two things the model does not have:

- **No anisotropy.** The polarized decays are built from a spectrum of
  lifetimes, and this decay is not a sum of exponentials. Fit a decay at the
  magic angle or a total decay.
- **No distance.** The fitted quantity is a density.

### Choosing the geometry: fit all three, with the donor fixed

The dimensionality is not fitted. Fit the decay with each of the three and
compare $\chi^2_r$. The numbers below are from simulated decays of $10^6$
photons (donor 4 ns, $\tau_0$ = 4 ns, laser period 12.5 ns, 16 ps per channel,
an IRF 0.1 ns wide, 5 background counts per channel, Poisson noise), fitted by
the model with `C/C₀`, `n₀`, `ts` and `bg` free.

With the donor lifetime **fixed at 4 ns**:

| Simulated | Fitted as 1-D | Fitted as 2-D | Fitted as 3-D |
|---|---|---|---|
| **1-D**, $C/C_0$ = 1.70 | **1.701**, $\chi^2_r$ 1.05 | 0.884, $\chi^2_r$ 1.62 | 0.540, $\chi^2_r$ 3.63 |
| **2-D**, $C/C_0$ = 1.30 | 2.581, $\chi^2_r$ 4.17 | **1.302**, $\chi^2_r$ 1.04 | 0.804, $\chi^2_r$ 2.61 |
| **3-D**, $C/C_0$ = 0.90 | 2.970, $\chi^2_r$ 17.5 | 1.512, $\chi^2_r$ 4.11 | **0.900**, $\chi^2_r$ 1.06 |

The right law returns the density within 0.2 %, and each wrong law is rejected
by its $\chi^2_r$.

With the donor lifetime **free**, as the model starts (fitted lifetime in
brackets):

| Simulated | Fitted as 1-D | Fitted as 2-D | Fitted as 3-D |
|---|---|---|---|
| **1-D**, $C/C_0$ = 1.70 | **1.691**, $\chi^2_r$ 0.99 (4.01 ns) | 1.072, $\chi^2_r$ 1.08 (4.75 ns) | 0.820, $\chi^2_r$ 1.59 (6.48 ns) |
| **2-D**, $C/C_0$ = 1.30 | 1.949, $\chi^2_r$ 1.12 (3.18 ns) | **1.306**, $\chi^2_r$ 1.05 (4.01 ns) | 1.043, $\chi^2_r$ 1.37 (5.98 ns) |
| **3-D**, $C/C_0$ = 0.90 | 1.593, $\chi^2_r$ 1.21 (2.58 ns) | 1.086, $\chi^2_r$ 1.06 (3.00 ns) | **0.908**, $\chi^2_r$ 1.00 (4.02 ns) |

The right law still returns the density within 1 % (within 2.5 % in two
further sets of such decays). But three of the four fits with a neighbouring
law now have a $\chi^2_r$ of 1.06 to 1.12, which nobody would reject. They
return a density that is wrong by 21 to 50 % and a donor lifetime that is
wrong by 19 to 25 %. The free lifetime takes up the difference of the shapes.

:::{warning}
A wrong dimensionality returns a **plausible** density. Report a density only
after the three geometries were compared with the decay of the donor fixed.
:::

With $10^5$ photons and the donor fixed, the $\chi^2_r$ of a wrong law (1.09
to 1.26) was close to that of the right one (1.08 to 1.14); only a
three-dimensional decay fitted as one-dimensional stood out (1.94). So few
photons do not decide the dimensionality.

**E** and **density** are computed from the fitted values and have no error of
their own. Take the relative error of `C/C₀` for the density
({ref}`concept-parameter-uncertainty`).

## Using it from a script

The decay law, $C_0$ and the efficiency are functions for scripts. They hold
for a donor with one lifetime $\tau_{D(0)} = \tau_0$:

```python
import numpy as np
from chisurf.core.fluorescence.fret.acceptor_density import (
    characteristic_density, donor_decay, transfer_efficiency,
)

r0 = 52.0                                   # Angstrom
c0 = characteristic_density(r0, dimension=2)   # acceptors per A^2
print(f"one acceptor per {1/c0:.0f} A^2")

t = np.linspace(0.0, 20.0, 512)             # ns
decay = donor_decay(t, tau_d0=4.0, c_over_c0=0.8, dimension=2)
print(transfer_efficiency(0.8, dimension=2))
```

To go from a measured surface density $\sigma$ (acceptors per Å²) to the
argument these take, divide by $C_0$: `c_over_c0 = sigma / c0`.

(concept-distributed-acceptors-summary)=
## Model summary

This is what the fit model **FRET: acceptor density (1, 2 or 3 dimensions)**
computes. Everything around the decay law is that of the model `Lifetime`
({ref}`concept-tcspc-lifetime-summary`).

**Assumptions.**

1. The acceptors are placed at random in a volume, a plane or along a line,
   with a mean density $C$, and independently of each other.
2. Nothing moves during the lifetime of the donor.
3. An acceptor can be at any distance from the donor; there is no distance of
   closest approach.
4. The transfer to each acceptor has the rate $\tau_0^{-1}(R_0/R)^6$ with one
   $R_0$ ($\kappa^2 = 2/3$ for every pair).
5. The donors do not transfer to each other, and all donors see the same
   density.

**Fitted equation.** In the equation of the lifetime model, $I(t)$ is replaced
by

$$
I_{DA}(t) = \Big[\sum_i x_i\,e^{-t/\tau_i}\Big]\,
  \exp\!\left[-\Gamma\!\left(1 - \tfrac{d}{6}\right)\frac{C}{C_0}
  \left(\frac{t}{\tau_0}\right)^{d/6}\right] .
$$

The second factor falls steeply in the first channels (its slope is infinite
at $t = 0$). The model therefore takes the mean of $I_{DA}$ over each time
channel, not its value at the edge of the channel. With **Excitation**
*Periodic* the decays of the eight pulses before are added. The model is
always convolved with the IRF.

**Names in the program.**

| Box | Shown | Name in a script | Unit | At first |
|---|---|---|---|---|
| Lifetimes | `x_L,i`, `τ_L,i` | `xD0`, `tD0`, … | 1, ns | 1 fixed; 4, free |
| Distributed acceptors | `C/C₀` | `C/C0` | 1 | 1, free |
| Distributed acceptors | `τ_D(0) [ns]` | `tau0` | ns | 4, fixed |
| Distributed acceptors | `R₀ [Å]` | `R0` | Å | 52, fixed |
| Distributed acceptors | **E**, **density** | `E`, `density [Å^-d]` | 1, Å⁻ᵈ | computed |
| Convolution | `n_0` | `n0` | photons/ns | free |
| Convolution | `ts` | `timeshift` | channels | 0, free |
| Generic | `sc` | `scatter` | ns | 0, fixed |
| Generic | `bg` | `background` | photons | free |
| (result) | | `<tau>x donor` | ns | computed: $\sum x_i\tau_i$ of the donor |

`n_0` and `sc` mean what they mean in the lifetime model: with $C = 0$ a
donor of 4 ns and `n_0` = 1000 gives 4000 photons for any channel width, and
`sc` = 0.05 adds 50 photons with the shape of the IRF.

**Objective and uncertainty.** As in the lifetime model: $\chi^2$ with
weights from the data, errors of the fitted parameters from the fit
({ref}`concept-parameter-uncertainty`). **E** and **density** have no error.

**Where it fails.**

- **`τ_D(0) [ns]` is not tied to the donor.** A wrong value scales `C/C₀` by
  $(\tau_0^\mathrm{set}/\tau_0)^{d/6}$ and changes neither the fit nor
  $\chi^2_r$.
- **A free donor lifetime hides the dimensionality** and gives a wrong density
  with a good $\chi^2_r$ (tables above).
- **Few photons**: $10^5$ photons do not decide between neighbouring
  dimensionalities, even with the donor fixed.
- **The assumptions**: diffusion, a distance of closest approach, clusters and
  frozen orientations change the law itself
  ([Assumptions](#assumptions-and-when-they-break)); the model has no term for
  them.

**Checked.** For this page, with decays computed independently of the model
(the law integrated over each channel, the IRF and the earlier pulses
included): without noise the fit returns $C/C_0$ = 1.002 to 1.004 for 1.000 in
one, two and three dimensions and for channels of 4, 16 and 50 ps. At $C = 0$
the model equals the model `Lifetime` channel by channel (largest difference
of the normalised shapes $1.2\times10^{-8}$), the light before the pulse
included. **E** equals $1 - \int I_{DA}/\int I_D$ of the decay for
$\tau_0 \neq \tau_D$ and for a donor with two lifetimes (0.6408 in two
dimensions for 4 ns and 1 ns in equal fractions). $C_0$, $\eta_d$ and the
efficiencies of the table agree with their formulas to all digits given. With
scattered light of 2 % of the fluorescence and `sc` free, a two-dimensional
$C/C_0$ of 1.30 comes back as 1.31.

## See also

- Fundamentals: {ref}`fundamentals-energy-transfer` (the $1/R^6$ mechanism these
  laws integrate over).
- Related concepts: {ref}`concept-fret` (the single-distance case) ·
  {ref}`concept-distance-distributions` (a distribution of *linked* pairs, which
  is a different problem) · {ref}`concept-energy-migration` ·
  {ref}`concept-kappa2-orientation` · {ref}`concept-maximum-entropy`.
- Guide: {doc}`/guides/03_polymer_distance_distributions` — the linked-pair
  alternative, for when the acceptor is attached rather than dissolved.
- Implementation: the fit model is IMP.bff's description
  `tcspc_fret_acceptor_density` (the decay law per channel in
  `FRETAcceptorDensity.h`, the node `AcceptorDensityDecay`). The functions for
  scripts are
  {src}`chisurf/core/fluorescence/fret/acceptor_density.py#donor_decay` ·
  {src}`chisurf/core/fluorescence/fret/acceptor_density.py#characteristic_density`
  · {src}`chisurf/core/fluorescence/fret/acceptor_density.py#transfer_efficiency`;
  tests in `test/fluorescence/test_fret_acceptor_density.py` and
  `test/fitting/test_acceptor_density_model.py`.
- Literature: {cite}`foerster1949` (three dimensions), {cite}`wolber1979` (two),
  {cite}`blumen1979` (any $d$), {cite}`baumann1986` (geometry and orientation
  from the decay shape), {cite}`thomas1978` (diffusion); {cite}`lakowicz2006`,
  the chapter on energy transfer to multiple acceptors in one, two or three
  dimensions.
