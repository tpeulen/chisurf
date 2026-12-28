---
type: Playbook
title: Single-molecule FRET pipelines, checked against simulated photons
description: Which way from raw photons to the last export was tested, against which known truth, with what accuracy, and which combinations are not covered.
tags: [testing, burst, smfret, simulation, release]
timestamp: '2026-12-28T00:00:00Z'
---

# What this page answers

A burst analysis can start from many files, run in several windows or commands, and end in several
places. This page says which combinations make sense, which one is held by which test, and how close
to the simulated truth each number comes. The single tools have tests of their own; here only what
passes from one to the next.

Tests: `test/pipelines/` (about 3 min, and `test_burst_sweep.py`, marked slow: many seeds). `truth.py`
simulates; `Truth(...)` holds every number that must come back.

# Inputs

| Input | Tested by | Remark |
|---|---|---|
| PIE | nearly every test | 20 MHz, one detector per colour |
| µs-ALEX, macro time only | `test_us_alex_from_the_raw_file_to_the_factors` | period measured, then folded |
| cw (one laser) | `test_one_laser_calibrates_the_leakage_alone` | no S: only alpha can be found |
| polarised, four channels | `test_lifetimes_with_irf_buffer_and_reference_dye` | with buffer, water, reference dye |
| PTU, HT3, SPC-130, the photon files of phconvert, `.pto` | `test_every_format_gives_the_same_bursts` | same bursts; `.sm` has no micro time |
| three files of one measurement | `test_three_files_hold_the_bursts_of_the_whole_measurement`, `test_every_file_of_a_measurement_is_analysed` | |
| files with different clocks in one batch | `test_files_with_different_clocks_keep_their_own_times` | |
| container moved to another folder, original gone | the `run` fixture of `test_burst_paths.py` | photons and setup are in the container |
| no bursts in any file, in one of several | `test_a_search_that_finds_nothing_stops_the_workflow`, `test_a_file_without_bursts_does_not_stop_the_others`, `test_a_run_without_bursts_is_said_in_one_line` | |
| a setup with G\|G alone | `test_a_run_without_an_acceptor_detector_has_no_acceptor` | 2CDE, BVA, H2MM and the kinetics refuse it and name the missing detector; channels 1 and 9 apply only when neither a setup nor a run is given |
| 5 bursts; 30 min with 5.9 million photons | by hand, 28 Dec 2026 | every command ends; search 4 s, each later step below 4 s |

# Entry points and steps

*Compared*: a test holds the result against the simulated truth or against another path. *Run*: a
test computes and stores it, no more.

| Step | Compared | Run |
|---|---|---|
| Setup from the file | FRET check, ALEX Suite | hub |
| Search | hub, Python, FRET check, ALEX Suite | command |
| Background | command, FRET check, ALEX Suite (through the factors) | hub |
| Fusion | command | hub |
| Cleanup | - | command, ALEX Suite |
| BVA, 2CDE | command | hub, ALEX Suite |
| SVA | - | command, hub, ALEX Suite |
| Lifetimes (Burst MLE) | hub | - |
| H2MM | command | hub |
| Photon-by-photon kinetics | command | hub |
| Accurate FRET | command, hub, FRET check, ALEX Suite | - |
| Burst FCS | the controller of its window | hub |
| PDA histograms, two colours | its window | from ndXplorer |
| Recurrence, decay of a population | Python | - |

The ALEX Suite has no lifetime and no H2MM step on purpose: its micro time is the phase of the laser
alternation.

ndXplorer opens a run by its address and gives a gated population on to PDA and burst FCS
(`test_a_population_gated_in_ndx_goes_to_the_next_analysis`). Project save and reload, the export of
old formats and the sampling step are in `test/e2e/test_release_scenario.py`.

ebFRET is no step of this chain: it reads traces of immobilised molecules (`id, donor, acceptor`),
not burst runs.

# Order and repetition

`test_burst_order.py` and `test_burst_handover.py` drive the window with clicks: a second search, a
search without result, a changed setup, a fit stopped, a fit that ends while another step is open, a
window closed in the middle and opened again. The rule: **when the bursts change, every step drops
what it shows; what computes by itself computes again, what waits for a button waits.** A job that
fails must not leave the old result on screen either: a background job merges nothing when it raises,
so the step has to clear itself.

# Accuracy

Truth: alpha 0.08, delta 0.06, gamma 0.70, beta 1.30, E 0.25 and 0.75; donor-only and acceptor-only
molecules, dark counts, scattered light.

| Quantity | Result | Condition |
|---|---|---|
| gamma, 300 to 450 bursts | 0.71 ± 0.05 | mean and scatter of one measurement, 6 seeds each |
| gamma, 900 bursts | 0.685 ± 0.022 | 6 seeds |
| gamma, 1200 bursts | 0.698 ± 0.031 | 6 seeds |
| gamma, 1800 bursts | 0.693 ± 0.023 | 6 seeds, 2 molecules in the simulated box |
| alpha, delta | 0.080 to 0.087 ± 0.006, 0.059 to 0.063 ± 0.004 | the same measurements |
| E of the low state, 300 to 450 bursts | 0.245 ± 0.02 | its scatter follows gamma |
| E, 900 bursts | 0.258 ± 0.005 and 0.747 | |
| background per detector, 0.2 to 2 molecules in the box | +0 to 4 % | the strict selection, PIE, 30 to 60 s |
| ... 4 and 8 molecules | +2 to 7 %, +6 to 17 % | molecules below the burst threshold add to it |
| ... 16 molecules | +10 to 31 % | 15 % of the time is left |
| ... 40 molecules | not determined, nothing subtracted | 0.5 % of the time is left |
| the same run without background | alpha 0.095, delta 0.071 | `accurate-fret` without `--estimate-background` |
| lifetimes 4, 3 and 1 ns | 4.04, 2.99, 0.99 | polarised, with buffer, water and dye; 5 % allowed |
| ... with scattered light in the dye file | +0.06 ns | the IRF shift stops at its limit; the program says so |
| rates 500 and 1000 /s | 532 ± 17 and 1190 ± 53 | 60 s, 4 seeds |
| ... equal brightness, dilute, no background | 530 ± 24 and 1060 ± 31 | what overlapping molecules add is gone |
| static sample | about 10 /s | not zero: overlapping molecules look like exchange |
| PDA acceptor share | 0.459 (burst table 0.460) | |
| diffusion time 0.45 ms (burst FCS) | 0.448 ms | median over bursts |
| lag axis of burst FCS | slope 0.994 | against an exactly known correlation |

# What a user should know

* **alpha and delta need 20 bursts** of donor-only and acceptor-only molecules each. With fewer, the
  value that was there is kept, and the status line says so. An alpha left at 0 moves every
  efficiency: 17 donor-only bursts gave E 0.38 instead of 0.25.
* **"Not identified; retained value" is not always the starting value.** When a first round takes
  bursts for donor only and the last round does not, alpha keeps the number of the first round: with
  40 molecules in the box 0.293 (truth 0.08, start 0). The cause is in tttrlib,
  `auto_calibrate_iterate`: a round that does not identify a factor leaves it as it is.
* **With fewer than 500 bursts, gamma scatters by about 7 %** from measurement to measurement. The
  uncertainty shown is somewhat too small there (0.033 to 0.039, found 0.05).
* **At 40 MHz a 4 ns decay reaches into the delayed window.** The donor tail there counts as directly
  excited acceptor and moves gamma. At 20 MHz it does not.
* **Overlapping molecules raise exchange rates.** A static mixture is the control: its rate is the
  smallest one that means anything.

# When you write more of these tests

* Polarised decays: draw the emission times from `e^(-t/tau) (G (1 + 2 r) + 1 - r)`. Drawing an
  exponential first and splitting it by polarisation afterwards makes lifetimes 3 to 5 % too long.
* A finished job replaces the model's session: read `mle.model.session` again after each fit.
* `hub.settle()` waits for every step, also those not on screen.
* Reading a container while another thread adds an object to it can, rarely (below 1 in 1000 with
  three writers), return it without its tags. ptolib up to v0.3.2-33 freed the old metadata before
  the new index was written; from v0.3.2-34 on it is freed afterwards. The readers wait for the writer anyway,
  for containers written by older versions.

# Not covered

* PDA with three colours and the PDA reader of the main window from a burst run (it still uses fixed
  default channels).
* Real measurements: everything here is simulated. The suites of the single tools use real files.
* SPC-600 with 256 channels; windows other than Linux and macOS.
