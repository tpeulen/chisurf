---
type: Index
title: Guides — how to do it in ChiSurf
description: Step-by-step guides for the fluorescence analyses in ChiSurf.
tags: [guides, index]
---

# Guides — how to do it in ChiSurf

Step-by-step guides for the fluorescence analyses in ChiSurf. Each guide shows
**how to run the analysis in the actual user interface** and links to the
matching {doc}`concept </concepts/index>` page for the underlying theory. Figures
are real output — matplotlib plots produced by [`make_figures.py`](make_figures.py)
from synthetic data using the very functions the guide describes, and
screenshots of the real tools drawn without a display (see
[Regenerating the figures](#regenerating-the-figures)).

The guides are grouped by what you are trying to measure. If you are starting
from a raw photon file, begin with *Photon data and the burst pipeline*; if you
already have a burst list or a decay, jump straight to the analysis you need.

## Projects and session lifecycle

```{toctree}
:maxdepth: 1

saving_projects
```

## Photon data and the burst pipeline

```{toctree}
:maxdepth: 1

65_live_acquisition
12_handling_tttr_files
87_channel_definition
33_timestamps_and_bursts
13_burst_identification
116_more_samples
117_burst_sva
119_burst_variance
120_pda_histograms
118_alternation_fold
15_background_rates
22_binned_photon_traces
74_intensity_traces_and_file_tools
73_tttr_decay_and_correlation
88_microtime_shifter
37_tttr_microtime_lut
34_exporting_burst_data
35_combining_repeats
53_reusing_results
63_pto_inspector
89_microtime_histogram
94_tttr_audifier
108_photon_table
100_alex_creator
101_photon_data_tools
102_mmfdb_admin
109_zenodo_deposit
113_metadata_editor
114_project_data
```

## smFRET: efficiency, stoichiometry and corrections

```{toctree}
:maxdepth: 1

112_fret_check
115_excitation_windows
14_multiparameter_es
41_accurate_fret
82_fret_lines
107_fret_calculator
83_spectra_and_r0
104_lightpath_simulator
61_kappa2_distribution
fret_calibration
07_rcm_calibration
25_rcm_from_fret_samples
27_alex_smfret_workflow
66_alex_suite
28_selecting_fret_populations
29_fret_histogram_fitting
36_multispot
```

## Dynamics: distributions, kinetics and hidden states

```{toctree}
:maxdepth: 1

01_fret_2cde
08_burst_variance_analysis
02_recurrence_rasp
19_h2mm_hidden_markov
h2mm
30_h2mm_workflow_results
31_h2mm_simulation_validation
20_ebfret_binned_hmm
54_hidden_markov_models
92_hmm_binned_traces
49_photon_by_photon_kinetics
11_pda2c
42_pda3c
57_mfd_fitting
85_mfd_prepare
58_burst_fusion
```

## Fluorescence decays and anisotropy

```{toctree}
:maxdepth: 1

10_lifetime_anisotropy_fitting
irf_estimation
21_lifetime_from_bursts
32_nsalex_lifetime
76_decay_analysis_tools
91_vv_vh_g_factor
```

## Correlation spectroscopy

```{toctree}
:maxdepth: 1

09_diffusion_fcs
16_fret_fcs
17_filtered_fcs
05_enderlein_mdf_two_focus_fcs
06_nsfcs_second_order
75_fcs_toolbox
56_fcs_saturation
04_fida_pch
```

## Imaging and microscopy

```{toctree}
:maxdepth: 1

24_scan_images
48_regions
38_colocalization
67_number_and_brightness
43_drift_correction
50_particle_tracking
51_frc_resolution
72_psf_calculator
77_phasor_calculator
84_spot_finder
86_image_browser
93_psf_determination
98_clsm_generator
98_imaging_tools
99_img_calibration
45_scan_precision
55_pair_correlation
```

## Structure and modelling

```{toctree}
:maxdepth: 1

23_accessible_volume
03_polymer_distance_distributions
121_deer_distance_distribution
44_molecular_viewer
79_hydropro
80_quenching_estimator
111_quenching_analysis
81_trajectory_tools
88_fret_docking
106_protein_monte_carlo
```

## Exploration, simulation and automation

```{toctree}
:maxdepth: 1

46_ndxplorer
47_ndxplorer_bridges
52_send_bursts_to_analysis
26_2d_peak_fitting
18_tttr_simulation
39_parameter_uncertainty
78_model_comparison_and_batch
62_maxent_decay
60_global_analysis
40_ai_assistant
70_ask_the_documentation
59_console
110_terminal
64_notebooks
```

## Where each guide starts in ChiSurf

| Guide | ChiSurf entry point |
|----------|---------------------|
| [FRET-2CDE / ALEX-2CDE burst dynamics](01_fret_2cde.md) | `tttrlib.TwoCDE`, `burst_2cde` plugin |
| [Recurrence analysis (RASP)](02_recurrence_rasp.md) | `core.fluorescence.burst.recurrence` |
| [Polymer inter-dye distance distributions](03_polymer_distance_distributions.md) | `rdf.saw_nu`, `rdf.ising_chain` |
| [FIDA — photon-counting histograms](04_fida_pch.md) | `core.models.pch.fida` |
| [Enderlein MDF & two-focus FCS](05_enderlein_mdf_two_focus_fcs.md) | `core.fluorescence.fcs.enderlein` |
| [Three-photon correlation g(3)](06_nsfcs_second_order.md) | `core.fluorescence.fcs.correlate.second_order_correlation` |
| [RCM detection calibration](07_rcm_calibration.md) | `tttrlib.rcm_from_dye_solutions` |
| [Burst Variance Analysis (BVA)](08_burst_variance_analysis.md) | `tttrlib.BurstVariance`, `burst_bva` plugin |
| [Diffusion FCS](09_diffusion_fcs.md) | FCS models + `fcs_correlator` plugin |
| [Lifetime & anisotropy decay fitting](10_lifetime_anisotropy_fitting.md) | `core.fluorescence.tcspc`, TCSPC models |
| [Two-colour PDA (PDA2c)](11_pda2c.md) | `tttrlib.Pda`, `core.models.pda2c` |
| [Live acquisition](65_live_acquisition.md) | `core/acq` plugin, `acq.pipeline`, `tttrlib` streaming consumers |
| [Handling TTTR files (& Photon-HDF5)](12_handling_tttr_files.md) | `tttrlib.TTTR`, `plugins/tttr` |
| [Photon burst identification](13_burst_identification.md) | `TTTR.burst_search`, `burst_selection` |
| [More samples, processed the same way](116_more_samples.md) | Burst Analysis step 4 (`burst_analysis.more_samples`), `BurstWorkflow.process_more` |
| [SVA and burst cleanup](117_burst_sva.md) | `burst_variance`, `burst_cleanup`, `core.fluorescence.burst.{variance,cleanup}` |
| [PDA histograms from Burst IDs and photon streams](120_pda_histograms.md) | `pda_histogram`, `core.experiments.pda2c.Pda2cReader` |
| [Burst variance (BVA and SVA in one tool)](119_burst_variance.md) | `tttrlib.BurstVariance`, `core.fluorescence.burst.variance`, `burst_variance` |
| [Multi-parameter E–S & correction factors](14_multiparameter_es.md) | `tttrlib.corrected_es`, `fret/calibration.py` |
| [Background rates](15_background_rates.md) | `burst/background.py`, `burst_background` |
| [FRET-FCS](16_fret_fcs.md) | FRET-FCCS models + correlator |
| [Filtered FCS (fFCS / 2D-FLCS)](17_filtered_fcs.md) | `fcs/filtered.py`, `flc_2d` |
| [TTTR simulation of diffusing particles](18_tttr_simulation.md) | `tttrlib.SimEngine` |
| [Photon-by-photon HMM (H2MM)](19_h2mm_hidden_markov.md) | `burst_h2mm`, `tttrlib.HMM` |
| [HMM of binned traces (ebFRET)](20_ebfret_binned_hmm.md) | `burst_ebfret` |
| [Lifetime from photon bursts (MLE)](21_lifetime_from_bursts.md) | `core.fluorescence.mle`, `burst_mle_analysis` |
| [Binned photon traces (MCS)](22_binned_photon_traces.md) | `trace_browser`, TTTR binning |
| [Accessible-volume (AV) calculations](23_accessible_volume.md) | `core.structure.av`, `chimol.plugins.labelling` |
| [Confocal scan images (CLSM)](24_scan_images.md) | `tttrlib.CLSMImage`, `plugins/microscopy` |
| [RCM from FRET-labelled samples (PIE/ALEX)](25_rcm_from_fret_samples.md) | `fret/calibration.py`, `tttrlib.corrected_es` |
| [2-D peak fitting](26_2d_peak_fitting.md) | `burst_selection` GMM features |
| [Complete µs-ALEX smFRET workflow](27_alex_smfret_workflow.md) | `BurstWorkflow` facade |
| [Selecting & comparing FRET populations](28_selecting_fret_populations.md) | `Bursts.table`, `burst_selection` |
| [FRET-efficiency histogram fitting](29_fret_histogram_fitting.md) | Gaussian mixture on `E` |
| [H2MM: complete workflow & results](30_h2mm_workflow_results.md) | `burst_h2mm.core.analysis` |
| [H2MM: simulating & validating](31_h2mm_simulation_validation.md) | `BurstWorkflow.simulate`, `burst_h2mm` |
| [ns-ALEX / PIE: FRET + stoichiometry + lifetime](32_nsalex_lifetime.md) | burst nanotimes, E–τ plot |
| [Working with timestamps and bursts](33_timestamps_and_bursts.md) | `tttrlib.TTTR`, burst index ranges |
| [Exporting burst data](34_exporting_burst_data.md) | burst tables, `burst_h2mm` export, `bid_to_analysis` |
| [Combining measurements / repeats](35_combining_repeats.md) | `BurstWorkflow.register_all` |
| [Multispot (8-spot) smFRET](36_multispot.md) | per-channel burst analysis |
| [TAC linearization: microtime LUTs](37_tttr_microtime_lut.md) | `tttr_lut_tools` plugin, `staging.open_tttr` |
| [Two-channel colocalization](38_colocalization.md) | `img_coloc` plugin, `imaging.colocalization` |
| [Number & Brightness](67_number_and_brightness.md) | `img_pixel_nb` plugin, `imaging.number_brightness` |
| [Parameter uncertainty: priors, sampling, convergence](39_parameter_uncertainty.md) | `fitting.priors`, `fitting.sample`, `fitting.diagnostics`, `fitting.reweight`, `fitting.graphview` |
| [The AI assistant: operating ChiSurf in plain language](40_ai_assistant.md) | `chisurf.core.agent`, agent skills |
| [Asking the documentation](70_ask_the_documentation.md) | Help browser **Ask** panel, `csc help ask`, `help.docs.ask` |
| [Accurate FRET: automatic correction factors](41_accurate_fret.md) | `accurate_fret` plugin, `tttrlib.auto_calibrate`, `fret.accurate`, `fret.lines` |
| [Light path simulator: crosstalk and R0 of an optical setup](104_lightpath_simulator.md) | `lightpath_simulator` (Tools → Calculators), `csc lightpath-simulator`, `core.workflow.simulate_lightpath` |
| [κ² distributions: how much is the orientation assumption costing?](61_kappa2_distribution.md) | `kappa2_dist` plugin, `fluorescence.anisotropy.kappa2` |
| [Three-colour PDA (PDA3c)](42_pda3c.md) | `core.models.pda3c`, `core.fluorescence.pda3c`, `core.fluorescence.kinetics` |
| [Drift correction](43_drift_correction.md) | `img_drift` plugin, `imaging.drift` |
| [The molecular viewer (ChiMOL)](44_molecular_viewer.md) | `chimol` plugin, PyMOL-compatible commands, `get_area` |
| [Planning a scan: which dwell time measures D best?](45_scan_precision.md) | `rics_precision` calculator, `experiments.ics.precision` |
| [Exploring & fitting multidimensional data (ndX)](46_ndxplorer.md) | `ndxplorer`, `ndxplorer.analysis.curve_fit`, `chisurf.core.support.expressions` |
| [From a selection to a fit: the ndX bridges](47_ndxplorer_bridges.md) | `ndxplorer.analysis.burst_bridge`, `pda.from_bursts`, `burst_fcs.*`, `burst_mle.*` |
| [Regions: selecting pixels, measuring what you selected](48_regions.md) | `chisurf.core.roi`, `regionprops`, `region_mle --roi` |
| [Photon-by-photon kinetics: rates without binning](49_photon_by_photon_kinetics.md) | `burst_gs` plugin, `core.fluorescence.burst.gopich_szabo` |
| [Particle tracking: from spots to a diffusion coefficient](50_particle_tracking.md) | `img_tracking` plugin, `imaging.tracking` |
| [Image resolution: measuring it from the image itself](51_frc_resolution.md) | `img_frc` plugin, `imaging.frc` |
| [Sending a gated burst population to FCS, TCSPC, PDA or PCH](52_send_bursts_to_analysis.md) | ndX bridge, `*.from_bursts` services |
| [Reusing results: when a step recomputes](53_reusing_results.md) | `chisurf.core.runtime.analysis_cache`, burst workflow steps |
| [Inspecting a container: what is in a .pto](63_pto_inspector.md) | `pto_inspector` plugin, `core.fio.pto`, `core.plugin.operations`, `csg_pto_inspect` |
| [Administering the measurement database: MMFDB Admin](102_mmfdb_admin.md) | `mmfdb_admin` plugin (native emtk app), MMFDB RPC services, `python -m chisurf.emtk --plugin mmfdb_admin` |
| [Hidden Markov models of binned traces](54_hidden_markov_models.md) | `hmm` plugin, `chisurf.core.math.hmm`, `csc hmm` |
| [Pair correlation and flow maps: where molecules go](55_pair_correlation.md) | `experiments.ics.pair_correlation`, `experiments.ics.flow_map` |
| [FCS saturation and focal-volume expansion](56_fcs_saturation.md) | `fcs_saturation` calculator, `FCS (kinetics)` model, `chisurf.core.fluorescence.fcs.saturation` |
| [Fitting an MFD burst histogram](57_mfd_fitting.md) | `MFD` experiment, `MFD 2D` model, `chisurf.core.fluorescence.mfd` |
| [Fusing bursts the same molecule produced](58_burst_fusion.md) | `burst_fusion` plugin, `core.fluorescence.burst.fusion`, `csc burst-fusion` |
| [Global analysis: linking parameters across fits](60_global_analysis.md) | `fitting.fit.link_parameter`, `core.models.global_model`, `globalview` plugin |
| [Maximum-entropy decay analysis](62_maxent_decay.md) | `maxent_decay` plugin, `tcspc_maxent_*` descriptions, `math.regularization` |
| [Driving ChiSurf from its console](59_console.md) | Console dock (Terminal app), `chisurf.core.console`, `api`, `%run -i` |
| [Terminal panes: shells and Python side by side](110_terminal.md) | `terminal` / `python_terminal` plugins, `python -m chisurf.emtk --plugin terminal` |
| [Notebooks that run inside ChiSurf](64_notebooks.md) | Code Editor `.ipynb` tabs, `code_editor.gui.notebook_app`, `core.console.shell` |
| [Accurate FRET: calibration](fret_calibration.md) | `accurate_fret` plugin, `fret.calibration` |
| [IRF estimation](irf_estimation.md) | `irf_estimation`, TCSPC nuisances |
| [Photon-by-photon HMM (H2MM)](h2mm.md) | `burst_h2mm` plugin |
| [The PSF calculator: the focus your objective actually makes](72_psf_calculator.md) | `psf_calculator` (Tools → Calculators), `PSFModel`, `tttrlib.CLSMSuperRes.psf_volume` |
| [Decays and correlation curves straight from a photon file](73_tttr_decay_and_correlation.md) | `microtime_histogram` (inter-photon filter) + `fcs_correlator` (method, splits), `tttrlib.Correlator` |
| [Intensity traces and file tools](74_intensity_traces_and_file_tools.md) | `intensity_trace` plugin, File → Data tools (`tttr_splitter`, `tttr_to_pto`, `pto_inspector`, `tttr_header_edit`, `tttr_time_windows`, `bid_to_analysis`), `csc tttr-time-windows` |
| [FCS toolbox: correlate, merge, convert](75_fcs_toolbox.md) | `fcs_correlator` (Spectroscopy → Correlation → FCS: channel definitions, filter, correlator, merger), `fcs_convert`, `fcs.merge` |
| [The decay tools, Lazy Lifetime Analysis and synthetic decays](76_decay_analysis_tools.md) | `lltf`, `synthetic_decay` plugins, `csc lltf`, `csc synth-decay` |
| [The phasor calculator](77_phasor_calculator.md) | `phasor_calculator` (Tools → Calculators), `img_pixel_phasor.analysis` |
| [Model comparison and batch fits](78_model_comparison_and_batch.md) | `f_test`, `batch_analysis`, `core.math.statistics` |
| [HydroPro: diffusion coefficients from a structure](79_hydropro.md) | `hydropro` plugin, HYDROPRO / HYDRO++ |
| [QuEst: predicting dye quenching at a labelling site](80_quenching_estimator.md) | `quenching_estimator` |
| [QuEst Analysis: quench scale and stickiness from measured site lifetimes](111_quenching_analysis.md) | `quenching_estimator` (Analysis page), `csc quest analyse`, `quest.analysis.*` RPC |
| [Checking an smFRET measurement](112_fret_check.md) | `fret_check` (Spectroscopy → Single-Molecule → FRET check), `fret_check.analyse` / `fret_check.qc` RPC |
| [Detecting and checking PIE / ALEX excitation windows](115_excitation_windows.md) | `excitation_windows` (Setup → Excitation Windows), setup editor *Auto-detect*, Record live check, `csc windows`, `excitation_windows.detect` / `.check` RPC |
| [Editing a metadata record](113_metadata_editor.md) | `metadata_editor` (File → Data → Metadata Editor), embedded in Burst Selection and the Zenodo deposit |
| [Linked data in a project — find moved files, make a project self-contained](114_project_data.md) | `project_data` (File → Data → Project data), `chisurf.core.project.link_repair` |
| [Trajectory tools: align, convert, filter, score and FRET a structure ensemble](81_trajectory_tools.md) | `traj_align`, `traj_convert`, `traj_fret`, ... (Structure → Trajectory, one button each), `core.structure.trajectory_data` |
| [FRET lines: static, dynamic and model lines for the E–lifetime plot](82_fret_lines.md) | `fret_line` (Tools → Calculators), `core.fluorescence.fret.lines` |
| [Spectra, overlap integrals and R₀](83_spectra_and_r0.md) | `spectra_downloader` (Tools → Calculators), Förster calculator (TCSPC FRET κ² row → calc R0) |
| [Finding spots and objects in an image](84_spot_finder.md) | `spot_finder` (a step of Image Tools), `csc spot-finder`, `spot_finder.core.spots` |
| [Checking a burst folder before an MFD fit](85_mfd_prepare.md) | `mfd_prepare` (File → Data → MFD Prepare; CLI/RPC), `core.fluorescence.mfd.prepare` |
| [Browsing a folder of scan images](86_image_browser.md) | `tttr_image_browser` (Spectroscopy → Imaging → Image Tools → Browser), `csc tttr-image-browser`, `core.image` |
| [Detector setup: channels, PIE windows, timing and LUTs](87_channel_definition.md) | `setup_channel_definition` (File → Setup → Settings → Channel Definition), the shared detector setup editor |
| [FRET docking and pair selection](88_fret_docking.md) | `fret_docking` (Structure → FRET → Docking & Screening), `fret` CLI, `fret.dock` RPC |
| [The PSF measured on beads](93_psf_determination.md) | `psf_determination` (Imaging), `psf-determination` CLI, `PsfViewModel`, `psf_determination.fit.run` RPC |
| [States and rates from a binned trace](92_hmm_binned_traces.md) | `hmm` (Spectroscopy → Kinetics), `csc hmm`, `HmmViewModel`, `hmm.fit` RPC |
| [The G-factor of a polarised setup](91_vv_vh_g_factor.md) | `vv_vh_g_factor` (Spectroscopy → Decay), `csc`/`vv-vh-g-factor`, `GFactorModel` |
| [The Settings window: one list, every settings panel](97_settings_hub.md) | `setup` (File → Setup → Settings), the hub that hosts every settings panel |
| [Updating ChiSurf](90_updater.md) | `updater` (File → Setup → Settings → Updates), version check, changelog, Update Now |
| [Aligning detectors in micro time](88_microtime_shifter.md) | `microtime_shifter` (Tools → Photon data), `csc microtime-shift`, `core.fio.tttr_shift` |
| [The FRET calculator](107_fret_calculator.md) | `fret_calculator` (Tools → Calculators), `fret_calculator.*` RPC, `core.algorithms` |
| [Sampling a protein under FRET distance restraints](106_protein_monte_carlo.md) | `proteinmc` (no menu entry; CLI), `csc proteinmc`, `ProteinMCRunner` |
| [Reading the photons of a TTTR file](108_photon_table.md) | `photon_table` (Tools → Photon data), `PhotonTableModel` |
| [Distance distribution from a DEER trace](121_deer_distance_distribution.md) | **Read data** with *Experiment* DEER, `core.models.deer` |

## Regenerating the figures

```bash
pixi run -e docs python docs/guides/make_figures.py   # regenerate all figures
```

or, outside pixi, with the project on the path:

```bash
PYTHONPATH=. python docs/guides/make_figures.py
```

GUI screenshots are regenerated separately by drawing the real emtk apps
offscreen (needs the full GUI environment):

```bash
PYTHONPATH=. python docs/guides/make_screenshots.py
```

The calculators and generators that are native emtk apps (PSF, RICS precision, phasor, FCS
saturation, lifetime-FCS simulator, IRF estimator, synthetic decay, H2MM) are drawn without a display
by `emtk.testing.Driver` (`docs/guides/screenshots/emtk_shot.py`); the PSF figure comes
from `docs/guides/make_screenshot_psf.py`.

The per-guide screenshots of guides 02–67 and 83–85 live in
`docs/guides/screenshots/`, one module per range of guides; run one module per
process with `python docs/guides/screenshots/run.py <module> [_grab_name ...]`
and settings isolated in a scratch `CHISURF_SETTINGS_DIR`. Where each figure
came from, and how to retake it, is listed in the
{doc}`figure index </reference/figures>`.

All lengths in the polymer tutorials are in Ångström, FCS lag times in seconds
(displayed in ms), and diffusion coefficients in µm²/s.

## Application and settings

```{toctree}
:maxdepth: 1

97_settings_hub
90_updater
96_plugin_check
95_games
103_application_identity
105_application_shell
```
