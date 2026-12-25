---
type: Guide
title: IRF estimation
description: The one IRF extraction tool -- from a fluorescence decay (blind), a reference dye, a scatter or the photons outside the bursts; Burst MLE and Burst IRF & Background take their IRF from it.
tags: [guides, tcspc, decay, bursts, corrections]
---

# IRF estimation

:::{admonition} Theory
:class: seealso
See {ref}`concept-tcspc-lifetime` for the IRF and the reconvolution model it feeds.
:::

## Overview

IRF estimation infers the instrument response function (IRF) blindly from a
measured fluorescence decay, without a separate IRF measurement: a truncated
exponential is fitted to the decay tail, and the IRF is recovered from the decay
by Richardson–Lucy deconvolution with that exponential. This works for a sample with
**one lifetime**. Any faster component ends up in the recovered IRF.

Two entry points:

- the **IRF Estimation** tool (**Spectroscopy → Decay → IRF Estimation**,
  `chisurf/plugins/fluorescence_decay/irf_estimator/`);
- the function `blind_irf` (`chisurf.core.fluorescence.tcspc.blind_irf`) for scripts.

## Sources: one extraction for every tool

The tool extracts an IRF from what it is given. **Source** in the parameters
says what the loaded data is; the extraction is the module
`chisurf/plugins/fluorescence_decay/irf_estimator/core/extraction.py`, which
Burst MLE, Burst IRF & Background and the MFD burst fit call too -- no tool
extracts an IRF of its own ([theory](../concepts/irf_extraction.md)):

| Source | What the data is | How the IRF is taken |
|---|---|---|
| Blind | a fluorescence decay | truncated exponential + Richardson–Lucy (below) |
| Reference dye | a dye of one known lifetime (Rh110, Alexa647) | its polarised exponential deconvolved (Richardson–Lucy); τ from the tail of VV + 2VH, ρ from VV and VH |
| Scatter | water, Ludox | the prompt above the floor (and a buffer) |
| Non-burst | the photons outside the bursts | a (skewed) Gaussian fitted to the prompt's rising edge |

The window opens **Simple**: the source, **Estimate IRF**, the plot and the
results are all a typical run needs. **Advanced** (top right of the
parameters) shows every setting of the extraction. When Burst MLE opened the
window (**IRF tool**), every estimate you make here goes back to it for that
detector and is fitted there ("IRF tool (tuned)"); the estimate made on
opening is the one Burst MLE already has and is not sent back. An automatic
choice takes a reference dye first, then a scatter (`AUTO_ORDER`).

Burst MLE also calibrates the IRF's time shift against the reference dye
(`calibrate_shifts`, the dye's lifetime fixed to the dye database's); opened
from Burst MLE, **Advanced** shows **Shift VV / VH** and a value you change there
goes back with the IRF and replaces the calibrated one.

```{figure} figures/irf_estimation_advanced_from_mle.png
:name: fig-irf-estimation-advanced-from-mle
:width: 100%

**Advanced**, opened from Burst MLE: the dye's lifetime and rotation (0: from
the data) and the time shifts Burst MLE calibrated against the dye.
```

**VV | VH halves** says the data holds two polarisations one after the other
(the rotation of a reference dye is read from them). For a reference dye,
**Lifetime** 0 fits τ to the tail (the **Listed** one when that fails), **ρ** 0
reads the rotation from the data. Burst MLE's **IRF tool** button opens this
window with what its current detector's IRF was extracted from, and the
estimate starts at once: the IRF it shows is the one Burst MLE fits with.

```{figure} figures/irf_estimation_reference_from_mle.png
:name: fig-irf-estimation-reference-from-mle
:width: 100%

Opened from Burst MLE (DNA13bp_3, G|G): the Rh110_thick_1.ptu reference, VV
then VH, and the IRF extracted from each (green, scaled to its half's peak):
τ 4.02 ns from the tail, ρ 0.17 ns from the data -- the IRF Burst MLE fits with.
```

Script use (the arrays are counts on the same bins):

```python
from chisurf.plugins.fluorescence_decay.irf_estimator.core.extraction import (
    best_irf, irf_from_reference, irf_from_scatter,
)

dye = irf_from_reference(vv, vh, dt_ns=0.08, listed_tau_ns=4.0, name="Rh110.ptu", dye="Rh110")
water = irf_from_scatter([vv_h2o, vh_h2o], buffer=[vv_buf, vh_buf])
irf = best_irf([dye, water], min_counts=500)   # the reference dye first (AUTO_ORDER)
print(irf.text, irf.info)                      # irf.irf: VV | VH, each summing to one
```

**Measured** against a known IRF (simulated Rh110, 80 ps bins): the exact
difference IRF[i] = D[i] − exp(−Δt/τ)·D[i−1] used before was 0.16 (TV) off the
IRF and moved a 2.5 ns sample to 2.63 ns; the deconvolution is 0.03 off and
gives 2.50 ns. Details in the [concept](../concepts/irf_extraction.md).

## Algorithm Pipeline

1. **Decay Boundary Detection**: Uses Savitzky-Golay filtering to identify decay start (t0) and end (t1)
2. **Exponential Fitting**: Fits truncated exponential model to decay region
3. **Kernel Generation**: Creates normalized deconvolution kernel from fitted parameters
4. **Richardson-Lucy Deconvolution**: Iteratively deconvolves IRF from measured data
5. **Regularization**: Applies median filtering for noise reduction

```{figure} figures/irf_estimator.png
:name: fig-irf-estimator
:width: 100%

The **IRF Estimator** plugin on a simulated decay whose answer is known — a
single exponential at $\tau = 4.0$ ns reconvolved with a Gaussian instrument
response of 1.18 ns FWHM centred at 5.0 ns. The recovered IRF (**green**) peaks
at 5 ns with about the right width; the ragged tail beyond it is
Richardson-Lucy ringing at the one-count level, not instrument response. The
orange **forward model** is the check that matters: it is the estimated IRF
reconvolved with the fitted exponential, so where it lies on the measured decay
(**blue**) the estimate reproduces the data — across the whole 50 ns here. The
fitted offset comes back at 10 counts against a true 8.
```

### In the window

```{figure} figures/irf_estimator_native_window.png
:name: fig-irf-estimator-native-window
:width: 100%

The native estimator at its declared first-use size on the independent
Gaussian/exponential reference. Peak recovery does not imply an unbiased
lifetime: the displayed estimate is about 3.62 ns for a 4 ns input.
```

The standalone native estimator declares **1100 × 720** pixels on first use.
Its parameter, plot and result docks remain available after resizing; scroll the
parameters when the host is smaller than the declaration. Saved native
preferences retain geometry and docks, while a reopened analysis starts empty:
load the decay and estimate again. Check **Time/Channel (ns)** when the input has
no time metadata; the fallback is 1 ns per channel, not a measured calibration.

The estimated IRF peak and the fitted lifetime are distinct checks. In the
known 4 ns exponential/Gaussian reference, the peak is near 5.11 ns but the blind
fit returns about 3.62 ns. Inspect the reconvolved forward curve and residual
agreement as well as the recovered peak; an estimated IRF alone does not prove
that a measured decay fits the assumed exponential model.

1. Pick the decay in the **Input** section, which lists the decays of the Datasets workspace. Drop a
   file on the ChiSurf window to add one. **Load example** loads a simulated decay with a known IRF.
2. Check **Time/Channel (ns)**. It comes from the file; a file without a time
   axis gives 1 ns per channel. The native window lets you correct it, which
   rescales the lifetime and rate without re-estimating.
3. **🔮 Estimate IRF** runs the tail fit and the Richardson–Lucy deconvolution
   in the background. **📍 Use Range Selection** limits the estimate to the
   green region (drag it in the plot, or type the first and last channel).
   **🔄 Auto-Update IRF** re-estimates with 50 iterations after a change, once
   an IRF exists.
4. **💾 Save IRF** writes identical VV and VH channels. **🚀 Transfer to
   ChiSurf** registers the IRF as a TCSPC VV/VH dataset (g = 1, 10 MHz).

The scaled IRF is drawn only where it is at least one count, so the log axis
stays on the data. **Guide** walks through the same steps.

**Weighted residuals sit above the decay**, on its time axis — zooming or
panning one moves the other — in a strip whose range is always symmetric about a
thick zero line, so a deviation reads straight down onto the part of the decay
that causes it. They are taken against the model the plot shows: with a
**Reference dye** the reference fit (its model is drawn as *Reference fit*, both
VV and VH, $(d - F)/\sqrt{F}$, $\chi^2_r$ in the title); otherwise the blind
estimate's forward model, or the scaled IRF itself for a scatter or non-burst
IRF. The **Reference fit** tab shows the same fit with its data points.

```{figure} figures/irf_estimator_wres.png
:name: fig-irf-estimator-wres
:width: 90%

Rh110 handed over from Burst MLE (G|G, VV then VH on one time axis): the
measured decay, the reference fit and the extracted IRF, under the reference
fit's weighted residuals ($\chi^2_r = 1.398$). The strip is symmetric about
its thick zero line; each half's residuals sit above their own decay.
```

## In a script

```python
import numpy as np
from chisurf.core.fluorescence.tcspc.blind_irf import blind_irf

counts = np.loadtxt("decay.txt")       # counts per channel, as measured
dt = 0.0141                            # ns per channel
found = blind_irf(counts)

print(found.lifetimes * dt)            # ns, ascending
print(found.fractions)                 # their shares of the amplitude at the pulse
print(found.background, found.chi2r)   # counts per channel, reduced chi-square
irf = found.irf / found.irf.sum()      # on the channels of the decay
```

Do not subtract a background or normalise the counts first: the fit weights them by their
counting noise, and the background is part of its model.

| Argument | Meaning |
|---|---|
| `max_lifetimes` | the most lifetimes tried, 1 to 3 (default 3) |
| `background` | counts per channel when known; fitted otherwise |
| `iterations` | the most Richardson–Lucy steps (default 500) |
| `smooth` | channels of a running median over the finished IRF (default 1: none) |

`found.model` is the IRF convolved with the decay plus the background, in counts (NaN where no data
were used), and `found.tail` the fit of the tail with the channels it used. A decay without a
usable tail (fewer than ten channels, or one that does not fall) raises `ValueError`.
`fit_tail(counts)` returns the tail's lifetimes alone, without any deconvolution.

Two polarisations are estimated one after the other; each has its own response.

From the command line:

```bash
csc irf-estimator --file decay_vvvh.dat --dt 0.0141 --output irf_vvvh.dat
```

{src}`test/tcspc/test_blind_irf.py` holds the decays of known answer behind the table above.
