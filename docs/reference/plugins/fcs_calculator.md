---
type: Plugin Reference
title: Diffusion/Volume Calculator
description: FCS confocal diffusion/volume calculator (tau, D, r_h, Veff, concentration).
resource: chisurf/plugins/fcs/fcs_calculator/
tags: [reference, plugins, fcs-calculator, spectroscopy, fluorescence-correlation-spectroscopy, correlation]
anchor: plugin-fcs_calculator
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-fcs_calculator)=
# Diffusion/Volume Calculator

**In ChiSurf:** [Spectroscopy → Correlation → Diffusion/Volume Calculator](chisurf:tool/fcs_calculator) · [guided tour](chisurf:guide/fcs_calculator)

Convert the results of an FCS fit, diffusion time and amplitude, into the diffusion coefficient, the size of the molecule, the detection volume and the concentration. The tool reads no data.

## Steps

1. Calibrate the focus: choose the [reference dye](chisurf:tool/fcs_calculator#Reference%20dye%20%28D%20%40%2025%20%C2%B0C%2C%20water%29) and press **Apply Dref**, or choose **Fix D** and type D of your dye. Enter [τ](chisurf:tool/fcs_calculator#tau_us) (µs) and [S](chisurf:tool/fcs_calculator#S) of the fit of the dye, and the [temperature](chisurf:tool/fcs_calculator#temp_C). **Veff (fL)** is the detection volume.
2. For your sample choose **Fix Veff** under [Constraint](chisurf:tool/fcs_calculator#Constraint%20%28choose%20one%29) and enter τ of its fit.
3. Enter N or 1/N to get the concentration (nM). N is the number of a model whose amplitude is 1/N (*3D Gauss* and the general FCS model). Multiply the N of a model with the amplitude 1/(√8·N) by √8 first.
4. Read D (µm²/s), rₕ (nm), V_eff (fL) and the concentration.

## The relations

**τ_D = w_xy² / (4·D)** — diffusion time from the beam waist.

**V_eff = π^{3/2} · w_xy³ · S**, with **S = w_z/w_xy** the axial-to-lateral
aspect ratio of the focus.

**D = k_B·T / (6·π·η·rₕ)** — Stokes–Einstein, which turns a diffusion
coefficient into a hydrodynamic radius given the temperature and the viscosity.

**N = 1/G(0)** and **c = N / (V_eff · N_A)** — the amplitude gives the mean
number of molecules in the volume, and the concentration follows only once
V_eff is known.

Pin one of *D*, *rₕ* or *V_eff* with the constraint radios; the others are then
determined.

## What decides the accuracy

**FCS measures τ. It does not measure D.** Converting one to the other needs
w_xy, and w_xy comes from a **calibration measurement on a dye of known D** —
which is what the reference-dye panel is for. Every quantity downstream of that
calibration inherits its error:

- a waist **w_xy** that is 10 % too large gives a D that is 21 % too large and an rₕ
  17 % too small (they go with w_xy²), a **V_eff** that is **33 %** too large (it goes as
  **w_xy³**) and a concentration that is 25 % too low (**c** is proportional to 1/V_eff);
- a **reference D** that is 10 % too large enters through w_xy² = 4·D_ref·τ_ref: D is
  10 % too large, rₕ 9 % too small, V_eff 15 % too large and c 13 % too low.

If you need a concentration, the calibration is as important as the measurement itself.

**S** is the other part of V_eff. A typical confocal
S is 3–6, and the fitted value is poorly determined because the axial dimension
barely shows in the correlation curve. V_eff is linear in S, so choosing 5 when
the truth is 3 makes every volume 67 % too large and every concentration 40 % too
small. Fit it if the data support it, use a calibrated value if not, and quote it.

## Temperature and viscosity

D scales as **T/η**, and η itself depends strongly on T — water roughly halves
in viscosity between 10 °C and 40 °C. So a D measured at room temperature and a
literature D at 20 °C are not comparable numbers.

*Use water η(T)* takes the viscosity from an empirical relation. Override it
when the sample is not water: glycerol, a crowded lysate, or a membrane all have
an effective viscosity that is not water's, and no amount of temperature
correction will find it for you.

The reference-dye panel stores D at 25 °C in water, and can scale that reference
to your (T, η) before it is used — which is the correct order. Comparing an
uncorrected reference against a corrected measurement is a silent systematic.

## Shape

Stokes–Einstein gives the radius of the **sphere that would diffuse the way your
molecule does**. For anything elongated, that number is larger than the radius of
a sphere of the same volume, but smaller than half the length of the molecule:
read as a compact sphere, it overstates the mass and understates the extent.
Compared with the radius of gyration, Rg/rₕ is 0.775 for a solid sphere, about
1.5 for a random coil and larger still for a long rod.

The shape panel inverts the relation properly for the case you name:

- **Sphere** — Stokes–Einstein as it stands.
- **Ellipsoid** — the Perrin friction factor, for
  an axial ratio you know.
- **Cylinder** — the Hansen (2004) approximation, for rods.

These relations do not measure the shape. They give the size for a shape that you assume.

## Problems

- **Which constraint is active?** The value you think you are reading may be one
  the calculator just computed from the other two.
- **Is the calibration current?** Beam waists drift with alignment, cover-glass
  thickness and immersion oil. Calibrate on the day of the measurement.
- **Was S fitted or assumed?** Every volume is proportional to it.
- **Was the reference dye scaled to your conditions?** 25 °C water is rarely
  where you are working.
- **Does the shape assumption match the molecule?** For anything non-globular,
  the sphere model overstates the volume (and with it the mass) and understates
  the length, and it does so silently.

Export the state to JSON when a number goes into a figure. The file keeps the assumptions with the result.

## Learn more

- Introduction: [Introduction to fluorescence correlation spectroscopy](/getting_started/intro_fcs.md)
- Theory: [FCS: the correlation curve and its models](/concepts/fcs_correlation.md)
- Theory: [Optical saturation in FCS](/concepts/fcs_saturation.md)
- Guide: [FCS toolbox: from photon stream to a curve worth fitting](/guides/75_fcs_toolbox.md)
- Guide: [Diffusion FCS](/guides/09_diffusion_fcs.md)
- Guide: [Enderlein MDF & two-focus FCS](/guides/05_enderlein_mdf_two_focus_fcs.md)
- Manual: [Calibrating an FCS/FCCS setup](/manual/fcs_calibration.md)
- Literature: Kapusta, *Absolute diffusion coefficients: compilation of reference data for FCS calibration*, PicoQuant application note (2010); {cite}`perrin1936`; {cite}`hansen2004`

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `fcs_calculator` |
| Menu path | Spectroscopy → Correlation → **Diffusion/Volume Calculator** |
| Categories | Spectroscopy, Fluorescence Correlation Spectroscopy, Correlation |
| Version | 1.0.0 |
| Surfaces | cli, emtk, services |
| State namespace | `fcs_calculator` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Diffusion / volume

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| τ (µs) | `tau_us` | float | 0.001 … 1000000000.0 | Diffusion correlation time τ_D. |
| D (µm²/s) | `D_um2_s` | float | 0.0001 … 1000000.0 | Translational diffusion coefficient (read-only unless 'Fix D'). |
| rₕ (nm) | `rh_nm` | float | 0.001 … 1000000.0 | Hydrodynamic radius (read-only unless 'Fix rₕ'). |
| S (wz/wxy) | `S` | float | 0.1 … 20.0 | Confocal aspect ratio (axial / lateral beam waist). |
| Veff (fL) | `veff_fL` | float | 1e-06 … 1000000000.0 | Effective confocal volume (read-only unless 'Fix Veff'). |
| T (°C) | `temp_C` | float | -50.0 … 200.0 | Temperature. |
| η (mPa·s) | `eta_mPa_s` | float | 0.01 … 10000.0 | Solvent viscosity; computed from the water model when 'Use water η(T)' is enabled. |
| Use water η(T) | `use_water_eta` | bool |  | Use the temperature-dependent viscosity of water (Kapusta 2010 app note). |

### Occupancy

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| 1/N | `invN` | float | 0.0 … 1000000000.0 | Inverse occupancy G(0) = 1/N; exceeds 1 for sub-single-molecule occupancy. |
| N | `num_mols` | float | 0.0 … 1000000000000.0 (step 0.1) | Average number of molecules in Veff. |
| Conc (nM) | `conc_nM` | float | 0.0 … 1000000000.0 (step 0.01) | Concentration; N = 0.602214 × c_nM × Veff_fL. |

### Constraint (choose one)

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| constraint | `constraint` | choice | choices: ['D', 'Fix D'], ['rh', 'Fix rₕ'], ['V', 'Fix Veff'] | Fix D, rₕ or Veff: that field is the input, the other two are computed and read-only. |

### Reference dye (D @ 25 °C, water)

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| dye | `dye` | choice | choices: `dye_names` | Reference species from MMFDB carrying a diffusion coefficient D(25 °C, water); curate them in the MMFDB admin tool. |
| scale_dref | `scale_dref` | choice | choices: [True, 'Apply with Temp/η scaling'], [False, 'Apply at 25 °C (no scaling)'] | Scale the reference D from 25 °C water to the current temperature and viscosity (Stokes-Einstein), or use it as tabulated. |

### Molecular shape

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Type | `shape_type` | choice | choices: Sphere, Ellipsoid, Cylinder | Sphere (Stokes-Einstein), prolate ellipsoid (Perrin friction factor) or cylinder (Hansen approximation). |
| Size (nm) | `shape_size_nm` | float | 0.1 … 1000000000.0 | Sphere diameter, ellipsoid minor-axis diameter or cylinder diameter, in nanometres. |
| Aspect | `shape_aspect` | float | 0.1 … 1000.0 | Ellipsoid major/minor axis ratio or cylinder length/diameter (not used for a sphere). |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `fcs_calculator.compute` | no | Solve the linked confocal-FCS quantities for one constraint. |
| `fcs_calculator.water_viscosity` | no | Water viscosity (mPa·s) at a temperature. |
| `fcs_calculator.reference_dyes` | no | MMFDB reference species with a diffusion coefficient D(25 °C, water). |

## Source

- Plugin package: `chisurf/plugins/fcs/fcs_calculator/`
- Manifest: {src}`chisurf/plugins/fcs/fcs_calculator/manifest.json`
- UI spec: {src}`chisurf/plugins/fcs/fcs_calculator/fcs_calculator.view.json`
- UI spec: {src}`chisurf/plugins/fcs/fcs_calculator/gui/fcs_calculator_emtk.view.json`
