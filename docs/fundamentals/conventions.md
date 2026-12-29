---
type: Fundamentals
title: Symbols and conventions
description: Fluorescence notation is not uniform. The same letter means different things in the FRET and FCS literature, and the same quantity is written differently by different groups.
tags: [fundamentals, fret, fcs]
anchor: fundamentals-conventions
---

(fundamentals-conventions)=
# Symbols and conventions

Fluorescence notation is not uniform. The same letter means different things in
the FRET and FCS literature, and the same quantity is written differently by
different groups. This page records which spelling ChiSurf uses, what the
parameter is called in the code and interface, and which alternatives you will
meet elsewhere. It is a translation table, not a claim that one choice is
correct.

Read it when a number from a paper does not reproduce: more often than not the
formula is right and the convention is not.

(symbols-and-units)=
## Symbols and units used everywhere

This table is the reference for the whole documentation: every page uses these
symbols with these units. The last column gives the name under which the
program shows the quantity, in a model editor or as a column of a table. The
sections after the table translate from the notation of other authors.

| Symbol | Quantity | Unit | In the program |
|---|---|---|---|
| **Time** | | | |
| $t$ | time after the excitation pulse (micro-time) | ns | time axis of a decay |
| $\tau$ (as argument) | lag time of a correlation function | ms | time axis of a correlation curve |
| | macro-time, burst duration | ms | `Duration (ms)` |
| **Decays** | | | |
| $F(t)$ | fluorescence decay of the sample, before convolution | photons | |
| $\tau_i$ | fluorescence lifetime of species $i$ | ns | `τ_L,i` |
| $x_i$ | fraction of species $i$ | 1 | `x_L,i` |
| $\langle\tau\rangle_x$, $\langle\tau\rangle_F$ | species-weighted and fluorescence-weighted average lifetime | ns | `<tau>x`, `<tau>F` |
| $\mathrm{IRF}(t)$ | instrument response function | photons | **IRF** |
| $n_0$ | scale of the model: photons per nanosecond at time zero; $n_0\langle\tau\rangle_x$ is the number of fluorescence photons | photons/ns | `n_0` |
| $sc$ | scattered light: the IRF of area 1 times $sc$ is added to the decay; $n_0\,sc$ is the number of scattered photons | ns | `sc` |
| $bg$ | constant background per time channel | photons | `bg` |
| $ts$ | time shift of the IRF | time channels | `ts` |
| | width of a time channel; laser repetition rate | ns; MHz | `dt`; `rep` |
| **Anisotropy** | | | |
| $r(t)$ | anisotropy decay | 1 | |
| $r_0$, $r_\infty$ | fundamental and residual anisotropy | 1 | `r0` |
| $\rho_i$ | rotational correlation time | ns | `ρ_i` |
| $b_i$ | fraction of rotation $i$; its amplitude is $\beta_i = r_0 b_i$ | 1 | `b_i` |
| $G$ | G-factor | 1 | `g` |
| $l_1$, $l_2$ | mixing of the polarizations by the objective | 1 | `l1`, `l2` |
| VV, VH | decays of the emission polarized parallel (VV) and perpendicular (VH) to the excitation | | *VV (parallel)*, *VH (perpendicular)* of **Polarization** |
| **FRET** | | | |
| $E$ | FRET efficiency | 1 | `E_FRET`, `E` |
| $R_{DA}$ | distance between donor and acceptor | Å | `R_DA,i` |
| $R_0$ | Förster radius | Å | `R_0` |
| $\kappa^2$ | orientation factor | 1 | `κ^2` |
| $k_\mathrm{FRET}$ | rate constant of the transfer | ns⁻¹ | |
| $\tau_{D(0)}$ | lifetime of the donor without acceptor | ns | `τ_L,i` in the box **Donor** |
| $\tau_0$ | donor lifetime that belongs to the quantum yield used for $R_0$ | ns | `τ_0` |
| $\tau_{DA}$ | lifetime of the donor with acceptor | ns | |
| $x_{D(0)}$ | fraction of molecules without acceptor | 1 | `x_D,0` |
| $\sigma_{DA}$ | width (standard deviation) of a Gaussian distance distribution | Å | `w_i` |
| $Q_D$, $Q_A$ | fluorescence quantum yield of donor and acceptor | 1 | |
| $\langle R_{DA}\rangle$, $\langle R_{DA}\rangle_E$, $R_{mp}$ | mean distance, efficiency-averaged distance, distance between the mean dye positions | Å | |
| **Single-molecule bursts** | | | |
| $I_{DD}$, $I_{DA}$, $I_{AA}$ | photons of a burst in the detectors `G\|G`, `R\|G`, `R\|R` | photons | `Number of Photons (G\|G)`, `(R\|G)`, `(R\|R)` |
| $B_{DD}$, $B_{DA}$, $B_{AA}$ | background count rates of the same detectors | kHz | `Bg_<detector>` |
| $F_{DD}$, $F_{DA}$, $F_{AA}$ | signals after background subtraction (and, for $F_{DA}$, after cross-talk and direct excitation) | photons | |
| $E_\mathrm{PR}$ | proximity ratio (uncorrected) | 1 | `Proximity Ratio` |
| $S_\mathrm{PR}$, $S$ | stoichiometry, uncorrected and corrected | 1 | `Stoichiometry` |
| $\alpha$ | cross-talk of donor emission into the detector of the acceptor | 1 | `α (leakage)` |
| $\delta$ | direct excitation of the acceptor by the donor laser | 1 | `δ (dir. exc.)` |
| $\gamma$ | ratio of the detection efficiencies and quantum yields of acceptor and donor | 1 | `γ` |
| $\beta$ | ratio of the excitation rates of the two lasers | 1 | `β` |
| $N$ (bursts, PDA) | number of photons of a burst or time window | photons | `Number of Photons` |
| **Correlation** | | | |
| $G(\tau)$ | correlation function | 1 | |
| $N$ (FCS) | mean number of molecules in the effective volume | 1 | `N` |
| $\tau_D$ | diffusion time | ms | `td`, `τ_D[ms]` |
| $D$ | diffusion coefficient | µm²/s | `D[µm²/s]` |
| $w_{xy}$, $w_z$ | lateral and axial $1/e^2$ radius of the focus | nm | `w_r[nm]`, `w_z[nm]` |
| $s$ | shape of the focus, $w_z/w_{xy}$ | 1 | `s` |
| $b$ | offset of the correlation curve ($G$ at long lag times) | 1 | `b` |
| $V_\mathrm{eff}$ | effective volume | fL | `V_eff[fL]` |
| $c$ | concentration | nM | `c[nM]` |
| $\varepsilon$ | brightness: count rate per molecule | kHz | `ε[kHz]` |
| **DEER** | | | |
| $V(t)$ | DEER trace, normalised to 1 at the start | 1 | |
| $t$ (DEER) | time of the pump pulse; $t_0$ is its zero | µs | time axis of a DEER trace; `t_0[µs]` |
| $r$ | distance between the two spins | Å | `r_1[Å]`, axis of $P(r)$ |
| $P(r)$ | distance distribution of the spin pair, area 1 | Å⁻¹ | tab **P(r) 95% CI** of a fit window |
| $\lambda$ | modulation depth | 1 | `λ` |
| $k$ | decay rate of the background | µs⁻¹ | `k[µs^-1]` |
| $\nu$, $\sigma$ | distance of the mean positions and spread of a Rice distribution | Å | `ν[Å]`, `σ[Å]` |
| $\alpha$ (regularisation) | weight of the smoothness or of the entropy | 1 | `α` |
| **Imaging** | | | |
| $g$, $s$ (phasor) | phasor coordinates of a decay | 1 | `g`, `s` |
| | pixel dwell time; line time; frame time | µs; ms; s | |
| **Fitting** | | | |
| $\chi^2$, $\chi^2_r$ | sum of squared weighted residuals; the same divided by the degrees of freedom | 1 | `χ²ᵣ` |
| $w_k$ | weighted residual of data point $k$ | 1 | page *Residuals* of a fit window |

Some models that were taken over from other programs keep the units of their
origin; their parameter tables say so. The correlation models whose names end
in `(D, triplet)`, `(tauD, triplet)` and similar expect diffusion and triplet
times in microseconds and focus sizes in micrometres
({ref}`concept-fcs-correlation`).

## The excited state

| Quantity | ChiSurf | In code / UI | Also written |
|---|---|---|---|
| Fluorescence lifetime | $\tau$ | `t…`, `tau` | — |
| Radiative rate | $\Gamma$ | — | $k_r$, $k_f$ |
| Non-radiative rate (sum) | $k_{nr}$ | — | $k_{ic}+k_{isc}+\dots$ |
| Quantum yield | $Q$, donor $Q_D$ | `Phi_D`, `Phi_A` (Accurate FRET) | $\Phi$, $\Phi_F$, $\phi$ |
| Natural (radiative) lifetime | $\tau_n$ | — | $\tau_r$, $\tau_0$ |
| Decay amplitude of species $i$ | $a_i$ | `x…` | $\alpha_i$, $A_i$, $B_i$ |
| Species fraction | $x_i = a_i/\sum_j a_j$ | `x…` | $\alpha_i$ (normalized) |
| Intensity fraction | $f_i = a_i\tau_i/\sum_j a_j\tau_j$ | — | $\beta_i$ |
| Species-weighted average | $\langle\tau\rangle_x$ | `<tau>x` | $\bar\tau$, $\tau_\text{amp}$, $\langle\tau\rangle_1$; "species-averaged", "amplitude-weighted" |
| Fluorescence-weighted average | $\langle\tau\rangle_F$ | `<tau>F` | $\tau_\text{int}$, $\langle\tau\rangle_2$; "fluorescence-averaged", "intensity-weighted" |

:::{warning}
$\tau_0$ is used in the literature both for the natural lifetime $1/\Gamma$ and
for the unquenched lifetime in a Stern–Volmer plot. These are different
quantities. This documentation writes $\tau_n$ for the first and names the
second explicitly.
:::

## Anisotropy

| Quantity | ChiSurf | In code / UI | Also written |
|---|---|---|---|
| Time-resolved anisotropy | $r(t)$ | `r(t)` | $A(t)$, $P(t)$ (polarization, a different function) |
| Fundamental anisotropy | $r_0$ | `r0` | $r(0)$, $A_0$ |
| Residual anisotropy | $r_\infty$ | `rinf` | $r_\text{res}$, $r_\infty$ |
| Rotational correlation time | $\rho$ | `rho` | $\theta$, $\phi$, $\tau_r$, $\tau_c$ |
| Anisotropy amplitude of term $i$ | $\beta_i = r_0 b_i$ | `b_i` is the fraction $b_i$ | $r_{0,i}$, $A_i$ |
| G-factor | $G$ | `g` | $G$, or its reciprocal — check which |
| Channel mixing | $l_1, l_2$ | `l1`, `l2` | $\ell_1,\ell_2$ |

Two traps here. **$\rho$ versus $\theta$**: Lakowicz and much of the older
literature write $\theta$ for the rotational correlation time; ChiSurf writes
$\rho$ throughout, in the docs and in the code, and reserves $\theta$ for a
geometric angle. **The G-factor's direction**: some instruments and papers
define $G$ as the reciprocal of the definition used here
({ref}`concept-anisotropy`), which inverts the correction. A $G$ applied the
wrong way round shifts the whole $r(t)$ curve and biases $r_0$ and $r_\infty$
without breaking the fit.

Note also that $\rho$ is a correlation time and the Perrin equation is written
here per molecule, $\rho = \eta V/(k_B T)$, where the classical form uses the
molar gas constant, $\rho = \eta V/(RT)$ with $V$ the molar volume. Both are the
same relation; mixing them costs a factor of Avogadro's number.

## FRET

| Quantity | ChiSurf | In code / UI | Also written |
|---|---|---|---|
| Transfer efficiency | $E$ | `E` | $E_\text{FRET}$, $\eta$, $T$ |
| Donor–acceptor distance | $R$ | `RDA` | $r$, $d$ |
| Förster radius | $R_0$ | `R0`, `forster_radius` | $R_F$, $R_0$ |
| Orientation factor | $\kappa^2$ | `kappa2` | $\kappa^2$ |
| Overlap integral | $J$ | `J` | $J(\lambda)$, $\Omega$ |
| Donor lifetime, no acceptor | $\tau_{D(0)}$ | — | $\tau_D$, $\tau_{D,0}$ |
| Donor lifetime with acceptor | $\tau_{DA}$ | — | $\tau_{D(A)}$ |
| Leakage / spectral crosstalk | $\alpha$ | `alpha` | $lk$, $ct$, $\beta$ |
| Direct acceptor excitation | $\delta$ | `delta` | $dir$, $de$, $\gamma$ |
| Detection/quantum-yield factor | $\gamma$ | `gamma` | $\gamma$ |
| Excitation flux ratio | $\beta$ | `beta` | $\beta$ |

The correction-factor letters are the least stable notation in the field.
ChiSurf follows the multi-laboratory benchmark convention
{cite}`hellenkamp2018`, in which $\alpha$ is leakage, $\delta$ is direct
excitation, $\gamma$ folds detection efficiency and acceptor/donor quantum-yield
ratio together, and $\beta$ is the excitation flux ratio
({ref}`concept-accurate-fret`). Papers predating that convention frequently swap
$\alpha$ and $\delta$, or bundle leakage into $\gamma$.

$R_0$ carries a hidden convention of its own: it is quoted for an assumed
$\kappa^2$, almost always $2/3$, and for a particular refractive index and donor
quantum yield. A tabulated $R_0$ is therefore not a constant of the dye pair
({ref}`fundamentals-energy-transfer`).

## FCS

| Quantity | ChiSurf | In code / UI | Also written |
|---|---|---|---|
| Correlation function | $G(\tau)$ | — | $g^{(2)}(\tau)$, $G(\tau)-1$ |
| Number of molecules | $N$ | `N` | $\langle N\rangle$, $1/G(0)$ |
| Diffusion time | $\tau_D$ | `td`, `τ_D[ms]`; `tau_D` in the entries taken over from PAM | $\tau_\text{diff}$, $\tau_d$ |
| Lateral radius of the focus | $w_{xy}$ | `w_r[nm]`; `w_r` | $\omega_0$, $\omega_{xy}$, $w_0$, $r_0$ |
| Axial radius of the focus | $w_z$ | `w_z[nm]`; `w_z` | $\omega_z$, $z_0$ |
| Shape of the focus, $w_z/w_{xy}$ | $s$ | `s`; `p` in the entries taken over from PAM | $p$, $\kappa$, $S$, $\omega$; structure parameter, aspect ratio |
| Anomalous exponent | $\alpha$ | `alpha` | $\alpha$ |

:::{warning}
Seven collisions matter in practice, because both readings are plausible in a
multiparameter experiment:

- $\gamma$ is the FRET detection-correction factor; in the literature of FCS
  and photon-counting histograms $\gamma$ is the shape factor of the detection
  volume, $2^{-3/2} = 0.354$ for a three-dimensional Gaussian.
- $s$ is the shape $w_z/w_{xy}$ of the focus in FCS **and** the second phasor
  coordinate in imaging.
- $\alpha$ is FRET leakage, the anomalous-diffusion exponent **and** the
  regularisation weight of the model-free DEER and maximum-entropy fits.
- $\sigma$ is the width of a Gaussian distance distribution (`w_i` in the FRET
  models) **and** the spread of a Rice distribution in DEER.
- $\tau_D$ is the FCS diffusion time; the donor-only *lifetime* is written
  $\tau_{D(0)}$ here for exactly this reason.
- $r_0$ is the fundamental anisotropy; some FCS literature uses $r_0$ for the
  lateral beam waist that this documentation calls $w_{xy}$.
- $G$ is the anisotropy G-factor **and** the correlation function $G(\tau)$.
:::

## Units

Every number ChiSurf holds is a plain number in a fixed unit. Nothing carries a
unit with it and nothing converts behind your back, so the table below is
complete — a value you type into a field, read off a plot or find in a
file is in the unit given here.

| Quantity | Unit |
|---|---|
| Fluorescence lifetime $\tau$, decay time axis | nanoseconds |
| Rotational correlation time $\rho$ | nanoseconds |
| FCS correlation time, diffusion time $\tau_D$ | **milliseconds** |
| Burst duration, macro-time | milliseconds |
| Micro-time (TAC) resolution | picoseconds |
| Macro-time resolution | nanoseconds |
| Count rate | kilohertz |
| $R_0$, $R_{DA}$, distance distributions | ångström |
| Atomic coordinates, radius of gyration | ångström |
| Wavelength | nanometres |

Two of these surprise people, and both are deliberate.

**Times are not all the same.** A fluorescence lifetime is nanoseconds and an
FCS correlation time is milliseconds, because that is what each field publishes;
forcing one unit on both would make one of them a number with six leading zeros.
The unit follows the *quantity*, not the dimension — $\tau$, $\rho$ and $\tau_D$
are all times and are not all in the same unit.

Note the two things called a correlation time. The **rotational** correlation
time $\rho$ of an anisotropy decay shares the decay's nanosecond axis; the
**translational** diffusion time $\tau_D$ of an FCS curve is milliseconds. They
differ by roughly six orders of magnitude and are easy to conflate by name
alone.

**Lengths are all ångström.** Structures, Förster radii, fitted distances and
distance distributions alike, so a distance computed from coordinates and a
distance fitted from a decay compare directly. Every structure format ChiSurf
reads (PDB, mmCIF, DCD) is already ångström, so nothing is rescaled on the way
in.

ChiSurf uses per-molecule (Boltzmann) rather than molar (gas-constant) forms of
thermodynamic relations.

:::{warning}
The Förster-radius formula is evaluated with $J$ in M⁻¹ cm⁻¹ nm⁴ and the
prefactor $0.02108$, which yields $R_0$ in **nanometres**
({ref}`concept-fret`); {src}`chisurf/core/fluorescence/fret/forster.py#forster_radius`
converts and returns ångström. The same formula written for ångström has the
prefactor $0.2108$; written for $J$ in M⁻¹ cm³ (ångström result) it is
$9.78\times10^3$. The differences are powers of ten and easy to miss — check the units of an $R_0$
before combining it with a distance from anywhere else.
:::

Spectra carry a units convention too: an emission spectrum per unit wavelength
and the same spectrum per unit wavenumber have different shapes, and the overlap
integral is defined on one of them ({ref}`fundamentals-absorption-emission`).

### Units in saved files

A ChiSurf photon container (`.pto`) records the unit of every column beside the
column itself, so a table read back says what its numbers are without relying on
the column name. Names like `Duration (ms)` are written for people and for
other tools; the unit is recorded beside them.

## See also

- {ref}`concept-anisotropy` · {ref}`concept-fret` · {ref}`concept-accurate-fret`
  · {ref}`concept-fcs-correlation` for the definitions in context.
- Literature: {cite}`hellenkamp2018` for the FRET correction-factor convention;
  {cite}`lakowicz2006` for the classical notation this page translates from.
