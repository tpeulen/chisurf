---
name: fit-decay
description: >-
  Fit time-resolved fluorescence decays (TCSPC): attach the instrument
  response, choose the number of lifetime components, judge the result and
  report lifetimes. Use whenever the user wants a decay, lifetime, IRF or
  TCSPC measurement fitted or interpreted.
triggers:
  - decay
  - decays
  - lifetime
  - lifetimes
  - tcspc
  - irf
  - instrument response
  - fluorescence decay
  - exponential
  - deconvolution
experiments: [TCSPC, Stopped flow]
tools:
  - load_data
  - create_fit
  - set_irf
  - set_components
  - run_fit
  - fit_report
  - plot_fit
  - auto_fit_decay
  - run_python
---

# Fitting a fluorescence decay

A TCSPC measurement is a histogram of photon arrival times. What you measure
is **not** the fluorescence decay itself: it is that decay convolved with the
instrument's response to a scattering sample. Fitting the raw histogram
therefore answers the wrong question, and the lifetimes come out too long.

## The procedure

1. **Find both files.** A decay measurement almost always comes with an IRF
   measured on the same instrument. Its file name usually contains `irf`,
   `prompt` or `lamp`. `list_files` labels what it finds; `load_data` flags
   datasets that look like IRFs.
2. **Create the fit on the sample**, not on the IRF. The IRF is a reference
   measurement — it is never fitted as if it were a sample.
3. **Attach the IRF** with `set_irf`.
4. **Start with one lifetime, then add components** with `set_components`,
   running the fit after each change, until the reduced chi-square stops
   improving materially. If χ²r stays far above 2 while components are
   added, stop: the IRF or the polarisation is wrong (next sections).
5. **Judge the fit** with `fit_report`, and show it with `plot_fit`.

`auto_fit_decay` performs steps 3–4 in a single call and returns the trace of
chi-square against component count. Prefer it when the user simply wants the
decay fitted; drive the steps yourself when you need control over one of them.

## What the numbers mean

On a real donor-only decay from the sample data, the sequence looks like this:

| configuration | reduced chi2 |
| --- | --- |
| no IRF, one lifetime | 8.5 |
| IRF, one lifetime | 12.8 |
| IRF, two lifetimes | 1.37 |
| IRF, three lifetimes | 1.03 |

Two things are worth learning from that table. Attaching the IRF made
chi-square *worse* — because a one-exponential model cannot describe a
properly deconvolved decay, and the fit was previously hiding that behind the
instrument response. And the honest answer needed three components.

* **Reduced chi-square** near 1 means the model describes the data within
  Poisson noise. Above ~2, the model is wrong.
* **Durbin-Watson** near 2 means the residuals are random. Well below 2 means
  they are correlated — something systematic remains even if chi-square looks
  tolerable. Check it before you call a fit good.
* Stop adding components when chi-square improves by only a few per cent.
  Extra components fit noise, and their amplitudes become meaningless.

## Reporting

Give the lifetimes with their uncertainties, the reduced chi-square, and how
many components you needed. A multi-exponential decay usually means a mixture
of states or environments, so present the amplitudes too — they are the
fractions of the species. Say plainly if the fit is not good.

## Test the IRF before adding components

Extra components cannot repair a wrong instrument response, and with 10⁶–10⁷
photons a wrong IRF shows as χ²r of 20–50 that does not move. Recognise it:

* χ²r barely changes from two to three or four lifetimes, and the extra
  components come back with zero amplitude or as copies of another lifetime.
* The weighted residuals have the **same shape for every sample** of the
  session. That shape belongs to the instrument, not the sample.

Then check the IRF on a **single-exponential reference dye** from the same
session (Rh110, fluorescein, Alexa488 free dye). If one lifetime does not fit
the reference to χ²r ≈ 1–2, the IRF is wrong. Measured example: a water-scatter
IRF gave χ²r 288 on Rh110 and 31–55 on the samples, with 2, 3 or 4 lifetimes
alike. The fixes, in the order to try them:

1. **One IRF per detector.** Two detectors (two polarisations, two colours)
   differ in IRF shape and delay. Measured: FWHM 0.64 vs 0.70 ns, delay 0.06–0.15
   ns. Never sum two detectors' IRFs or decays before the fit unless both are
   shifted onto one time axis. Do not read the delay off the sample's decays: a
   VH decay peaks later than VV because of rotation (0.29 ns in the same data),
   not timing. Take it from the IRFs.
2. **The IRF from the reference dye**:
   `chisurf.plugins.fluorescence_decay.irf_estimator.core.extraction.irf_from_reference(vv, vh, dt_ns, listed_tau_ns=4.0, dye="Rh110", g_factor=G)`.
   It takes the polarised exponential out by Richardson–Lucy deconvolution, so
   the IRF is measured in the sample's own optical path. `irf.halves` gives the
   VV and VH IRFs. `irf_from_scatter` and `best_irf` are the other sources (guide
   `irf_estimation`).
3. **A modelled IRF shape.** With no usable reference, fit a generated prompt
   (width, skew, shift) together with the lifetimes:
   `chisurf.core.fluorescence.decay_fit_model.fit_lifetime_model(decay, bin_width=dt, irf=None, fit_irf=True, n_components=2, fit_background=True)`.
4. **Polarisation.** A sum of two polarisation channels is a magic-angle decay
   only with the right G and the right parallel channel. Otherwise rotation
   leaks into it as a fake fast component. Prefer the joint VV/VH fit
   (`tcspc-pol-resolved` skill). It fitted the same data to χ²r 1.1–2.2 where
   the magic-angle sum had given 31–55.
5. `period=` (ns) for a periodic convolution when the tail does not decay
   within one laser period.
6. **Start the fit range near the peak.** Start where the rising edge reaches
   80–90 % of the peak (lltf `analysis_range_parameter.start_fraction` 0.85;
   the default 0.005 fits the whole rise). A rising edge the IRF misses leaves
   structured residuals there and pushes fast components to their bounds.
   Measured: χ²r 2.6–3.3 → 1.4.

Do this before reporting lifetimes. Write the χ²r of the reference fit into
the report.

## Scripting it (headless, `run_python`)

```python
from chisurf.core.fluorescence.decay_fit_model import fit_lifetime_model

r = fit_lifetime_model(
    decay,
    bin_width=dt_ns,
    irf=irf,
    n_components=2,
    fit_background=True,
    fit_scatter=True,
    stop_bin=stop,
)
r["lifetimes"], r["amplitudes"], r["chi2_reduced"], r["weighted_residuals"]
```

`amplitudes` are pre-exponential; fractions of photons are `a_i τ_i / Σ a_j τ_j`.
Model comparison with an F test: `chisurf.core.math.statistics.f_test_confidence`
(guide 78).

## When it still will not fit

* **Scattered light** at the rising edge, or an empty tail: narrow the range
  with `set_fit_range`.
* **A shifted IRF**: the `ts` parameter shifts the IRF in time; let it float.
* **A wrong IRF**: an IRF measured with different settings, or one detector's
  IRF used for another, will not deconvolve. See *Test the IRF* above. Say so
  rather than adding components until chi-square drops.
* Lifetimes running to zero or to the edge of their range mean the model has
  more components than the data supports — go back down.
