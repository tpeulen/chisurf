---
type: Guide
title: Maximum-entropy decay analysis
description: This guide runs the MaxEnt MEM tool to recover a distribution of decay times — or of distances — instead of two or three exponential components.
tags: [guides, tcspc, decay]
---

# Maximum-entropy decay analysis

This guide runs the **MaxEnt MEM** tool to recover a *distribution* of decay
times — or of distances — instead of two or three exponential components. The
theory is in {ref}`concept-maximum-entropy`.

:::{admonition} At a glance
:class: tip
**Aim.** See which distribution of lifetimes, or of distances, a decay
supports, and how much of it the regularization weight decides.

**Data.** A decay histogram and the instrument response measured with it.
Without data of your own: **Load example** loads a simulated decay of two
lifetimes and its response.

**Time.** About 10 minutes. The example is solved in a few seconds.

**Result.** The distribution with its error band and a table of mean, width
and peaks with their errors; the numbers of the example are in
[Check your result](#check-your-result).
:::

**Open it:** *Spectroscopy → Decay → MaxEnt MEM*, or on its own with
`python -m chisurf.emtk --plugin maxent_decay`.

Press **Guide** in the tool for a walk through the buttons, step by step.

```{figure} figures/maxent_decay_window.png
:name: fig-maxent-decay-window
:width: 100%

The MaxEnt window after a run on a synthetic two-lobe decay (1.1 and 3.6 ns). **Left**, the actions (Run MEM, L-curve, Save), the data buttons (Refresh, Clear IRF, JSON), the inputs and the settings forms; **right**, the decay with fit, IRF and fit range under its weighted residuals (one time axis), the recovered distribution and the L-curve of a sweep, whose corner (green diamond) the sweep has written into ν — the status line says so; press Run MEM to use it. The mouse wheel zooms every plot and a drag on the box in the decay plot moves the fit range.
```

```{figure} figures/maxent_native_amplitudes.png
:name: fig-maxent-native-amplitudes
:width: 100%

The solver on the measured donor-only decay and response, with the amplitudes
(not normalised) and the residuals.
```

## When to reach for it

Use MEM when you suspect a continuum rather than states: a dye sampling many
environments, a quencher at a range of distances, a disordered chain. Use it
*also* as a check on a discrete fit — if two exponentials fit well and MEM
returns two narrow peaks at the same lifetimes, the discrete reading is safe; if
MEM returns one broad hump, the two "states" were a parameterization of a
continuum ({ref}`concept-tcspc-lifetime`).

Do not use it to squeeze more components out of a decay. It cannot add
information, only choose which of the many fitting answers you are shown.

## Step 1 — decay and IRF

Two ways lead in:

- From the workspace: drop the decay and the IRF on the ChiSurf window and pick both in the
  **Decay and IRF** input. The curve named *IRF* or *prompt* is the response, otherwise the
  second one picked.
- From a fit: **Refresh** lists the fits of the session. Choose one and press **Fit**. Decay, fit
  range, response, background and grid follow it.

**Load example** loads a simulated decay and its response and solves it (1.0 ns, 60 %, and
4.5 ns, 40 %; see [Check your result](#check-your-result)).

Always use a measured response. Without one the tool assumes a pulse in the first channel and
says so in yellow under the name of the decay: *No response is loaded: a pulse in the first
channel is assumed. Pick the measured response together with the decay.*

With **Periodic convolution** on, the model adds the light that earlier pulses leave in the
window. **Period (ns)** must then be the pulse separation of the measurement. Leave it off for a
decay of a single pulse, such as the example.

An instrument response taken on a different day, at a different count rate, or
after an optical adjustment no longer matches the data — and the mismatch does
not raise $\chi^2_r$ visibly, it appears in the recovered distribution as
structure ({ref}`fundamentals-photon-counting`).

## Step 2 — run once, and distrust the answer

Press **Run MEM**. You get a smooth, positive distribution that depends entirely on
the regularization weight $\nu$ you have not chosen yet. That is the honest
state of the result, not a defect: the inversion is ill-posed, so $\nu$ decides
how much structure you are shown.

```{figure} figures/maxent_distribution.png
:name: fig-maxent-distribution
:width: 100%

MEM on a decay built from a **known** bimodal lifetime distribution — Gaussian
lobes at $\tau = 1.1$ ns and $\tau = 3.6$ ns, not two discrete exponentials.
**Right**, the recovered distribution: the long lobe comes back at $\approx 3.8$
ns, and the short one appears split (at $\approx 0.7$ and $1.45$ ns), which is $\nu$ showing more structure than
the data support — the reason Step 3 exists. **Middle**, the decay with the MEM
fit over it and the weighted residuals ($\chi^2_r = 1.04$, structureless; the
status line under the buttons reads it out after every run): a good
$\chi^2_r$ constrains the distribution far less than it looks like it should —
the split short lobe here has the same $\chi^2_r$ as a single broad one would.
**Fit time shift and backgrounds** is off, and on data this clean it has nothing to find: it
recovers a timeshift of $-0.014$ channels and improves $\chi^2_r$ by $0.0006$
for about 160× the run time. Turn it on when the IRF was measured separately
from the decay, which is when a real shift exists to fit.
```

## Step 3 — choose ν with the L-curve

Press **L-curve**. It solves at 16 values of $\nu$, two decades to each side of
the current one, and plots $\chi^2$ against the norm of the amplitudes; the
corner — marked automatically
({src}`chisurf/core/math/regularization.py#discrete_lcurve_corner`) — is the
point past which more smoothness starts costing real fit quality. The corner
depends on the span: when $\chi^2$ hardly changes over the sweep there is no
corner in it, so raise $\nu$ and press **L-curve** again until $\chi^2$ rises
clearly at the right end
({ref}`how the corner is found <concept-maximum-entropy>`).

Then check that $\chi^2_r$ at that $\nu$ is still acceptable
({ref}`fundamentals-photon-statistics`). The corner is a heuristic, not a
criterion with a confidence level.

## Step 4 — the step that decides whether you can publish it

Re-run at $\nu$ a factor of two either side of the corner and compare.

| Outcome | Reading |
|---|---|
| Peaks stay put | Real features |
| Peaks move, split or merge | Regularization artefacts |
| A peak sits at the grid edge | Mass the data cannot constrain — widen the grid |
| Structure follows the prior | The prior showing through — change it and re-run |

Nothing in the goodness of fit distinguishes these. Only the sweep does.

Then vary the grid range and spacing, and vary the prior. Two lifetimes closer
than about a factor of two usually merge into one band in a decay of $10^5$ to $10^6$ photons.
More photons help only slowly. A fit with two lifetimes separates them better if you know
that there are two ({doc}`76_decay_analysis_tools`).

## Step 5 — FRET mode

**FRET** mode recovers $p(R)$ directly on a distance grid, using the same solver
with the transfer kernel substituted. It is the model-free counterpart to the
Gaussian and polymer distance models ({ref}`concept-distance-distributions`).

It needs a donor-only reference: a curve with lifetimes on x and amplitudes on y in the **Donor-only
spectrum** input, or **Donor from fit** (the lifetimes of the selected fit). Getting
that reference wrong puts the donor's own heterogeneity into your distance
distribution, which is the most common way a MEM distance result goes wrong.

## Step 6 — uncertainty and export

The axis of the distribution is **Amplitude**, not probability: the exported
coefficients reconstruct the fitted signal on its unscaled decay basis and
need not sum to one. The entropy uses the solver’s dimensionless
coordinates, whose scale depends on the data and active basis; dividing the
exported amplitudes by their sum would define a different target. The default
prior is uniform. Positive prior weights are retained even when tiny;
nonpositive raw weights are replaced by the solver’s small positive floor
before normalization.

Every run lists what the decay determines in the table **Result** / **Value ±
error**: **Mean lifetime** (or **Mean distance**), **Mean lifetime, weighted by
intensity**, **Width (standard deviation)** and, when the decay asks for more
than one maximum, **Peak n: mean** and **Peak n: share of the amplitude**. The
error is one standard deviation from the photon noise. The shaded band
**± 1 σ** around the distribution is the same error for every single point;
neighbouring points are strongly correlated, so report the numbers of the
table and not single points.

The lines below the table say what the errors hold and what not. The first
is always there: *± is one standard deviation from the photon noise. A change
of ν shifts the values too; compare runs with other ν.* When peaks are listed,
a second line follows: *The ± of a single peak is up to 2.5 times too large.*
When $\chi^2_r$ is well above 1, a line before these two says that the fit
does not describe the decay, so the errors do not hold; check the IRF, its
shift, the background and $\nu$. How the errors are computed and how they
compare with repeated decays: {ref}`concept-maximum-entropy`, *Error bars*.

**Save** writes the result out; **JSON** edits the run configuration.

## From a script

```python
from chisurf.plugins.fluorescence_decay.maxent_decay.api.helpers import (
    build_tau_grid,
    run_lifetime_mem_from_arrays,
)

tau = build_tau_grid(tau_min=0.05, tau_max=6.0, tau_bins=192)
result = run_lifetime_mem_from_arrays(
    decay=decay, irf=irf, dt=0.0141, tau=tau, nu=1e-3,
)
print(result["chisq"], result["S"])
```

The same analysis is available as the `csc maxent-decay` CLI, and the plugin ships
worked notebooks for both modes under its `notebooks/` folder
(`maxent_lifetime_example.ipynb`, `maxent_fret_example.ipynb`).

## Check your result

**Load example** loads a decay of two lifetimes, 1.0 ns (60 % of the
amplitude) and 4.5 ns (40 %), simulated with 240 000 photons in 400 channels
of 0.05 ns, 2 counts of background per channel and a Gaussian response at
2.0 ns with a standard deviation of 0.15 ns. With the settings as they are
($\nu$ = 0.001, 192 lifetimes from 0.01 to 6 ns) the distribution has two
maxima, at 1.01 and 4.53 ns, $\chi^2_r$ is 1.09, and the table reads (rounded here):

| **Result** | **Value ± error** | Simulated |
| --- | --- | --- |
| **Mean lifetime** | 2.41 ± 0.02 ns | 2.40 |
| **Mean lifetime, weighted by intensity** | 3.64 ± 0.02 ns | 3.63 |
| **Width (standard deviation)** | 1.72 ± 0.01 ns | 1.71 |
| **Peak 1: mean** | 1.02 ± 0.02 ns | 1.0 |
| **Peak 1: share of the amplitude** | 60.5 ± 0.6 % | 60 |
| **Peak 2: mean** | 4.54 ± 0.04 ns | 4.5 |
| **Peak 2: share of the amplitude** | 39.5 ± 0.6 % | 40 |

The last digit can differ between versions of the solver.

One decay is one draw of the noise. Over 60 other draws of the same decay the
medians were 0.95 ns, 61 % and 4.50 ns, with standard deviations of 0.15 ns,
4.5 % and 0.08 ns, and $\chi^2_r$ lay between 0.81 and 1.18. The stated
errors differ from draw to draw (0.02 to 0.6 ns for the two means); the
simulated value lay within two stated errors in 97 to 98 % of the draws. Two
peaks were listed in all 60.

## See also

- Concept: {ref}`concept-maximum-entropy` — the entropy functional, the L-curve,
  and what a MEM distribution can claim.
- Fundamentals: {ref}`fundamentals-photon-statistics` (why the width costs far
  more photons than the mean) · {ref}`fundamentals-photon-counting`.
- Guides: {doc}`10_lifetime_anisotropy_fitting` (the discrete fit to compare
  against) · {doc}`03_polymer_distance_distributions` (the parametric
  alternative in FRET mode) · {doc}`39_parameter_uncertainty`.
- Tool: **MaxEnt MEM**
  (`chisurf/plugins/fluorescence_decay/maxent_decay/`).
