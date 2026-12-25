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

The tool takes the instrument response function (IRF) from what was measured: a reference dye, a
scatter, the photons outside the bursts, or, when there is nothing else, from the fluorescence decay
itself (**blind**). For a blind estimate one to three lifetimes are fitted to the decay's tail, and
its prompt is deconvolved with them (Richardson–Lucy). The idea, that the tail fixes the
exponential and the rest of the decay then gives the IRF, is that of the blind IRF identification of
{cite}`gomezsanchez2024`, who show it for one lifetime.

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
| Blind | a fluorescence decay | the lifetimes of its tail, then Richardson–Lucy (below) |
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

## How the blind estimate works

1. **The tail.** It starts where the response is over. It ends with the data, at the next pulse's
   rise, or where the counts climb towards the edge of the time window. A rise counts only when it
   is larger than the counting noise.
2. **Its lifetimes.** A sum of exponentials on a constant background is fitted, each channel weighted
   by its Poisson noise. It begins with one lifetime; a second and a third are taken only when the
   fit improves by more than two further parameters cost (BIC). Channels before the rise belong to
   the fit: they hold the background and, when the window is as long as the pulse period, the end of
   the previous decay.
3. **The IRF.** The same exponentials, started at the pulse, are what the IRF was smeared with.
   Richardson–Lucy deconvolution takes them out of the prompt. The IRF is zero where the tail has
   begun, and the iteration stops when the prompt is described at its counting noise.

```{figure} figures/irf_estimator.png
:name: fig-irf-estimator
:width: 100%

The **IRF Estimator** plugin on a simulated decay whose answer is known: $\tau = 4.0$ ns behind a
Gaussian instrument response of 1.18 ns FWHM centred at 5.0 ns, 8 counts of background. The
recovered IRF (**green**) sits at 5 ns with the right width. The orange **forward model** is the IRF
convolved with the fitted decay plus the background; it lies on the measured decay (**blue**), and
the residuals above show no structure.
```

### How far to trust it

Simulated decays of known answer, Gaussian IRF, eight sets of photons each. The mismatch is half the
summed difference of the two normalised IRFs (0: the same, 1: nothing in common).

| Decay | Peak counts | Lifetimes found | IRF mismatch |
|---|---|---|---|
| 1.1 ns (70 %) + 3.9 ns (30 %), 10 ns window (**Load example**) | 10 000 | 1.07–1.13 and 3.81–3.97 ns | 0.03 |
| 2.5 ns or 3.9 ns, 10 ns window | 10 000 | within 0.02 ns | 0.03 |
| 0.3, 1.5 and 4.0 ns | 200 000 | 0.24–0.31, 1.46–1.52, 3.99–4.01 ns | below 0.05 |
| a decay of a burst selection | 300 | within 12 % | 0.16, centre within 40 ps |

Against measured IRFs of the same instrument the mismatch is 0.03 for a bright decay with one main
lifetime (4.06 ns; a fit with the measured IRF gives 4.20 ns) and 0.09 to 0.4 for quenched samples
and broad IRFs.

What it cannot do:

- **A component as short as the IRF** cannot be told from it. It ends up in the IRF, or the IRF in it.
- **An IRF with a slow part** (the diffusion tail of an avalanche diode) is read as a decay component
  for the same reason. Only a measured IRF shows it.
- **An IRF estimated from a decay is no check of a fit to that decay.** It has taken up whatever the
  model lacks. Use it on another measurement.

### In the window

```{figure} figures/irf_estimator_native_window.png
:name: fig-irf-estimator-native-window
:width: 100%

**Load example**: a decay of 1.1 ns (70 %) and 3.9 ns (30 %) behind an IRF of 0.18 ns FWHM at
0.4 ns. **Est Results** lists both lifetimes with their shares and the background.
```

The standalone native estimator declares **1100 × 720** pixels on first use.
Its parameter, plot and result docks remain available after resizing; scroll the
parameters when the host is smaller than the declaration. Saved native
preferences retain geometry and docks, while a reopened analysis starts empty:
load the decay and estimate again. Check **Time/Channel (ns)** when the input has
no time metadata; the fallback is 1 ns per channel, not a measured calibration.

**Manual Background** 0 leaves the background to the fit. Type a value only when you measured it.
The last channels of a short window do not tell it, they still hold fluorescence.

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
