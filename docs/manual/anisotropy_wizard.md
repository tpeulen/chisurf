---
type: Manual Page
title: Anisotropy Wizard
description: Set up a joint fit of the VV and VH decays in six steps - files, IRF background, corrections, lifetimes and rotations - with all shared parameters linked.
tags: [manual, anisotropy, wizard]
---

# Anisotropy Wizard

The wizard sets up the joint fit of the two polarised decays VV and VH: one fit per
polarisation and a global fit over both, with lifetimes, rotations and corrections linked.

Open it with **Tools → Wizards → Anisotropy Wizard**. The six steps are listed on the left and get a
check mark once complete. **Back** and **Next** walk them, **Guide** starts a tour, **Help** opens the
background. Theory: {ref}`concept-anisotropy`.

## Data

```{figure} figures/anisotropy_wizard_two_files.png
:width: 90%

Four two-column files, one per curve.
```

Give the instrument response (IRF) and the decay of both polarisations. Type the path, press
**Browse**, or drop the files on the window; "missing" turns to "found" once a file exists.

- **Two files per curve pair** (time and counts): leave *Two stacked VV/VH files* off and tick *First
  column is time (ns)*. The bin width then comes from the file.
- **One VV/VH file** (VV followed by VH, counts only; {ref}`the format <import-vv-vh>`): tick
  *Two stacked VV/VH files*. One IRF file and one data file are enough. Enter the *Bin width (ns)*.

```{figure} figures/anisotropy_wizard_stacked.png
:width: 90%

Stacked files: a recording of the source code (below `test/data/tcspc`; the installers do not contain
the test data), 2048 channels of 0.008 ns per polarisation.
```

*Use file header* or *Header rows* skips a header. *Repetition rate (MHz)* is the rate at which this dye
is excited, because the model folds the tail of the previous pulses into the period. With pulsed
interleaved excitation that is the rate of one colour: 20 MHz for two colours at 40 MHz in total.

## Normalize IRF

```{figure} figures/anisotropy_wizard_normalize_irf.png
:width: 90%

The green box marks the background region of the IRF; raw IRFs are faint, corrected ones solid.
```

**Load / reload data** reads the files. Drag the edges of the green box to a region without signal, or
type *Background from* and *Background to*. The mean of the region is subtracted from both IRFs, which
are then scaled to the same intensity. **Export corrected IRFs** writes them to a file.

## Corrections

```{figure} figures/anisotropy_wizard_corrections.png
:width: 90%

The Corrections step.
```

*g-factor* corrects the different sensitivity of the two channels, *l1* and *l2* the mixing of the
polarisations by an objective of high aperture. Enter your calibrated values; they are kept for the next
session. Do not accept the numbers shown at the first start unchecked, they belong to another
instrument. On a set-up of low aperture *l1* = *l2* = 0. {doc}`anisotropy_g_factor` shows how to measure all three.

## Components

```{figure} figures/anisotropy_wizard_components.png
:width: 90%

The lifetime spectrum and the rotation spectrum, shared by the VV and the VH fit.
```

Type an amplitude and a lifetime or a correlation time below the table and press **Add component**.
Double-click a cell to edit it; **Remove selected** (or Delete) drops a row. **Save spectra** and **Load
spectra** keep both tables in a `.spk.json` file.

The amplitudes of the lifetimes are normalised to 1. The amplitudes of the rotations add up to the
fundamental anisotropy $r_0$, at most 0.4 and about 0.38 for most dyes.

## Finish

**Create fits** adds three fits to the main window: *Lifetime - Anisotropy VV*, *Lifetime - Anisotropy
VH* and *Global anisotropy*, which holds the two and minimises them together.
The button is greyed until the data are loaded (step *Normalize IRF*) and both spectra are
defined; its tooltip says so.

```{figure} figures/anisotropy_fit_windows.png
:width: 100%

The three fit windows after **Tile Windows** (*Main* tab), before fitting.
```

Then:

1. Fit VV alone (**Fit** in the **Analysis** dock). This finds the shift between IRF and decay and the
   background.
2. Make *Global anisotropy* the current window and press **Fit**.
3. Judge the residuals of both polarisations. Structure at the start of the decay points to a missing
   lifetime or to scatter; add it in both fits and link it.

In each polarised fit the *Anisotropy* section holds the polarisation of the data (VM, VV or VH), $r_0$,
*g*, *l1*, *l2* and the rotations. All other parameters are those of a
{doc}`lifetime fit <fluorescence_lifetime>`.
