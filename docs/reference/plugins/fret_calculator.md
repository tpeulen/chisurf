---
type: Plugin Reference
title: FRET Calculator
description: Combined heteroFRET and homoFRET parameter calculator.
resource: chisurf/plugins/calculator/fret_calculator/
tags: [reference, plugins, fret-calculator, tools, calculators, fret]
anchor: plugin-fret_calculator
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-fret_calculator)=
# FRET Calculator

**In ChiSurf:** [Tools → Calculators → FRET Calculator](chisurf:tool/fret_calculator) · [guided tour](chisurf:guide/fret_calculator)

Convert between distance, FRET efficiency, donor lifetime and transfer rate, for one distance or for a distribution of distances.

## What goes in

The donor lifetime without acceptor in ns, the Förster radius R₀ in Å, and one of: distance, efficiency, lifetime with acceptor, transfer rate. There is no file to read.

## Steps

1. Enter the [Lifetime D0](chisurf:tool/fret_calculator#tau0) and the [Förster R0](chisurf:tool/fret_calculator#R0).
2. Enter the [Distance DA](chisurf:tool/fret_calculator#R) to get efficiency, lifetime and rate, or enter one of [these](chisurf:tool/fret_calculator#E) to get the distance.
3. Set a width to average over a Gaussian distribution of distances, or tick [χ distribution](chisurf:tool/fret_calculator#use_chi) for the distribution of the distance between two flexible points (noncentral χ), which can never be negative.
4. On the [HomoFRET](chisurf:tool/fret_calculator#tab_homofret) page, enter the anisotropy decay time caused by energy migration and the rotational correlation time to get the migration rate and the distance between two equal dyes, or enter the distance to get the time.

A value takes effect with Enter or when you leave the field. The arrows change it in steps.

## Results

The plots show the distribution of distances and of the transfer rate (HeteroFRET) or of the anisotropy decay time (HomoFRET) as probability densities: the area under a curve is 1. The chosen distribution is a solid line, the other one dashed.

With a width, the efficiency is the mean over the distribution. A distance computed back from this mean is a single effective distance, not the centre of the distribution.

## Problems

- The message below the buttons says when a value has no solution: an efficiency of exactly 0 or 1 belongs to no finite distance. The fields then keep their last values.
- Distances below about half of R₀ or above 1.5 R₀ are poorly determined, because the efficiency hardly changes there: at 1.5 R₀ it is 8 %, at 0.5 R₀ 98 %.
- R₀ contains κ². Check the assumption κ² = 2/3 with [Kappa2 Distribution](chisurf:tool/kappa2_dist).

## Learn more

- Introduction: [Introduction to structure and modelling](/getting_started/intro_structure.md)
- Theory: [Förster resonance energy transfer (FRET)](/concepts/fret.md)
- Guide: [The FRET calculator](/guides/107_fret_calculator.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `fret_calculator` |
| Menu path | Tools → Calculators → **FRET Calculator** |
| Categories | Tools, Calculators, FRET |
| Version | 1.0.0 |
| Surfaces | cli, emtk, services |
| State namespace | `fret_calculator` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Lifetime D0 | `tau0` | float |  | 0.001 … 9999.0 | Donor-only fluorescence lifetime (no acceptor). |
| Förster R0 | `R0` | float |  | 0.1 … 999.0 | Förster radius R0. |
| Distance DA | `R` | float |  | 0.1 … 9999.0 | Donor-acceptor distance. Any of distance, lifetime, efficiency or rate may be entered; the others are recomputed. |
| Lifetime DA | `tau` | float |  | 0.0 … 9999.0 | Donor lifetime in the presence of acceptor (D in DA). Editable input that back-computes the distance. |
| Efficiency | `E` | float |  | 0.0 … 1.0 | FRET efficiency. Editable input that back-computes the distance. |
| kFRET | `kFRET` | float |  | 0.0 … 9999.0 | FRET rate constant. Editable input that back-computes the distance. |
| σ | `sigma` | float |  | 0.1 … 999.0 | Width of the donor-acceptor distance distribution. |
| χ distribution | `use_chi` | bool |  |  | Use a 3D non-central chi distance distribution instead of a Gaussian. Distances are never Gaussian: a Gaussian assigns weight to negative / near-zero distances, while the chi distribution is non-negative and vanishes at contact (R=0). |
| t_RM | `t_RM` | float |  | 0.001 … 9999.0 | Anisotropy decay (energy-migration) time t_RM. |
| ρ | `rho` | float |  | 0.001 … 9999.0 | Rotational correlation time rho. |
| k_homo | `k_homo` | float |  | 0.0 … 9999.0 | Homo-FRET (energy-migration) rate constant (derived from t_RM / rho). A computed output, not an input. |
| R_DA | `R_DA` | float |  | 0.0 … 9999.0 | Donor-acceptor distance implied by the homo-FRET rate. Editable input that back-maps to the anisotropy relaxation time. |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `fret_calculator.fret.compute` | no | Compute FRET parameters from donor-acceptor distance. |
| `fret_calculator.fret.compute_from_efficiency` | no | Compute FRET parameters from transfer efficiency. |
| `fret_calculator.fret.compute_from_lifetime` | no | Compute FRET parameters from donor lifetime with acceptor. |
| `fret_calculator.fret.compute_from_rate` | no | Compute FRET parameters from rate constant. |
| `fret_calculator.homo.compute` | no | Compute homoFRET exchange rate and effective distance. |
| `fret_calculator.homo.backmap` | no | Back-map homoFRET distance to anisotropy relaxation time. |

## Source

- Plugin package: `chisurf/plugins/calculator/fret_calculator/`
- Manifest: {src}`chisurf/plugins/calculator/fret_calculator/manifest.json`
- UI spec: {src}`chisurf/plugins/calculator/fret_calculator/gui/fret.view.json`
- UI spec: {src}`chisurf/plugins/calculator/fret_calculator/gui/homofret.view.json`
