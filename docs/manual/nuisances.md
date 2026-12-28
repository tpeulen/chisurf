---
type: Manual Page
title: Nuisances
description: The instrument part of a decay model - convolution with the IRF, background, pile-up and channel non-linearity.
tags: [manual, nuisances]
---

# Nuisances

These sections of a decay model describe the instrument, not the sample.

## Convolution

A measured decay is broadened by the instrument response function (IRF). ChiSurf convolves the model with
the IRF before it compares it with the data.

```{figure} figures/manual_convolution.png
:width: 100%

**The Convolution box** of a lifetime fit (Analysis dock), here with the
measured prompt of the IBH sample loaded as IRF. **IRF**: the measured
instrument response (**Choose…** takes one of the datasets, **✕** unloads it; without one a synthetic
IRF is computed), with its full width at half maximum (**FWHM**, ns) beside it.
**Excitation**: *Periodic* (the tail of earlier laser pulses is
included; the default), *Single pulse* and *Full* (one laser pulse). **Convolve** switches the
convolution on or off. A {doc}`parsed equation <equation_parsing>` starts with *Single pulse*; it, the acceptor-density model and the MaxEnt models
are always convolved and have no **Convolve**. The MaxEnt models have no **Excitation** either: they take the laser as a pulse train. The table holds the convolution parameters, each with
*Fixed*, the bounds *Lo*/*Hi* and *Bounds*, and the fitted *Error*: *n₀* the
scale of the model (photons per nanosecond at time zero; *n₀* times the mean lifetime ⟨τ⟩ₓ is the number of fluorescence photons), *dt* the bin width, *rep* the
repetition rate (MHz) for periodic convolution, *stop* the end of the
convolution, *IRF_start*/*IRF_stop* the part of the IRF used, *lb* the IRF
background, *ts* the IRF time shift, and *IRF_w*, *IRF_k*, *IRF_pos* the width,
skewness and position of the synthetic IRF.
```

Load the IRF first. Normally only the time shift *ts* is fitted; fix it again once it is found. Set *rep* to
the repetition rate and use *Periodic* when the decay does not end before the next pulse. Without a measured IRF
fit the width and skewness of the synthetic one, but expect less precise short lifetimes.

## Background

```{figure} figures/manual_generic.png
:width: 100%

**The Generic box: background.** **Background**: a measured background
pattern (**Choose…** takes one of the datasets, **✕** unloads it). *sc* the scatter pre-factor (the
IRF added as scattered light), *bg* a constant background offset, *tBg* and
*tMeas* the acquisition times of the background and of the measurement, and
*#Ph_B*, *#Ph_F* the numbers of background and fluorescence photons they give.
```

The background has three parts: (1) scattered light, added to the model
with the shape of the instrument response, (2) a constant offset for dark counts, and
(3) a measured background pattern. The acquisition times of the background file and of
the experiment scale the pattern to the experiment. The acquisition time of the
experiment also enters the pile-up correction, together with the dead time.

## Pile-up and non-linearity

Two artefacts of the electronics distort a decay. **Pile-up**:
 more than one photon arrives in one excitation cycle, but only the first is registered.
 Early photons are over-represented and the decay looks too fast {cite}`coates1968`.
 **Differential non-linearity** (DNL): the time channels are not equally wide, so that
 constant light, which should give a flat micro-time histogram, gives a structured one.

```{figure} figures/manual_corrections.png
:width: 100%

**The Corrections box: pile-up and differential non-linearity.**
**Lin. table**: the linearisation (white-light) table for the DNL correction
(**Choose…** takes one of the datasets, **✕** unloads it). **Smoothing**: the window function used to
smooth the table, over *win-size* channels. **Pile-up**, **DNL** and
**Reverse** switch the pile-up correction, the DNL correction and reversing the
table. *tDead* is the instrument dead time (ns) used by the pile-up correction.
```

ChiSurf applies both to the model, not to the data. The data keep their counting
statistics and the error estimates stay valid.

The pile-up correction needs the measurement time *tMeas* (box **Generic**), the
repetition rate *rep* (box **Convolution**) and *tDead*. Photon files, Becker &
Hickl `.sdt` files and TimeHarp `.thd` files record the measurement time and the
laser period; the fit takes both from the file. A text file records neither. For
such a decay type *tMeas*, otherwise the correction is computed for 1 s. A note
under the fit result in the **Analysis** dock says when the measurement time is
missing, and when it allows fewer pulses than the decay has photons; in the
second case the decay is not corrected ({ref}`concept-tcspc-lifetime-summary`).
