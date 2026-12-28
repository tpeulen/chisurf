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
| IRF from a reference dye, blind IRF | by hand | table below |
| Buffer with its own measurement time | path | `test_a_buffer_counts_for_the_time_it_was_measured` |
| FCS from photons, gated, lifetime-filtered, two foci | path | `test_fcs_paths.py` |
| FCS from correlator files | part | readers; the units of every entry in `test_fcs_catalogue_recovery.py` |
| FLIM image from one photon file | path | `test_one_image_file.py` |
| Image series (RICS, N&B, flow, drift, tracking) | part | tests of the tools, with planted truth |
| PDA from photons, time windows and bursts | path | `test_pda_axes.py`, `test_pda_of_a_run.py` |
| Three-colour PDA | path to the counts | `test_pda_axes.py`; fit: `test_pda3c_rates.py` |
| DEER | path | `test_fit_button.py` (MaxEnt) |
| Stopped flow | - | |

# Analyses

| Analysis | Known truth | Through the program |
|---|---|---|
| Lifetimes, several components | yes | yes |
| Anisotropy, joint VV/VH fit | yes | yes |
| FRET: Gaussian, discrete, worm-like, self-avoiding, Ising chain | yes, `test_fret_views.py` | by hand |
| FRET: acceptor density | yes | by hand |
| FRET: MaxEnt distances, lifetime MaxEnt | yes | by hand |
| Parsed equation | yes | FCS yes, decay by hand |
| Structure-based FRET, PDDEM, mixture | against recorded curves | - |
| Global fit with links | yes | yes, `test_global_fit.py` |
| FCS catalogue, 76 equations | yes, every entry | yes |
| FCS MaxEnt, kinetics, dye shape, MDF | yes, in their tests | - |
| Photon counting histogram, FIDA | yes | yes |
| Phasor, pixel and region MLE, N&B | yes | phasor, pixel and region yes |
| RICS, STICS, TICS, iMSD | yes, in their tests | - |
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
| PDA, one species | E 0.2 | 0.20 on every axis | both segmentations |

The stated error bars cover the truth in 64 to 72 % of repeated simulations for decays and joint
fits. For correlation curves they do so only with at least four merged pieces; from one curve they
are too small, and the program says so.

# What a user should know

* **Neyman weights shorten decays with few counts** (3.946 instead of 4.0 ns at 10⁵ photons). The
  Poisson estimator is in the settings of TCSPC.
* **Channels that are wide against the lifetime bias the fast components.** The convolution takes a
  trapezoid per channel; the error is (u/2)·coth(u/2) - 1 with u = channel width/lifetime.
* **On the logarithmic distance axis a distribution is weighted by 1/R.** *Linear distance axis* in
  the editor gives the distribution in Å.
* **A step in the start values can end in another minimum**, most of all for two rotations and for
  anomalous diffusion. Look at chi2r and the residuals, not only at the parameters.

# Not covered

* Stopped flow, PDDEM, mixture, structure-based FRET and image correlation through the program.
* Rates of three-colour PDA: they come out up to a third too fast, see
  [Known issues](../references/known-issues.md).
* Real measurements: everything here is simulated.
* Windows. The paths ran on Linux; the program on macOS was only used by hand.
