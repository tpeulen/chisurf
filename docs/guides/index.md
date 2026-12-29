---
type: Index
title: Guides — how to do it in ChiSurf
description: Step-by-step guides for the fluorescence analyses in ChiSurf.
tags: [guides, index]
---

# Guides — how to do it in ChiSurf

Step-by-step guides for the analyses in ChiSurf. A guide shows the work in the
program, with the names of the buttons and fields, and links to the
{doc}`concept </concepts/index>` page with the theory. The pictures show the
program and the results of the functions the guide describes; where each one
comes from is in the {doc}`figure index </reference/figures>`.

If you have not used ChiSurf yet, begin with {ref}`intro-first-hour`. With your
own data, begin here:

| Your data | First guide | Then |
|---|---|---|
| A fluorescence decay (TCSPC) | {doc}`10_lifetime_anisotropy_fitting` | {doc}`irf_estimation`, {doc}`60_global_analysis`, {doc}`39_parameter_uncertainty` |
| A correlation curve, or photons for FCS | {doc}`09_diffusion_fcs` | {doc}`75_fcs_toolbox`, {doc}`17_filtered_fcs` |
| Photons of single molecules (bursts) | {doc}`112_fret_check` | {doc}`13_burst_identification`, {doc}`27_alex_smfret_workflow`, {doc}`41_accurate_fret` |
| A scanned image | {doc}`24_scan_images` | {doc}`98_imaging_tools`, {doc}`48_regions` |
| A structure and FRET distances | {doc}`23_accessible_volume` | {doc}`88_fret_docking`, {doc}`81_trajectory_tools` |

{ref}`intro-data-to-path` has the full map from the kind of file to the tool.
The guides below are grouped by what you measure. Symbols and units are in one
table: {ref}`symbols-and-units`.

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

A path in bold is a path of the menu bar and of the ribbon. *Read data* is the dock of this name; the fit window opens with **Add fit** ({ref}`getting-started-main-window`). A tool named as a step or a side tool has no menu entry of its own: open the workflow and choose it in the list on the left. A guide that starts with a script has no window: its commands run in the **Console** dock or in a Python file.

| Guide | Where it starts |
|---|---|
| [FRET-2CDE / ALEX-2CDE burst dynamics](01_fret_2cde.md) | **Spectroscopy → Single-Molecule → Burst Analysis**, step *2.3 Burst 2CDE* (with *Advanced*) |
| [Recurrence analysis of single particles (RASP)](02_recurrence_rasp.md) | **Spectroscopy → Single-Molecule → Burst Analysis**, step *2.1 Burst Fusion (optional)* (with *Advanced*) |
| [Polymer inter-dye distance distributions](03_polymer_distance_distributions.md) | the fit window: decay models *FRET: polymer (SAW-ν)* and *FRET: Ising two-state chain*; a script with `rdf.saw_nu` |
| [FIDA — photon-counting histograms](04_fida_pch.md) | **Spectroscopy → Correlation → PCH** |
| [Enderlein MDF & two-focus FCS](05_enderlein_mdf_two_focus_fcs.md) | **Read data**, experiment *FCS*; model *FCS MDF (Gauss-Lorentz)* |
| [Three-photon correlation g(3)](06_nsfcs_second_order.md) | a script: `second_order_correlation` |
| [RCM detection calibration from dye solutions](07_rcm_calibration.md) | a script: `tttrlib.rcm_from_dye_solutions` |
| [Burst Variance Analysis (BVA)](08_burst_variance_analysis.md) | **Spectroscopy → Single-Molecule → Burst Analysis**, step *2.2 Burst variance* |
| [Diffusion FCS](09_diffusion_fcs.md) | **Spectroscopy → Correlation → FCS**; then the fit window |
| [Fluorescence lifetime and anisotropy decay fitting](10_lifetime_anisotropy_fitting.md) | **Read data**, experiment *TCSPC*; then the fit window |
| [Two-colour PDA (PDA2c)](11_pda2c.md) | **Spectroscopy → Single-Molecule → PDA histograms**; then the fit window, experiment *PDA* |
| [Handling TTTR files](12_handling_tttr_files.md) | **File → Data** (⇄ .pto, Split/Convert, TTTR Inspector) |
| [Photon burst identification and the burst list](13_burst_identification.md) | **Spectroscopy → Single-Molecule → Burst Analysis**, step *2. Burst Selection* |
| [Multi-parameter E–S histograms and correction factors](14_multiparameter_es.md) | **Spectroscopy → Single-Molecule → FRET check**, page *E / S*; **ALEX Suite** |
| [Background rates](15_background_rates.md) | **Spectroscopy → Single-Molecule → Burst Analysis**, side tool *Background* (with *Advanced*) |
| [FRET-FCS](16_fret_fcs.md) | **Spectroscopy → Correlation → Burst-wise FCS** |
| [Filtered FCS (fFCS / 2D-FLCS)](17_filtered_fcs.md) | **Spectroscopy → Correlation** (FCS Filter Calculator, 2D-FLCS) |
| [TTTR simulation of diffusing particles](18_tttr_simulation.md) | **Spectroscopy → Correlation → Lifetime-FCS Simulator** |
| [Photon-by-photon hidden Markov models (H2MM)](19_h2mm_hidden_markov.md) | **Spectroscopy → Single-Molecule → Burst Analysis**, step *3.1 Burst segmentation (H2MM)* (with *Advanced*) |
| [Hidden Markov analysis of binned FRET traces (ebFRET)](20_ebfret_binned_hmm.md) | **Spectroscopy → Single-Molecule → ebFRET** |
| [Fluorescence lifetime from photon bursts](21_lifetime_from_bursts.md) | **Spectroscopy → Single-Molecule → Burst Analysis**, side tool *IRF & Background* and step *3. Burst MLE* |
| [Binned photon traces (MCS)](22_binned_photon_traces.md) | **Spectroscopy → Single-Molecule → Trace Browser** |
| [Accessible-volume (AV) calculations](23_accessible_volume.md) | **Structure → Modelling → ChiMOL**, then *Tools → Labelling* in its window |
| [Confocal scan images (CLSM)](24_scan_images.md) | **Spectroscopy → Imaging → Image Tools**, step *CLSM Draw* |
| [RCM from FRET-labelled samples (PIE/ALEX)](25_rcm_from_fret_samples.md) | **Spectroscopy → Single-Molecule → Burst Analysis**, side tool *Accurate FRET* (with *Advanced*) |
| [2-D peak fitting](26_2d_peak_fitting.md) | **Tools → Views → ndX**, then *View → Fit Gaussians* in its window |
| [A complete µs-ALEX smFRET burst-analysis workflow](27_alex_smfret_workflow.md) | **Spectroscopy → Single-Molecule → Burst Analysis** |
| [Selecting and comparing FRET populations](28_selecting_fret_populations.md) | **Spectroscopy → Single-Molecule → Burst Analysis**, side tool *Browser* (with *Advanced*) |
| [FRET-efficiency histogram fitting](29_fret_histogram_fitting.md) | a script: `GaussianMixture` on the proximity ratio of the bursts |
| [H2MM: complete workflow and results](30_h2mm_workflow_results.md) | **Spectroscopy → Single-Molecule → Burst Analysis**, step *3.1 Burst segmentation (H2MM)* (with *Advanced*) |
| [H2MM: simulating and validating](31_h2mm_simulation_validation.md) | a script: `BurstWorkflow.simulate` and `burst_h2mm` |
| [ns-ALEX / PIE: FRET, stoichiometry and lifetime together](32_nsalex_lifetime.md) | a script on the bursts of a folder (`load_bur_dataframe`) |
| [Working with timestamps and bursts (the data model)](33_timestamps_and_bursts.md) | **Tools → Photon data** and **Spectroscopy → Single-Molecule → Burst Analysis** |
| [Exporting burst data](34_exporting_burst_data.md) | **File → Data** |
| [Combining measurements / technical repeats](35_combining_repeats.md) | **Spectroscopy → Single-Molecule → Burst Analysis**, step *4. More samples*; a script with `concat_stores` |
| [Multispot (8-spot) smFRET](36_multispot.md) | a script: `BurstWorkflow` with one `Setup` per spot |
| [TAC linearization: micro-time LUTs](37_tttr_microtime_lut.md) | **File → Setup → Settings**, pages *Channel Definition* and *TTTR LUT Tools* |
| [Two-channel colocalization](38_colocalization.md) | **Spectroscopy → Imaging → Image Tools**, step *Colocalization* |
| [Parameter uncertainty: priors, sampling and convergence](39_parameter_uncertainty.md) | the fit window, pages of the sampler; **Tools → Views → ndX** for the chains |
| [The AI assistant: operating ChiSurf in plain language](40_ai_assistant.md) | **Help → AI Agent** |
| [Accurate FRET: automatic correction factors](41_accurate_fret.md) | **Spectroscopy → Single-Molecule → Burst Analysis**, side tool *Accurate FRET* (with *Advanced*) |
| [Three-colour PDA (PDA3c)](42_pda3c.md) | **Spectroscopy → Single-Molecule → PDA histograms**, *Colours* 3; then the fit window |
| [Drift correction](43_drift_correction.md) | **Spectroscopy → Imaging → Drift Correction** |
| [The molecular viewer (ChiMOL)](44_molecular_viewer.md) | **Structure → Modelling → ChiMOL** |
| [Planning a scan: which dwell time measures D best?](45_scan_precision.md) | **Tools → Calculators → RICS Precision** |
| [Exploring & fitting multidimensional data (ndX)](46_ndxplorer.md) | **Tools → Views → ndX** |
| [From a selection to a fit: the ndX analysis bridges](47_ndxplorer_bridges.md) | **Tools → Views → ndX** |
| [Regions: selecting pixels, measuring what you selected](48_regions.md) | **Spectroscopy → Imaging → Image Tools** |
| [Photon-by-photon kinetics: rates without binning](49_photon_by_photon_kinetics.md) | **Spectroscopy → Single-Molecule → Burst Analysis**, side tool *Kinetics (GS)* (with *Advanced*) |
| [Particle tracking: from spots to a diffusion coefficient](50_particle_tracking.md) | **Spectroscopy → Imaging → Particle Tracking** |
| [Image resolution: measuring it from the image itself](51_frc_resolution.md) | **Spectroscopy → Imaging → Image Tools**, step *Resolution* |
| [Sending a gated burst population to FCS, TCSPC, PDA or PCH](52_send_bursts_to_analysis.md) | **Tools → Views → ndX** |
| [Reusing results: when a step recomputes, and when it does not](53_reusing_results.md) | **Spectroscopy → Single-Molecule → Burst Analysis** |
| [Hidden Markov models of binned traces](54_hidden_markov_models.md) | **Spectroscopy → Kinetics → Hidden Markov model** |
| [Pair correlation and flow maps: measuring where molecules go](55_pair_correlation.md) | **Spectroscopy → Imaging → Image Tools**, step *Flow*; the fit window for pair correlation |
| [FCS saturation and focal-volume expansion](56_fcs_saturation.md) | **Tools → Calculators → FCS Saturation** |
| [Fitting an MFD burst histogram](57_mfd_fitting.md) | **Read data**, experiment *MFD*; then the fit window |
| [Fusing bursts the same molecule produced](58_burst_fusion.md) | **Spectroscopy → Single-Molecule → Burst Analysis**, step *2.1 Burst Fusion (optional)* (with *Advanced*); `csc burst-fusion` |
| [Driving ChiSurf from its console](59_console.md) | the **Console** dock; **Macro → Record** |
| [Global analysis: linking parameters across fits](60_global_analysis.md) | **Tools → Views → Global View** |
| [κ² distributions: how much is the orientation assumption costing?](61_kappa2_distribution.md) | **Tools → Calculators → Kappa2 Distribution** |
| [Maximum-entropy decay analysis](62_maxent_decay.md) | **Spectroscopy → Decay → MaxEnt MEM** |
| [Inspecting a container: what is in a `.pto`, and how it got there](63_pto_inspector.md) | **File → Data → PTO Inspector** |
| [Notebooks that run inside ChiSurf](64_notebooks.md) | **Tools → System → Code Editor** |
| [Live acquisition: watching a measurement while it happens](65_live_acquisition.md) | **Tools → Views → Acquisition** |
| [Coming from ALEX-Suite](66_alex_suite.md) | **Spectroscopy → Single-Molecule → ALEX Suite** |
| [Number & Brightness](67_number_and_brightness.md) | **Spectroscopy → Imaging → Image Tools**, step *Number & Brightness* |
| [Asking the documentation](70_ask_the_documentation.md) | **Help → Documentation**, pane *Ask Docs* |
| [The PSF calculator: the focus your objective actually makes](72_psf_calculator.md) | **Tools → Calculators → PSF Calculator** |
| [Decays and correlation curves straight from a photon file](73_tttr_decay_and_correlation.md) | **Spectroscopy → Decay → Histogram-Microtime** and **Spectroscopy → Correlation → FCS** |
| [Intensity traces and file tools](74_intensity_traces_and_file_tools.md) | **Spectroscopy → Single-Molecule → Intensity trace** and **File → Data** |
| [FCS toolbox: from photon stream to a curve worth fitting](75_fcs_toolbox.md) | **Spectroscopy → Correlation → FCS** |
| [The decay tools, Lazy Lifetime Analysis and synthetic decays](76_decay_analysis_tools.md) | **Spectroscopy → Decay** |
| [The phasor calculator: where a lifetime lands before you measure it](77_phasor_calculator.md) | **Tools → Calculators → Phasor Calculator** |
| [Model comparison and batch fits](78_model_comparison_and_batch.md) | **Tools → Calculators → F-Test** and **Tools → Wizards → Batch Analysis** |
| [HydroPro: diffusion coefficients from a structure](79_hydropro.md) | **Structure → Computation → HydroPro** |
| [QuEst: predicting dye quenching at a labelling site](80_quenching_estimator.md) | **Structure → Computation → QuEst** |
| [Trajectory tools: align, convert, filter, score and FRET a structure ensemble](81_trajectory_tools.md) | **Structure → Trajectory** |
| [FRET lines: static, dynamic and model lines for the E–lifetime plot](82_fret_lines.md) | **Tools → Calculators → FRET Line Generator** |
| [Spectra, overlap integrals and R₀](83_spectra_and_r0.md) | **Tools → Calculators → Spectra Downloader** |
| [Finding spots and objects in an image](84_spot_finder.md) | **Spectroscopy → Imaging → Image Tools**, step *Spot Finder* |
| [Checking a burst folder before an MFD fit](85_mfd_prepare.md) | **File → Data → MFD Prepare** |
| [Browsing a folder of scan images (Image Browser)](86_image_browser.md) | **Spectroscopy → Imaging → Image Tools**, step *Browser* |
| [Detector setup: channels, PIE windows, timing and LUTs](87_channel_definition.md) | **File → Setup → Settings**, page *Channel Definition* |
| [FRET docking and pair selection](88_fret_docking.md) | **Structure → FRET → Docking & Screening** |
| [Aligning detectors in micro-time (Micro-time Shifter)](88_microtime_shifter.md) | **Tools → Photon data → Microtime Shifter** |
| [Histogramming micro-times per detector and polarization (Histogram-Microtime)](89_microtime_histogram.md) | **Spectroscopy → Decay → Histogram-Microtime** |
| [Updating ChiSurf (Updater)](90_updater.md) | **File → Setup → Settings**, page *Updates* |
| [The G-factor of a polarised setup (VV/VH G-Factor Calculator)](91_vv_vh_g_factor.md) | **Spectroscopy → Decay → VV/VH G-Factor Calculator** |
| [States and rates from a binned trace (Hidden Markov model)](92_hmm_binned_traces.md) | **Spectroscopy → Kinetics → Hidden Markov model** |
| [The PSF measured on beads (PSF Determination)](93_psf_determination.md) | **Spectroscopy → Imaging → PSF Determination** |
| [Audifier: photon streams as sound and as a waterfall](94_tttr_audifier.md) | **Tools → Photon data → Audifier** |
| [Games: a break between fits](95_games.md) | **Tools → Games** |
| [Checking that every plugin starts (Plugin Check)](96_plugin_check.md) | **File → Setup → Settings**, page *Plugin Check* |
| [The Settings window: one list, every settings panel](97_settings_hub.md) | **File → Setup → Settings** |
| [CLSM Simulator: a scan whose answer is known](98_clsm_generator.md) | **Spectroscopy → Imaging → CLSM Simulator** |
| [The imaging pipeline in one window (Image Tools)](98_imaging_tools.md) | **Spectroscopy → Imaging → Image Tools** |
| [IRF and background calibration of an imaging detector (IRF & BG)](99_img_calibration.md) | **Spectroscopy → Imaging → Image Tools**, step *IRF & BG* |
| [Turning ALEX alternation into micro-time (ALEX Creator)](100_alex_creator.md) | **Tools → Photon data → ALEX Creator** |
| [The photon-data tools and count rates (Tools → Photon data)](101_photon_data_tools.md) | **Tools → Photon data** |
| [Administering the measurement database: MMFDB Admin](102_mmfdb_admin.md) | **Tools → System → MMFDB Admin** |
| [Application details for a support request](103_application_identity.md) | **Help → About ChiSurf** |
| [Light path simulator: crosstalk and R0 of an optical setup](104_lightpath_simulator.md) | **Tools → Calculators → Light Path Simulator** |
| [Working in the shell: interface, account, calculators and wizards](105_application_shell.md) | **File → Setup → Menu Switch** and **Switch User** |
| [Sampling a protein under FRET distance restraints](106_protein_monte_carlo.md) | the command `csc proteinmc` (no window) |
| [The FRET calculator](107_fret_calculator.md) | **Tools → Calculators → FRET Calculator** |
| [Reading the photons of a TTTR file](108_photon_table.md) | **Tools → Photon data → Photon Table** |
| [Uploading a record to Zenodo](109_zenodo_deposit.md) | **File → Data → Zenodo deposit** |
| [Terminal panes: shells and Python side by side](110_terminal.md) | **Tools → System → Terminal** and **Python Terminal** |
| [QuEst Analysis: quench scale and stickiness from measured site lifetimes](111_quenching_analysis.md) | **Structure → Computation → QuEst**, page *Analysis* |
| [Checking an smFRET measurement](112_fret_check.md) | **Spectroscopy → Single-Molecule → FRET check** |
| [Editing a metadata record](113_metadata_editor.md) | **File → Data → Metadata Editor** |
| [Linked data in a project — find moved files, make a project self-contained](114_project_data.md) | **File → Data → Project data** |
| [Detecting and checking excitation windows](115_excitation_windows.md) | **File → Setup → Excitation Windows** |
| [More samples, processed the same way](116_more_samples.md) | **Spectroscopy → Single-Molecule → Burst Analysis**, step *4. More samples* |
| [SVA and burst cleanup](117_burst_sva.md) | **Spectroscopy → Single-Molecule → Burst Variance** |
| [Folding the µs-ALEX alternation](118_alternation_fold.md) | the burst tools (option *Fold alternation*); `csc … --no-fold-alternation` |
| [Burst variance: BVA, SVA and AVA in one tool](119_burst_variance.md) | **Spectroscopy → Single-Molecule → Burst Variance** |
| [PDA histograms from Burst IDs and photon streams](120_pda_histograms.md) | **Spectroscopy → Single-Molecule → PDA histograms** |
| [Distance distribution from a DEER trace](121_deer_distance_distribution.md) | **Read data**, experiment *DEER*; then the fit window |
| [Accurate FRET: calibration](fret_calibration.md) | **Spectroscopy → Single-Molecule → Burst Analysis**, side tool *Accurate FRET* (with *Advanced*); a script with `fret.calibration` |
| [Photon-by-photon HMM (H2MM)](h2mm.md) | **Spectroscopy → Single-Molecule → Burst Analysis**, step *3.1 Burst segmentation (H2MM)* (with *Advanced*) |
| [IRF estimation](irf_estimation.md) | **Spectroscopy → Decay → IRF Estimation** |
| [Saving and reopening projects](saving_projects.md) | **File → Project** and **File → Fits** |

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
