---
type: Plugin Reference
title: Kappa2 Distribution
description: Calculate and visualise the k² orientation-factor distribution for FRET using WIC, DWT, or isotropic models.
resource: chisurf/plugins/calculator/kappa2_dist/
tags: [reference, plugins, kappa2-dist, tools, calculators, fret]
anchor: plugin-kappa2_dist
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-kappa2_dist)=
# Kappa2 Distribution

**In ChiSurf:** [Tools → Calculators → Kappa2 Distribution](chisurf:tool/kappa2_dist) · [load the example](chisurf:example/kappa2_dist) · [guided tour](chisurf:guide/kappa2_dist)

Estimate how uncertain a FRET distance is because the orientation factor κ² is not known. The tool computes the values of κ² that agree with the measured residual anisotropies of the dyes, and the spread of the distance that follows. The number to quote is **SD R_DA/R_app**, the relative error of the distance.

## Steps

1. Enter the residual anisotropies [r_D∞ and the others](chisurf:tool/kappa2_dist#r_Dinf), or press [Load example](chisurf:example/kappa2_dist).
2. Choose the [model](chisurf:tool/kappa2_dist#model_type). Use *WIC (Cone)* for dyes on flexible linkers.
3. Press [Compute](chisurf:tool/kappa2_dist#compute).
4. Read **SD R_DA/R_app** and [save](chisurf:tool/kappa2_dist#save) the result.

## What goes in

| Input | Where it comes from |
|---|---|
| **r₀** | Fundamental anisotropy of the dye, at your excitation wavelength |
| **r_D∞** | Residual anisotropy of the **donor**, donor-only sample |
| **r_A∞** | Residual anisotropy of the **directly excited acceptor** |
| **r_AD∞** | Residual anisotropy of the **FRET-sensitized acceptor** |

The first three come from ordinary time-resolved anisotropy fits. The fourth is
the difficult one: it needs sensitized acceptor emission separated from directly
excited acceptor emission and from donor leakage. **If you do not have it,
leave `r_AD known` unchecked**: the tool then drops the δ angle and returns the
wider limit instead of one that is too narrow.

The order parameters S follow from S² = r_∞/r₀: zero for a freely reorienting
dye, ±1 for a rigidly fixed one. The donor gets the negative sign up to
r_∞/r₀ = 1/4; an order parameter below −1/2 does not exist, so above it S is
positive for both dyes.

## The three models

**WIC (Cone)** — each dye reorients freely inside a cone whose half-angle
follows from its order parameter, with the two cone axes separated by δ. This is
the right model when the dyes are on flexible linkers and simply restricted.
Setting both order parameters to zero returns κ² = 2/3 exactly, which is the
sanity check to run when a number looks wrong.

**DWT (Diffusion)** — a fraction of molecules has the dye *trapped* in a fixed
orientation while the rest reorients freely; the trapped fraction is
S² = r_∞/r₀. Four sub-populations result (both free, donor trapped, acceptor
trapped, both trapped), each with its own transfer rate. Use it when you suspect
dye sticking rather than uniform restriction.

DWT is the only model that needs **FRET E**, because it averages *efficiencies*
rather than rates, and efficiency is non-linear in distance — so it has to know
where on the E(R) curve you are. Leaving E at its default while using DWT gives
a meaningless answer.

**Isotropic** — dipoles randomly but rigidly oriented, no reorientation at all.
Its mean is exactly 2/3 but its distribution is broad and peaked near zero. It
is the worst-case reference, not a model of a real sample.

## Results

* **Mean κ²** near 2/3 does **not** mean the assumption is safe. A broad
  distribution with the right mean still spreads distances.
* **SD R_DA/R_app** is the number to quote. Under ~0.10 is the usual outcome for
  long flexible linkers, and it is why κ² = 2/3 has survived as a convention.
* **Direction of the ratio.** R_DA/R_app = (κ²/κ²_assumed)^(1/6) is the factor that
  takes the apparent distance to the true one: a κ² above the assumed value means
  that the true distance is longer than the apparent one.
* **δ (deg)** near 0 with large order parameters is the bad case: both dyes
  restricted *and* mutually aligned.

## Problems

* Changing **Bins** must not change the reported mean. If it does, the result is
  a binning artefact.

## Learn more

- Introduction: [Introduction to structure and modelling](/getting_started/intro_structure.md)
- Theory: [The orientation factor κ² and what it costs](/concepts/kappa2_orientation.md)
- Theory: [Resonance energy transfer](/fundamentals/energy_transfer.md)
- Theory: [Photoselection, depolarization, and rotation](/fundamentals/polarization_and_rotation.md)
- Theory: [Time-resolved fluorescence anisotropy](/concepts/anisotropy.md)
- Guide: [κ² distributions: how much is the orientation assumption costing?](/guides/61_kappa2_distribution.md)
- Literature: {cite}`dale1979`; {cite}`sindbert2011`; {cite}`peulen2017`

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `kappa2_dist` |
| Menu path | Tools → Calculators → **Kappa2 Distribution** |
| Categories | Tools, Calculators, FRET |
| Version | 1.1.0 |
| Surfaces | cli, emtk, services |
| State namespace | `kappa2_dist` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### General

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Model | `model_type` | choice |  | choices: cone, diffusion, isotropic | Wobbling-in-Cone, Diffusion-with-Traps, or isotropic orientation model. |

### Anisotropy Parameters

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| r₀ (fund.) | `r_0` | float |  | 0.0 … 0.4 (step 0.01) | Fundamental anisotropy of the dye. |
| r_D∞ | `r_Dinf` | float |  | 0.0 … 0.4 (step 0.01) | Residual anisotropy of the donor without FRET. |
| r_A∞ | `r_Ainf` | float |  | 0.0 … 0.4 (step 0.01) | Residual anisotropy of direct-excited acceptor. |
| r_AD∞ | `r_ADinf` | float |  | 0.0 … 0.4 (step 0.001) | Residual anisotropy of FRET-sensitised acceptor. |

### Calculation Options

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| True κ² | `kappa2_true` | float |  | 0.0 … 4.0 (step 0.01) | Assumed orientation factor used for R_DA / R_app. |
| FRET E | `fret_efficiency` | float |  | 0.001 … 0.999 (step 0.01) | FRET efficiency (used for DWT model). |
| Step (°) | `step` | float |  | 0.01 … 10.0 (step 0.1) | Angular step size for the WIC grid search. |
| Bins | `n_bins` | int |  | 5 … 999 (step 1) | Number of bins in the κ² histogram. |
| r_AD known (use δ) | `rAD_known` | bool |  |  | When checked, use the δ angle computed from residual anisotropies. |

### Results

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Mean κ² | `k2_mean` | float |  |  | Mean orientation factor of the computed distribution. |
| SD κ² | `k2_sd` | float |  |  | Standard deviation of the orientation factor over the computed distribution. |
| Mean R_DA/R_app | `Rapp_mean` | float |  |  | Mean true-to-apparent donor–acceptor distance ratio for the assumed orientation factor. |
| SD R_DA/R_app | `RappSD` | float |  |  | Standard deviation of the true-to-apparent distance ratio; the relative orientation-induced distance uncertainty. |
| δ (deg) | `delta_deg` | float |  |  | Inter-dipole angle inferred from the measured residual anisotropies, in degrees. |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `kappa2_dist.compute` | no | Compute the κ² distribution and the apparent-distance statistics for the given model and anisotropies. |

## Source

- Plugin package: `chisurf/plugins/calculator/kappa2_dist/`
- Manifest: {src}`chisurf/plugins/calculator/kappa2_dist/manifest.json`
- UI spec: {src}`chisurf/plugins/calculator/kappa2_dist/k2dist.view.json`
