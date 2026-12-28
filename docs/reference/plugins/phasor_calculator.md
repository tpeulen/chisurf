---
type: Plugin Reference
title: Phasor Calculator
description: 'Interactive phasor plot: universal semicircle with reference-lifetime grid/ticks, a FRET trajectory and a two-component mixing line.'
resource: chisurf/plugins/calculator/phasor_calculator/
tags: [reference, plugins, phasor-calculator, tools, calculators, phasor-flim]
anchor: plugin-phasor_calculator
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-phasor_calculator)=
# Phasor Calculator

**In ChiSurf:** [Tools → Calculators → Phasor Calculator](chisurf:tool/phasor_calculator) · [guided tour](chisurf:guide/phasor_calculator)

See where a lifetime, a mixture or a donor with FRET lies on the phasor plot at the frequency of your laser, before you measure or while you read a measurement. Nothing is loaded and nothing is written.

## Steps

1. Set the [Frequency](chisurf:tool/phasor_calculator#frequency) to the repetition rate of the laser. The [Harmonic](chisurf:tool/phasor_calculator#harmonic) multiplies it.
2. Enter the [lifetimes](chisurf:tool/phasor_calculator#taus) you expect, in ns.
3. Add what you want to compare: the [FRET trajectory](chisurf:tool/phasor_calculator#show_fret), or two components and the [fraction](chisurf:tool/phasor_calculator#frac1) of photons of the first.
4. Change the frequency or the harmonic until the points you want to tell apart are far from each other.

## Results

- A **single exponential** of lifetime τ sits on the semicircle at
  g = 1/(1+(ωτ)²), s = ωτ/(1+(ωτ)²), with ω = 2π · frequency · harmonic. Short
  lifetimes are on the right, long ones on the left; the apex is ωτ = 1.
- A **mixture** lies inside, on the chord between its components, at the
  position set by the **photon fractions** (the lever rule).
- Two apparent lifetimes are read from any point: τφ = s/(gω) along the
  **iso-phase** ray, τM = √(1/(g²+s²) − 1)/ω along the **iso-modulation** arc.
  They are equal on the circle; inside it τφ < τM.

## Settings

- **Frequency**, **Harmonic** — use the laser repetition rate; the harmonic
  multiplies it. Lifetimes near τ = 1/(2π · frequency · harmonic) are separated best: 4 ns at 40 MHz.
- **Lifetimes (ns)** — reference points; their g, s are listed in the **Reference lifetimes** table.
- **Iso-lifetime grid**, **Lifetime ticks**, **Polar grid** — reading aids.
- **FRET trajectory**, **Donor τ0** — a mono-exponential donor quenched as
  τDA = τD0(1 − E). Real samples with a donor-only fraction fall off it, towards
  the donor-only point.
- **Two-component line**, **g1 s1 g2 s2**, **Mixing region**, **Fraction c1** —
  two component phasors, their chord and the mixture at a photon fraction.
- **Cursor** — a circular gate outline, as used for selecting pixels in
  [Phasor-FLIM](chisurf:tool/img_pixel_phasor).

## Problems

- A measured point does not lie where the calculator puts it: a measurement needs the correction with its instrument response first, and the same frequency.
- The fraction is a fraction of photons, not of molecules: a component with half the lifetime at the same number of molecules gives half the photons.

## Learn more

- Introduction: [Introduction to imaging](/getting_started/intro_imaging.md)
- Theory: [FLIM and the phasor approach](/concepts/imaging_flim_phasor.md)
- Guide: [The phasor calculator: where a lifetime lands before you measure it](/guides/77_phasor_calculator.md)
- Literature: {cite}`digman2008`

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `phasor_calculator` |
| Menu path | Tools → Calculators → **Phasor Calculator** |
| Categories | Tools, Calculators, Phasor-FLIM |
| Version | 1.0.0 |
| Surfaces | emtk |
| State namespace | `phasor_calculator` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Excitation

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Frequency | `frequency` | float |  | 0.001 … 10000.0 (step 1.0) | Modulation frequency used to map lifetimes onto the phasor plot. |
| Harmonic | `harmonic` | int |  | 1 … 16 (step 1) | Harmonic number; the effective frequency is frequency x harmonic. |
| Lifetimes (ns) | `taus` | str |  |  | Comma-separated reference lifetimes (ns) drawn as the iso-lifetime grid and semicircle ticks. |

### Reference geometry

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Iso-lifetime grid | `show_grid` | bool |  |  | Draw iso-phase and iso-modulation lines for the reference lifetimes. |
| Lifetime ticks | `show_ticks` | bool |  |  | Mark the reference lifetimes on the universal semicircle. |
| Polar grid | `show_polar_grid` | bool |  |  | Draw a polar coordinate grid (concentric circles + angular spokes) for reading phase and modulation. |
| FRET trajectory | `show_fret` | bool |  |  | Draw the quenched-donor FRET trajectory for the donor-only lifetime below. |
| Donor τ0 | `tau_d0` | float |  | 0.001 … 1000.0 (step 0.1) | Donor-only lifetime for the FRET trajectory (tau_DA = tau_D0 * (1 - E)). |

### Two-component line

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Two-component line | `show_component` | bool |  |  | Draw a mixing line between the two component phasors below. |
| g1 | `g1` | float |  | -0.1 … 1.1 (step 0.01) | Component 1 g. |
| s1 | `s1` | float |  | -0.1 … 0.7 (step 0.01) | Component 1 s. |
| g2 | `g2` | float |  | -0.1 … 1.1 (step 0.01) | Component 2 g. |
| s2 | `s2` | float |  | -0.1 … 0.7 (step 0.01) | Component 2 s. |

### Mixing region

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Mixing region | `show_mixing` | bool |  |  | Draw the two-component mixing geometry and the fraction-weighted mixture point (uses g1/s1, g2/s2 as the components). |
| Fraction c1 | `frac1` | float |  | 0.0 … 1.0 (step 0.05) | Fractional intensity of component 1 (component 2 gets the remainder); sets the mixture point. |

### Cursor

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Cursor | `show_cursor` | bool |  |  | Draw a circular gating-cursor outline at the position below. |
| Cursor g | `cursor_g` | float |  | -0.1 … 1.1 (step 0.01) | Cursor centre g. |
| Cursor s | `cursor_s` | float |  | -0.1 … 0.7 (step 0.01) | Cursor centre s. |
| Cursor radius | `cursor_radius` | float |  | 0.001 … 0.5 (step 0.01) | Radius of the circular gating cursor. |

## Source

- Plugin package: `chisurf/plugins/calculator/phasor_calculator/`
- Manifest: {src}`chisurf/plugins/calculator/phasor_calculator/manifest.json`
- UI spec: {src}`chisurf/plugins/calculator/phasor_calculator/gui/phasor_emtk.view.json`
