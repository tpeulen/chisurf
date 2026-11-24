---
name: fit-correlation
description: >-
  Fit fluorescence correlation curves (FCS) for diffusion times, particle
  numbers and fast photophysics. Use when the user mentions FCS, correlation
  curves, diffusion, or a .cor/.asc/.sin correlation file.
triggers:
  - fcs
  - correlation
  - correlogram
  - diffusion
  - diffusion time
  - triplet
  - autocorrelation
  - cross-correlation
  - brightness
  - fccs
  - co-diffusion
  - codiffusion
  - confocor
  - bound fraction
  - simulate tttr
  - simulate and correlate
  - simulate fcs
experiments: [FCS, PCF]
tools:
  - list_files
  - load_data
  - simulate_tttr_and_correlate
  - list_experiments
  - create_fit
  - run_fit
  - get_fit
  - set_parameter
  - fit_report
  - plot_fit
---

# Fitting a correlation curve

An FCS curve is the temporal autocorrelation of the fluorescence signal. Its
amplitude carries the number of molecules in the observation volume and its
decay carries how fast they move through it.

## Simulating and fitting FCS data

When asked to simulate TTTR data, correlate, and fit:
1. Call `simulate_tttr_and_correlate()` to generate simulated diffusing photons and compute the multi-tau autocorrelation curve with tttrlib. This automatically registers the resulting curve into ChiSurf as an FCS dataset.
2. Call `create_fit(model_name="fcs")` to create a standard 3D diffusion fit (`FCS (general: diffusion + bunching/anticorr)`).
3. Call `run_fit()` to optimize the parameters (diffusion coefficient `D`, particle number `N`).
4. Call `plot_fit(path="fcs_fit.png")` to render the curve, model and residuals, and report the fitted values and reduced chi2.

## How these models differ from decay models

There is **no instrument response and no component count to raise** — the
correlation models are closed-form expressions with a fixed parameter set, so
`set_irf` and `set_components` do not apply. Improving a correlation fit means
deciding **which parameters are free and which are fixed**, and that is a
judgement about the instrument, not about the data.

Call `get_fit` and look at what is free before doing anything else.

## What the parameters mean

The general model has a **diffusion mode**, and only that mode's parameters
are fitted. In the default `gauss` mode they are:

* `N` — average number of particles in the observation volume. The
  correlation amplitude is essentially `1/N`.
* `D` — diffusion coefficient; `tauD` is the corresponding diffusion time.
* `w_r`, `w_z` — the lateral and axial dimensions of the observation volume,
  in nm. **These are the shape parameters.**
* `b` — the offset, plus the bunching/antibunching terms for fast
  photophysics such as triplet blinking (microseconds, well below the
  diffusion time).

The `mdf` mode uses `w0`/`wem` instead, and the two-focus mode adds `diam`.
Call `get_fit` and read the names that are actually there rather than
assuming — they change with the mode.

## The judgement that matters

**The shape of the observation volume is a calibration, not a fit result.**
`w_r` and `w_z` come from a calibration measurement with a dye of known
diffusion coefficient. In one focus the curve depends on `D` only through
`D/w_r²` and `D/w_z²`, so a fresh fit arrives with `w_r` **fixed** — at a
default of 250 nm, not at your instrument's waist — and `w_z` free. Leaving
`w_r` free while also fitting `D` makes both meaningless, because the fit can
trade a wider volume against slower diffusion and reach the same curve. Set
`w_r` (and, once calibrated, `w_z`) to the calibrated values with
`set_parameter` and `fixed=true`, then fit `N` and `D`.

Across a **series** of measurements the shape is the same in every one, so
link it rather than fixing it — see the `fit-series` skill.

If the curve shows a fast component that diffusion cannot explain, free `b`.
Do not free it by reflex: an unnecessary bunching term will absorb noise.

## When one file holds many curves

A correlator usually writes a whole session into one file, so a dataset is
often a **group of curves rather than a single measurement**. Call
`list_datasets` and read `n_curves` and each curve's `correlation_type`
before deciding what to fit.

A two-colour (FCCS) measurement gives curves of different kinds, and they
answer different questions:

* `AC1`, `AC2` — the autocorrelation of each detector. Fit these for `N` and
  `D` of each labelled species.
* `CC12`, `CC21` — the cross-correlation between the detectors. Its amplitude
  carries the **co-diffusing fraction**, i.e. how much of the two species is
  bound together. `CC12` and `CC21` are the same quantity computed both ways
  and should agree.

Never treat curves of different kinds as repeats of one another, and never
average across kinds. Curves of the *same* kind in one file usually are
repeats, and the `fit-series` skill applies to them.

`create_fit` on the group creates one fit with a member per curve, and
`run_fit` optimises every member. The headline reduced chi-square is the
selected member's only — the result carries `n_members` and the spread, so
report the spread and name any curve that is far out of line. When the kinds
need different treatment, fit them separately rather than accepting one model
over all of them:

```python
# which curve is which, before creating any fit
for index, dataset in enumerate(datasets):
    for position, curve in enumerate(dataset):
        print(index, position, curve.name, curve.meta_data.get("correlation_type"))
```

## Interpreting

* A brighter species contributes to the correlation quadratically, so a
  correlation-derived particle number is not a headcount of a mixed sample.
* Diffusion times scale with the square of the beam waist, so they are only
  comparable between measurements on the same calibrated instrument.
* Report `N` and `D` (or `tauD`) with uncertainties, and **say which
  parameters you fixed and to what** — the numbers are meaningless without it.

## When it will not fit

Correlation curves are weighted most heavily at short lag times, where the
noise is smallest. Structured residuals only at long lag usually mean the
measurement was too short. A curve that does not flatten at long lag, or that
rises again, means drift, aggregates or a bleaching sample — no choice of
model fixes that, and saying so is the useful answer.

A reduced chi-square in the **hundreds** is not a fit that needs one more
iteration. On measurements in living cells it is normal and it means the
model, not the optimiser: cells give two or more diffusing species, anomalous
diffusion, bleaching and drift, none of which a single free-shape diffusion
term can absorb. Say that plainly instead of reporting the parameters as if
they were determined.

**When there are repeats, they are your error bar.** The scatter of a fitted
quantity across repeated measurements of the same sample is the honest
uncertainty, and on live cells it is far larger than the statistical error the
weights imply — the point-to-point scatter between repeats of one sample runs
several times the per-curve noise at long lag, because the cell itself changed
between them. Quote the spread across repeats, not the error estimate of a
single fit.
