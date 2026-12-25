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
| **MCTS** | Searches the model structures the model declares, for example the number of lifetimes, and keeps the best one. |
| **Sample** | Samples the distribution of the free parameters ({doc}`parameter_sampling`). |
| **⚙** | Settings of the optimiser and the sampler. |
| **auto** | Chooses the fit range from the data: from the rising edge to where the signal reaches the background. |
| **…** | Attaches another dataset to this fit. |
| **Remove fit** | Closes the fit. |
| **Local first** | Optimises every dataset of a group on its own before the global fit. |
| **Search fit settings** | MCTS also tries optimiser settings and keeps the best. |
| **Dataset** | The member of a group that is shown. |
| **Result** | Which stored result is shown. |
| **First**, **Last** | The first and last channel used for the score ({doc}`model_scoring_range`). |
