---
type: Index
title: Fitting interface & worked examples
description: This section teaches ChiSurf's fitting interface — importing data, creating a fit, the analysis dock, parameters and linking, global fits, nuisances, and plots…
tags: [manual, fitting, global-analysis]
---

# Fitting interface & worked examples

This section teaches ChiSurf's **fitting interface** — importing data, creating a
fit, the analysis dock, parameters and linking, global fits, nuisances, and plots
— and walks through complete **worked examples** (a full FCS fit with detection-
volume calibration, and a joint anisotropy analysis) using real screenshots of the
application.

It complements the two other layers: the {doc}`Concepts </concepts/index>` explain
the *theory* (e.g. {ref}`FCS <concept-fcs-correlation>`,
{ref}`TCSPC lifetimes <concept-tcspc-lifetime>`,
{ref}`anisotropy <concept-anisotropy>`,
{ref}`filtered FCS <concept-filtered-fcs>`), and the
{doc}`Guides </guides/index>` cover specific single-molecule analyses.

```{toctree}
:maxdepth: 1
:caption: The fitting interface

Introduction <introduction>
Overview <overview>
Data import <data_import>
Fit models <fit_models>
Creating fits <creating_fits>
Analysis dock <analysis_dock>
Parameters <parameters>
Fit interface <fit_interface>
Model scores <model_scores>
Model scoring range <model_scoring_range>
Parameter optimization <parameter_optimization>
Parameter sampling <parameter_sampling>
Multiple document interface <multiple_document_interface>
Fit plots <fit_plots>
Parameter scan <parameter_scan>
Nuisances <nuisances>
Equation parsing <equation_parsing>
```

```{toctree}
:maxdepth: 1
:caption: Fluorescence decay models

Fluorescence lifetime <fluorescence_lifetime>
FRET lines <fret_lines>
Discrete FRET rate constants <discrete_fret_rate_constants>
Partial donor-donor energy migration <partial_donordonor_energy_migration>
Worm-like chain <wormlike_chain>
Reference curves <reference_curves>
F-Calculator <fcalculator>
```

```{toctree}
:maxdepth: 1
:caption: Anisotropy wizard

Anisotropy wizard <anisotropy_wizard>
```

```{toctree}
:maxdepth: 1
:caption: Correlator plugin

Correlator: overview <overview_2>
Loading & plotting data <loading__plotting_data>
Photon filter <photon_filter>
Correlator <correlator>
Correlation merging <correlation_merging>
```

```{toctree}
:maxdepth: 1
:caption: Parameter dependency graphs

Global view: overview <overview_3>
Changing visualizations <changing_visualizations>
Saving and loading networks <saving_and_loading_networks>
Linking parameters <linking_parameters>
```

```{toctree}
:maxdepth: 1
:caption: Worked example — FCS and FCCS

Fit of an FCS curve, step by step <fit_of_a_fcs_curve>
Calibrating an FCS/FCCS setup <fcs_calibration>
Live-cell FCS and FCCS <fcs_live_cell>
FRET dynamics in FCS curves <fcs_fret_dynamics>
```

```{toctree}
:maxdepth: 1
:caption: Worked example — anisotropy (g-factor & depolarization)

Determination of g-factor and depolarization factors <determination_of_gfactor_and_depolarization_factors_using_chisurf>
Data input and file format <data_input_and_file_format>
Loading the data: defining the reading parameter <loading_the_data_defining_the_reading_parameter>
Two single files <two_single_files>
VV/VH format <vv_vh_format>
Loading the Alexa488 data into the anisotropy plugin <loading_the_alexa488_data_into_the_anisotropy_plugin>
Step 1: approximating g-factor with a small fluorophore <step_1_approximating_gfactor_with_small_fluorophore>
Step 2: joint analysis to determine g-factor, ls and lp <step_2_joint_analysis_to_determine_gfactor_ls_and_lp>
Loading and setting up the eGFP data set <loading_and_setting_up_the_egfp_data_set>
Setting up the joint global fit of A488 & eGFP <setting_up_the_joint_global_fit_of_a488__egfp>
Saving & exporting the results <saving__exporting_the_results>
Re-using the parameters to analyse the actual samples <reusing_the_parameter_to_analyse_the_actual_samples>
```

```{toctree}
:maxdepth: 1
:caption: References

```
