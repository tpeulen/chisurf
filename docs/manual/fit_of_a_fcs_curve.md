---
type: Manual Page
title: Fit of the green-excitation FCS curve
description: Load three autocorrelation curves of a free green dye, fit them with a 3D Gaussian diffusion model with one bunching term, link the shared parameters and set up a global fit.
tags: [manual, fitting, fcs, diffusion, global-analysis]
---

# Fit of the green-excitation FCS curve

```{seealso}
Theory — the correlation function, diffusion models and derived quantities:
{ref}`concept-fcs-correlation`. A shorter task-focused version:
{doc}`/guides/09_diffusion_fcs`.

```

Start ChiSurf. The first start can take a few seconds while the analysis
plugins are discovered.

The window has two halves. Left, the docks: **Read data** (experiment and file
type, **Add data…**), **Datasets**, **Analysis** and **Plot settings**; below,
the **Log** and the Python **Console**. Right, the working area: every analysis opens
in its own fit window.

```{image} figures/fcs_main_window.png
:align: center
```

In **Read data**, set **Experiment** to **FCS** and **File type** to the format of
your correlation files -- here **Seidel Kristine** (`.cor`). Load the files with
**Add data…** (also **File → Add data…**, Ctrl+N), or drop them on the window. The pictures
in this chapter use three repeated measurements of free Alexa 488
(`A488_ACF_1.cor` … `A488_ACF_3.cor`: the detector-1 autocorrelation of the three
Zeiss Confocor3 A488 measurements in `test/data/fcs/confocor3` of the source code).
A curve correlated from your own photon file with the **FCS** tool
({doc}`/guides/75_fcs_toolbox`) is in **Datasets** already.

```{image} figures/fcs_datasets_added.png
:align: center
```

The curves are listed in the **Datasets** dock. Select a curve, choose
**Parse-Model** under **Model** and press **Add fit**; repeat for each curve:

```{image} figures/fcs_add_analysis.png
:align: center
```

One fit window opens per curve, as a tab of the working area:

```{image} figures/fcs_fit_windows.png
:align: center
```

Windows opened as tabs lie behind each other; a click on a window's tab brings it
to the front (**Tab Windows** in the *Main* tab of the ribbon gathers them as
tabs again):

```{image} figures/fcs_fit_windows_tabbed.png
:align: center
```

Or tile them (**Tile Windows**) to see the curves side by side; the **Analysis**
dock follows the current window (here curve 1, on the left):

```{image} figures/fcs_fit_windows_tiled.png
:align: center
```

Make the first window current; the **Analysis** dock follows it. Under
**Equation**, choose the formula **3D Gauss, 1 bunching** in **Model**; the
equation, its rendered form and a description appear beneath:

```{image} figures/fcs_model_3d_gauss_bunching.png
:align: center
```

The model has six parameters: the number of molecules in the focus (`N`), the
diffusion time (`td`), the shape factor of the detection volume (`s`, the ratio
of axial to lateral waist), the offset (`b`), and the amplitude and relaxation
time of the bunching term (`ba`, `bt`). They are listed under **Equation
parameters**, each with a **Fixed** box, optional bounds (**Lo**, **Hi**,
**Bounds**) and, after a fit, its **Error**.

Note: ChiSurf comes with a catalogue of predefined equations; you can modify them
or add your own models (see {doc}`/reference/user_models`).

```{image} figures/fcs_model_parameters.png
:align: center
```

Press **Fit** (section **Fit** of the dock):

```{image} figures/fcs_first_fit.png
:align: center
```

Fitted over the whole curve, the bunching term takes an amplitude of 0.97 at
74 ns and `N` drops to 0.16: it is fitting the first point (0.2 µs), which
carries the detector's afterpulsing, not the photophysics of the dye. A result
like this -- a relaxation time at the first lag point, an amplitude near 1 -- is
a sign that the fit range is wrong, not the model.

The table also gives an **Error** for each parameter, from the curvature of χ²
around the solution. It is **NOT** a reliable **uncertainty** of the fit result,
but it gives a first hint whether the uncertainty is rather large or small. What
it does and does not say -- and what to do instead -- is
{ref}`concept-parameter-uncertainty`. Under the result the dock adds a line for
correlation curves: neighbouring points vary together, so the error bars are too
small unless the curve was merged from at least five pieces
({ref}`concept-fcs-parameter-errors`).

For a more reliable estimate, ChiSurf can (i) scan the χ² surface (the
**Parameter scan** tab) or (ii) sample the posterior with **Sample…**, which also shows the
mutual dependencies between the parameters. That uncertainty analysis is beyond
the scope of this calibration and is shown in {doc}`/guides/39_parameter_uncertainty`.

Here, we take advantage of multiple measurements of the same sample and take these
as additional restraints.

First set the fit range: start at the second point (**First point** 1) to leave out
the afterpulsing, and end at ~100 ms (**Last point**), where the curve has reached its
baseline and only noise follows. Type the indices in the **Fit** section, or drag
the edges of the shaded range in the plot:

```{image} figures/fcs_fit_range.png
:align: center
```

To fit the diffusion time reliably, the curve must reach its baseline (0 or 1,
depending on the correlation algorithm) inside the fit range.

Press **Fit** again and observe the changes:

```{image} figures/fcs_second_fit.png
:align: center
```

Now `N` = 4.84, `td` = 25.4 µs, `s` = 7.56, and a bunching term of 22 % at
0.86 µs -- triplet blinking of the dye. The shape factor is above
what a well-aligned confocal setup gives (about 3 to 7); on a single short
measurement it is poorly determined by the long-lag tail.

Now let's add the other measurements into the play and see whether a joint fit
stabilises this value.

Go to the other fit windows, choose **3D Gauss, 1 bunching**, set the same fit
range and fit them as done for the first curve:

```{image} figures/fcs_all_fitted.png
:align: center
```

Fitted alone, the second curve gives `s` = 5.98 with a bunching time of 2.7 µs and the
third `s` = 6.50 with 1.3 µs -- one measurement does not pin the volume and the
bunching term down.

Next, we link the fits together so that shared parameters are minimised jointly.
Decide on one "parent" curve to which all others point -- here curve 1 -- and
make a "child" curve current.

**Right-click a parameter row** in **Equation parameters**: the menu offers
**🔗 Link *name* to**, listing every fit of the session; open a fit and pick
the parameter to link to (**Unlink** drops a link again):

```{image} figures/fcs_link_menu.png
:align: center
```

For our joint fit, link (i) the diffusion time `td`, (ii) the shape factor `s`
and (iii) the bunching time `bt` of curves 2 and 3 to curve 1. Linked
parameters are shown in blue, with the value of the parameter they follow.

A child now computes with curve 1's `td`, `s` and `bt` but still with the `N`
and `ba` it found alone. Press **Fit** once in each child: only its own `N` and
`ba` (and the offset `b`) are free, and the curve fits with the shared values.
Curve 3 after that fit:

```{image} figures/fcs_linked_parameters.png
:align: center
```

Then set up a global fit: in the **Datasets** dock select **Global Dataset**,
choose **Global fit** under **Model** and press **Add fit**:

```{image} figures/fcs_add_global_fit.png
:align: center
```

The global fit opens as a fit window of its own. In its **Analysis** dock, pick
each curve's fit in **Add** and press **Add**, so that **Local fits** lists the
three curves (**Remove** and **Clear** take them out again; there is no need
to keep the global fit out of its own list). Press **Fit**: all curves are now
fitted jointly, with the linked `td`, `s` and `bt` shared and `N` and `ba` free
per curve. Read the joint values on the global fit's **Info** tab: each curve's
parameters under its number (`1:N`, `2:N`, ...), the linked ones with the
parameter they follow (→`td`). Here the joint fit gives `td` = 25.3 µs,
`s` = 6.86 and `bt` = 1.2 µs, with `N` = 5.1 to 5.3 and `ba` = 15 to 18 % per
curve, at a global χ²ᵣ of 0.84 (0.59, 0.91 and 1.01 for the three curves):

```{image} figures/fcs_global_fit.png
:align: center
```

If you fit many and / or complicated models, a fit can take a while; a progress
dialog shows how far it is.

Finally, save the fits with **File → Save Current Fit…** (Ctrl+Alt+S) or **Save All Fits…** (section *Fits*):

```{image} figures/fcs_file_menu.png
:align: center
```

Save the results of all measurements. The next step uses $t_D$, $s$ and $N$ for the detection volume and
the concentration: {doc}`fcs_calibration`.
