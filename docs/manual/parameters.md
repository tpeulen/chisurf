---
type: Manual Page
title: Parameters
description: Free, fixed, bounded and linked parameters, and the table that edits them.
tags: [manual, parameters]
---

# Parameters

A model has parameters. A **free** parameter is varied by fitting and sampling, a **fixed** one is not, and a
**linked** one takes the value of another parameter ({doc}`linking_parameters`).

```{figure} figures/manual_parameter_table.png
:width: 100%

(a) The parameters of a lifetime fit's *Convolution* section. Fixed ones are grey. (b) The right-click menu
of a row, with the links.
```

| Column | Meaning |
| --- | --- |
| *Value* | Double-click to type a new value. |
| *Fixed* | Click to toggle. A fixed parameter keeps its value during fitting and sampling. |
| *Lo*, *Hi*, *Bounds* | The allowed range; it applies while *Bounds* is ticked. Double-click a bound to type it. |
| *Error* | One standard deviation, from the curvature of χ² at the optimum of the last fit. After a **Smart scan** of the parameter: half the width of its 68 % interval ({doc}`parameter_scan`). *N/A* before the first fit and for a parameter that sits on a bound. |
| *Prior* | What is known about the parameter besides its bounds. |

The last column, *Prior*, says what the fit believes about the parameter besides
its bounds. **Box** (the default) is the plain *Lo*/*Hi* range; a family
(**Gaussian**, **Truncated Gaussian**, **Log-normal**, **Half-normal**,
**Exponential**, **Gamma**, **Beta**) attaches a smooth prior that pulls the fit
toward a value. Pick the family from the **Prior** entry of the row's right-click
menu (its location parameters start at the parameter's current value, its width at
a tenth of it), or type it into the cell with its shape parameters in the order
the family lists them, e.g. `Gaussian(4, 0.4)` (mean 4, standard deviation 0.4); `Box`
clears it. A linked parameter follows its master: its row is drawn in blue, its
tooltip says *linked to* the master's name, and its cells are read only until
**Unlink**.

Outside the model editor a parameter appears under a short name, for instance in the *Parameter scan*
list and in **Global View**. For the `Lifetime` model: `t0` and `a0` are the first lifetime `τ_L,1` and its
amplitude `x_L,1`, `timeshift` is `ts`, `background` is `bg`, `scatter` is `sc`.

## From the console

```python
uid = api.list_fits()[0]["uid"]
api.get_parameter("N", fit_uid=uid)                       # value, fixed, bounds, error_estimate, linked_to
api.set_parameter_value("N", 2.0, fit_uid=uid)
api.set_parameter_fixed("N", True, fit_uid=uid)
api.set_parameter_bounds("N", (0.0, 10.0), fit_uid=uid)
api.set_parameter_bounds_on("N", True, fit_uid=uid)
```

Links are made between the unique identifiers of two parameters:

```python
def parameter_uid(fit_index, name):
    member = api.get_fit_info(fit_index=fit_index)["members"][0]
    return next(p["uid"] for p in member["parameters_all"] if p["name"] == name)

api.link_parameter(parameter_uid(1, "N"), parameter_uid(0, "N"))   # fit 1 follows fit 0
api.unlink_parameter(parameter_uid(1, "N"))
```
