---
type: Concept
title: Time-resolved fluorescence anisotropy
description: Fluorescence anisotropy measures how the polarization of emitted light decays as a fluorophore rotates.
tags: [concepts, anisotropy]
anchor: concept-anisotropy
---

(concept-anisotropy)=
# Time-resolved fluorescence anisotropy

Fluorescence **anisotropy** measures how the *polarization* of emitted light
decays as a fluorophore rotates. A molecule excited by polarized light emits
partially polarized fluorescence; as it tumbles during its excited-state
lifetime it scrambles that polarization. The rate of this depolarization reports
on **rotational mobility** — the size, shape and local viscosity of the emitter's
environment — a quantity orthogonal to the fluorescence lifetime
({ref}`concept-tcspc-lifetime`). This page explains what the polarized channels
are, how the anisotropy $r(t)$ is built from them, why the **G-factor** matters,
and how the rotational-correlation-time decay maps onto physical volume through
the Perrin equation.

For the step-by-step workflow in ChiSurf, see the guide
{doc}`/guides/10_lifetime_anisotropy_fitting`.

## Polarized excitation and detection

A polarized excitation pulse preferentially excites fluorophores whose
absorption dipoles are aligned with the excitation field (*photoselection*).
Immediately after excitation the excited population is therefore anisotropic. Two
detection channels, both after a polarizer, record this:

- **$I_\parallel$ (VV)** — emission polarized *parallel* to the (vertical)
  excitation polarization.
- **$I_\perp$ (VH)** — emission polarized *perpendicular* (horizontal) to it.

The subscripts name the two states of the excitation/emission polarizers, hence
the **VV / VH** convention ChiSurf uses for the two stacked polarized decays. A
third, **magic-angle (VM)** configuration sets the emission polarizer to
$54.7^\circ$. There the detector sees $I_\parallel/3 + 2I_\perp/3$, so the
recorded decay is *free of anisotropy* and proportional to the total intensity
$I(t)=I_\parallel + 2I_\perp$.

## The anisotropy function and the G-factor

The anisotropy is the normalized difference of the two channels,

$$
r(t) = \frac{I_\parallel(t) - G\,I_\perp(t)}{I_\parallel(t) + 2\,G\,I_\perp(t)}.
$$

The denominator $I_\parallel + 2G I_\perp$ is proportional to the *total*
emitted intensity, so $r$ is dimensionless and independent of concentration and
of the overall decay.

The **G-factor** $G$ corrects for the detection system's intrinsic polarization
bias: gratings, mirrors and detectors do not transmit and detect the two
polarizations equally, so a depolarized (isotropic) source would still give
$I_\parallel \ne I_\perp$. $G = S_\parallel / S_\perp$ is the ratio of the two
channel sensitivities, measured from a reference whose emission is truly
unpolarized (e.g. tail-region emission, horizontally polarized excitation, or a
freely tumbling small dye). Getting $G$ wrong shifts the whole $r(t)$ curve up
or down and biases the recovered $r_0$ and $r_\infty$. ChiSurf additionally
carries two small **channel-mixing** factors $l_1, l_2$ that account for
leakage between the polarized channels — chiefly the geometric
depolarization of a high-aperture objective {cite}`koshioka1995`, with
imperfect polarizers adding to it; the same correction is used for
single-molecule MFD {cite}`schaffer1999` and TIRF anisotropy imaging
{cite}`erdelyi2014`. They enter the anisotropy as

$$
r(t) = \frac{I_\parallel - G\,I_\perp}
{(1-3l_2)\,I_\parallel + (2-3l_1)\,G\,I_\perp},
$$

applied after the $G$ correction, and the forward model builds
$f_\parallel = f_\mathrm{VM}\,[1 + (2-3l_1)\,r]$ and
$f_\perp = f_\mathrm{VM}\,[1 - (1-3l_2)\,r]/G$ so the two invert exactly.

Tail-matched G = VV/VH must multiply the VH signal in both the
anisotropy and linked-mixing equations. An isotropic reference with VV = 2 VH
therefore gives G = 2 and r = 0. Applying that same ratio to VV instead creates
spurious anisotropy. Background subtraction can leave bins with a zero total
signal; their anisotropy is undefined, rather than a measured zero.

The tool **VV/VH G-Factor Calculator** measures $G$ by tail matching and reports its
standard deviation; it subtracts a background per channel when that correction
is switched on ({doc}`/guides/91_vv_vh_g_factor`). A slowly rotating reference
can in addition give one common value for $l_1$ and $l_2$. The detector setup
stores $G$, $l_1$ and $l_2$ for each detector; a calibration that fails leaves
the stored values as they are
([detector setup, reference calibration](../guides/87_channel_definition.md#6-independent-reference-calibration)).

## The fundamental anisotropy $r_0$

At $t=0$, before any rotation, the anisotropy takes its **fundamental** value
$r_0$, set purely by the angle $\theta$ between the absorption and emission
transition dipoles:

$$
r_0 = \frac{2}{5}\left(\frac{3\cos^2\theta - 1}{2}\right).
$$

For collinear dipoles ($\theta = 0$) this gives the theoretical maximum
$r_0 = 0.4$; for perpendicular dipoles ($\theta = 90^\circ$) it reaches its
minimum $-0.2$. Real fluorophores excited near their absorption maximum have
$r_0$ somewhat below $0.4$; ChiSurf's anisotropy group defaults to
$r_0 = 0.38$. $r_0$ sets the amplitude that the rotational decay starts from.

## The rotational-correlation-time decay

As the fluorophore tumbles, $r(t)$ relaxes from $r_0$ toward zero. For a
mixture of rotational modes the decay is a sum of exponentials,

$$
r(t) = \sum_i \beta_i\, e^{-t/\rho_i}, \qquad \sum_i \beta_i = r_0,
$$

where each **rotational correlation time** $\rho_i$ is a depolarization
timescale and $\beta_i$ its amplitude. A single small dye tumbling freely gives
one $\rho$; a dye rigidly attached to a large protein shows a fast $\rho$ (local
wobble of the linker) and a slow $\rho$ (global tumbling of the protein).
ChiSurf stores these as an interleaved rotation spectrum
$[\beta_1, \rho_1, \beta_2, \rho_2, \dots]$, mirroring the lifetime spectrum.

**Hindered rotation.** When the emitter cannot fully randomize — a dye confined
in a membrane or a bound protein sampling only a restricted cone — a fraction of
the initial anisotropy never decays. This residual is modeled by adding a
constant **$r_\infty$** (a $\rho\to\infty$ term):

$$
r(t) = (r_0 - r_\infty)\,e^{-t/\rho} + r_\infty .
$$

The size of $r_\infty/r_0$ measures the cone semi-angle of the restricted
motion (the order parameter), a common readout in membrane and structural work.

```{figure} figures/anisotropy_decays.png
:name: fig-anisotropy-decays
:width: 100%

**What rotation does to the two polarised channels.** *Left:* $r(t)$ built by {src}`chisurf/core/fluorescence/anisotropy/decay.py#vm_rt_to_vv_vh` from a 4 ns magic-angle decay and three rotation spectra — a freely tumbling dye ($\rho = 0.5$ ns), the same dye on a protein ($\rho = 12$ ns), and a hindered case that levels off at $r_\infty = 0.15$. *Right:* the VV and VH decays themselves for the first and last case. Free rotation brings the two channels together within a few nanoseconds; hindered rotation leaves them apart for the whole decay, which is the shape difference the joint fit reads $\rho$ from.
```

## The Perrin equation: $\rho$, volume and viscosity

For a spherical rotor the correlation time is linked to the hydrodynamic volume
$V$ and the solvent viscosity $\eta$ by the **Perrin (Stokes–Einstein–Debye)**
relation,

$$
\rho = \frac{\eta V}{k_\mathrm{B} T} = \frac{1}{6 D_r},
$$

with $D_r$ the rotational diffusion coefficient, $k_\mathrm{B}$ Boltzmann's
constant and $T$ the temperature. Larger, more viscous, or more asymmetric
rotors depolarize more slowly (larger $\rho$). The same physics is often written
for the *steady-state* anisotropy $r$ as the **Perrin equation**,

$$
\frac{r_0}{r} = 1 + \frac{\tau}{\rho} = 1 + \frac{k_\mathrm{B}T\,\tau}{\eta V},
$$

which shows why the interplay of the fluorescence lifetime $\tau$ and the
rotational time $\rho$ governs the measured depolarization: only motions on the
scale of $\tau$ are visible in the anisotropy. ChiSurf reports this
steady-state anisotropy directly from the fitted lifetime and rotation spectra.

**Worked numbers.** Take a globular protein of mass $M = 25$ kDa in water at
20 °C ($\eta = 1.00$ mPa·s, $k_\mathrm{B}T = 4.04 \times 10^{-21}$ J). With a
typical specific volume plus hydration ($\approx 1.0\ \mathrm{cm^3\,g^{-1}}$,
i.e. $V \approx M/N_A \approx 4.2 \times 10^{-26}\ \mathrm{m^3}$),

$$
\rho = \frac{\eta V}{k_\mathrm{B}T}
\approx \frac{(1.0\times10^{-3})(4.2\times10^{-26})}{4.04\times10^{-21}}
\approx 10\ \mathrm{ns}.
$$

A useful rule of thumb follows: **$\rho \approx 0.4$ ns per kDa** for a hydrated
globular protein in water at room temperature. So a 10 kDa domain gives
$\rho \approx 4$ ns, a 100 kDa complex $\approx 40$ ns.

Now compare that with a dye lifetime of $\tau = 4$ ns. The Perrin equation gives
the steady-state anisotropy as a fraction of $r_0$:

| system | $\rho$ | $\tau/\rho$ | $r/r_0$ |
|---|---|---|---|
| free dye | 0.3 ns | 13.3 | 0.07 |
| 25 kDa protein | 10 ns | 0.4 | 0.71 |
| 100 kDa complex | 40 ns | 0.1 | 0.91 |

This is the practical content of "only motions on the scale of $\tau$ are
visible": a free dye depolarizes almost completely within its lifetime, while a
100 kDa complex barely rotates and retains 91 % of $r_0$. It also shows the
sensitivity limit — once $\rho \gg \tau$ the anisotropy saturates near $r_0$ and
becomes nearly independent of size, so a 4 ns dye cannot distinguish a 100 kDa
from a 300 kDa assembly. Measuring large complexes needs a longer-lived probe.

### When the rotor is not a sphere

Everything above assumes one rotational diffusion coefficient, which is true only for a sphere. A
general rigid body has three principal axes and three diffusion coefficients, and the anisotropy
decay it produces is a sum of **five** exponentials in general — reducing to three for a body with
an axis of symmetry, and to one only in the spherical limit {cite}`belford1972`, building on
{cite}`perrin1934,perrin1936`. Their amplitudes depend on where the absorption and emission dipoles
sit relative to those axes, so two dyes on the same protein can report visibly different decays
without either being wrong.

Two consequences matter in practice:

- **A multi-exponential anisotropy decay is not evidence of two populations.** A single
  rigid ellipsoid produces one. Before reading a second correlation time as a second
  species or a segmental motion, check whether the shape alone accounts for it — a 2:1
  axial ratio already spreads the correlation times by a factor of 1.6 and a 3:1 ratio
  by 2.4, about the separation a fit can just barely resolve.
- **The volume from a Perrin fit is a sphere-equivalent volume.** For an
  elongated body it overestimates the true volume, because the slowest of the
  three motions dominates the observable decay. Quote it as a hydrodynamic
  volume, not a molecular one.

ChiSurf fits the rotation spectrum as a sum of exponentials without assuming a
shape, which is the honest thing to do: the decay constrains the correlation
times, and mapping those onto an axial ratio needs a model the data cannot
supply on its own.

The tool **VV/VH Anisotropy Decay** reports as $r_\infty$ the mean of $r(t)$
over the channel range you select. It is a property of that range, not a fitted
long-time limit: note the range and the channel width with the number.

## Practical notes and pitfalls

**Calibration first.** The $G$ factor is not optional. It corrects the unequal
transmission/detection of the two polarizations, and an uncorrected $G$ biases $r(t)$ at *every*
time point — including $r_0$ and $r_\infty$, the two numbers usually of interest. ChiSurf's decay
models take the start values of $G$, $l_1$ and $l_2$ from the dataset: the reader writes there what
its form says (**g-factor**, **l1**, **l2**; 1, 0 and 0 unless you change them). Lazy Lifetime
Analysis starts at $G = 1$ and $l_1 = l_2 = 0$. Replace them with the values
measured on your instrument. $l_1 = l_2 = 0$ is right for a cuvette instrument with low-aperture
collection; a high-NA water-immersion objective has values near $l_1 = 0.031$ and $l_2 = 0.037$
(the values the simulated acquisition uses). $l_1, l_2$ describe polarization mixing from the
high-aperture objective and matter most in confocal geometries.

**$r_0$ is a ceiling, and fitted values above it signal a problem.** The
theoretical maximum for one-photon excitation is $r_0 = 0.4$ (collinear
absorption and emission dipoles); real dyes give 0.35–0.39. A fit returning
$r_0 > 0.4$ means something else is wrong — usually a bad $G$, an IRF shift
between the polarized channels, or scattered excitation light leaking into VV
(scatter is fully polarized and drives the apparent $r_0$ up).

**Fast components hide under the IRF.** A sub-100 ps $\rho$ from local linker
wobble is comparable to the IRF width and is recoverable only through the joint
reconvolution fit, and only with good signal — a short $\rho$ that "improves"
$\chi^2$ marginally is often absorbing IRF mismatch instead. Fit VV and VH
jointly rather than forming the ratio $r(t)$, which is undefined in the tail
where both channels approach background.

**Distinguishing $r_\infty$ from a slow $\rho$ needs range.** A rotational
component much slower than the observation window is indistinguishable from a
true constant offset, so the split between "slow tumbling" and "hindered" is a
modelling choice as much as a measurement, and depends on how many lifetimes of
decay you actually recorded.

The **Anisotropy Wizard** creates a fit of the VV decay, a fit of the VH decay
and a global fit in which both share the lifetimes, the rotation and the
correction parameters. Each channel keeps its own IRF. Linking the parameters
does not make the fit good: run it and look at the residuals of both channels.

## Coupling to the intensity decay (VV/VH combined fit)

The anisotropy cannot be observed on its own — it rides on the intensity decay.
ChiSurf therefore does not fit $r(t)$ in isolation; it reconstructs the two
polarized decays from a *single* magic-angle intensity decay $f_\mathrm{VM}(t)$
(the lifetime spectrum, {ref}`concept-tcspc-lifetime`) and the rotation
spectrum:

$$
f_\parallel(t) = f_\mathrm{VM}(t)\,\big(1 + (2-3l_1)\,r(t)\big), \qquad
f_\perp(t)     = \frac{f_\mathrm{VM}(t)\,\big(1 - (1-3l_2)\,r(t)\big)}{G}.
$$

$G = S_\mathrm{VV}/S_\mathrm{VH}$ is the ratio of the two channel sensitivities, so the
VH channel records $1/G$ of what an equally sensitive one would: $G$
*divides* the whole VH channel rather than scaling only its
depolarization term. That placement is the one the corrected estimator at the
top of this page inverts —
$r = (f_\parallel - G\,f_\perp)/\big((1-3l_2) f_\parallel + (2-3l_1)\,G\,f_\perp\big)$
returns exactly the $r(t)$ the pair was built from, for any $G$, $l_1$, $l_2$
{cite}`schaffer1999`.

Both channels are then reconvolved with the IRF and compared to the measured
VV and VH histograms in **one combined fit**, with the lifetimes shared (linked)
across the two channels and the calibration parameters $G$, $l_1$, $l_2$ held
in common. Fitting the two polarizations jointly — rather than forming the noisy
ratio $r(t)$ and fitting that — keeps the Poisson statistics correct and lets
short $\rho_i$ shorter than the IRF width be recovered from the *shape*
difference between the channels. A file that holds the VV decay followed by the
VH decay is read as two datasets, *VV* and *VH*; each gets its own fit, and a
global fit links them.

### The joint fit in Lazy Lifetime Analysis

Lazy Lifetime Analysis fits the pair with the same forward model and its own
rules. Each channel is a sum of exponentials — the lifetimes $\tau_i$ with
fractions $x_i$ and the products $x_i b_j$ at $1/(1/\tau_i + 1/\rho_j)$, the
rotation terms scaled by $2-3l_1$ (VV) and $-(1-3l_2)$ (VH), VH divided by $G$
— reconvolved with that channel's IRF (median removed, restricted to the
channels where it stands above its baseline noise) and shifted by its own IRF
shift. **One scale** serves both channels, so $G$ fixes their ratio and is not
a free parameter; each channel has its own constant background. A residual
anisotropy $r_\infty$ is a rotation term that does not decay. The objective is
the Poisson deviance $2I^*$ {cite}`maus2001` summed over both channels (the
Neyman $\chi^2$ is selectable), and the number of lifetimes can be chosen by the
extra-sum-of-squares F test of nested models, as for one decay
({ref}`concept-tcspc-model-selection`).

Assumptions: both channels share one time axis and one fit range (taken from
the magic-angle sum $(1-3l_2) I_\mathrm{VV} + (2-3l_1)\,G\,I_\mathrm{VH}$);
$G$, $l_1$, $l_2$ are known (from the data, the configuration or the user);
the lifetimes do not depend on orientation, so one $F(t)$ describes both
channels (an associated anisotropy, where each lifetime has its own $r(t)$, is
outside this model). A wrong $G$ is not absorbed: on a simulated pair with
$G$ = 1.2 fitted at $G$ = 1.0, $\chi^2_r$ rises to 1.40 and $\rho$ moves from 1.5
to 2.6 ns. Measured recoveries and the comparison with ChiSurf's linked global
fit are in {doc}`/guides/76_decay_analysis_tools`.

(concept-anisotropy-summary)=
## Model summary

This is what the decay models of the experiment TCSPC compute when
**Polarization** in the box **Anisotropy** is *VV (parallel)*, *VH (perpendicular)* or
*VV/VH (both together)*. With *VM (magic angle)* the box has no effect and the model is the one of
{ref}`concept-tcspc-lifetime-summary`. A fit starts with the polarization
that the reader recorded for its curve (VV, VH or magic angle). Curves without
such a record start as *VM (magic angle)* when one is fitted alone, and as
*VV (parallel)* and *VH (perpendicular)* in turn when two are fitted together.

**Assumptions.** All species share one anisotropy decay $r(t)$ (no associated
anisotropy). $r(t)$ is a sum of exponentials. $G$, $l_1$ and $l_2$ are known
from a calibration.

**Fitted equation.** With the intensity decay
$F(t) = \sum_i x_i e^{-t/\tau_i}$:

$$
r(t) = r_0 \sum_j b_j\, e^{-t/\rho_j}, \qquad \sum_j b_j = 1,
$$

$$
F_\mathrm{VV}(t) = F(t)\,\big[1 + (2-3l_1)\,r(t)\big], \qquad
F_\mathrm{VH}(t) = \frac{F(t)\,\big[1 - (1-3l_2)\,r(t)\big]}{G}.
$$

Each channel then replaces $I(t)$ in the equation of
{ref}`concept-tcspc-lifetime-summary`: convolution with the IRF, scatter,
background, pile-up, linearization. The choice *VV/VH (both together)* models the sum
$F_\mathrm{VV} + F_\mathrm{VH}$ on one time axis, for a detector that records
both polarizations together. The amplitudes $\beta_j$ used further up on this
page are $\beta_j = r_0 b_j$.

**Parameters as the program shows them** (box **Anisotropy**).

| Name | Symbol | Unit | Meaning |
|---|---|---|---|
| **Polarization** | | | which channel the dataset is: *VM (magic angle)*, *VV (parallel)*, *VH (perpendicular)* or *VV/VH (both together)*, the sum of both |
| `r0` | $r_0$ | 1 | fundamental anisotropy; starts at 0.38, bounded to 0…0.4 |
| `g` | $G$ | 1 | ratio of the sensitivities, VV over VH; divides the VH channel; starts at **g-factor** of the reader's form (1) |
| `l1`, `l2` | $l_1$, $l_2$ | 1 | mixing of the polarizations by the objective; start at **l1**, **l2** of the reader's form (0) |
| `b_j` | $b_j$ | 1 | fraction of rotation $j$, between 0 and 1; the program normalises the sum to 1 |
| `ρ_j` | $\rho_j$ | ns | rotational correlation time of rotation $j$; the upper bound starts at the excitation period 1/`rep` |

One or two rotations can be added. A rotation slower than the excitation
period (a large protein with an 80 MHz laser) needs a higher upper bound: type
it into the column *Hi* of the row. A residual anisotropy $r_\infty$ is a
rotation with a fixed, very long $\rho$ (for example 10⁶ ns, after raising
*Hi*); then $r_\infty = r_0 b_j$.

**Objective and uncertainty.** As for every decay fit:
{ref}`concept-tcspc-lifetime-summary`, {ref}`concept-fitting-objectives`,
{ref}`concept-parameter-uncertainty`. In a global fit of VV and VH the sum
runs over both decays.

**Corrections and their order.** (1) $r(t)$ and $F(t)$ give the two ideal
channels. (2) $l_1$, $l_2$. (3) $G$. (4) Everything of the lifetime model, for
each channel with its own IRF.

**Where the model fails.** A wrong $G$ is not absorbed by another parameter; it
biases $r_0$ and $\rho$. Scattered light is fully polarized and raises the
apparent $r_0$ in VV. A $\rho$ much longer than the lifetime cannot be told
from $r_\infty$. If species with different lifetimes rotate differently, one
$r(t)$ for all of them is wrong.

**Checked.** VV and VH of the model `Lifetime` (4 ns; $r_0$ = 0.38; rotations
0.7 × 0.5 ns and 0.3 × 12 ns) against the equations computed separately, for
$G$ = 1.3 with $l_1$ = 0.03 and $l_2$ = 0.04, and for $G$ = 2 and $G$ = 0.5 with
$l_1 = l_2 = 0.1$: the largest deviation is 0.7 % in VV and 0.3 % in VH (at the
rising edge, from the integration rule of the convolution). Amplitudes 0.35 and
0.15 give the same curves as 0.7 and 0.3. With $b$ = 0.6 at 1.5 ns and 0.4 at
10⁶ ns the curves hold $r$ = 0.1642 and 0.1526 at 4.4 ns and 10.8 ns after the
pulse (expected 0.1641 and 0.1522). The choice *VV/VH (both together)* agrees with the sum of
the two equations within 0.5 %. This needs IMP.bff 0.15 or later.

**Module.** The polarized channels are built by the node
`PhotophysicsAnisotropySpectrumNode` of IMP.bff; ChiSurf's side is
{src}`chisurf/core/models/tcspc/classic_editor.py#Anisotropy`. The same
equations outside a fit:
{src}`chisurf/core/fluorescence/anisotropy/decay.py#vm_rt_to_vv_vh`.

**References.** {cite}`schaffer1999`, {cite}`koshioka1995`, {cite}`lakowicz2006`.

## See also

- Introduction: {ref}`intro-decays`. Symbols: {ref}`symbols-and-units`.
- Fundamentals: {ref}`fundamentals-polarization` (photoselection, the 0.4
  ceiling, what depolarizes besides rotation).
- Guide: {doc}`/guides/10_lifetime_anisotropy_fitting`; the joint VV/VH fit of
  Lazy Lifetime Analysis: {doc}`/guides/76_decay_analysis_tools`; the intensity
  decay it rides on: {ref}`concept-tcspc-lifetime`.
- Implementation: polarized-decay kernels
  {src}`chisurf/core/fluorescence/anisotropy/decay.py#vm_rt_to_vv_vh` builds
  VV/VH from the magic-angle decay and the rotation spectrum; the anisotropy
  parameter group is
  {src}`chisurf/core/models/tcspc/classic_editor.py#Anisotropy` and the combined-fit
  model is declared in {src}`chisurf/core/models/views/tcspc_lifetime.view.json`.
- Key literature: {cite}`lakowicz2006` (anisotropy chapters) covers
  steady-state and time-resolved anisotropy, the Perrin equation and hindered
  rotors; {cite}`schaffer1999` gives the $l_1, l_2$ correction used throughout. It
  writes the same estimator with $G = g_\perp/g_\parallel$ on the VV signal,
  the inverse of the $G = S_\parallel/S_\perp$ of this page; {cite}`perrin1934` and
  {cite}`perrin1936` are the ellipsoid papers behind the non-spherical case.
- Tools in ChiSurf: the **Anisotropy Wizard** (`chisurf/plugins/fluorescence_decay/tr_anisotropy/`) sets up the linked VV/VH fit, **VV/VH Anisotropy Decay** (`chisurf/plugins/vv_vh_anisotropy/`) computes $r(t)$ from a stacked file, and the **VV/VH G-Factor Calculator** (`chisurf/plugins/vv_vh_g_factor/`) measures $G$ by tail matching.
