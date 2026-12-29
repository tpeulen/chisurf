---
type: Manual Page
title: Parameter scan
description: Vary one parameter, refit the others, and read its uncertainty from the curve.
tags: [manual, parameter, scan]
---

# Parameter scan

A scan shows how well the data determine one parameter. The parameter is held at a series of values, all
others are fitted again at each of them, and χ²ᵣ is plotted against the value.

```{figure} figures/fit_window_parameter_scan.png
:width: 100%

The scan of the lifetime `t0` of the IBH sample.
```

1. Fit first. The scan starts from the optimum.
2. Choose the *Parameter scan* tab of the fit window.
3. In the **Plot settings** dock pick the *Parameter* and the *Scan range*, given as fractions below and
   above the fitted value, and the number of steps.
4. Press **scan**.

**Smart scan** needs no range. It walks away from the optimum until the highest *p value* is crossed
(0.68, 0.95 and 0.99 unless you type others) and marks where the curve crosses each of them: the
confidence intervals. The number of steps is the most points it places on each side. With *Bound range* ticked it stays
inside the *Scan range*. Half the width of the 68 % interval becomes the *Error* of the parameter.

A narrow parabola means a well determined parameter, a flat curve means the data do not determine it. The
error at a chosen confidence level is where the curve crosses the χ²ᵣ limit of the
{doc}`F-test calculator <fcalculator>`. When parameters are correlated, {doc}`sampling <parameter_sampling>`
says more.
