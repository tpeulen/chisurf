---
type: Guide
title: Fitting an MFD burst histogram
description: A burst-analysis folder loaded as a fittable dataset, and a kinetic model fitted to its FRET-efficiency-against-lifetime histogram — instead of a static line drawn on top and eyeballed.
tags: [guides, fitting, bursts, fret, tcspc, lifetime]
---

# Fitting an MFD burst histogram

A burst-analysis folder is loaded as a dataset, and a kinetic model is fitted
to its histogram of FRET efficiency against lifetime, in place of a static
line that is drawn on top and judged by eye. The theory is in
[Fitting the 2D MFD histogram](../concepts/mfd_fitting.md); this page is the
workflow.

:::{admonition} At a glance
:class: tip
**Aim.** Fit the exchange rate between two FRET states to the MFD histogram
of a burst measurement.

**Data.** A burst-analysis folder (a `bi4_bur` directory of `.bur` tables) and
the photon files it points to. No IRF file and no separately measured
correction factors are needed: the instrument response and the background
rate are taken from the photons outside the bursts. Without data of your own:
the simulator of [section 6](#6-try-it-on-data-whose-answer-you-know) writes
such a folder.

**Time.** About 15 minutes with a folder at hand. The example script takes
about 6 minutes.

**Result.** The exchange rate and the share of bursts between the two states;
what the simulated folders give is in
[Check your result](#check-your-result).
:::

## 1. Load the folder

Choose **MFD** as the experiment and **MFD (burst folder)** as the reader, then
point it at the analysis folder — the one containing `bi4_bur`, or the `bi4_bur`
directory itself, or any `.bur` inside it. All three work.

Three settings are worth understanding before you press anything:

| Setting | What it does |
|---|---|
| **Donor / Acceptor** | Detector names as they appear in the `.bur` columns. Their channel definitions are *verified* against the count columns; a detector that fails is refused rather than used. |
| **Min donor photons** (collapsed **Selection** panel) | Bursts below it are excluded, because the Gaussian kernel the model uses for `⟨t⟩` is not valid there. The model applies the identical cut. |
| **⟨t⟩ min / max [ns]** | The mean-micro-time axis, in nanoseconds. Bursts outside it are excluded and counted. |

The dataset reports what it dropped — typically 40–50% of bursts at a 20-photon
cut on a measurement (22% on the simulated folder of §6: 3387 of 4340 bursts
kept). That is expected, and it is shown rather than hidden.

```{note}
If the reader refuses a detector, its channel definition could not be reproduced
from the photons. An acceptor-excitation detector such as `R|R` is usually a micro-time *window*
on the routing channels of `R|G`, and no detector name can convey which window — record the
detectors in the analysis manifest, or pass them explicitly through the API.
```

## 2. Fit the static model first

Add a fit with **MFD 2D**. There is one model, not two: its rate matrix starts
empty, which *is* the static analysis. Fit that first — the static answer is what a
dynamic one has to beat, and starting with exchange makes it far too easy to
explain static heterogeneity as dynamics.

A new fit comes with two states and start values read off the histogram
(**↺ Estimate start** re-reads them): `tauD0`, `alpha`, `R1`, `R2`, `x2` and
`donorOnly` free, everything else fixed. If you want to build the fit up by hand,
free in roughly this order:

1. **donorOnly** and **alpha** — the donor-only population's position pins both.
2. **tauD0** — the donor-only population's `⟨t⟩` pins it.
3. **R1** — the FRET population's position.

Leave `sigma`, `gamma`, `R0` and `tauA` fixed to begin with. `sigma` in particular
is *not* a free broadening parameter: under the histogram source alone it will
happily absorb width that belongs to the kinetics.

```{figure} figures/57_mfd_fit_window.png
:name: fig-57-mfd-fit-window
:width: 100%

The simulated intermediate-exchange folder of §6 loaded as **MFD (burst folder)**
with an **MFD 2D** fit added. Left, the **Analysis** dock: the fit controls, the
two states with their distances and amplitudes, the (empty) **Rate matrix** and
the **calibration** group. Right, the **MFD map** tab — the measured histogram;
the **channel** selector flips the same axes to the model, the residual or the
difference.
```

```{figure} figures/57_mfd_marginals.png
:name: fig-57-mfd-marginals
:width: 100%

The **MFD marginals** tab of the same fit at its data-seeded start values, before
**Fit**: measured (blue) against model (red), proximity ratio above and `⟨t⟩`
below. The static two-state model puts two peaks where the exchanging data has a
bridge between them — the signature §4 is about.
```

The plot tabs are **MFD map** (one heat map with a channel selector: measured,
model, residual, difference), **MFD marginals** (the proximity-ratio and `⟨t⟩`
marginals of both), **State Scheme**, **Info**, **Residuals 2D** and
**Parameter scan**, followed by the sampling tabs every fit has (**Posterior
graph**, **Chain diagnostics**, **What-if**). Both axes are *raw* — proximity ratio and mean micro-time —
and every correction lives in the model, so the measured histogram never moves
while a correction factor is fitted. On **Residuals 2D**, dragging the yellow
selection and letting go restricts the fit to exactly the bins under it. The
fields of the **Analysis** panel follow: the histogram's rows are the proximity
ratio, its columns the micro-time.

## 3. Read the width, not just the position

The position is easy to hit. What tells you whether the model is right is whether
it reproduces the **width** of the cloud, and the donor-only population is where to
look: it has no distance and no efficiency, so its width is shot noise and nothing
else.

If the model is narrower than the data there, something is wrong with the
background or the photon counts. If it is *wider*, the model has been given a
broadening parameter it should not have.

A FRET population broader than the model is the normal and interesting case: that
excess is heterogeneity — a distribution of distances, acceptor photophysics, or
exchange — and it is what the kinetic model exists to explain.

## 4. Add exchange

Type rates into the **Rate matrix** of the same model (row → column, 1/s). Leaving them at zero is
the static analysis; any non-zero rate turns the occupation-time law on. Adding or
removing a state resizes the matrix with it, and a new state never arrives already
exchanging.

The three regimes are worth recognising in the plot:

* **Slow** (far below one transition per burst) — indistinguishable from two static
  populations. If the fit lands here, the data does not support exchange.
* **Fast** (many transitions per burst; the simulator's `"fast"` regime has 60) — one averaged
  population at the population-weighted mean, as wide as the shot noise at that mean.
* **Intermediate** — bursts caught mid-exchange fill the space *between* the states
  and pull the cloud off the static line. That displacement is the signal.

## 5. From a script

Everything above runs without the GUI:

```python
from chisurf.core.fluorescence.mfd.fit import load_mfd_data, MfdModel
from chisurf.core.fluorescence.mfd.patterns import FretState, Optics

data = load_mfd_data("path/to/burstwise_All 0.1000#15", min_green_photons=20)
print(data.report())          # sources, detectors, exclusions, background rates

model = MfdModel(
    optics=Optics(r0=52.0, tau_d0=1.57, tau_a=3.0, sigma=6.0, alpha=0.03),
    states=[FretState(distance=54.4)],
    donor_only=0.394,
)
score = model.score(data)
print(score.score, score.n_points, score.summary)
```

For exchange, use `MfdKineticModel` with a `rate_matrix` in the shared
`K[target, source]` convention:

```python
import numpy as np
from chisurf.core.fluorescence.mfd.fit import MfdKineticModel

kinetic = MfdKineticModel(
    optics=model.optics,
    states=[FretState(distance=40.0), FretState(distance=70.0)],
    populations=[0.5, 0.5],
    donor_only=0.2,
    rate_matrix=np.array([[0.0, 800.0], [500.0, 0.0]]),   # Hz
)
```

## 6. Try it on data whose answer you know

You do not need a measurement to learn what the three regimes look like. The
simulator writes a real burst folder, so it goes through everything above:

```python
from chisurf.core.fluorescence.burst.simulate import (
    rate_matrix_for, simulate_smfret)

simulated = simulate_smfret(
    alex=False, polarized=True,                       # single laser, MFD detectors
    efficiencies=(0.786, 0.152), donor_only=0.15,
    n_photons=360_000, irf_centre=1.2, irf_width=0.09,
    rate_matrix=rate_matrix_for("intermediate", mean_duration=2e-3),
)
folder = simulated.write_folder("/tmp/mfd-demo")     # load this like any folder
```

Regimes are named in **transitions per burst** — `"static"`, `"slow"`,
`"intermediate"`, `"fast"` — because a rate only means something next to a burst
duration. `simulated.true_responses()` hands back the declared instrument response
and background, which you can pass to `load_mfd_data(..., responses=...)` to separate
whatever you are testing from the contamination of the estimated one.

{src}`examples/mfd_dynamics_timescales.py` runs all four regimes and fits each one back.
Bear in mind what it proves: the simulator shares its physics with the model, so it
is a **code** test. It shows that the parts of the program work together, not that the physics
is right.

On the §6 folder `data.report()` lists the four detectors with a count agreement
of 1.0000 each and a background of 0.001 kHz — the simulator adds no dark counts
(`true_responses()` declares 0), so the estimate should be near zero; one static model evaluation
(`model.score`) takes 0.3 s and the two-state kinetic one 1.5 s.

## Check your result

{src}`examples/mfd_dynamics_timescales.py` simulates two states with FRET
efficiencies of 0.786 and 0.152 and bursts of 2 ms on average, in four
regimes, and fits the exchange rate of each:

| Regime | True rate (s⁻¹) | Fitted rate (s⁻¹) | Bursts between the states |
| --- | --- | --- | --- |
| static | 0 | 37 | 1.9 % |
| slow | 50 | 80 | 3.4 % |
| intermediate | 1500 | 1474 | 29.1 % |
| fast | 60 000 | 62 960 | 75.3 % |

The rate is the sum of the two rate constants. It is found to 2 % at 1.5
transitions per burst (intermediate) and to 5 % at 60 transitions per burst
(fast). Where almost no burst changes its state (0.05 transitions per burst
in the slow regime) the fit gives a small rate that is not zero: 37 s⁻¹ for
the static sample and 80 s⁻¹ for 50 s⁻¹. A rate far below one transition per
burst is an upper limit, not a value.

## Two things not to misread

**Amplitudes are not population fractions.** The donor-photon cut removes high-FRET
bursts preferentially — they put most of their photons on `R|G` — so
the histogram understates every high-FRET species. The fit is unaffected, because
the model histogram is cut identically, but the numbers you read off the picture
are not the mixture.

**Uncertainties do not come from this fit.** The summed deviance over marginals is
an M-estimator, not a likelihood: the same bursts appear in every marginal, so its
curvature reports errors that are too small. ChiSurf refuses to report them rather
than letting confidently narrow error bars look like success. Take them from the
burst-wise source or a bootstrap over bursts.

## See also

* [Fitting the 2D MFD histogram](../concepts/mfd_fitting.md) — the theory.
* [Accurate FRET](../concepts/accurate_fret.md) — where α, β, γ and δ come from.
* [Burst selection](../concepts/multidimensional_exploration.md) — producing the
  folder this guide starts from.
