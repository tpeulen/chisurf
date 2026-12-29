---
type: Manual Page
title: Overview
description: The parts of the ChiSurf window, the steps of an analysis, and what a global analysis is.
tags: [manual, fitting, global-analysis]
---

# Overview

The ChiSurf window has three parts.

```{figure} figures/main_overview.png
:width: 100%

Two decays of the IBH sample (`test/data/tcspc/ibh_sample` in the source code; the installers do not
contain the test data), fitted with the *Lifetime* model.
```

- **(a) Docks on the left.** *Tools*, *Read data* and *Datasets* above; *Analysis* (the controls and
  parameters of the current fit) and *Plot settings* below. Choose one by its tab.
- **(b) Console** and *Log* at the bottom. The console runs Python in the session, see
  {doc}`/guides/59_console`.
- **(c) Workspace on the right.** Every fit has a window with its plots, see
  {doc}`multiple_document_interface`.

## From data to a result

1. Read the data ({doc}`data_import`).
2. Combine a dataset with a model ({doc}`creating_fits`).
3. Set the model's parameters and corrections ({doc}`parameters`, {doc}`nuisances`).
4. Fit ({doc}`parameter_optimization`), look at the residuals and χ²ᵣ ({doc}`model_scores`).
5. Estimate the uncertainties ({doc}`parameter_sampling`, {doc}`parameter_scan`).
6. Save the results ({doc}`saving__exporting_the_results`).

## Global analysis

Parameters of different fits can be linked. The fits are then optimised together, and a quantity they
share is determined by all the data.

```{figure} _images/image_rId12.png
:width: 100%

(a) Data and a model make a fit. (b) Each model has fixed and free parameters. (c) Links between
parameters of different fits. (d) A global fit optimises or samples all fits together. (e) The links of a
FRET analysis: donor decay with and without acceptor, directly excited and sensitised acceptor.
```

How to link: {doc}`linking_parameters`. A picture of all links: {doc}`overview_3`.

## Tools

The tools open from the menus and work without a fit: **ndX** for burst data, the **FCS** tool for
correlation curves, the **Image Browser** for lifetime images, **Histogram-Microtime** for decays from
photon files, and many more.

```{figure} figures/tools_montage.png
:width: 100%

ndX, the FCS tool, the Image Browser and Histogram-Microtime.
```
