---
type: Playbook
title: Ensemble, FCS and imaging pipelines, checked against simulated data
description: Which way from a raw file to a saved project was tested for decays, FCS, images, photon counting histograms, PDA, DEER and stopped flow, against which known truth, with what accuracy, and what is not covered.
tags: [testing, tcspc, fcs, imaging, pda, simulation, release]
timestamp: '2026-12-28T00:00:00Z'
---

# What this page answers

Every analysis has tests of its own. This page is about whole paths: a file is read, a model is
fitted with the button the user presses, parameters are linked or bounded, the project is saved,
moved and loaded. It says which test holds which path, how close the numbers come to the truth of
the simulation, and what nobody has checked.

Tests: `test/pipelines/`, all files without `burst` in their name (about 4 min). `program.py` is the
program without a window, `curves.py` simulates decays and correlation curves. The burst part is
[Single-molecule FRET pipelines](pipelines-burst.md).

# The rule for a test of a fit

**Fit through `fit_create` and `run_fit`, as `program.py` does.** The Fit button works on a
`FitGroup`, also for one curve. A `Fit(...)` built in a test takes another run method: repairs passed
their tests there and never reached the user (entropy weight of DEER, noise model, measurement time
of a buffer).

# Inputs

*Path*: from the file through the program to a compared number. *Part*: the reader or the tool has a
test against a known truth, the way through the program was not walked. *-*: not checked.

| Input | State | Test or remark |
|---|---|---|
| Decay from a text file, VV/VH pairs | path | `test_polarised_pair.py`, `test_fit_button.py` |
| Decay, FCS and counting histogram from one photon file | path | `test_one_photon_file.py` |
| photon files of four vendor formats and `.pto` | path | same photons, same decay and correlation curve |
| SDT, THD | part | period and measurement time are read (`test_measurement_time.py`) |
| Measured IRF | path | `test_fit_button.py` |
| IRF from a reference dye | by hand | table below |
| Blind IRF; decays of pulsed interleaved excitation | part | `test/tcspc/test_blind_irf.py`; journey `test_acq_journey[lifetime]` |
| Buffer with its own measurement time | path | `test_a_buffer_counts_for_the_time_it_was_measured` |
| FCS from photons, gated, lifetime-filtered, two foci | path | `test_fcs_paths.py` |
| FCS from correlator files | part | readers; the units of every entry in `test_fcs_catalogue_recovery.py` |
| FLIM image from one photon file | path | `test_one_image_file.py` |
| Image series, correlation (ICS, RICS) | path | `test_image_correlation.py` |
| Image series (N&B, flow, drift, tracking) | part | tests of the tools, with planted truth |
| PDA from photons, time windows and bursts | path | `test_pda_axes.py`, `test_pda_of_a_run.py` |
| Three-colour PDA | path to the counts | `test_pda_axes.py`; fit: `test/models/test_pda3c_rates.py` |
| DEER | path | `test_fit_button.py` (MaxEnt); Gaussian, Rice and Tikhonov by hand |
| Stopped flow | path | `test_stopped_flow.py` |

# Analyses

| Analysis | Known truth | Through the program |
|---|---|---|
| Lifetimes, several components | yes | yes |
| Anisotropy, joint VV/VH fit | yes | yes |
| FRET: Gaussian, discrete, worm-like, self-avoiding, Ising chain | yes, `test_fret_views.py` | by hand |
| FRET: acceptor density | yes | by hand |
| FRET: MaxEnt distances, lifetime MaxEnt | yes, `maxent_decay/test/test_uncertainty.py` | by hand |
| Parsed equation | yes | FCS yes, decay by hand |
| Donor-donor energy migration (PDDEM), mixture of species | yes | yes, `test_decay_models.py` |
| Structure-based FRET | against recorded curves | - |
| Reaction scheme, exponentials of a stopped-flow trace | yes | yes |
| Global fit with links; focus from a reference dye | yes | yes, `test_global_fit.py` |
| FCS catalogue, 50 equations | yes, every entry | yes |
| FCS MaxEnt | yes | yes, `test_fcs_paths.py` |
| FCS kinetics, dye shape, MDF | yes, in their tests | run once by hand |
| Photon counting histogram, FIDA | yes | yes |
| Phasor, pixel and region MLE, N&B | yes | phasor, pixel and region yes |
| ICS, RICS, STICS (frame lags) | yes | yes |
| TICS, iMSD | yes, in their tests | - |
| DEER | yes | MaxEnt yes |

# Handling of parameters and sessions

| Action | Test |
|---|---|
| Link, fix | `test_global_fit.py`, `test_what_was_not_linked_stays_so` |
| Bounds: kept over runs, changes of the model, save and reload | `test_chosen_bounds_hold_through_runs_and_changes_of_the_model` |
| A bound that stops a fit is named | `test_a_parameter_that_a_bound_stopped_is_named` |
| Scan, error bar, chain agree | `test_the_interval_of_a_scan_is_that_of_the_error_bar`, `test/fitting/test_covariance_errors.py` |
| Range, IRF or data change after the fit | `test_a_result_does_not_outlive_its_conditions` |
| Stop a fit or a chain | `test_a_fit_stopped_on_the_way_shows_no_result`, `test_a_chain_stopped_half_way_leaves_the_fit_as_it_was` |
| Undo, redo | `test_undo_and_redo_give_the_result_back_with_its_errors` |
| Save, move the folder, load | `test_the_project_keeps_every_analysis_when_its_folder_moves` |
| Change or run a fit that a mixture reads | `test_a_mixture_follows_its_species` |
| Range of gridded data (columns and rows) | `test/server/test_grid_range.py` |
| Remove a dataset in use | refused; `test_a_project_keeps_the_irf_whose_dataset_was_removed` |
| 100 fits open | `test_a_hundred_fits_in_one_session` (below 1 GB more) |
| The same steps twice | `test_the_same_steps_give_the_same_numbers` |

# Accuracy

Poisson noise, Poisson estimator, measured IRF unless said otherwise. *Stated*: the error bar of the
program.

| Quantity | Truth | Found | Condition |
|---|---|---|---|
| two lifetimes | 4 and 1 ns | 3.998 ± 0.006 and 0.997 ± 0.010 (stated 0.006, 0.009) | 2·10⁶ photons, 8 runs |
| ... IRF from a reference dye | | 3.992 ± 0.007 and 0.967 ± 0.013 | 3 % too short for the fast one |
| ... blind IRF | | 3.999 ± 0.005 and 1.001 ± 0.013 | |
| rotations of a VV/VH pair | 12 and 1 ns, r0 0.38 | 11.2 ± 0.8, 0.95 ± 0.07, 0.372 ± 0.009 | 3·10⁶ photons, 25 ps channels |
| Gaussian distance | 45 ± 8 Å | 44.98 ± 8.01 linear axis, 46.39 ± 7.90 logarithmic | the default axis is logarithmic |
| two distances | 40 and 60 Å | 39.93 ± 0.07 and 60.02 ± 0.10 | donor only 0.098 for 0.1 |
| diffusion coefficient | 50 µm²/s | 52.9 ± 1.6, N 1.021 ± 0.010 for 1 | one photon file |
| slow of two species | 20 µm²/s | 21.6 ± 1.5 late gate, 20.5 ± 1.2 lifetime filters | |
| fast of two species | 150 µm²/s | 152 ± 3 and 164 ± 4 | two filter settings |
| two foci, no known radius | 50 µm²/s | D 47.2 ± 4.2, waist 183 ± 8 nm | |
| brightness | 169.7 kHz | 166.8 ± 1.5 (PCH), 168.1 ± 8.3 (FIDA) | 2 µs bins; 143 at 50 µs: molecules move |
| FLIM halves | 1.5 and 3.5 ns | pixel, phasor, region and whole decay agree | |
| DEER | 40 Å, 3 Å wide | 39.95 Å, 3.93 Å | MaxEnt broadens |
| ... Gaussian model | 40 Å, 2.5 Å wide | 40.001 ± 0.040, 2.542 ± 0.072 | |
| PDA, one species | E 0.2 | 0.20 on every axis | both segmentations |
| three-colour PDA, rates of two states | 200 and 300 /s | 204 ± 11, 304 ± 17 | exact average over the exchange |
| ... distances | 52, 46, 68 Å, ρ 0.8 | 52.0, 46.1, 67.3 Å, ρ 0.79 | 11 nodes; 23 nodes give the same within 0.01 Å |
| distance and width, energy migration | 50 and 5 Å | 49.96 ± 0.08, 5.11 ± 0.18 (stated 0.07, 0.15) | 2·10⁶ photons, linear axis, rates known |
| share of a species in a mixture | 0.3 | 0.300 ± 0.002 | species measured alone, 10⁶ photons each |
| D with the focus from a reference dye | 60 µm²/s | 59.9 ± 0.9 (stated 0.9) | dye 400 µm²/s, w_r and w_z linked, 24 runs |
| FCS MaxEnt: share and times of two species | 0.4; 0.05 and 3 ms | 0.398 ± 0.007; 0.049 and 2.90 ms | 1 % noise |
| rate constants A⇌B | 1.5 and 0.5 /s | 1.500 ± 0.004, 0.500 ± 0.001 (stated 0.004, 0.001) | stopped flow, 40 runs |
| ... A + B → C | 1.7 | 1.701 ± 0.006 (stated 0.006) | |
| image correlation: amplitude, focus | 2.546, 250 nm | 2.538 ± 0.111, 250.9 ± 5.6 nm (stated 0.112, 8.2) | 40 series of 40 frames |
| RICS: D | 2 µm²/s | 2.00 ± 0.09 (stated 0.09) | lags up to ±4 pixels of 50 nm, 16 scans (seeds 21 to 36, run again on 28 Dec) |
| ... | | 2.00 ± 0.14 (stated 0.13) | up to ±10 pixels, twice the focus radius |
| ... | | 1.99 ± 0.46 (stated 0.44) | the whole map, as a new fit does |
| ... slow sample | 0.5 µm²/s | 0.497 ± 0.064 (stated 0.099) | lags up to ±8 pixels, 100 frames, 12 scans |
| ... | | 0.38 ± 0.23 (stated 0.17) | the whole map |
| STICS: D | 0.5 µm²/s | 0.486 ± 0.019 (stated 0.023) | frame lags 0 to 3 of 82 ms, ±8 pixels, 12 scans |
| ... | 0.05 µm²/s | 0.0503 ± 0.0016 (stated 0.0020) | frame lags 0 to 3 of 82 ms, 100 frames, 10 scans |
| ... | | 0.0499 ± 0.0041 (stated 0.0030) | frame lags 0 to 8; N stated 0.014 for a scatter of 0.022 |
| blind IRF, one of several pulses | 2.0 ns | 2.000 ± 0.023 | 2·10⁴ photons on the decay of an earlier pulse |

The stated error bars cover the truth in 64 to 72 % of repeated simulations for decays and joint
fits. For correlation curves they do so only with at least four merged pieces; from one curve they
are too small, and the program says so.

## Errors of the maximum entropy method

*MaxEnt Decay* states mean, width and peaks with one standard deviation, from the curvature of
χ²/2 - αS at the solution in the metric of the entropy. A sampler did this before; its band did not
depend on the photons and is gone.

| Quantity | Truth within one stated error (40 decays) |
|---|---|
| mean of a broad lifetime distribution, 1.5·10⁶ photons | 60 to 65 % |
| its width | 60 to 72 % |
| mean distance | 62 to 85 % |
| intensity-weighted mean lifetime | 37 to 50 %; 30 to 40 % at 10⁵ photons |
| mean of two sharp lifetimes, ν = 0.1 | 27 % |
| mean and share of one peak | errors 1.2 to 2.4 times too large at ν = 0.01; 0.9 to 1.7 times the scatter at ν = 0.001, 0.6 to 1.4 times at ν = 10⁻⁵ ([measured again](documentation-review.md)) |

The two poor lines are shifts, not noise: the weights taken from the counts shorten lifetimes, and a
large ν broadens sharp peaks. No error from the noise contains them. Two maxima are listed as two
peaks only where the best distribution with one maximum has a χ² higher by more than 4: none of 480
decays of one peak was split, 240 of 240 pairs were found at 1.5·10⁶ photons, about 18 of 30 at 10⁵.
That holds with shift, background and donor-only fraction given. Where they are fitted too, 2 of 40
decays of one distance (50 Å, 10⁵ photons) had a false second peak near 26 Å with 5 to 30 %.

The example of the tool (1.0 and 4.5 ns, 60:40, 2.4·10⁵ photons, a Gaussian response of 0.15 ns at
2 ns) over 60 noise draws at the default ν = 0.001:

| Quantity | Truth | Median | Scatter | Stated error (median) | Within one, two stated errors |
|---|---|---|---|---|---|
| peak 1: mean | 1.0 ns | 0.94 | 0.15 | 0.12 | 78, 97 % |
| peak 1: share | 0.60 | 0.61 | 0.045 | 0.049 | 82, 97 % |
| peak 2: mean | 4.5 ns | 4.50 | 0.08 | 0.11 | 78, 98 % |

At the shortest lifetimes, below the width of a channel, noise often puts a spike that holds no photons.
Until 28 December it moved the cut between the two peaks or hid the second one: in 10 to 25 % of the
draws the table gave 2.4 ns ± 0.07 for the peak at 4.5 ns.

## Start values of the FCS catalogue

50 equations, ten random truths each, 1 % noise, started from the values the program proposes:

| Truth within this factor of the start values | χ²r below 1.3 after one fit | After a second |
|---|---|---|
| 1.5 | 499 of 500 | 500 |
| 3 | 450 of 500 | 462 |
| 10 | 396 of 500 | 416 |

The others stop in another minimum, which χ²r shows. Weakest at a factor of 3, with 6 or 7 of 10:
two-focus diffusion with triplet, scanning FCS with triplet, two components with their own bunching.

# What a user should know

* **Restrict a RICS fit to near lags** (about twice the focus radius) with the range fields of the
  Analysis panel. The whole map, the start value, is noisier by a factor of 3 to 5.
* **The rate constants of a new reaction scheme are fixed**, and so are D and N of *FCS (kinetics)*.
  The Fit button then moves only scale and background. Release what is to be found.
* **Neyman weights shorten decays with few counts** (3.946 instead of 4.0 ns at 10⁵ photons). The
  Poisson estimator is in the settings of TCSPC.
* **Channels that are wide against the lifetime bias the fast components.** The convolution takes a
  trapezoid per channel; the error is (u/2)·coth(u/2) - 1 with u = channel width/lifetime.
* **On the logarithmic distance axis a distribution is weighted by 1/R.** *Linear distance axis* in
  the editor gives the distribution in Å.
* **A decay of pulsed interleaved excitation holds several pulses.** The blind estimate describes the
  highest one, names the others, and takes the decay of an earlier pulse beneath it into account.
* **A step in the start values can end in another minimum**, most of all for two rotations and for
  anomalous diffusion. Look at chi2r and the residuals, not only at the parameters.

# Not covered

* Structure-based FRET, TICS and iMSD through the program.
* Rates of three and more states in three-colour PDA: they come out too fast by some tens of percent,
  see [Known issues](../references/known-issues.md). The window says so beside the rates.
* The last point of the data is in no fit: the range ends before `xmax`, and `xmax` ends at the last
  index. See [Known issues](../references/known-issues.md).
* Tools that read photons do not all apply the lookup table of the active detector setup: the TCSPC
  reader and the correlator do, the pixel fits, the phasor and the filter calculator do not.
* Real measurements: everything here is simulated.
* Windows. The paths ran on Linux; the program on macOS was only used by hand.
