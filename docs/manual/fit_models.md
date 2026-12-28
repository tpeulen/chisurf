---
type: Manual Page
title: Fit models
description: What a model is, where the selector finds it, and where your own models go.
tags: [manual, fitting, models]
---

# Fit models

A **model** computes theoretical data from its parameters. Together with a dataset, a fit range and a
weighting it makes a **fit** ({doc}`creating_fits`).

The **Model** selector offers the models that suit the kind of data you selected: decay models for TCSPC,
correlation models for FCS, and so on. What the parameters do is on {doc}`parameters`.

## The models of each experiment

The names are those of the **Model** list. The theory page gives the fitted
equation and what each row of the editor means; the guide shows the steps.

| Experiment | Model | Theory | Guide or manual page |
|---|---|---|---|
| TCSPC | `Lifetime`, `Lifetime mixture` | {ref}`concept-tcspc-lifetime-summary`, {ref}`concept-anisotropy-summary` | {doc}`/guides/10_lifetime_anisotropy_fitting`, {doc}`fluorescence_lifetime`, {doc}`nuisances` |
| TCSPC | `FRET: Gaussian distances`, `FRET: discrete distances`, `FRET: worm-like chain`, `FRET: self-avoiding chain (SAW-ν)`, `FRET: Ising two-state chain` | {ref}`concept-distance-distributions-summary` | {doc}`/guides/03_polymer_distance_distributions`, {doc}`discrete_fret_rate_constants`, {doc}`wormlike_chain` |
| TCSPC | `PDDEM: partial donor-donor energy migration` | {ref}`concept-energy-migration` | {doc}`partial_donordonor_energy_migration` |
| TCSPC | `FRET: acceptor density (1, 2 or 3 dimensions)` | {ref}`concept-distributed-acceptors-summary` | |
| TCSPC | `Lifetime: MaxEnt`, `FRET: MaxEnt distances` | {ref}`concept-maximum-entropy` | {doc}`/guides/62_maxent_decay` |
| TCSPC | `FRET: Structure fit` | {ref}`concept-accessible-volume` | {doc}`/guides/23_accessible_volume` |
| TCSPC, FCS, PCF | `Parse-Model` (an equation you choose or type) | | {doc}`equation_parsing` |
| TCSPC | `Acquisition` (the fit window of a running measurement) | | {doc}`/guides/65_live_acquisition` |
| FCS | `FCS (general: diffusion + bunching/anticorr)`, `FCS MDF (Gauss-Lorentz)`, `FCS dye shape`, `FCS (kinetics)` | {ref}`concept-fcs-correlation-summary`, {ref}`concept-fcs-saturation` | {doc}`/guides/09_diffusion_fcs`, {doc}`fit_of_a_fcs_curve`, {doc}`fcs_calibration` |
| FCS | `FCS MaxEnt` (distribution of diffusion times), `FCS MaxEnt rH` (of hydrodynamic radii) | the method: {ref}`concept-maximum-entropy`; from a diffusion time to a radius: {ref}`concept-hydrodynamics` | |
| PCF | `Parse-Model` | {ref}`concept-pair-correlation` | {doc}`/guides/55_pair_correlation` |
| Image correlation | `Image correlation (RICS/STICS/TICS/iMSD)`, `ICS 2D Gaussian (2 sigma + angle)` | {ref}`concept-image-correlation-summary` | {doc}`/guides/45_scan_precision` |
| PCH | `PCH multi-component`, `FIDA` | {ref}`concept-pch-fida` | {doc}`/guides/04_fida_pch` |
| PDA | `PDA2c-discrete`, `PDA2c-Gaussian-distance`, `PDA2c-SAW-ν-distance`, `PDA2c-dynamic-2-state`, `PDA2c-dynamic-N-state`, `PDA2c-anisotropy` | {ref}`concept-pda2c` | {doc}`/guides/11_pda2c`, {doc}`/guides/120_pda_histograms` |
| PDA | `PDA3c (three-colour)` | {ref}`concept-pda3c` | {doc}`/guides/42_pda3c` |
| MFD | `MFD 2D` | {ref}`concept-mfd-fitting` | {doc}`/guides/57_mfd_fitting` |
| DEER | `DEER Gaussian(s)`, `DEER Rice`, `DEER model-free (Tikhonov)`, `DEER model-free (MaxEnt)` | {ref}`concept-deer-summary` | {doc}`/guides/121_deer_distance_distribution` |
| Modelling | `ProteinMC` | {ref}`concept-protein-monte-carlo` | {doc}`/guides/106_protein_monte_carlo` |
| several fits together | `Global fit`, `Parameter Transform` | {ref}`concept-global-analysis` | {doc}`/guides/60_global_analysis`, {doc}`linking_parameters` |

The experiments *Single photon counting*, *Imaging* and *Instrument setup* have
no models: tools analyse their data.

- All models with their parameters: {doc}`plugin and model reference </reference/index>`.
- Your own formula: {doc}`equation_parsing`.
- Your own model: {doc}`/reference/user_models`.

**Code** in the top right corner of a fit window shows the model's source, **Plots** goes back.
