---
type: Index
title: Concepts (theory)
description: These pages explain the theory behind each analysis ChiSurf performs — what the models mean, which assumptions they make, and how their parameters map onto physical quantities.
tags: [concepts, index]
---

# Concepts (theory)

These pages explain the **theory** behind each analysis ChiSurf performs — what
the models mean, which assumptions they make, and how their parameters map onto
physical quantities. They are self-contained and cited, and each links to the
{doc}`guide </guides/index>` that shows how to run the analysis in ChiSurf. The
pages are grouped by field; a group names the introduction of its field and the
guide to begin with.

The photophysics these pages assume — the excited state, orientation and
transfer, the instrument, the counting statistics — is one layer down, in
{doc}`Fundamentals </fundamentals/index>`. Symbols and the common literature
alternatives are collected in {doc}`/fundamentals/conventions`.

## Fitting and inference

What every fit of the program has in common: the objective, shared parameters, and the errors of the
result.

```{toctree}
:maxdepth: 1

fitting_objectives
global_analysis
factor_graphs
parameter_uncertainty
maximum_entropy
```

## Fluorescence decays (TCSPC)

Introduction: {ref}`intro-decays`. In the program: {doc}`/guides/10_lifetime_anisotropy_fitting` and the
{doc}`manual </manual/index>`.

```{toctree}
:maxdepth: 1

tcspc_lifetime
irf_extraction
microtime_histogram
tac_linearization
anisotropy
reference_dye_calibration
```

## FRET and distances

The transfer itself is in {doc}`/fundamentals/energy_transfer`; these pages give the models that are fitted.

```{toctree}
:maxdepth: 1

fret
kappa2_orientation
distance_distributions
energy_migration
acceptor_density
```

## Correlation and counting (FCS, PCH)

Introduction: {ref}`intro-fcs`. In the program: {doc}`/guides/09_diffusion_fcs`.

```{toctree}
:maxdepth: 1

fcs_correlation
fcs_saturation
filtered_fcs
pch_fida
```

## Single-molecule bursts (smFRET)

Introduction: {ref}`intro-bursts` and {ref}`intro-pda`. In the program: {doc}`/guides/112_fret_check`, then
{doc}`/guides/13_burst_identification`.

```{toctree}
:maxdepth: 1

intensity_traces
smfret_bursts
fret_check
excitation_windows
us_alex
alternation_fold
accurate_fret
burst_2cde
burst_fusion
bva
sva
burst_variance
burst_cleanup
recurrence
pda2c
pda3c
```

## Dynamics and kinetics

```{toctree}
:maxdepth: 1

hidden_markov_models
h2mm
photon_by_photon_kinetics
mfd_fitting
ebfret
```

## Imaging

Introduction: {ref}`intro-imaging`. In the program: {doc}`/guides/24_scan_images`.

```{toctree}
:maxdepth: 1

imaging_flim_phasor
region_properties
colocalization
number_and_brightness
image_correlation
pair_correlation
scan_precision
frap
drift_correction
particle_tracking
super_resolution
frc_resolution
point_spread_function
deconvolution
```

## Structure and modelling

Introduction: {ref}`intro-structure`. In the program: {doc}`/guides/23_accessible_volume`.

```{toctree}
:maxdepth: 1

accessible_volume
deer
hydrodynamics
dye_quenching
quenching_inference
structure_trajectories
protein_monte_carlo
molecular_surfaces
molecular_viewer
```

## Exploration and selection

```{toctree}
:maxdepth: 1

multidimensional_exploration
density_clustering
```

## Data and provenance

```{toctree}
:maxdepth: 1

photon_container
file_tools
tttr_stream_tools
detector_setup
measurement_database
data_deposition
metadata_editor
burst_folder_export
microtime_shift
live_streaming_analysis
```

## Simulation

Introduction: {ref}`intro-simulation`.

```{toctree}
:maxdepth: 1

photophysics_simulation
biofilm_growth
```

## Recreational tools

```{toctree}
:maxdepth: 1

games
```

## Application information

```{toctree}
:maxdepth: 1

application_identity
application_shell
code_editor
workflow_agent
terminal
flrcif_vocabulary
```
