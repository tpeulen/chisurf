---
type: Manual Page
title: Parameter optimization
description: Run a fit, judge it, and the settings of the optimiser.
tags: [manual, parameter, optimization]
---

# Parameter optimization

**Fit** in the **Analysis** dock varies the free parameters until the score is minimal, with the
Levenberg-Marquardt algorithm. Start from values that are roughly right: the algorithm finds the nearest
minimum, not necessarily the best one. Press **Fit** again until χ²ᵣ no longer changes.

```{figure} figures/manual_fit_before_after.png
:width: 100%

A lifetime fit of the IBH sample before (a) and after (b) **Fit**. The lifetime moves from its start value
to the optimum and gets an *Error*. The residuals lose their structure and χ²ᵣ drops to about 1.6.
```

For a group, **Fit each dataset first** optimises each member on its own before the global fit.

From the console:

```python
uid = api.list_fits()[0]["uid"]
api.run_fit(fit_uid=uid)                      # returns chi2_before and chi2_after
api.run_fit(fit_uid=uid, local_first=True)    # a group
```

## Settings

**Settings…** beside **Fit** opens the settings of the optimiser and the sampler. They are stored in the
`optimization` section of the {doc}`settings file </reference/settings>`:

```yaml
optimization:
  global_optimize_local_first: false
  leastsq:
    epsfcn: 1.0e-06
    factor: 100
    ftol: 1.49012e-08
    gtol: 0
    maxfev: 0
    xtol: 1.0e-10
```

Two values are chosen on purpose. `epsfcn` sets the step of the numerical derivative; with 0 the step
drowns in the rounding noise of a convolved decay and the lifetimes often do not move. `xtol` ends the fit
once the steps are smaller than this fraction of the parameters; a larger value stops global anisotropy
fits at their start values.
