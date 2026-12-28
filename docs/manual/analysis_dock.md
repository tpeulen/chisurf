---
type: Manual Page
title: Analysis dock
description: The controls and parameters of the current fit, and the special sections some models add.
tags: [manual, fitting, analysis, dock]
---

# Analysis dock

The **Analysis** dock holds the controls and parameters of the current fit window. Click another fit
window and the dock follows.

```{figure} figures/main_analysis_dock.png
:width: 60%

The dock for the FRET decay of the IBH sample.
```

At the top is the **Fit** section with the buttons to fit and to sample and with the fit range
({doc}`fit_interface`). Below are the sections of the model, such as *Convolution* and *Generic*
({doc}`nuisances`). Each parameter is a row with its value, *Fixed*, bounds and error
({doc}`parameters`).

A dataset dragged from the **Datasets** list onto a fit window is attached to that fit.

## Special sections

Depending on the model there are also:

- **Curve pickers** (IRF, Background, Lin. table, a described model's measurements): **Choose…** lists the session's datasets and the pick is copied into the model; **✕** unloads it. The IRF shows its FWHM.
- **Component tables** pair a component's parameters on one row (`x_L | τ_L`).
- **Right-click** a parameter (or a rate cell) for the link menu: *Link … to* → a fit → its parameter, and *Unlink*. A rate cell's menu also toggles *Fixed*.
- **κ² controls**: *dynamic κ²* / *static κ²*, *show κ²* (the κ² and R_app/R_DA distributions; *Fast* picks the loop-based convolution there), *compute κ²* (the κ² distribution calculator; *OK* uses its mean and distribution) and *calc R0* (the Förster radius calculator; *Apply* writes R₀).
- **Anisotropy**: *VV/VH diag* and *show r(t)* (data and model r(t), uncorrected and corrected, with g, l1, l2, the backgrounds and the VH–VV shift as live fields, *Reset* and *Save CSV*).
- **L-curve**: the sweep window (*min*, *max*, *N*), *⟳ sweep*, *⌾ corner*, and a click on the curve picks that weight.
- **Rate matrices**, **scalar tables**, a structure fit's **PDB ensemble** list, a mixture's **fits** (add, remove, fractions), a sampler's **start / stop** with its progress, and the global fit's **parameter table** (filter, column picker, *Link row*, export to CSV).
