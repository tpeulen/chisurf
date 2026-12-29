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
ordering below runs from the core methods to the specialized ones.

The photophysics these pages assume — the excited state, orientation and
transfer, the instrument, the counting statistics — is one layer down, in
{doc}`Fundamentals </fundamentals/index>`. Symbols and the common literature
alternatives are collected in {doc}`/fundamentals/conventions`.

## Core methods

```{toctree}
:maxdepth: 1

fret
kappa2_orientation
distance_distributions
energy_migration
acceptor_density
tcspc_lifetime
irf_extraction
microtime_histogram
tac_linearization
anisotropy
fcs_correlation
reference_dye_calibration
```

## Fitting and inference

```{toctree}
:maxdepth: 1

fitting_objectives
global_analysis
factor_graphs
maximum_entropy
parameter_uncertainty
```

## Correlation methods

```{toctree}
:maxdepth: 1

fcs_saturation
filtered_fcs
image_correlation
pair_correlation
scan_precision
pch_fida
frap
```

## Single-molecule FRET (bursts)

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

## Dynamics (hidden Markov)

```{toctree}
:maxdepth: 1

hidden_markov_models
h2mm
photon_by_photon_kinetics
mfd_fitting
ebfret
```

## Imaging and resolution

```{toctree}
:maxdepth: 1

imaging_flim_phasor
region_properties
colocalization
number_and_brightness
drift_correction
particle_tracking
super_resolution
frc_resolution
point_spread_function
```

## Exploration & selection

```{toctree}
:maxdepth: 1

multidimensional_exploration
density_clustering
deconvolution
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

## Structure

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

## Simulation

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
