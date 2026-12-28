---
type: Manual Page
title: Equation parsing
description: Fit a decay with a formula you type yourself.
tags: [manual, tcspc, decay]
---

# Equation parsing

The model *Parse-Model* computes a decay from a formula you type. The names in the formula become the
parameters of the fit.

```{figure} figures/manual_equation_parsing.png
:width: 100%

**A parsed decay equation** (model *Parse-Model*) fitted to the IBH
sample decay. In the **Equation** box, **Model** picks one of the predefined
equations (here *2-Lifetimes*); they ship with ChiSurf in
`chisurf/core/models/tcspc/parse/tcspc_model.yaml`, each with its initial
values and a description, shown under the equation. **f(x)** holds the equation
in Python syntax, with `x` the time; it takes effect when you leave the field.
Every free name becomes a parameter in the **Equation parameters** table (here
`a1`, `tau1`, `a2`, `tau2`, fitted). The Convolution, Generic and Corrections
boxes work as for the lifetime models ({doc}`nuisances`).
```

1. Create a fit with *Parse-Model*.
2. Pick an equation under **Model**, or type your own in **f(x)**. `x` is the time in ns. Example:
   `a1*exp(-x/tau1) + a2*exp(-x/tau2)`.
3. In the *Convolution* section load the IRF. The equation is convolved with it for **one laser pulse** (**Excitation**
   *Single pulse*, the start value for this model). If the decay does not end before the next pulse, set *rep* to the
   repetition rate of the laser and choose *Periodic*. The convolution of a parsed equation cannot be switched off.
4. Set start values and press **Fit**.

IRF, background and corrections work as for the lifetime models ({doc}`nuisances`).
