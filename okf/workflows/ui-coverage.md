---
type: Playbook
title: UI coverage before the prerelease
description: Which window, control, computation and guide was exercised, with what result, what was fixed and what is left; how to run it again.
tags: [testing, ui, e2e, release]
timestamp: '2026-12-28T00:00:00Z'
---

# What this page answers

"Everything in the UI was tested" -- by whom, how, and what was left out. Each table row is written
by `test/e2e/coverage_table.py` from the results of the sweeps; the last column is written by hand.

# Not covered

* **Instruments.** The acquisition window ran on its simulator only. No laser, camera, scanner,
  shutter or photon counter was opened.
* **Network.** Zenodo upload and token test, the spectra download, the updater's download, the
  MMFDB server's own pages (only the disconnected state) and the quenching stages that fetch data.
* **FRET docking.** The IMP.bff at hand had no docking engine; the tool was opened, clicked and its
  refusal read, no docking was computed. For the picture of guide 88 the window was run once with
  a complete IMP build (28 December: **Load example**, Runs 3, Iterations 60, **Run**; three
  results, scores 40.8, 123.6 and 175.9). The other operations (refine, screen, score), the
  method mc and the tabs *Score* and *Structure* were not tried.
* **Long computations.** The quenching estimator's Bayesian run and the MCTS of the FCS kinetics
  model were started, not run to the end.
* **Windows.** Linux (home, Mesa's software adapter, virtual display) and macOS (offscreen) only.
* **Languages.** The click test in German and French covers the tools named `lang_de-*` and
  `lang_fr-*` in the sweep, not every tool.
* **Judged by eye** were the pictures of all tools at 1280x800 in the dark theme (see *As a new user*);
  the burst, ALEX and FCS workflows step by step; the light theme for the main window, the settings, the
  burst workflow and the 25 most used tools; a large screen (1920x1080) for the main window and the
  settings. The numbers a tool shows were not checked there. Undo, the order of the Tab key and remembered
  sizes were tried in six tools only.

# Guides to their end (28 December 2026)

All 126 tools with a guided tour, and 11 windows that only open inside a tool or a workflow, were
walked from the first step to the last on Linux (`test_guided_tour_reaches_its_last_step`): the test
does what each step asks, loads the example, types the value the step names, waits for the result and
takes a picture of every step.

* All 137 can be finished with the interface branch merged. The 39 tools with tabs were walked a
  second time with the other tabs in front (`CHISURF_TOUR_TABS=other`): six tours lost their
  control that way; the tour now looks behind the tabs.
* The faults found: steps that waited for something already done, controls that exist only in
  Advanced or after another choice, choices the text left open although the next steps need one
  (the measurement type and the mode of `acq`), tools without data of their own to try, and one
  example described with numbers it does not have (`acq`: 0.25 and 0.75, not 0.2 and 0.8).
* A measurement that runs until the user presses Stop is watched for 25 s and stopped by the tour
  itself. A tour that starts such a run needs a step that ends it.
* The test also refuses a card that names another step than the one that is open, a card whose text is
  cut, and a frame around the legend instead of the plot.
* On a busy server the limits need air: `CHISURF_E2E_TIMEOUT=600`. The longest example is ebFRET's.
  `quenching_estimator.analysis` is walked with few searches and a stand-in for its site tables
  (`short_quenching_analysis`): the quick preset takes about 20 minutes. Its real numbers are the
  matter of `test_male_reproduction.py`.
* What the test does not see: whether the text is right. The numbers a text gives for its
  example have to be compared with the picture of the step; `acq` was wrong and nothing failed.

The rules of a tour are in
[Help buttons and guided tours](../subsystems/gui-help-and-guides.md).

# How it was run

| Sweep | What it does | Command |
|---|---|---|
| Click | Opens every tool in its own process and home folder, hands it workspace data, presses every safe control, opens every tab, choice and context menu, follows the guide through its introduction and the first step that waits for a real action, checks that the tool comes to rest | `pytest -m "e2e and not slow" test/e2e/test_click_all_plugins.py` |
| Compute | The same tools: loads the example and presses what computes, waits for the result, records texts that are cut | `CHISURF_E2E_MATRIX=compute pytest -m "e2e and not slow" test/e2e/test_click_all_plugins.py -k real_use` |
| Model editors | Opens a fit of each catalogued model in the main window, presses every control of its editor, fits, removes the fit | `pytest -m slow test/gui/test_model_editors_all_models.py` |
| Release scenario | Example data to burst search, MLE, H2MM, FCS, ndX, project autosave and reload, in the main window | `pytest test/e2e/test_release_scenario.py` |
| Journeys | Photons dropped on the window to bursts, decay, fit, FCS, images, acquisition on the simulator | `pytest -m "e2e or slow" test/e2e/test_workspace_journeys.py test/e2e/test_acq_journeys.py test/e2e/test_pto_journeys.py` |

Write the tables again after a sweep:

```bash
python test/e2e/coverage_table.py okf/workflows/ui-coverage.md \
    --click <CHISURF_E2E_DIR of the click sweep> --compute <of the compute sweep> \
    --editors <CHISURF_MODEL_EDITORS_DIR>
```

# Tools

*Clicked* counts the controls pressed by the click sweep. *Computed* names the actions of the compute sweep that ran to a result. *Result* is click / compute.

<!-- tools:start -->
| Tool | Opened | Clicked | Computed | Guide | Result | Found, fixed, left |
|---|---|---|---|---|---|---|
| `about` | yes | 1 | 1: 📖 Guide | first 2 steps | passed / passed |  |
| `accurate_fret` | yes, 7 pages | 35 | 4: configure detector setup, Plot, Add, Auto-detect | first 8 steps | passed / passed | Stop was enabled at rest: fixed (56525b99c) |
| `acq` | yes | 14 | 0 | first 3 steps | passed / passed | Tooltips added (7e98d6d34); the laser's Use button was cut at 800x600 (8ba24af15). No instrument was used: simulator only |
| `agent` | yes | 3 | 0 | none by design | passed / passed | No guide on purpose; `gui/guide.json` and `help.md` in the plugin are orphaned (left) |
| `ai_settings` | yes | 16 | 1: ♻ Reset | first 4 steps | passed / passed |  |
| `alex_suite` | yes, 31 pages | 40 | 22: 🧪 Load example, Import now, Run remaining, 🧹 Clean up, Next, Plot, +15 | first 3 steps | passed / passed | Status said "Unknown panel: mle" once bursts were found: fixed (b5ae0f2c7). **Detect alternation and convert** after a search emptied the container with all its bursts: fixed (db35dc124). Compute variant run alone: passed |
| `batch_analysis` | yes, 6 pages | 9 | 5: Next, 🧪 Load example, Refresh, Refresh fits, Run batch | first 3 steps | passed / passed |  |
| `bid_to_analysis` | yes, 4 pages | 35 | 5: 🧪 Load example, Plot, Process, Add, Auto-detect | first 3 steps | passed / passed |  |
| `boarding` | yes, 12 pages | 47 | 6: Next, Refresh, Create missing files, Plot, Add, Auto-detect | first 2 steps | passed / passed |  |
| `breakout` | yes | 1 | 2: 🔁 Restart, 📖 Guide | first 2 steps | passed / passed |  |
| `burst_2cde` | yes | 8 | 2: ▶ Run, 🔁 Restart | first 3 steps | passed / passed |  |
| `burst_analysis` | yes, 6 pages | 41 | 4: 🧪 Load example, Run remaining, Fit this decay, Next | first 3 steps | passed / passed | Steps open in order. The demo simulation takes most of the click test's 120 s on a loaded machine |
| `burst_background` | yes, 4 pages | 31 | 5: Use selected, Detector setup, Plot, Add, Auto-detect | first 5 steps | passed / passed | File names overlapped, Stop enabled at rest: fixed (c7a02337a) |
| `burst_browser` | yes | 10 | 0 | first 2 steps | passed / passed | Axis title "Number of Photons (red)" cut in a narrow plot (left) |
| `burst_bva` | yes, 7 pages | 39 | 5: ▶ Run, 🔁 Restart, Plot, Add, Auto-detect | first 3 steps | passed / passed |  |
| `burst_cleanup` | yes | 10 | 1: 🧹 Clean up | first 5 steps | passed / passed | Guide stopped after the run was picked: fixed (94e1385bb) |
| `burst_ebfret` | yes | 11 | 1: 🧪 Load example | first 3 steps | passed / failed | Compute variant: the example is analysed for longer than the 90 s the sweep waits; Stop works |
| `burst_fcs_correlator` | yes | 9 | 4: 🧪 Load example, Run FCS, Add pair, Show JSON | first 3 steps | passed / passed | "No fitted diffusion times" cut in a narrow plot (left) |
| `burst_fusion` | yes, 6 pages | 20 | 3: 🧪 Load example, 🚀 Run (Fuse), 🔄 Estimate | first 3 steps | passed / passed |  |
| `burst_gs` | yes | 23 | 1: ▶ Fit Kinetics | first 3 steps | passed / passed |  |
| `burst_h2mm` | yes | 15 | 3: Run H2MM, 🔁 Restart, LL scan | first 3 steps | passed / passed |  |
| `burst_irf_bg` | yes, 4 pages | 31 | 5: Use selected, Detector setup, Plot, Add, Auto-detect | first 6 steps | passed / passed |  |
| `burst_mle_analysis` | yes | 10 | 6: 🧪 Load example, 1. Auto IRF/background, Fit this decay, Optimize settings, 2. Fit bursts, 🔁 Restart | first 3 steps | passed / passed |  |
| `burst_selection` | yes, 4 pages | 21 | 5: Plot, Auto range, Fit GMM, Add, Auto-detect | first 3 steps | passed / passed | Refused the photon stream of a dropped `.pto`: fixed (7b81c3c8c). A decay took other bursts than the histogram showed after the fallback to Duration: fixed (c1a77b7bd) |
| `burst_variance` | yes, 7 pages | 29 | 1: ▶ Run variance analysis | first 3 steps | passed / passed | Guide stopped after the run was picked: fixed (94e1385bb) |
| `chimol` | yes | 3 | 1: 🧪 Load example | first 3 steps | passed / passed |  |
| `clsm` | yes | 52 | 5: 🧪 Load example, Build CLSM, Add representation, Reset view, Compute decay | first 3 steps | passed / passed |  |
| `clsm_generator` | yes | 14 | 3: 🧪 Load example, Reset view, Generate | first 2 steps | passed / passed |  |
| `code_editor` | yes, 2 pages | 40 | 1: ▶ Run | first 3 steps | passed / passed |  |
| `excitation_windows` | yes | 4 | 3: 🧪 Load example, 🔍 Detect, Use detected windows | first 2 steps | passed / passed |  |
| `f_test` | yes | 13 | 1: 🧪 Load example | first 3 steps | passed / passed |  |
| `fcs-lfcs-sim` | yes | 11 | 1: Simulate + Correlate | first 7 steps | passed / passed | Had no Stop: fixed (c35e51721) |
| `fcs_calculator` | yes | 17 | 1: Apply Dref | first 4 steps | passed / passed |  |
| `fcs_channel_preset` | yes | 6 | 0 | to the end (4 steps) | passed / passed |  |
| `fcs_correlator` | yes, 4 pages | 53 | 5: 🧪 Load example, Run remaining, 🚀 Add to ChiSurf, Next, Correlate | first 3 steps | passed / passed |  |
| `fcs_filter_calculator` | yes | 16 | 9: 🧪 Load example, Auto-fit, Compute filters, From correlator, Add lifetime, Add spectrum, +3 | first 3 steps | passed / passed | Legend names longer than the plot: fixed (bc14387ab) |
| `fcs_merger` | yes | 6 | 2: 🧪 Load example, 🚀 Add to ChiSurf | first 3 steps | passed / passed |  |
| `fcs_saturation` | yes | 17 | 1: Compute | first 3 steps | passed / passed |  |
| `flc-2d` | yes | 33 | 3: 🧪 Load example, ▶ Run, Reset view | first 3 steps | passed / passed | Load example froze the window: fixed (7c3f295ff) |
| `formats` | yes | 9 | 1: Use selected | first 8 steps | passed / passed |  |
| `fret_calculator` | yes, 2 pages | 21 | 0 | first 2 steps | passed / passed |  |
| `fret_check` | yes | 4 | 2: 🧪 Load example, Analyse | first 3 steps | passed / passed |  |
| `fret_docking` | yes, 2 pages | 43 | 2: 🧪 Load example, ▶ Run | first 3 steps | passed / passed | Needs an IMP.bff with the docking engine: the standalone build has none and the tool shows "RuntimeError: this IMP.bff has no docking engine" (left: a sentence without the class name). Docking itself was not computed here |
| `fret_line` | yes | 10 | 3: 🧪 Load example, Apply dye pair, Add FRET line | first 3 steps | passed / passed |  |
| `globalview` | yes | 8 | 6: Refresh, Link, Unlink, Fit view, ❓ Help, 📖 Guide | first 3 steps | passed / passed |  |
| `help` | yes, 1 pages | 19 | 2: Next, Reset zoom | first 3 steps | passed / passed |  |
| `hmm` | yes | 10 | 3: 🧪 Load example, Fit, Scan states | first 3 steps | passed / passed |  |
| `hydropro` | yes | 26 | 3: 🧪 Load example, ▶ Run, Executable… | first 3 steps | passed / passed | First sweep pressed Run with the user's own HOME and overwrote a demo job; every worker has its own HOME since 29c6c3eb5 |
| `imaging_tools` | yes, 14 pages | 409 | 24: 🧪 Load example, Reset view, Select all, Run remaining, Next, Measure, +16 | first 4 steps | passed / passed | 17 tools in one window, about 650 controls: the slowest click test (105 s on CI) |
| `img_calibration` | yes | 3 | 1: Refresh | first 3 steps | passed / passed | Text above the editor was cut to one line: fixed (3ef8d2955) |
| `img_coloc` | yes | 73 | 3: 🧪 Load example, ▶ Run, Estimate background | first 3 steps | passed / passed | More dock tabs than fit their captions (left) |
| `img_drift` | yes | 6 | 2: 🧪 Load example, Measure | first 3 steps | passed / passed |  |
| `img_flow` | yes | 16 | 1: 🧪 Load example | first 3 steps | passed / passed | Had no Stop: fixed (fb8aecf9f) |
| `img_frc` | yes | 19 | 3: 🧪 Load example, Measure, Reset view | first 3 steps | passed / passed | Load example froze the window: fixed (7c3f295ff). The x label was cut and named two units: fixed (bc14387ab) |
| `img_pixel_intensity` | yes | 2 | 4: 🧪 Load example, ▶ Run, Create imaging HDF5, Reset view | first 3 steps | passed / passed |  |
| `img_pixel_micro_time` | yes | 3 | 4: 🧪 Load example, ▶ Run, Add mean micro-time to HDF5, Reset view | first 3 steps | passed / passed |  |
| `img_pixel_mle` | yes, 2 pages | 27 | 1: 🧪 Load example | first 3 steps | passed / passed |  |
| `img_pixel_nb` | yes | 58 | 4: 🧪 Load example, ▶ Run, Add N&B to HDF5, Reset view | first 3 steps | passed / passed | Compute variant: run alone: passed (24 s) |
| `img_pixel_phasor` | yes | 41 | 4: 🧪 Load example, ▶ Run, Reset view, +1 | first 3 steps | passed / passed | More dock tabs than fit their captions (left) |
| `img_tracking` | yes | 31 | 2: 🧪 Load example, Reset view | first 3 steps | passed / passed | Stop enabled while nothing plays: fixed (65dfe5a66) |
| `intensity_trace` | yes | 41 | 2: 🧪 Load example, Processing | first 3 steps | passed / passed |  |
| `irf_estimator` | yes | 15 | 2: 🧪 Load example, 🔮 Estimate IRF | first 4 steps | passed / passed | "w.res." stayed English: fixed (7bf606575). The estimate was wrong on its own example (one lifetime, 1.106 ns, chi2r 262): new estimate gives 1.13 and 3.99 ns, chi2r 1.12; true 1.1 and 3.9 ns (897843d15, adaa7a571) |
| `kappa2_dist` | yes | 12 | 2: 🧪 Load example, Compute | first 3 steps | passed / passed |  |
| `burst_folder_export` | yes | 12 | 2: 🧪 Load example, Refresh | first 3 steps | passed / passed |  |
| `lightpath_simulator` | yes, 5 pages | 31 | 4: Add to Graph, Reset to Default, Fit, Calculate Emission Intensity | first 3 steps | passed / passed |  |
| `lltf` | yes, 5 pages | 24 | 2: 🧪 Load example, ▶ Fit | first 3 steps | passed / passed |  |
| `maxent_decay` | yes | 32 | 4: 🧪 Load example, Run MEM, Sample, Refresh | first 3 steps | passed / passed | Compute variant: run alone with a long limit: passed (84 s) |
| `metadata_editor` | yes | 7 | 2: Add entry, Apply | first 3 steps | passed / passed |  |
| `mfd_prepare` | yes | 2 | 0 | first 3 steps | passed / passed | Guide stopped when no run was picked: the sweep now offers one |
| `microtime_histogram` | yes, 1 pages | 27 | 2: 🧪 Load example, ▶ Compute | first 3 steps | passed / passed |  |
| `microtime_shifter` | yes, 1 pages | 21 | 2: 🧪 Load example, ⚡ Auto align | first 3 steps | passed / passed |  |
| `minesweeper` | yes | 1 | 2: 🔁 Restart, 📖 Guide | first 2 steps | passed / passed |  |
| `mmfdb_admin` | yes, 24 pages | 48 | 2: Refresh, Next | first 4 steps | passed / passed | Without a server: only the disconnected state was tested |
| `model_manager` | yes | 7 | 1: Rescan | first 3 steps | passed / passed | Descriptions showed markup: fixed (925bae6a0) |
| `ndxplorer` | yes | 52 | 5: Contrast, Update, Data, Cluster, ▶ Run | first 3 steps | passed / passed |  |
| `number_quest` | yes | 1 | 2: 🔁 Restart, 📖 Guide | first 2 steps | passed / passed |  |
| `pch` | yes | 8 | 3: 🧪 Load example, Compute PCH, Fit Model | first 3 steps | passed / passed |  |
| `pda_histogram` | yes | 16 | 0 | first 8 steps | passed / passed | Guide stopped where no detector setup is saved: fixed (04904b754) |
| `phasor_calculator` | yes | 26 | 0 | first 3 steps | passed / passed |  |
| `photon_table` | yes | 10 | 2: 🧪 Load example, Next | first 3 steps | passed / passed |  |
| `plot_settings` | yes | 32 | 1: Reset to defaults | first 3 steps | passed / passed |  |
| `plugin_check` | yes | 7 | 1: Refresh | first 4 steps | passed / passed |  |
| `plugin_manager` | yes | 14 | 1: Rescan | first 3 steps | passed / passed |  |
| `pong` | yes | 1 | 2: 🔁 Restart, 📖 Guide | first 2 steps | passed / passed |  |
| `project_browser` | yes | 7 | 2: Import Project, Refresh | first 3 steps | passed / passed |  |
| `project_data` | yes | 7 | 4: 🧪 Load example, Search in folder…, Search MMFDB, Make self-contained | first 3 steps | passed / passed |  |
| `psf_calculator` | yes | 17 | 0 | first 3 steps | passed / passed | A new volume takes about 13 s on a busy machine; the sweep now waits for a running job (3e459c449) |
| `psf_determination` | yes, 3 pages | 20 | 5: 🧪 Load example, Detect, Fit selected, Fit all, Reset view | first 3 steps | passed / passed |  |
| `pto_inspector` | yes | 7 | 2: 🧪 Load example, Fit graph | first 3 steps | passed / passed |  |
| `ptu_alex_creator` | yes | 10 | 3: 🧪 Load example, Re-detect, Detect period | first 3 steps | passed / passed |  |
| `python_terminal` | yes | 8 | 2: Split ⇥, Split ⇣ | first 3 steps | passed / passed |  |
| `quenching_estimator` | yes, 6 pages | 27 | 4: Analysis, 🧪 Load example, ▶ Run, Build site tables | first 3 steps | passed / failed | Real run longer than 90 s, stages need the internet: not computed to the end. The link search "fps" gives about 1.4 % other rms than "fast" (left) |
| `region_mle` | yes, 2 pages | 68 | 4: 🧪 Load example, Preview, Reset view, ▶ Run | first 3 steps | passed / passed | Load example froze the window: fixed (7c3f295ff) |
| `rics_precision` | yes | 22 | 1: Predict | first 3 steps | passed / passed |  |
| `setup` | yes, 23 pages | 188 | 16: Next, Refresh, Reset to defaults, Apply, Reset styles, Reset files, +9 | first 2 steps | passed / passed |  |
| `setup_channel_definition` | yes, 4 pages | 30 | 3: Plot, Add, Auto-detect | first 4 steps | passed / passed | A dialog placed on half pixels redraws forever (left, emtk `emtk/dialog_window.py`, `_place`) |
| `spectra_downloader` | yes, 2 pages | 13 | 3: Refresh, Next, Add all to MMFDB | first 3 steps | passed / passed |  |
| `spot_finder` | yes | 63 | 6: 🧪 Load example, Preview, Reset view, Detect, Run, Region measurements | first 3 steps | passed / passed |  |
| `style_manager` | yes | 13 | 5: Apply, Reset styles, Reset files, Button, Hover me | first 4 steps | passed / passed |  |
| `switch_user` | yes | 6 | 0 | first 3 steps | passed / passed |  |
| `synthetic_decay` | yes | 20 | 4: Generate, Fit group, Add | to the end (7 steps) | passed / passed |  |
| `table_viewer` | yes | 2 | 0 | to the end (4 steps) | passed / passed |  |
| `terminal` | yes | 7 | 2: Split ⇥, Split ⇣ | first 3 steps | passed / passed |  |
| `tetris` | yes | 1 | 2: 🔁 Restart, 📖 Guide | first 2 steps | passed / passed |  |
| `tr_anisotropy` | yes, 6 pages | 32 | 3: 🧪 Load example, Next, Add component | first 3 steps | passed / passed |  |
| `trace_browser` | yes, 4 pages | 15 | 5: 🧪 Load example, ← Select setup, Plot, Add, Auto-detect | first 3 steps | passed / passed |  |
| `traj_align` | yes | 8 | 1: 🧪 Load example | first 3 steps | passed / passed |  |
| `traj_convert` | yes | 15 | 2: 🧪 Load example, ▶ Convert | first 3 steps | passed / passed |  |
| `traj_energy_calculator` | yes | 18 | 3: 🧪 Load example, Add, Process | first 3 steps | passed / passed |  |
| `traj_fret` | yes | 28 | 2: 🧪 Load example, ▶ Process trajectory | first 3 steps | passed / passed |  |
| `traj_join` | yes | 12 | 1: 🧪 Load example | first 3 steps | passed / passed |  |
| `traj_remove_clashes` | yes | 9 | 1: 🧪 Load example | first 3 steps | passed / passed |  |
| `traj_rotate_translate` | yes | 19 | 1: 🧪 Load example | first 3 steps | passed / passed |  |
| `traj_save_topology` | yes | 6 | 1: 🧪 Load example | first 3 steps | passed / passed |  |
| `tttr_audifier` | yes | 6 | 2: 🧪 Load example, Update | first 3 steps | passed / passed |  |
| `tttr_count_rate_analysis` | yes, 5 pages | 36 | 5: 🧪 Load example, Calculate, Plot, Add, Auto-detect | first 3 steps | passed / passed |  |
| `tttr_header_edit` | yes | 40 | 2: 🧪 Load example, ➕ Add | first 3 steps | passed / passed |  |
| `tttr_image_browser` | yes, 6 pages | 45 | 6: 🧪 Load example, Reset view, Select all, Plot, Add, Auto-detect | first 3 steps | passed / passed |  |
| `tttr_lut_tools` | yes | 19 | 3: 🧪 Load example, Add all channels to setup, Auto-detect region | first 3 steps | passed / passed | `lut_compute.view.json` holds four objects with duplicate keys (left) |
| `tttr_splitter` | yes | 17 | 2: 🧪 Load example, Split | first 3 steps | passed / passed |  |
| `tttr_time_windows` | yes, 1 pages | 10 | 2: 🧪 Load example, Process | first 3 steps | passed / passed |  |
| `tttr_to_pto` | yes | 4 | 2: 🧪 Load example, Use selected | first 2 steps | passed / passed |  |
| `updater` | yes | 2 | 0 | first 3 steps | passed / passed |  |
| `user_editor` | yes | 16 | 1: 🧪 Load example | first 3 steps | passed / passed |  |
| `vv_vh_anisotropy` | yes | 10 | 1: 🧪 Load example | first 3 steps | passed / passed |  |
| `vv_vh_g_factor` | yes | 13 | 1: 🧪 Load example | first 3 steps | passed / passed |  |
| `zenodo_deposit` | yes, 2 pages | 8 | 0 | first 2 steps | passed / passed | No network: upload and token test not run |
<!-- tools:end -->

# Model editors

<!-- editors:start -->
| Model | Fits opened | Controls pressed | Fit run | Result | Found, fixed, left |
|---|---|---|---|---|---|
| `tcspc_polarized` | 1 | 13: MCTS, Sample, ⚙, auto, …, Local first, +5 | 1 of 1 | passed |  |
| `tcspc_mixture` | 3 | 39: MCTS, Sample, ⚙, auto, …, Local first, +5 | 3 of 3 | passed |  |
| `tcspc_fret_gaussian` | 1 | 13: MCTS, Sample, ⚙, auto, …, Local first, +5 | 1 of 1 | passed |  |
| `tcspc_fret_discrete` | 1 | 13: MCTS, Sample, ⚙, auto, …, Local first, +5 | 1 of 1 | passed |  |
| `tcspc_fret_worm_like_chain` | 1 | 13: MCTS, Sample, ⚙, auto, …, Local first, +5 | 1 of 1 | passed |  |
| `tcspc_fret_saw_nu` | 1 | 13: MCTS, Sample, ⚙, auto, …, Local first, +5 | 1 of 1 | passed |  |
| `tcspc_fret_ising_chain` | 1 | 13: MCTS, Sample, ⚙, auto, …, Local first, +5 | 1 of 1 | passed |  |
| `tcspc_pddem` | 1 | 13: MCTS, Sample, ⚙, auto, …, Local first, +5 | 1 of 1 | passed |  |
| `tcspc_fret_acceptor_density` | 1 | 13: MCTS, Sample, ⚙, auto, …, Local first, +5 | 1 of 1 | passed |  |
| `ParseDecayModel` | 1 | 12: MCTS, Sample, ⚙, auto, …, Local first, +5 | 1 of 1 | passed |  |
| `FRETStructure` | 1 | 13: MCTS, Sample, ⚙, auto, …, Local first, +5 | 1 of 1 | passed |  |
| `tcspc_maxent_lifetime` | 1 | 12: MCTS, Sample, ⚙, auto, …, Local first, +5 | 1 of 1 | passed |  |
| `tcspc_maxent_fret` | 1 | 12: MCTS, Sample, ⚙, auto, …, Local first, +5 | 1 of 1 | passed |  |
| `AcquisitionModel` | 1 | 6: Sample, ⚙, auto, …, Local first, Search fit settings | 1 of 1 | passed |  |
| `ParseStoppedFlowModel` | 1 | 7: MCTS, Sample, ⚙, auto, …, Local first, +1 | 1 of 1 | passed |  |
| `ReactionModel` | 1 | 11: MCTS, Sample, ⚙, auto, …, Local first, +5 | 1 of 1 | passed |  |
| `Pda2cSimpleModel` | 1 | 10: MCTS, Sample, ⚙, auto, …, Local first, +4 | 1 of 1 | passed |  |
| `Pda2cGaussianDistanceModel` | 1 | 9: MCTS, Sample, ⚙, auto, …, Local first, +3 | 1 of 1 | passed | Limited width was not saved, so recording failed: fixed (b8061fa26) |
| `Pda2cSawNuModel` | 1 | 7: MCTS, Sample, ⚙, auto, …, Local first, +1 | 1 of 1 | passed |  |
| `Pda2cDynamicTwoStateModel` | 1 | 7: MCTS, Sample, ⚙, auto, …, Local first, +1 | 1 of 1 | passed |  |
| `Pda2cDynamicNStateModel` | 1 | 7: MCTS, Sample, ⚙, auto, …, Local first, +1 | 1 of 1 | passed |  |
| `Pda2cAnisotropyModel` | 1 | 8: MCTS, Sample, ⚙, auto, …, Local first, +2 | 1 of 1 | passed | An added species was not saved, so recording failed: fixed (b8061fa26) |
| `Pda3cModel` | 1 | 9: MCTS, Sample, ⚙, auto, …, Local first, +2 | 1 of 1 | passed | The demo has fewer data points than parameters: the fit is refused with that reason |
| `DeerGaussianModel` | 1 | 8: MCTS, Sample, ⚙, auto, …, Local first, +2 | 1 of 1 | passed |  |
| `DeerRiceModel` | 1 | 7: MCTS, Sample, ⚙, auto, …, Local first, +1 | 1 of 1 | passed |  |
| `DeerTikhonovModel` | 1 | 7: MCTS, Sample, ⚙, auto, …, Local first, +1 | 1 of 1 | passed |  |
| `DeerMaxEntModel` | 1 | 7: MCTS, Sample, ⚙, auto, …, Local first, +1 | 1 of 1 | passed |  |
| `ParseFCSModel` | 1 | 7: MCTS, Sample, ⚙, auto, …, Local first, +1 | 1 of 1 | passed |  |
| `DyeShapeFCSModel` | 1 | 7: MCTS, Sample, ⚙, auto, …, Local first, +1 | 1 of 1 | passed |  |
| `MdfFCSModel` | 1 | 7: MCTS, Sample, ⚙, auto, …, Local first, +1 | 1 of 1 | passed |  |
| `GeneralFCSModel` | 1 | 10: MCTS, Sample, ⚙, auto, …, Local first, +4 | 1 of 1 | passed |  |
| `FCSKineticsModel` | 0 | 0:  | 0 of 0 | 1 errors | MCTS still searched after 90 s (not judged); every control before it passed |
| `MaxEntFCSModel` | 1 | 8: Sample, ⚙, auto, …, Local first, Search fit settings, +2 | 1 of 1 | passed | The corner button failed: fixed (cccbeb822) |
| `MaxEntRHModel` | 1 | 6: Sample, ⚙, auto, …, Local first, Search fit settings | 1 of 1 | passed |  |
| `ParsePCFModel` | 1 | 7: MCTS, Sample, ⚙, auto, …, Local first, +1 | 1 of 1 | passed |  |
| `ImageCorrelationModel` | 1 | 7: MCTS, Sample, ⚙, auto, …, Local first, +1 | 1 of 1 | passed |  |
| `IcsGaussian2DModel` | 1 | 7: MCTS, Sample, ⚙, auto, …, Local first, +1 | 1 of 1 | passed |  |
| `Mfd2DModel` | 1 | 9: MCTS, Sample, ⚙, auto, …, Local first, +3 | 1 of 1 | passed | A state added in the table left the rate matrix at two states, so recording failed: fixed (e8e2436bb). Passed on a laptop afterwards; on the loaded server the fit was still busy after 240 s |
| `PchMultiComponentModel` | 1 | 8: MCTS, Sample, ⚙, auto, …, Local first, +2 | 1 of 1 | passed |  |
| `FidaModel` | 1 | 7: MCTS, Sample, ⚙, auto, …, Local first, +1 | 1 of 1 | passed |  |
| `ProteinMCModel` | 1 | 7: Sample, ⚙, auto, …, Local first, Search fit settings, +1 | 0 of 1 | passed |  |
| `GlobalFitModel` | 3 | 23: MCTS, Sample, ⚙, auto, …, Local first, +2 | 3 of 3 | passed | Removing a linked fit made every later recording fail: fixed (97829d8b9) |
| `ParameterTransformModel` | 2 | 17: MCTS, Sample, ⚙, auto, …, Local first, +4 | 1 of 2 | passed | No data of its own: the fit is refused with that reason |
<!-- editors:end -->

# The main window itself

| Part | How it was exercised | Result |
|---|---|---|
| Menus, docks, layout, View > Start, close and delete questions | shell tests in `test/native_emtk/test_emtk_shell_*.py`, `test/gui` | passed; closing a project lost its docks and View > Start did nothing: fixed (595c32603) |
| Read-data forms of every experiment | the model editor sweep reads each model's sample data through them | passed |
| Plot pages of the fit window | drawn by the model editor sweep for each fit | passed; w.res. and a.corr. stayed English: fixed (7bf606575) |
| Fit: run, range, IRF, background, L-curve, MCTS, sampling, link, remove | model editor sweep, `test/server/test_model_sections_service.py` | plain fits refused an IRF: fixed (a2eb11b33); a removed fit left links behind and no change was recorded any more: fixed (97829d8b9); the L-curve's corner button failed: fixed (cccbeb822) |
| Project: record, autosave, save, reload | release scenario, journeys, `test/project` | limited width and added species of PDA models were not saved: fixed (b8061fa26) |
| Drop of photon files and containers | workspace and container journeys | Burst Selection refused the photons of a dropped `.pto`: fixed (7b81c3c8c); the burst run of a `.pto` got no row in the workspace: fixed (36a8cedce) |

# As a new user

On 28 December every tool was looked at in pictures: just opened, with workspace data, with its example,
after its computing buttons (the compute sweep keeps them). The question was not "does it work" but
"would a person who has a task and has not seen the tool know what to do". What came up in many tools
became a shared helper and a rule, so that a new tool gets it without thinking of it:

| What stopped a new user | Now | Kept by |
|---|---|---|
| Help, Guide and the example stood somewhere else in every tool, or twice | first row of every tool, once | `emtk_layout.tool_header`, rules `header`, `twice` |
| Run could be pressed without data and answered with an error, or with nothing | greyed, and the tooltip says what it still needs | `emtk_layout.explain_greyed`, rule `silent` |
| Stop could be pressed while nothing ran; long jobs had none | greyed at rest; the busy card offers one | rules `stop at rest`, `no stop` |
| An empty plot said nothing | the hint what to do stands in the plot | `emtk_layout.plot_hint` |
| "ValueError: ..." as a message | a sentence; the class only for a mistake in the program | `core/support/messages.py`, rule `exception` |
| Whole folder paths in status lines, tables and logs | the name; the path is the tooltip | `path_line`, `short_paths`, rule `path` |
| Units missing, or written in two ways | in round brackets in the label | `test/test_view_spec_labels.py` |
| Load example, and the window still asked for data | the example is what the tool shows | rule `empty example` |
| A guide waited for a press on a button that was greyed, so it could not be continued | the card says that the control takes no click now, and *Next* opens (`help_guide.py`, `_refused`) | `test_guided_tour_translation.py`, the click test of each tool |
| Steps of a workflow without a check mark although their result was there (Accurate FRET, Kinetics, Burst FCS, Background, IRF) | `step_done` asks the step's own model for its result | `test_rail_grip.py` |

The rules are described in `test/e2e/usability_rules.py`. `stop at rest`, `exception` and `empty example`
fail the sweep; the others are listed in its results (`usability`) for a person to look at.

What the pictures showed that no test had noticed:

| What a user saw | Commit |
|---|---|
| Imaging Tools: the example and every PTU image were "not a photon file", because the unsaved setup says SPC-130; read with that format a PTU file gave photons nobody measured, without an error | 7b743090d |
| Imaging Tools: a picked image went back and forth between the Browser and the collection until Python's recursion limit | 7b743090d |
| Burst Analysis with a setup of one colour (its own example): 2CDE ran on channels 1 and 9, which the setup does not name, and stored the values; kinetics kept the same channels, H2MM took the donor twice | e3e7824d3 |
| No measurement could be added to a burst workflow while the configured MMFDB database was absent | 38843d1ec |
| ALEX creator: a PTU file declared as SPC-130 was read as such, and an .spc output got the PTU header | 2b7fbc299 |
| ebFRET computed only while the mouse moved | 622763417 |
| TTTR time windows accepted a folder named "None" | 09f17ec60 |
| The fit windows laid their legend on the box with the fit statistics | 0bf57c5aa |
| The 2CDE map ended at 0 and at the 99.5 % quantile while its axis went on: bursts were missing in it without a word | 8525fcf6c |
| ALEX: after the automatic analysis Fusion, Accurate FRET and the browser said "No bursts yet", because the run was no dataset of the workspace | 8525fcf6c |
| Light theme: the measured curve was white on white in the FCS filter calculator, the burst-wise FCS, the light path and the phasor calculator; yellow, cyan and light green curves and notes were hard to see in twelve more places | 0e1dc6245 |
| Micro-time shifter: the photons that come after the last bin stood all in it, a peak a hundred times as high as the decays of the example; nothing else was visible and *Auto align* went by that peak. Nine more photon-stream tools use the same generator | c7d8119ed |
| IRF estimation: the whole path of a file in a deep folder wrapped over four lines, and in a small window every caption jumped above its field | 3387e5dfa |
| LUT tools with their own example: one frame took two seconds, 110,000 dashes for the raw counts of two detectors. Noticed because the click test reached its limit of 600 s on a loaded computer | eb92f2ff8 |
| The status line showed what a library writes for its programmers ("Migrated the seeded database at ...") | 698a83747 |

# Left, with place

| What a user sees | Place |
|---|---|
| Dock captions cut where many docks share a bar (colocalization, pixel phasor) | `img_coloc`, `img_pixel_phasor` |
| Remove fit in the Analysis dock does not ask (the owner decides) | `chisurf/emtk/fit_docks.py:896` |
| LUT tools: the example is a fluorescence decay, not constant light, so *Auto-detect region* finds nothing in it; the detection asks for at least about 1000 photons per channel because it does not allow for counting noise | `tttr_lut_tools/demo.py`, `api/lut.py` `autodetect_linear_region` |
| The burst workflow numbers its steps from 0, ALEX and FCS from 1 (guides and manual name the numbers; the owner decides) | `burst_analysis/gui/native.py` |
| Micro-time histogram: the example is a spike four channels wide (3000 + 1500 photons at 32 ps), which does not look like a decay; guide, help page and guide 89 of the documentation name its numbers | `tttr/microtime_histogram/demo.py` |
| Burst properties of the ALEX example: single bursts with an efficiency of -3 or 117 (nearly no photons left after the background) set the range of the histogram and of the gates, all others stand in one bar. The range should come from the bulk of the bursts; it also decides what is selected, so it was not changed before the prerelease | `chisurf/plugins/burst/burst_browser` |
| Pixel intensity, phasor and other image tools: after *Load example* the input table still marks the row used before; the tool works on the example, as its file line says | `chisurf/core/plugin/workspace_input.py` |
| Three files in the Input list: the third row is half cut | `chisurf/core/plugin/workspace_input.py` |
| A dashed line through counts is computed dash by dash, also where the points are closer than a dash; a solid line is meant for such data until emtk draws it solid itself | emtk `implot_items.py:710` |
| LUT tools, step 2: on the logarithmic axis an empty channel is drawn at 0.0001, so four decades of the plot are empty | `tttr_lut_tools/gui/app.py` `draw_plots` |
| ALEX *Detect alternation* and *Detect period* of the ALEX creator take 6 to 8 s on a loaded computer without a Stop | `burst/alex_suite`, `tttr/ptu_alex_creator` |
| Units in square brackets in the MMFDB administration | mmfdb |
| Guide and help of the AI agent that no window opens | `chisurf/plugins/core/agent/gui/guide.json`, `help.md` |
| Spot Finder (and every image tool that outlines found regions): the legend of the image has one entry for each region, *Found 1*, *Found 2*, …; with the 151 regions of the guide's example the list runs out of the plot and is cut at its edge. One entry for all found regions, and one for all picked ones, would say the same. Seen in `docs/guides/figures/spot_finder_detection.png` | `chisurf/emtk/image_canvas.py:270` (one `plot_line` with its own name per region) |
| Spot Finder: at automatic levels the camera image of the example is nearly black, because a few bright pixels set the upper level; the spots are only seen through their outlines | `spot_finder`, the levels of `chisurf/emtk/image_canvas.py` |
| Three captions for the same step, handing a result to the Datasets workspace: **Export dataset to Workspace** (Histogram-Microtime, Burst-wise FCS), **🚀 Transfer to ChiSurf** (IRF Estimation), **🚀 Add to ChiSurf** (FCS Merger, also inside FCS Correlator). The guides name each as the tool shows it; one caption needs German and French and the three tours | `tttr/microtime_histogram/gui/histogram.view.json`, `burst/burst_fcs_correlator/gui/burst_fcs_emtk.view.json`, `fluorescence_decay/irf_estimator/gui/irf_estimator_emtk.view.json`, `fcs/fcs_merger/gui/fcs_merger_emtk.view.json` |

# Fixed after the first round

| What a user saw | Commit |
|---|---|
| The IRF estimator gave one wrong lifetime with four decimals | 897843d15, adaa7a571, ec976974f |
| Converting a recording again emptied its container: every burst run and analysis in it was lost | db35dc124 |
| The burst run of a `.pto` was not shown in the workspace, so no later tool could take it | 36a8cedce |
| `~/.chisurf` was used although `CHISURF_SETTINGS_DIR` names another folder (seven places) | adb694a22 |
| FRC axis and filter legends were cut; the FRC axis named two units | bc14387ab |
| A dialog on half a pixel redrew for good; the status said "answered None" | emtk b6800bc, d65ec91 |
| Two windows asking for the GPU at the same time ended the program (Linux) | emtk 22fb4bb |

The ten window test files that failed on `release-prep` 35d90713a all pass on 236f73ab2.

# Tests that fail for a reason of the machine

Only on the Linux server: `test_web_release.py`, `test_web_docs.py` (no tttrlib wheel for Pyodide
there), `test_chigame_audio.py` (speed, 3.7 s for 2 s), `test_emtk_psf_rotate_fps.py` (speed),
`test_adjust_shifts_needs_a_calibration_...` of the detector setup (a number field takes a double click only
when both presses are drawn within 0.4 s, `emtk/im_widgets.py` 1639: at a high load it sometimes stays closed),
`test_reference_decay.py` of the LUT tools
(4129 MB, cap 4096 MB; passes on macOS), `test_male_reproduction.py` of the quenching
estimator (`test_the_refit_on_todays_geometry` with its worker processes: 4257 MB, also when run alone), `test_desktop_render.py` `[user_editor]` (a 5 s server answer
came late) and its help document case (a fixture that is not in the repository).

# The 36 failures of CI run 51819472502

"Click every plugin (headless)" on `c71ba8127`, 2026-12-25: 36 failed, 171 passed. On the merged
branch all 36 pass on Linux with Mesa's software adapter and a virtual display, as on the runner.
None had its cause in the runner (display, fonts, adapter, permissions).

| Tests | Cause | Now |
|---|---|---|
| `agent`, `lang_fr-agent` | The AI agent has no guide on purpose | The sweep knows it |
| `formats`, `table_viewer` | No guide | Guides written on the help branch |
| `burst_2cde`, `burst_browser`, `burst_bva`, `burst_h2mm`, `burst_variance`, `tttr_to_pto`, `img_pixel_intensity`, `img_pixel_micro_time` (+ `resize`), `img_pixel_phasor` (+ `size_800x600`), `mfd_prepare` (+ `resize`), `fret_check`, `img_calibration`, `clsm_generator` | The guide waits until data was picked, and the sweep's workspace was empty or had the wrong kind | The sweep offers data of every kind the tool takes (fbe6f47df, 735fb4a4f) |
| `burst_cleanup` (+ `zoom_125`) | **Defect**: the guide did not go on after the run was picked | 94e1385bb |
| `pda_histogram` | **Defect**: the guide stopped where no detector setup is saved | 04904b754 |
| `acq` (+ `size_800x600`), `zenodo_deposit` | **Defect**: the guide could not pass a step whose control is not shown | 41d0b3611, 915aae63e; at 800x600 also a cut button, 8ba24af15 |
| `img_frc` | **Defect**: Load example froze the window until the worker's time was over | 7c3f295ff |
| `img_tracking` | **Defect**: Stop was enabled while nothing played | 65dfe5a66 |
| `lang_fr-irf_estimator` | **Defect**: "w.res." stayed English | 7bf606575 |
| `tttr_image_browser`, `fcs_filter_calculator` | The sweep's own checks: a tab's close button under an open preview, a sample on a plot's side edge | 8d7075dd7 |
| `release_scenario[mle, h2mm, run_picker, autosave, reload]` | The test named the detectors "green" and "red" and looked for an autosave file beside the project; both were changed on purpose | 930d4e532, 0207863a0 |

## Time-outs that only came from an overloaded machine

The server used here was about four times slower than the CI runner (`help` in German: 99 s against
20 s) because other work ran on it. In the last sweep of the merged branch 152 of 157 test
processes passed; `imaging_tools`, `img_flow`, `intensity_trace`, `setup` and `tttr_lut_tools` passed
the worker's limit of 120 s. Each of them passes without a limit (411, 146, 237, 172 and 75 s), and took 21 to
105 s on the runner. The first four have 280 s now. **A runner much slower than today's could still
exceed it with `imaging_tools`.** The model editors' `MCTS` of the FCS kinetics (90 s), the fit of the
2-D MFD model (240 s; passes in 168 s in all on a laptop) and its project round trip (90 s) also
ended only on the loaded server.
