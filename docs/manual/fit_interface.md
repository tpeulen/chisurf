---
type: Manual Page
title: Fit interface
description: The buttons and fields of the Fit section in the Analysis dock.
tags: [manual, fitting, sampling]
---

# Fit interface

The **Fit** section at the top of the **Analysis** dock acts on the current fit window.

```{figure} figures/manual_fit_controller.png
:width: 60%

The **Fit** section.
```

| Control | What it does |
| --- | --- |
| **Fit** | Optimises the free parameters ({doc}`parameter_optimization`). |
| **Search model** | Finds the structure the data supports, for example the number of lifetimes: every structure the model declares is fitted and scored by a Monte Carlo tree search, and the best one is applied. Shown only for models that declare structures. |
| **Sample…** | Samples the distribution of the free parameters ({doc}`parameter_sampling`). |
| **Settings…** | Settings of the optimiser and the sampler. |
| **Auto range** | Chooses the fit range from the data: from the rising edge to where the signal reaches the background. |
| **Change data…** | Attaches another dataset to this fit. |
| **Remove fit** | Closes the fit. |
| **Fit each dataset first** | Optimises every dataset of a group on its own before the global fit. Shown for a fit of several datasets. |
| **Search fit settings too** | **Search model** also tries optimiser settings and keeps the best. |
| **Dataset** | The member of a group that is shown. |
| **Result** | Which stored result is shown. |
| **First point**, **Last point** | The range of data points used for the score: from the index in **First point** up to, but without, the index in **Last point** ({doc}`model_scoring_range`). |
| **First column**, **Last column**, **First row**, **Last row** | For data on a grid (an image correlation, an MFD histogram): the rectangle of the grid that is fitted, counted from 0. The last column and the last row are included. |
