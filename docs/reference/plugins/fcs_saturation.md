---
type: Plugin Reference
title: FCS Saturation
description: FCS Saturation Calculator for arbitrary multi-state kinetic schemes (including Cy5).
resource: chisurf/plugins/calculator/fcs_saturation_calc/
tags: [reference, plugins, fcs-saturation, tools, calculators, fluorescence-correlation-spectroscopy]
anchor: plugin-fcs_saturation
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-fcs_saturation)=
# FCS Saturation

**In ChiSurf:** [Tools → Calculators → FCS Saturation](chisurf:tool/fcs_saturation) · [guided tour](chisurf:guide/fcs_saturation)

Find out how much laser power an FCS measurement tolerates: how far the detection volume, the number of molecules and the diffusion time change because the dye saturates or goes into a dark state.

## Steps

1. Choose a [Scheme](chisurf:tool/fcs_saturation#scheme_preset), the states of the dye.
2. Enter the [wavelength](chisurf:tool/fcs_saturation#wavelength_nm) (nm) and pick the dye.
3. Enter the [beam waists](chisurf:tool/fcs_saturation#optics) (nm) and *D* (µm²/s) of a measurement at low power.
4. Set the [power](chisurf:tool/fcs_saturation#power_mW) (mW) in the sample: the power measured before the objective times its transmission.
5. Read V_eff/V₀ and the apparent τ_D, and choose a power at which the curves in [Volume(P)](chisurf:tool/fcs_saturation#Volume%28P%29) are still flat.

## Why saturation distorts an FCS curve

An FCS fit assumes the detection volume is a fixed 3D Gaussian. That holds only
while the molecule's response to the excitation is linear. It stops holding
when:

1. **The excited state saturates.** Near the focal centre the molecule is
   already excited when the next photon arrives, so emission stops tracking
   excitation. The profile grows a flat top.
2. **A dark state traps population.** A triplet, a photo-isomer or any other
   long-lived non-emitting state removes molecules from the bright cycle for as
   long as it lives — preferentially at the centre, where the excitation is
   strongest. The profile can go from flat-topped to hollow.

### What that costs you

* **Concentration overestimated.** `V_eff` grows, so `G(0) = 1/(c V_eff)` falls
  and an unsaturated fit reports `N` too high — by exactly the `V_eff/V₀`
  factor this tool reports.
* **Diffusion time inflated.** A wider emission profile takes longer to cross,
  so apparent `τ_D` rises with power while `D` has not changed.
* **Extra relaxation terms.** Dark-state cycling adds bunching at the relaxation
  time 1/(k_on + k_off) of the dark state. It is shorter than the lifetime of the
  state and becomes shorter with power: microseconds for a triplet, and also for a
  cyanine isomer, because the excitation light drives both the isomerisation and
  the way back {cite}`widengren2000`.

## The scheme

A scheme consists of three tables:

* **K_dark** — every power-independent rate: fluorescence decay,
  intersystem crossing, isomerisation, thermal recovery, energy transfer.
* **K_exc** — relative excitation cross-sections, multiplied by the
  local excitation rate.
* **Q** — the relative brightness of each state.

Two states (ground + excited) is the minimum and six the maximum; a new scheme
starts as the three-state singlet/triplet case because that is what most dyes
do. In the two tables the row is the state a
transition starts from and the column the state it ends in; the diagonal is derived
from the other rates and stays read-only, so what you type is always a valid
master-equation generator.

In the *Cyanine 5* preset the excitation light drives the isomer back: the rate from the
isomer to the ground state in *K_exc* is 0.04 of the absorption, measured at 638 nm.
Another cyanine or wavelength needs its own value. Without light the isomer returns in about 1 ms.

**A state that cannot absorb a photon must have Q = 0.** A ground state with
`Q > 0` would emit outside the focus, and the effective volume would then be set
by the size of the integration grid rather than by the photophysics. The
calculator warns when a scheme does this.

## Settings

| Field | Meaning |
| --- | --- |
| **Excitation λ** | Laser wavelength (nm). Sets the photon energy — the same power delivers 33 % more photons at 650 nm than at 488 nm. |
| **Dye (MMFDB)** | Type-to-search over the dyes of the repository that have an absorption spectrum, matching any part of the name. A dye that is not listed needs ε typed by hand. Reads ε **at the excitation wavelength** off the stored absorption spectrum. |
| **Laser power** | Total average power in the sample (mW): the power before the objective times its transmission. Type a value, use the arrows, or drag the **logarithmic** *Power (log)* slider below it to watch the curve respond; results are cached, so revisiting a power is instant. |
| **w_r, w_z** | 1/e² beam waists (nm) — calibration, from a dye standard at low power. |
| **D** | Diffusion coefficient (µm²/s). |

> The catalogued ε is the **peak** value. Exciting a dye off its absorption
> maximum can deliver a small fraction of it, so pick the dye
> instead of typing the peak ε.

At **P = 0** the saturated curve equals the unsaturated Gaussian exactly. That
is not an approximation — with no excitation there is no populated scheme.

## Results

* **FCS curve** — unperturbed Gaussian against the saturated curve, with the
  single 3D-Gaussian component an experimenter would fit overlaid on it. Tick
  *Normalize G(τ)* to compare shapes rather than amplitudes.
* **Residual** — the saturated curve minus that one-component fit. A flat line
  means one diffusion time describes the data; systematic structure is the
  **second, faster component** saturation introduces, and it is only visible
  here because it is a few times 10⁻³ of an amplitude of order 1. The summary
  reports the apparent τ_D that naive fit returns — at strong saturation it is
  several times the true one.
* **Profiles** — the excitation rate, one population curve per state, and the
  emission profile `F(r) = Σ Q_i P_i(r)`. The flattening of `F(r)` is the
  saturation.
* **Volume(P)** / **τ_D(P)** — both quantities swept over power with your
  current power marked. Choose an operating power where these are still flat.
* **State diagram** — the scheme as circles and arrows (dark transitions
  orange, excitation pink) with the rate on each arrow. Edit the rates by
  double-clicking a cell of the *K_dark* / *K_exc* tables on the left;
  **Save scheme** writes the scheme to a JSON file. To read one, drop the file on
  the ChiSurf window and pick it in the **Scheme** list. The *Optics and measurement* table under the
  diagram holds P, λ, ε, the beam waists, D, N, the offset and the background.
* **Info** — the summary above: the peak focal rate, G(0), V_eff/V₀, the
  relaxation times of the scheme and the apparent diffusion time.

The prediction tabs sit to the right of the controls; the bar between them
drags. A plot zooms with the mouse wheel and pans by dragging; a double click
frames all of it again.

## Problems

1. **Measure the power dependence.** Extrapolate a power series to zero instead of correcting one measurement.
2. **Calibrate at low power.** Fit `w_r` from a standard (Rhodamine 6G,
   D ≈ 400 µm²/s at 25 °C) at a few microwatts, or extrapolate a power series to
   zero, then fix it. At 0.1 mW with 488 nm the volume of Rhodamine 6G is already
   20 % too large, more when the dye is excited at its maximum.
3. **Watch the dark-state timescale.** A dark state that relaxes in microseconds is
   separable from millisecond diffusion. One that relaxes as slowly as the molecule
   diffuses is not, and will be absorbed into your diffusion term if you do not model
   it.
4. **Fitting?** The same physics is the `FCS (kinetics)` model. Use *Full* mode
   when the amplitude matters — *Fast* mode omits the volume expansion.
5. **Session persistence.** **Save session** (and closing the window) writes
   the settings and the scheme to
   `~/.chisurf/plugins/fcs_saturation_calc/settings.json`; **Load session**
   restores them, and the tool reads them again when it starts.

## Learn more

- Introduction: [Introduction to fluorescence correlation spectroscopy](/getting_started/intro_fcs.md)
- Theory: [Optical saturation in FCS](/concepts/fcs_saturation.md)
- Theory: [FCS: the correlation curve and its models](/concepts/fcs_correlation.md)
- Guide: [FCS saturation and focal-volume expansion](/guides/56_fcs_saturation.md)
- Literature: {cite}`widengren1995`; {cite}`widengren2000`; {cite}`gregor2005`

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `fcs_saturation` |
| Menu path | Tools → Calculators → **FCS Saturation** |
| Categories | Tools, Calculators, Fluorescence Correlation Spectroscopy |
| Version | 1.0.0 |
| Surfaces | cli, emtk, services |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Photophysics

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Scheme | `scheme_preset` | choice | choices: `scheme_names` | Load a photophysical scheme. Presets are starting points, not constraints: every rate, cross-section and brightness stays editable. |
| Laser power | `power_mW` | float | 0.0 … 100.0 (step 0.05) | Total laser power measured at the objective (mW). It sets the photon flux and with it the peak excitation rate k_exc(0,0) = 2 sigma Phi / (pi w_r^2). At 0 the saturated curve is exactly the unsaturated Gaussian. Type a value or use the arrows. |
| Power (log) | `power_log` | float | -3.0 … 2.0 | The same power on a logarithmic scale from 0.001 to 100 mW (the exponent is shown), because the interesting range spans decades. |
| Excitation λ | `wavelength_nm` | float | 200.0 … 1200.0 (step 1.0) | Excitation wavelength. It sets the photon energy, so the same power delivers more photons at longer wavelengths, and the extinction read from a chosen dye. |
| Dye (MMFDB) | `dye` | choice | choices: `dye_options` | Read the extinction coefficient at the excitation wavelength from the dye's stored absorption spectrum in MMFDB. Leave empty to type the extinction in the Optics table. |
| Rate units | `rate_unit` | choice | choices: 1/s, 1/ms, 1/µs (`1/us`), 1/ns | Time base of the dark transition rates. Changing it rescales the entered values, it does not reinterpret them. |
| Bunching dynamics | `include_bunching` | bool |  | Include the photokinetic bunching factor in the saturated curve: the relaxation of the scheme on the diffusion timescale. |
| Number of states | `n_states` | int | 2 … 6 (step 1) | Number of states of the scheme. Two is the minimum (ground and excited); add one for each dark, isomeric or bleached state. |

### General

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Normalize G(τ) to 1.0 | `normalize_fcs` | bool |  | Scale both curves to G(0) = 1 to compare their shapes: the saturated curve is not only smaller but broader. |
| 1-component fit | `show_gaussian_fit` | bool |  | Overlay the best single-component 3D Gaussian fit of the saturated curve, what a standard FCS analysis would report. |
| Excitation k(r) | `show_power_profile` | bool |  | Show the excitation rate profile across the focus, relative to its peak. |
| State populations | `show_state_profiles` | bool |  | Show the fraction of molecules in every state as a function of the radial position. |
| Emission Σ Q·P | `show_fluorescence_profile` | bool |  | Show the emission profile, the sum of the state brightnesses times their populations. |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `fcs_saturation.compute` | no | Compute unperturbed and saturated FCS curves for arbitrary kinetic scheme. |

## Source

- Plugin package: `chisurf/plugins/calculator/fcs_saturation_calc/`
- Manifest: {src}`chisurf/plugins/calculator/fcs_saturation_calc/manifest.json`
- UI spec: {src}`chisurf/plugins/calculator/fcs_saturation_calc/gui/saturation.view.json`
