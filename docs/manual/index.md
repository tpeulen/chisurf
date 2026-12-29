---
type: Index
title: Fitting interface & worked examples
description: The fit window of ChiSurf, chapter by chapter, and worked examples for FCS and anisotropy.
tags: [manual, fitting, global-analysis]
---

# Fitting interface & worked examples

The manual describes the **fit window**: how data come in, how a fit is made, what the docks and
the parameter rows show, how parameters are linked across fits, how errors are obtained and how
results are saved. Two worked examples follow each step with the numbers the program gives: an FCS
fit with the calibration of the detection volume, and the anisotropy of two reference dyes.

The theory of each method is under {doc}`Concepts </concepts/index>`
({ref}`decays <concept-tcspc-lifetime>`, {ref}`anisotropy <concept-anisotropy>`,
{ref}`FCS <concept-fcs-correlation>`, {ref}`filtered FCS <concept-filtered-fcs>`). The
{doc}`Guides </guides/index>` show the work in each tool. If you have not fitted with ChiSurf yet,
begin with {ref}`first-hour-first-fit`.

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
Saving and exporting the results <saving__exporting_the_results>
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
:caption: The FCS tool: from photons to a correlation curve

The FCS tool: overview <overview_2>
Loading the photon files <loading__plotting_data>
Photon filter <photon_filter>
Correlator <correlator>
Correlation merging <correlation_merging>
```

```{toctree}
:maxdepth: 1
:caption: Global View: parameters and their links

Global view: overview <overview_3>
Changing visualizations <changing_visualizations>
Saving and loading networks <saving_and_loading_networks>
Linking parameters <linking_parameters>
```

```{toctree}
:maxdepth: 1
:caption: Worked example: FCS and FCCS

Fit of an FCS curve, step by step <fit_of_a_fcs_curve>
Calibrating an FCS/FCCS setup <fcs_calibration>
Live-cell FCS and FCCS <fcs_live_cell>
FRET dynamics in FCS curves <fcs_fret_dynamics>
```

```{toctree}
:maxdepth: 1
:caption: Worked example: anisotropy

G-factor and depolarisation factors from two dyes <anisotropy_g_factor>
```
