---
type: Playbook
title: Documentation review for the release (the whole, not the pages)
description: How docs/ reads from the first page to the last; the page names and anchors the program's help links to; what was found, changed and left open.
tags: [documentation, review, release, help]
timestamp: '2026-12-29T00:00:00Z'
---

# Where to pick this up

The single pages of `docs/` were checked against the program and the literature in December
([documentation browser](../subsystems/documentation-browser.md)). This page is about the whole:
the reading order, the introductions, the theory with one set of symbols, the guides with an aim
and a result, and the names the program's help links to.

Order of work: (1) names and anchors, below, fixed first because the in-program help (`help.md`,
`guide.json`) links to them; (2) reading notes; (3) introductions; (4) theory; (5) guides and
manual; (6) the built site and the help viewer. The state of each is in "State" at the end.

The last round (29 December) compared every page with the program, step by step and number by
number: see "Round of 29 December: every page against the program" near the end. Open after it:
the review records (not renewed, see there), the pictures, and the faults of the program it lists.

# Stable page names and anchors

Rules for everybody who links into the documentation:

1. **A page keeps its file name.** No existing page is renamed or moved in this round. The
   program links by path (`docs/concepts/tcspc_lifetime.md`), so a rename breaks a `?` page.
2. **A section is addressed by its label**, `(label)=` above the heading, written
   `docs/<page>.md#<label>`. The reader also finds a heading by its slug, but a slug changes
   with the wording; a label does not. Labels are lower case with hyphens.
3. **Every theory page has its `concept-…` label** on the title and ends with a section
   **Model summary** labelled `<concept-label>-summary` (assumptions, fitted equation, parameter
   names as shown, objective, uncertainty, corrections and their order, limits, module,
   references). Link there for "what does this tool fit".
4. **Every guide** opens with the box **At a glance** (aim, what you need, time) and ends with
   the section **Check your result**, slug `check-your-result`.
5. **New pages go into `docs/getting_started/`**, not into a new folder: a new folder needs the
   help tree's wording, the registers, the review registry, the front-matter types and the
   packaging list changed with it.

## New pages of this round

| Page | Label | Fixed section labels |
|---|---|---|
| `getting_started/what_chisurf_is.md` | `intro-what-chisurf-is` | `intro-what-it-is-not` |
| `getting_started/choosing_a_path.md` | `intro-choosing-a-path` | `intro-which-measurement`, `intro-data-to-path` |
| `getting_started/first_hour.md` | `intro-first-hour` | `first-hour-install`, `first-hour-example`, `first-hour-first-fit`, `first-hour-first-bursts`, `first-hour-saving` |
| `getting_started/intro_decays.md` | `intro-decays` | per area: `<label>-question`, `-principle`, `-measure`, `-path`, `-mistakes` |
| `getting_started/intro_fcs.md` | `intro-fcs` | as above |
| `getting_started/intro_bursts.md` | `intro-bursts` | as above |
| `getting_started/intro_pda.md` | `intro-pda` | as above |
| `getting_started/intro_imaging.md` | `intro-imaging` | as above |
| `getting_started/intro_structure.md` | `intro-structure` | as above |
| `getting_started/intro_simulation.md` | `intro-simulation` | as above |
| `getting_started/glossary.md` | `glossary` | one `term-<word>` per entry |
| `fundamentals/conventions.md` (exists) | `fundamentals-conventions` | `symbols-and-units` (the one table), `units` |
| `concepts/deer.md` | `concept-deer` | `concept-deer-summary` |
| `guides/121_deer_distance_distribution.md` | none (linked by path) | the heading anchor `check-your-result` |

Theory pages that had no label get one: `concept-excitation-windows`, `concept-fret-check`,
`concept-live-streaming-analysis`, `concept-metadata-editor`, `concept-data-deposition`,
`concept-workflow-agent`, `concept-games`, `concept-application-identity`.

## Tool → introduction, theory, guide, manual

One row per tool of the catalogue (`docs/reference/plugins/`). Introduction pages are in
`docs/getting_started/`, theory pages in `docs/concepts/`, guides in `docs/guides/`, manual pages
in `docs/manual/`; the `.md` is left out. The theory column names the page that states the
tool's model; its anchor is the page's `concept-…` label, the summary `…-summary`. "hub:" marks a
tool that is opened from another window and has no menu entry of its own. An empty cell means
there is no such page and none is planned (settings panels, file utilities, games).

| Tool (plugin id) | Menu | Introduction | Theory | Guide | Manual |
|---|---|---|---|---|---|
| About ChiSurf (`about`) | Help → About ChiSurf |  | application_identity | 103_application_identity |  |
| Accurate FRET (`accurate_fret`) | hub: Spectroscopy → FRET → Accurate FRET | intro_bursts | accurate_fret | 41_accurate_fret, fret_calibration, 14_multiparameter_es |  |
| Acquisition (`acq`) | Tools → Views → Acquisition |  | live_streaming_analysis | 65_live_acquisition |  |
| AI Agent (`agent`) | Help → AI Agent |  | workflow_agent | 40_ai_assistant |  |
| AI Settings (`ai_settings`) | hub: Tools → AI Settings |  | application_shell | 97_settings_hub |  |
| ALEX Suite (`alex_suite`) | Spectroscopy → Single-Molecule → ALEX Suite | intro_bursts | us_alex | 66_alex_suite |  |
| Batch Analysis (`batch_analysis`) | Tools → Wizards → Batch Analysis |  | parameter_uncertainty | 78_model_comparison_and_batch | creating_fits |
| BID→Analysis (`bid_to_analysis`) | File → Data → BID→Analysis | intro_bursts | smfret_bursts | 34_exporting_burst_data |  |
| Boarding Wizard (`boarding`) | hub: Help → Boarding Wizard |  | application_shell | 97_settings_hub |  |
| Breakout (`breakout`) | Tools → Games → Breakout |  | games | 95_games |  |
| 2CDE (`burst_2cde`) | hub: Spectroscopy → Single-Molecule → 2CDE | intro_bursts | burst_2cde | 01_fret_2cde |  |
| Burst Analysis (`burst_analysis`) | Spectroscopy → Single-Molecule → Burst Analysis | intro_bursts | smfret_bursts | 27_alex_smfret_workflow, 13_burst_identification, 116_more_samples |  |
| Burst Background Estimation (`burst_background`) | hub: Spectroscopy → Single-Molecule → Burst Background Estimation | intro_bursts | smfret_bursts | 15_background_rates |  |
| Burst Browser (`burst_browser`) | hub: Spectroscopy → Single-Molecule → Burst Browser | intro_bursts | smfret_bursts | 14_multiparameter_es |  |
| BVA (`burst_bva`) | hub: Spectroscopy → Single-Molecule → BVA | intro_bursts | bva | 08_burst_variance_analysis |  |
| Burst cleanup (`burst_cleanup`) | hub: Spectroscopy → Single-Molecule → Burst cleanup | intro_bursts | burst_cleanup | 117_burst_sva |  |
| ebFRET (`burst_ebfret`) | Spectroscopy → Single-Molecule → ebFRET | intro_bursts | ebfret | 20_ebfret_binned_hmm |  |
| Burst-wise FCS (`burst_fcs_correlator`) | Spectroscopy → Correlation → Burst-wise FCS | intro_fcs | fcs_correlation | 16_fret_fcs |  |
| Burst Fusion (`burst_fusion`) | hub: Spectroscopy → Single-Molecule → Burst Fusion | intro_bursts | burst_fusion | 58_burst_fusion |  |
| Photon-by-photon kinetics (`burst_gs`) | hub: Spectroscopy → Single-Molecule → Photon-by-photon kinetics | intro_bursts | photon_by_photon_kinetics | 49_photon_by_photon_kinetics |  |
| H2MM (`burst_h2mm`) | hub: Spectroscopy → Single-Molecule → H2MM | intro_bursts | h2mm | 19_h2mm_hidden_markov, 30_h2mm_workflow_results, h2mm |  |
| Burst IRF & Background (`burst_irf_bg`) | hub: Spectroscopy → Single-Molecule → Burst IRF & Background | intro_decays | irf_extraction | 15_background_rates, irf_estimation |  |
| Burst MLE (`burst_mle_analysis`) | hub: Spectroscopy → Single-Molecule → Burst MLE | intro_decays | tcspc_lifetime | 21_lifetime_from_bursts |  |
| Burst Selection (`burst_selection`) | hub: Spectroscopy → Single-Molecule → Burst Selection | intro_bursts | smfret_bursts | 13_burst_identification, 28_selecting_fret_populations |  |
| Burst Variance (`burst_variance`) | Spectroscopy → Single-Molecule → Burst Variance | intro_bursts | burst_variance | 119_burst_variance, 08_burst_variance_analysis |  |
| ChiMOL (`chimol`) | Structure → Modelling → ChiMOL | intro_structure | molecular_viewer | 44_molecular_viewer, 23_accessible_volume |  |
| CLSM-Draw (`clsm`) | hub: Spectroscopy → Imaging → CLSM-Draw | intro_imaging | imaging_flim_phasor | 24_scan_images |  |
| CLSM Simulator (`clsm_generator`) | Spectroscopy → Imaging → CLSM Simulator | intro_simulation | photophysics_simulation | 98_clsm_generator |  |
| Code Editor (`code_editor`) | Tools → System → Code Editor |  | code_editor | 64_notebooks, 59_console |  |
| Database Connector (`database_connector`) | hub: Core → Database Connector |  | measurement_database | 102_mmfdb_admin |  |
| Excitation Windows (`excitation_windows`) | Setup → Excitation Windows | intro_bursts | excitation_windows | 115_excitation_windows |  |
| F-Test (`f_test`) | Tools → Calculators → F-Test |  | parameter_uncertainty | 78_model_comparison_and_batch | model_scores |
| Lifetime-FCS Simulator (`fcs-lfcs-sim`) | Spectroscopy → Correlation → Lifetime-FCS Simulator | intro_simulation | photophysics_simulation | 18_tttr_simulation |  |
| Diffusion/Volume Calculator (`fcs_calculator`) | Spectroscopy → Correlation → Diffusion/Volume Calculator | intro_fcs | fcs_correlation | 75_fcs_toolbox | fcs_calibration |
| FCS Definitions (`fcs_channel_preset`) | hub: Setup → FCS Definitions | intro_fcs | fcs_correlation | 75_fcs_toolbox, 97_settings_hub |  |
| FCS Converter (`fcs_convert`) | hub: Spectroscopy → Correlation → FCS Converter | intro_fcs | fcs_correlation | 75_fcs_toolbox |  |
| FCS (`fcs_correlator`) | Spectroscopy → Correlation → FCS | intro_fcs | fcs_correlation | 09_diffusion_fcs, 75_fcs_toolbox | correlator |
| FCS Filter Calculator (`fcs_filter_calculator`) | Spectroscopy → Correlation → FCS Filter Calculator | intro_fcs | filtered_fcs | 17_filtered_fcs | fcs_fret_dynamics |
| FCS-Merger (`fcs_merger`) | hub: Spectroscopy → Correlation → FCS-Merger | intro_fcs | fcs_correlation | 75_fcs_toolbox, 35_combining_repeats | correlation_merging |
| FCS Saturation (`fcs_saturation`) | Tools → Calculators → FCS Saturation | intro_fcs | fcs_saturation | 56_fcs_saturation |  |
| 2D-FLCS (`flc-2d`) | Spectroscopy → Correlation → 2D-FLCS | intro_fcs | filtered_fcs | 17_filtered_fcs |  |
| Formats (`formats`) | File → Data → Formats |  | file_tools | 12_handling_tttr_files |  |
| FRET Calculator (`fret_calculator`) | Tools → Calculators → FRET Calculator | intro_structure | fret | 107_fret_calculator |  |
| FRET check (`fret_check`) | Spectroscopy → Single-Molecule → FRET check | intro_bursts | fret_check | 112_fret_check |  |
| Docking & Screening (`fret_docking`) | Structure → FRET → Docking & Screening | intro_structure | accessible_volume | 88_fret_docking |  |
| FRET Line Generator (`fret_line`) | Tools → Calculators → FRET Line Generator | intro_bursts | accurate_fret | 82_fret_lines | fret_lines |
| Global View (`globalview`) | Tools → Views → Global View |  | global_analysis | 60_global_analysis | overview_3 |
| Documentation (`help`) | Help → Documentation |  | application_shell | 70_ask_the_documentation |  |
| Hidden Markov model (`hmm`) | Spectroscopy → Kinetics → Hidden Markov model | intro_bursts | hidden_markov_models | 54_hidden_markov_models, 92_hmm_binned_traces |  |
| HydroPro (`hydropro`) | Structure → Computation → HydroPro | intro_structure | hydrodynamics | 79_hydropro |  |
| Imaging Common (`imaging_common`) | hub: Uncategorized → Imaging Common |  | imaging_flim_phasor | 24_scan_images |  |
| Image Tools (`imaging_tools`) | Spectroscopy → Imaging → Image Tools | intro_imaging | region_properties | 98_imaging_tools, 48_regions |  |
| IRF & BG (`img_calibration`) | hub: Spectroscopy → Imaging → IRF & BG | intro_imaging | irf_extraction | 99_img_calibration |  |
| Colocalization (`img_coloc`) | hub: Spectroscopy → Imaging → Colocalization | intro_imaging | colocalization | 38_colocalization |  |
| Drift Correction (`img_drift`) | Spectroscopy → Imaging → Drift Correction | intro_imaging | drift_correction | 43_drift_correction |  |
| Flow Maps (`img_flow`) | hub: Spectroscopy → Imaging → Flow Maps | intro_imaging | pair_correlation | 55_pair_correlation |  |
| FRC Resolution (`img_frc`) | hub: Spectroscopy → Imaging → FRC Resolution | intro_imaging | frc_resolution | 51_frc_resolution |  |
| Intensity (`img_pixel_intensity`) | hub: Spectroscopy → Imaging → Intensity | intro_imaging | imaging_flim_phasor | 24_scan_images |  |
| Mean Micro-Time (`img_pixel_micro_time`) | hub: Spectroscopy → Imaging → Mean Micro-Time | intro_imaging | imaging_flim_phasor | 24_scan_images |  |
| Pixel-wise MLE (`img_pixel_mle`) | hub: Spectroscopy → Imaging → Lifetime → Pixel-wise MLE | intro_imaging | imaging_flim_phasor | 24_scan_images |  |
| Number & Brightness (`img_pixel_nb`) | hub: Spectroscopy → Imaging → Number & Brightness | intro_imaging | number_and_brightness | 67_number_and_brightness |  |
| Phasor-FLIM (`img_pixel_phasor`) | hub: Spectroscopy → Imaging → Phasor-FLIM | intro_imaging | imaging_flim_phasor | 77_phasor_calculator, 24_scan_images |  |
| Particle Tracking (`img_tracking`) | Spectroscopy → Imaging → Particle Tracking | intro_imaging | particle_tracking | 50_particle_tracking |  |
| Intensity trace (`intensity_trace`) | Spectroscopy → Single-Molecule → Intensity trace | intro_bursts | intensity_traces | 74_intensity_traces_and_file_tools |  |
| IRF Estimation (`irf_estimator`) | Spectroscopy → Decay → IRF Estimation | intro_decays | irf_extraction | irf_estimation |  |
| Kappa2 Distribution (`kappa2_dist`) | Tools → Calculators → Kappa2 Distribution | intro_structure | kappa2_orientation | 61_kappa2_distribution |  |
| Legacy Export (`legacy_export`) | File → Data → Legacy Export | intro_bursts | legacy_export | 34_exporting_burst_data |  |
| Light Path Simulator (`lightpath_simulator`) | Tools → Calculators → Light Path Simulator | intro_simulation | accurate_fret | 104_lightpath_simulator |  |
| Lazy Lifetime Analysis (`lltf`) | Spectroscopy → Decay → Lazy Lifetime Analysis | intro_decays | tcspc_lifetime | 76_decay_analysis_tools |  |
| MaxEnt MEM (`maxent_decay`) | Spectroscopy → Decay → MaxEnt MEM | intro_decays | maximum_entropy | 62_maxent_decay |  |
| Menu Switch (`menu_switch`) | Setup → Menu Switch |  | application_shell | 105_application_shell |  |
| Metadata Editor (`metadata_editor`) | File → Data → Metadata Editor |  | metadata_editor | 113_metadata_editor |  |
| MFD Prepare (`mfd_prepare`) | File → Data → MFD Prepare | intro_bursts | mfd_fitting | 85_mfd_prepare |  |
| Histogram-Microtime (`microtime_histogram`) | Spectroscopy → Decay → Histogram-Microtime | intro_decays | microtime_histogram | 89_microtime_histogram, 73_tttr_decay_and_correlation |  |
| Microtime Shifter (`microtime_shifter`) | Tools → Photon data → Microtime Shifter | intro_decays | microtime_shift | 88_microtime_shifter |  |
| Minesweeper (`minesweeper`) | Tools → Games → Minesweeper |  | games | 95_games |  |
| Mle Common (`mle_common`) | hub: Uncategorized → Mle Common |  | tcspc_lifetime | 24_scan_images |  |
| MMFDB Admin (`mmfdb_admin`) | Tools → System → MMFDB Admin |  | measurement_database | 102_mmfdb_admin |  |
| Models (`model_manager`) | hub: Setup → Models |  | application_shell | 97_settings_hub |  |
| ndX (`ndxplorer`) | Tools → Views → ndX | intro_bursts | multidimensional_exploration | 46_ndxplorer, 47_ndxplorer_bridges |  |
| Number Quest (`number_quest`) | Tools → Games → Number Quest |  | games | 95_games |  |
| PCH (`pch`) | Spectroscopy → Correlation → PCH | intro_fcs | pch_fida | 04_fida_pch |  |
| PDA histograms (`pda_histogram`) | Spectroscopy → Single-Molecule → PDA histograms | intro_pda | pda2c | 120_pda_histograms |  |
| Phasor Calculator (`phasor_calculator`) | Tools → Calculators → Phasor Calculator | intro_imaging | imaging_flim_phasor | 77_phasor_calculator |  |
| Photon Table (`photon_table`) | Tools → Photon data → Photon Table |  | photon_container | 108_photon_table |  |
| Plots (`plot_settings`) | hub: Setup → Plots |  | application_shell | 97_settings_hub |  |
| Plugin-Check (`plugin_check`) | hub: Tools → Miscellaneous → Plugin-Check |  | application_shell | 96_plugin_check |  |
| Plugins (`plugin_manager`) | hub: Setup → Plugins |  | application_shell | 96_plugin_check, 97_settings_hub |  |
| Pong (`pong`) | Tools → Games → Pong |  | games | 95_games |  |
| Open Project (`project_browser`) | hub: Tools → Open Project |  | measurement_database | saving_projects | saving__exporting_the_results |
| Project data (`project_data`) | File → Data → Project data |  | photon_container | 114_project_data |  |
| Protein Monte Carlo (`proteinmc`) | hub: Structure → Computation → Protein Monte Carlo | intro_structure | protein_monte_carlo | 106_protein_monte_carlo |  |
| PSF Calculator (`psf_calculator`) | Tools → Calculators → PSF Calculator | intro_imaging | point_spread_function | 72_psf_calculator |  |
| PSF Determination (`psf_determination`) | Spectroscopy → Imaging → PSF Determination | intro_imaging | point_spread_function | 93_psf_determination |  |
| PTO Inspector (`pto_inspector`) | File → Data → PTO Inspector |  | photon_container | 63_pto_inspector |  |
| ALEX Creator (`ptu_alex_creator`) | Tools → Photon data → ALEX Creator | intro_bursts | us_alex | 100_alex_creator |  |
| Python Terminal (`python_terminal`) | Tools → System → Python Terminal |  | terminal | 110_terminal |  |
| QuEst (`quenching_estimator`) | Structure → Computation → QuEst | intro_structure | dye_quenching | 80_quenching_estimator, 111_quenching_analysis |  |
| Region MLE (`region_mle`) | hub: Spectroscopy → Imaging → Lifetime → Region MLE | intro_imaging | region_properties | 48_regions |  |
| RICS Precision (`rics_precision`) | Tools → Calculators → RICS Precision | intro_imaging | scan_precision | 45_scan_precision |  |
| Settings (`setup`) | Setup → Settings |  | application_shell | 97_settings_hub |  |
| Channel Definition (`setup_channel_definition`) | hub: Setup → Channel Definition | intro_bursts | detector_setup | 87_channel_definition |  |
| Spectra Downloader (`spectra_downloader`) | Tools → Calculators → Spectra Downloader | intro_structure | fret | 83_spectra_and_r0 |  |
| Spot Finder (`spot_finder`) | hub: Spectroscopy → Imaging → Spot Finder | intro_imaging | particle_tracking | 84_spot_finder |  |
| Styles (`style_manager`) | hub: Setup → Styles |  | application_shell | 97_settings_hub |  |
| Switch User (`switch_user`) | Setup → Switch User |  | application_shell | 105_application_shell |  |
| Synthetic Decay Generator (`synthetic_decay`) | Spectroscopy → Decay → Synthetic Decay Generator | intro_decays | tcspc_lifetime | 76_decay_analysis_tools |  |
| Table Viewer (`table_viewer`) | File → Data → Table Viewer |  |  | 34_exporting_burst_data |  |
| Terminal (`terminal`) | Tools → System → Terminal |  | terminal | 110_terminal |  |
| Tetris (`tetris`) | Tools → Games → Tetris |  | games | 95_games |  |
| Anisotropy Wizard (`tr_anisotropy`) | Tools → Wizards → Anisotropy Wizard | intro_decays | anisotropy | 10_lifetime_anisotropy_fitting | anisotropy_wizard |
| Trace Browser (`trace_browser`) | Spectroscopy → Single-Molecule → Trace Browser | intro_bursts | intensity_traces | 22_binned_photon_traces |  |
| Align (`traj_align`) | Structure → Trajectory → Align | intro_structure | structure_trajectories | 81_trajectory_tools |  |
| Convert (`traj_convert`) | Structure → Trajectory → Convert | intro_structure | structure_trajectories | 81_trajectory_tools |  |
| Energy Calculator (`traj_energy_calculator`) | Structure → Trajectory → Energy Calculator | intro_structure | structure_trajectories | 81_trajectory_tools |  |
| FRET (`traj_fret`) | Structure → Trajectory → FRET | intro_structure | structure_trajectories | 81_trajectory_tools |  |
| Join (`traj_join`) | Structure → Trajectory → Join | intro_structure | structure_trajectories | 81_trajectory_tools |  |
| Remove Clashed (`traj_remove_clashes`) | Structure → Trajectory → Remove Clashed | intro_structure | structure_trajectories | 81_trajectory_tools |  |
| Rotate/Translate (`traj_rotate_translate`) | Structure → Trajectory → Rotate/Translate | intro_structure | structure_trajectories | 81_trajectory_tools |  |
| Save Topol (`traj_save_topology`) | Structure → Trajectory → Save Topol | intro_structure | structure_trajectories | 81_trajectory_tools |  |
| Audifier (`tttr_audifier`) | Tools → Photon data → Audifier |  | tttr_stream_tools | 94_tttr_audifier |  |
| Count Rate Analysis (`tttr_count_rate_analysis`) | Tools → Photon data → Count Rate Analysis | intro_bursts | intensity_traces | 101_photon_data_tools |  |
| TTTR Inspector (`tttr_header_edit`) | File → Data → TTTR Inspector |  | file_tools | 12_handling_tttr_files |  |
| Image Browser (`tttr_image_browser`) | hub: Spectroscopy → Imaging → Tools → Image Browser | intro_imaging | imaging_flim_phasor | 86_image_browser |  |
| LUT Tools (`tttr_lut_tools`) | hub: Tools → TTTR → LUT Tools | intro_decays | tac_linearization | 37_tttr_microtime_lut |  |
| Split/Convert (`tttr_splitter`) | File → Data → Split/Convert |  | file_tools | 12_handling_tttr_files |  |
| TTTR→Time-Window BIDs (`tttr_time_windows`) | File → Data → TTTR→Time-Window BIDs |  | file_tools | 12_handling_tttr_files |  |
| ⇄ .pto (`tttr_to_pto`) | File → Data → ⇄ .pto |  | file_tools | 12_handling_tttr_files |  |
| Updates & Packages (`updater`) | hub: Setup → Updates & Packages |  | application_shell | 90_updater |  |
| User Editor (`user_editor`) | hub: Setup → User Editor |  | measurement_database | 97_settings_hub |  |
| VV/VH Anisotropy Decay (`vv_vh_anisotropy`) | Spectroscopy → Decay → VV/VH Anisotropy Decay | intro_decays | anisotropy | 76_decay_analysis_tools, 10_lifetime_anisotropy_fitting |  |
| VV/VH G-Factor Calculator (`vv_vh_g_factor`) | Spectroscopy → Decay → VV/VH G-Factor Calculator | intro_decays | anisotropy | 91_vv_vh_g_factor | anisotropy_g_factor |
| Zenodo deposit (`zenodo_deposit`) | File → Data → Zenodo deposit |  | data_deposition | 109_zenodo_deposit |  |

## Fit models → theory, manual

The fit window's models (register: `chisurf/settings/` experiment configuration, read by
`chisurf.core.experiments.packaged_experiment_config`).

| Experiment | Models | Introduction | Theory | Manual / guide |
|---|---|---|---|---|
| TCSPC | lifetime (polarized), mixture, parsed decay, acquisition | intro_decays | tcspc_lifetime, anisotropy | manual/fluorescence_lifetime, guides/10_lifetime_anisotropy_fitting |
| TCSPC | FRET: Gaussian, discrete, worm-like chain, SAW-ν, Ising chain, structure | intro_decays | distance_distributions, fret | manual/discrete_fret_rate_constants, manual/wormlike_chain, guides/03_polymer_distance_distributions |
| TCSPC | PDDEM | intro_decays | energy_migration | manual/partial_donordonor_energy_migration |
| TCSPC | acceptor density | intro_decays | acceptor_density | — |
| TCSPC | MaxEnt lifetime, MaxEnt FRET | intro_decays | maximum_entropy | guides/62_maxent_decay |
| FCS | general, parsed, dye shape, MDF, kinetics, MaxEnt (τ), MaxEnt (R_h) | intro_fcs | fcs_correlation, fcs_saturation | manual/fit_of_a_fcs_curve, manual/fcs_calibration, guides/09_diffusion_fcs |
| PCF | parsed | intro_imaging | pair_correlation | guides/55_pair_correlation |
| Image correlation | image correlation, 2-D Gaussian | intro_imaging | image_correlation | guides/45_scan_precision |
| PCH | PCH multi-component, FIDA | intro_fcs | pch_fida | guides/04_fida_pch |
| PDA | simple, Gaussian distance, SAW-ν, dynamic two-state, dynamic N-state, anisotropy | intro_pda | pda2c | guides/11_pda2c, guides/120_pda_histograms |
| PDA | three-colour | intro_pda | pda3c | guides/42_pda3c |
| MFD | 2-D histogram | intro_bursts | mfd_fitting | guides/57_mfd_fitting |
| DEER | Gaussian, Rice, Tikhonov, MaxEnt | choosing_a_path, glossary | deer | guides/121_deer_distance_distribution |
| Stopped flow (hidden) | parsed, reaction | — | — | — |
| Modelling | protein Monte Carlo | intro_structure | protein_monte_carlo | guides/106_protein_monte_carlo |
| Global | global fit, parameter transform | — | global_analysis | manual/creating_fits, guides/60_global_analysis |

# Reading notes

Written while reading the site in the order it offers. Kept short: place, what, what was done.
"open" means nothing was changed yet.

## The whole

| Place | Finding | Done |
|---|---|---|
| `docs/index.md` | said "four layers" and listed six; the manual was not in the list | rewritten as a numbered reading order |
| `getting_started/index.md` | began with the developer install (pixi); no installers, no scope, no map, no first result, no glossary | install moved to `first_hour.md` with the installers first; the page is now the entrance with three groups of pages; the description of the window stayed |
| `getting_started/settings.md` | listed only in the root toctree beside `getting_started/index`; the help viewer takes sections from entries ending in `/index`, so the page was in no tree of the viewer | moved into the toctree of `getting_started/index.md` |
| fit window | offers DEER (4 models); Stopped flow (2 models) is hidden; no theory page, no guide named them | `concepts/deer.md` written; no page for the hidden experiment |
| `manual/fit_models.md` | "all models" links to the reference index; no page lists the models of each experiment with their theory | done: table experiment → model → theory → guide in `manual/fit_models.md` |
| menu paths | three separators: `→` (141 bold paths on 82 pages), `›` (41 on 23), `▸` (41 on 19) | done: `→` on all pages (commit `136addeb1`) |
| guide numbers | 88 and 98 are used twice (`88_fret_docking`, `88_microtime_shifter`; `98_clsm_generator`, `98_imaging_tools`); 68, 69, 71 do not exist | open; file names are stable (rule 1), the numbers carry no meaning for a reader |
| jargon of the developers in pages for users | "native window" (8 pages), "handoff" (6), "emtk" (33), "Qt" (15), "headless" (50), "provenance" (29) | removed from `getting_started/index.md`; other pages open |
| `review_status.json` | entries of 2026-10-26 carry the reviewer name of an AI assistant | open: for the main session (the brief forbids such names in files); new entries use `agent` |
| manual | cites `test/data/...` as "shipped" or "bundled" files; an installed program has no `test/` folder | open |

## Terms and symbols

One table now holds them: `fundamentals/conventions.md#symbols-and-units`. Deviations found:

| Place | Finding | Done |
|---|---|---|
| all | "micro time" / "micro-time" on 87 pages, "microtime" on 34; "macro time" 45 pages, "macrotime" 6; "G-factor" 37, "g-factor" 26, "G factor" 16 hits | new pages use Micro-time, Macro-time, G-factor (ui-glossary); old pages open |
| `concepts/smfret_bursts.md` | `I_{dd}` lower case, `I_{DD}` elsewhere; `\Phi_D` for the quantum yield (`Q_D` elsewhere); "E_raw is the proximity ratio", then `E_PR` for α/δ-corrected values | open |
| `concepts/accurate_fret.md` | signals `I_{11}`, `I_{12}`, `I_{22}` (general for several colours) | open: one sentence that maps them to `I_{DD}`, `I_{DA}`, `I_{AA}` |
| `concepts/pda2c.md` | `F_D`, `F_A` for raw counts (elsewhere F is background corrected); the backgrounds `B_D` and that of the red detector; `E_app` for the proximity ratio | open |
| `concepts/tcspc_lifetime.md` | γ as background share of Fit23 (γ is the FRET detection factor); `b` both binning factor and background; `t_exp` (guide 10: `tMeas`); parameter names of the editor not on the page; no section on uncertainty | open |
| `concepts/fcs_correlation.md` | γ as shape of the focus; the program shows `s` (and `p` in the PAM-derived models) | done: `s`; γ only as the FRET detection factor |
| `concepts/pch_fida.md`, `number_and_brightness.md` | brightness `\epsilon` on one page, `\varepsilon` on the other | open: `\varepsilon` (the program shows ε[kHz]) |
| `fundamentals`, `tcspc_lifetime.md` | `\langle\tau\rangle_f` (9) and `\langle\tau\rangle_F` (15) | conventions table fixed to F as the program shows `<tau>F`; two pages open |
| `manual/fret_lines.md` | `\tau_0` for the donor lifetime without FRET (`\tau_{D(0)}` in the table) and `\tau_D` for the donor lifetime with FRET (τ_D is the diffusion time) | open |
| `fundamentals/conventions.md` | FCS row said the program calls the diffusion time `tauD`, the shape γ | done: table of symbols, FCS rows with the names the program shows, DEER rows |
| `concepts/pda2c.md` (third block) | the background of the two detectors written with retired names (rule bg of `test/test_nomenclature.py`); the model's parameters for it are mean counts per observation, not rates | done: `\bar b` for the mean count, `B_{DD}`, `B_{DA}` only for the rates; the page's line in `test/nomenclature_allowlist.txt` is struck |

Decisions of the third block, taken from the glossary and the program (running text only; a
caption of the program keeps its own spelling):

| Thing | Word in the pages | Not |
|---|---|---|
| time of a photon after the pulse, time since the start | micro-time, macro-time | microtime, micro time |
| ratio of the detection efficiencies of the two polarisations | G-factor | g-factor, G factor (the tool is **VV/VH G-Factor Calculator**) |
| the burst browser | ndX (package `ndxplorer` only in code and in the licensing table) | ndXplorer |
| $\langle\tau\rangle_x$, $\langle\tau\rangle_F$ | species-weighted, fluorescence-weighted average lifetime | amplitude-weighted, intensity-weighted (kept as aliases in the conventions table; a row of the MaxEnt table is **Mean lifetime, weighted by intensity**) |
| use without the window | from a script, from the command line, without a window | headless |
| developer words | taken out of the user pages and of the figure captions: native, Qt-free, facade, fixture, seam, payload, thread, contract, emtk, widget | |

`unify_terms.py '<list of (regex, replacement)>' [apply]` (scratch folder) replaces in running
text only: not in code, links, roles, bold and italic spans, mathematics, tags, anchors and
headings below the title. It does not look into `{figure}` fences; the captions were scanned
with a second script and corrected by hand. Not unified: `manual/fret_lines.md` and the FRET-line
guide write $\tau_F$, $\tau_x$ without the angle brackets.

## Program against text

| Place | Finding | Done |
|---|---|---|
| `chisurf/core/models/fcs/models.yaml`, the 19 PAM-derived entries (from "3D diffusion (D, triplet)") | written for a lag time in **seconds**; every FCS reader delivers **milliseconds**. With the example curve of **Read data → Load example** (truth N = 2, τD = 0.5 ms) the model "3D diffusion (tauD, triplet)" does not converge from its start values (χ²ᵣ 3099, N = −1381, tau_D = −3471); "3D Gauss" gives N = 2.001, td = 0.517 ms, χ²ᵣ 0.870. The test `test/fitting/test_fcs_pam_ab.py` evaluates the equations on an axis in seconds and so does not see it | repaired on `r26-analysis`: the entries take the lag time in milliseconds and keep PAM's units for their own parameters. `concepts/fcs_correlation.md` describes the repaired state (N = 0.713, tau_D = 536 µs, χ²ᵣ 0.87 on the example); the numbers hold only after that branch is merged |
| the same entries | amplitude `1/(sqrt(8) N)`; "3D Gauss…" and the general model use `1/N`. `c = N/(N_A V_eff)` with a PAM-family N is wrong by √8 = 2.83 unless V = (π/2)^{3/2} w_r² w_z is used. The docs never said so | derived on `concepts/fcs_correlation.md` (two rows, one concentration) and in `intro_fcs.md`; which convention the program should keep is the owner's decision |
| `chisurf/core/models/fcs/general.py` docstring | calls the √8 convention that of "the legacy parse catalogue"; it is that of the PAM-derived entries, the legacy "3D Gauss" entries use 1/N | reported |
| `concepts/fcs_correlation.md`, `fcs_factors.png` | draws the triplet as `1 + T/(1−T) e^{−τ/τ_T}`, the text names `(1 − T + T e^{…})` as ChiSurf's form; both exist in the catalogue | the page gives both forms and says which N each one fits |
| `manual/data_import.md` | "**Browse…** picks a file"; the button of the dock is **Add data…** | corrected |
| `manual/fit_of_a_fcs_curve.md` | dock "Logging"; the dock is **Log** | corrected |
| generated plugin pages | wrong or missing "Theory and workflow" links: `burst_bva` → burst_2cde, `burst_analysis` → photophysics_simulation, `img_calibration` → detector_setup; none for `burst_cleanup`, `pda_histogram`, `table_viewer`, `excitation_windows`. The links come from pages that name `chisurf/plugins/<dir>` | open: name the package on the right concept and guide page, then `pixi run docs-plugins` (main session) |
| 8 concept pages | no label (`excitation_windows`, `fret_check`, `live_streaming_analysis`, `metadata_editor`, `data_deposition`, `workflow_agent`, `games`, `application_identity`) | labels added as listed above |

## Checked and right

| Place | Check |
|---|---|
| `concepts/smfret_bursts.md`, E–S line | derived: 1/S_PR = 1 + βγ + β(1−γ)E_PR, so Ω = 1 + βγ, Σ = β(1−γ), β = Ω + Σ − 1, γ = (Ω − 1)/(Ω + Σ − 1): the page is right |
| first-hour example fit | general FCS model on the example curve: N = 2.001, D = 30.2 µm²/s (w_r = 250 nm fixed), w_z = 819 nm, b = 1.001, χ²ᵣ = 0.870 (truth: 2, 31.25, 1000, 1) |
| first-hour burst example | FRET check, example "PIE 2c": 65 671 photons, 170 bursts, grade warn, donor-only 22 %, acceptor-only 12 %, populations at proximity ratio 0.28 and 0.73, S 0.56 and 0.54; the same in two runs |
| IRF time shift `ts` | in time channels (IMP.bff `fit/Convolution.h`) |
| FRET rate | `k = 3/2 κ² (1/τ_0) (R_0/R)^6`, τ_0 the donor lifetime of the quantum yield used for R_0 (`chisurf/core/fluorescence/general.py`) |

## Names of buttons after the interface round

The interface round (branch `r26-ui`) renamed buttons. The documentation uses the new names since
commit `0fd377985`; until that branch is merged the program of this branch still shows the old ones.

| Where | Old | New |
|---|---|---|
| Read data | + Data | Read |
| Read data, File menu | Browse…, Add dataset | Add data… |
| Datasets | + Analysis; Model type | Add fit; Model |
| File → Fits | Load Fit, Current Fit, All Fits, Close all fits | Load Fit…, Save Current Fit…, Save All Fits…, Close All Fits |
| Analysis, Fit box | MCTS, Sample, ⚙, auto, …, First, Last, Local first, Search fit settings | Search model, Sample…, Settings…, Auto range, Change data…, First point, Last point, Fit each dataset first, Search fit settings too |
| curve pickers (IRF, background, linearization) | … | Choose… |
| decay models, Convolution | Type per / exp / full | Excitation Periodic / Single pulse / Full |
| workflow hubs | >>, "Fast-forward n/m" | Run remaining, "Running step n of m"; Load example at the top left |
| FCS Correlator | Ch A/B, µt A/B, Bins, Fine, µt bin, Unload | Channels A/B, Micro times A/B, Bins per cascade, Use the micro times, Micro-time binning, Unload filters |
| Burst Analysis, Data Selection | s, cpm (kHz), B (kHz), IRF (ps); "What this workflow works on" | z0/w0, Brightness (kHz), Background in kHz, IRF width (ps); "Files of this workflow" |
| main window | (text) | the Workspace opens on the **Start** page: Add data…, Load example, Open Project…, Curve Fitting, Burst Analysis, FCS, Image Tools, recent projects |
| every tool | Help, Guide, Load example in different places; `?` | first row of the window: Help, Guide, Load example; in a workflow step: Step help, Step guide |
| Image Tools | Next → Intensity, Next ▶; Resolution, Flow, Colocalization above the numbered steps | one Next at the bottom right; the three tools below the rule |
| Trace browser | HMM, TW, NDX | Intensity trace, Time windows, Open in ndX |
| Burst MLE | Opt, Refit, Opt iterations | Optimize settings, Fit this decay, Optimization iterations |
| Intensity trace; Microtime histogram | HMM Components; Generate synthetic demo | Number of states; Load example |
| decay models, Anisotropy | vm, vv, vh, vv/vh | VM (magic angle), VV (parallel), VH (perpendicular), VV/VH (both together) |
| workflows (burst background, IRF & background, BVA, FCS, count rate) | Channel definition, Channel Definitions | Detector setup (the tool in the menu Setup keeps the name Channel Definition); its help button: Setup help |

Found while writing them in:

- The decay editor of `r26-ui` says, while no IRF is chosen, "the model assumes an infinitely short
  pulse". The model convolves with a synthetic response (generalized normal, `IRF_w` = 0.1 ns at
  `IRF_pos`): with one lifetime of 4 ns the model rises from 10 % to 50 % in 0.11 ns at 1.9 ns
  (`chisurf/core/models/tcspc/classic_editor.py`, description `tcspc_lifetime`). The manual says it
  right ("without one a synthetic IRF is computed").
- `manual/loading__plotting_data.md` named buttons **Files…**, **Folder…**, **Database** that the
  FCS tool does not have; its files come from the workspace (**Input**, **Use selected**). Rewritten.
- A photon file is read by a curve reader (TCSPC · TTTR-file, PCH · PCH (TTTR), Image correlation)
  through **Datasets → right-click → Read as…** (`chisurf.core.registry.data_types.readers_for`).
  The reader pages said only "+ Data"; the route is now on `pch_files.md` and `ics_files.md`.
  PDA is not in that list, although the docstring of `read_as_items` names it.

### The caption check

`python build_tools/docs/check_captions.py` collects every bold span of the pages and looks it up
in the texts of the program (the sources of `*_en.ts`, all strings of `.json` and `.yaml` files,
all string constants of `.py` files; "Tab:Group:Name" split at the colons; a field is known
without its unit, a button without its sign; a menu path when each part is known). `--list`
prints the spans that look like a caption and are not found, `--only <text>` one of them,
`--before <checkout>` the spans another checkout knows and this one does not (exit 1 if any),
`--also <folder>` adds the texts of a sibling program (ndXplorer, ChiMOL, emtk, IMP.bff's
`data` folder for the names of decay models). State after the merge of the interface branch:
5709 bold spans, 3040 texts of the program, 455 that look like a caption and are not; most of
these are emphasis. The candidates that still need a look are tool names written the old way
("FCS Correlator", "TTTR: Correlate", "TTTR Split / Convert") and the captions of guide 76 and 65.

## Pictures of windows

Every screenshot was made again on 29 December 2026 in the new look (emtk 0.1.63, theme `dark`), at
twice the size, by a script, and looked at beside its caption and the page's text. 388 of the 492 pictures under `docs/` are windows of the program and were renewed; the others are
plots, drawings and ray-traced molecules. The records
are in `docs/references/figures.yaml`: `origin` names the script and its function, `recipe` the
command. A picture without a `caption` there takes the one of its page, so a caption is corrected in
one place.

### Making them again

1. `build_tools/docs/picture_run.sh OUT NAME COMMAND...` (Linux, `bwrap`) runs a picture script where
   the tree is `/srv/chisurf`, the settings `/srv/settings`, the scratch folder `/srv/scratch`, the
   user `user` on the host `workstation`, without network and display. The pictures land in
   `OUT/docs`. A complete round is about 220 runs and takes an hour with five at a time.
2. Look at every picture at a size where its text can be read, with the caption beside it. Read the
   text of all of them (tesseract) and search for `/home/`, `/Users/`, `/var/folders`, names and
   e-mail addresses.
3. `python build_tools/docs/shrink_pictures.py FILE...` stores a window with a palette of 256 colours
   (less than half the size); a confocal image or a 3-D view stays in true colour.
4. Copy them into `docs/`, renew the registers (`build_tools/docs/make_registers.py`) and review the
   pages whose text changed.

The pictures come out the same, pixel for pixel, when nothing changed, except for numbers that hold a
date, a temporary folder or a simulation without seed. Comparing a new round with the last one
therefore shows which pictures need a look (more than 0.4 % of the pixels differ).

| Pictures | Script |
|---|---|
| first pages | `docs/guides/screenshots/first_pages.py`, `readme_pictures.py` |
| manual | `manual_general.py`, `manual_fcs.py`, `manual_fitting.py`, `manual_anisotropy.py` |
| guides | `make_screenshots.py`, `screenshots/guides_*.py`, `*_shot.py` and others, by the names of their pictures |
| one tool in one state | `screenshots/tool_windows.py NAME...` (45 functions; none = all) |
| ndX on measured data, and what it hands to ChiSurf | `screenshots/ndx_measured_shot.py NAME...` |

### Helpers

- `screenshots/program_window.py` draws a tool with what the program's window has: fonts, theme,
  painters. `picture(app, path, size)` writes at twice the size, `crop` cuts a part out,
  `in_a_dock()` gives a tool without docks the ground it has in the program.
- `screenshots/emtk_shot.py`: `app_from("<plugin>")` builds a tool as the launcher does (only that
  sets the language), `hand_over(app, plugin, *files)` gives it data through the workspace as a user
  does, `wait(driver, done)` draws frames until a job is finished, `park` rests the pointer on an empty
  place, `render` takes the picture.
- `screenshots/manual_shell.py`: the whole program. `settle(predicate, what)` waits,
  `app.feed_from_workspace(plugin, rows)` is what a double click on a dataset does.

### What to keep in mind

- **Assert the state before the picture.** A field that a tool no longer has, a file queued behind the
  window's back or a computation still running gives an empty window and no error.
- **Hand data over as a user does**, so that the lists of the window show it. Files that ship with the
  sources are copied first where the tool writes beside them (ndX writes its session into a container).
- **A window shows more than its subject**: the path under the dataset list, a demo database with a
  login, a traceback. The namespace makes the paths neutral, the script must replace names in the data.
- The temporary folder needs a name long enough to fill a path field, or the field shows the folders
  above it.
- A live measurement is caught at a chosen moment by a slower simulation (`speed`) and a held
  display (`tool_windows._picture_held`), not by a sleep.
- **Read the guide beside every new picture.** More text than pictures was wrong in this round: buttons
  that moved, numbers from another version, detectors called `green` that are `G|G` now.
- Keep `<settings>/cache` between the runs: with new settings every child process compiles its modules
  again and prints the compiler's warnings into the tool's output.

### Not made again

Windows that still show the old look, because they show a measurement that is not in the test data:

- guide 21: `21_burst_mle_decay_strip`, `21_burst_mle_excluded`, `21_burst_mle_irf_auto`,
  `21_burst_mle_irf_difference`, `21_burst_mle_irf_tuned`, `21_burst_mle_residuals`,
  `21_burst_mle_shift_rows`, `21_data_selection_vv_vh_swapped`, `21_irf_tool_reference_fit`
  (`screenshots/guide_21_mle_shifts.py` makes two of them where the measurement is at hand);
- IRF guide: `irf_estimation_advanced_from_mle`, `irf_estimation_reference_from_mle`,
  `irf_estimator_wres`.

Molecules without a window around them, which do not change with the look: `chimol_biofilm_late`
(needs `IMP.swarm`), `chimol_molmap`, `chimol_npc_molecule`. The eight curves and drawings of the old
Word manual under `docs/manual/_images/` are results, not windows.

Three pictures need an installation that the namespace does not have: `65_record_device` and
`65_record_laser` need `phacq` and a recorded session of libphacq, `88_docking_results` an IMP.bff
that was built with IMP. They are made on a workstation, with a neutral settings folder.

No page uses these files: `16_burst_fcs`, `39_chain_ess`, `chimol_biofilm_early`,
`fcs_toolbox_filter`, `fcs_toolbox_merger`, `emtk_help_font`, `emtk_keyboard_focus` (guides),
`anisotropy_analysis_vh`, `anisotropy_analysis_vv`, `anisotropy_ribbon_tools`,
`anisotropy_two_samples`, `anisotropy_wizard_components_reuse`, `anisotropy_wizard_data_empty`
(manual).

## How to get the names the program shows

`api.model_editor(fit_uid=…)` returns the sections and rows of a model editor with the labels of
the Analysis dock (`n_0`, `sc`, `bg`, `ts`, `x_L,1`, `τ_L,1`, `R_DA,1`, `w_1`, `D[µm²/s]`,
`w_r[nm]`, …). `fit.model.parameters_all` gives the internal names (`scatter`, `background`,
`timeshift`), which a user never sees. Use the first for documentation.

# Theory: what was derived and compared with the program

Every number below was computed on the test machine with the release build of IMP.bff
(0.15.0a2) unless a line says "analysis branch". Statements about calculations are not checked on
the laptop: its IMP.bff is older and gives other numbers.

| Page | What the Model summary rests on |
|---|---|
| `concepts/tcspc_lifetime.md` | `m_k = L_k{P_k[n_0(Δt·(r⊗I)_k + sc·r_k) + B_k] + bg}`; program = equation to 1e-12. Pile-up factor `P_k = S_k/⟨S⟩` over **all** channels, `S_k = y_k/(−ln(1 − y_k/(N_p − C_k)))`, `N_p = (tMeas − N_det·tDead)·rep` (IMP.bff `include/internal/DecayConvolution.h`, `add_pile_up_to_model_ad`); = formula to 8e-11 on the analysis branch. The measurement time comes from photon files, `.sdt` and `.thd`; else 1 s and a note under the fit result. Default weighting (Neyman) biases: background 3 fitted as 1.6, Poisson objective 2.7 |
| `concepts/anisotropy.md` | `F_VV = F[1 + (2 − 3 l1) r]`, `F_VH = F[1 − (1 − 3 l2) r]/G`; needs IMP.bff ≥ 0.15. The choice VV/VH is the **sum** of both, although reader texts say "stacked". ρ and τ are bounded by the excitation period (owner's list). A third rotation is only a log warning |
| `concepts/distance_distributions.md` | weights on a logarithmic axis are p(R)·R (so p is weighted by 1/R against the linear axis): E 0.580 against 0.560 for 50 Å/6 Å. **Linear distance axis** with `Rmin [Å]`, `Rmax [Å]`, `Points` is on the analysis branch |
| `concepts/fcs_correlation.md` | general model = equation to 2e-16, also *Two-focus* and *Components* (`g_D = Σ f_i g_i`, `f_i = x_i/Σx`; analysis branch). The 18 entries taken over from PAM carry `1/(√8 N)`; units µs/µm after the repair on the analysis branch. Errors of the parameters of a merged curve come from the scatter of ≥ 5 pieces (sandwich covariance, `chisurf/core/fitting/repeats.py`, analysis branch): stated 0.60 against a scatter of 0.63 µm²/s, 2.7 times too small without the pieces |
| `concepts/deer.md` | `V(t) = V0[(1−λ) + λ∫K P dr]·B(t − t0)`, `ω_dd = 2π·52.04 MHz nm³/r³`; Rice in three dimensions. Sources read online: Pannier 2000, Schiemann 2021, Fábregas Ibáñez 2020, Chiang 2005a/b |

Open on these pages, each with what to do:

- **DEER MaxEnt: done.** The entropy weight is chosen again at the solution, also for a fit made
  with the Fit button (analysis branch, commit 7ed45b0a7; `_until_chosen` in
  `chisurf/core/fitting/fit.py`). Checked on that branch through `fit_create` + `run_fit`:
  χ²ᵣ 1.106, α 0.0228, mean 39.95 Å, width 3.93 Å for a true 3 Å; a second run changes nothing.
  The page carries these numbers. Until the analysis branch is merged, the program of the
  release state still gives 2.28 and 5.4 Å.
- **Worm-like chain.** The equation on `concepts/distance_distributions.md` (label `concept-wlc`)
  is eq. 77 of Supplementary Note 6 of Barth et al. (arXiv:2107.14770, read as PDF; published as
  J. Chem. Phys. 156, 141501) with the coefficients of eq. 89 of Everaers, Becker, Rosa
  (J. Chem. Phys. 154, 024903). IMP.bff 0.15.0a2 computes the same formula with `c_{−1,2}` =
  **−23/64** and weights without the factor R². The page is written for the corrected formula
  with R². What depends on R² is the paragraph with the label `concept-wlc-weights` and the note
  under it, and nothing else; the manual page and the guides 03 and 82 only link to it. If the
  factor is not taken into the program, change that paragraph and the note. Numbers
  (`home_checks/check_wlc_change.py`; l 100 Å, R0 52 Å, l_p 12 / 20 / 30 Å): exact rms distance
  46.0 / 56.6 / 65.3 Å; program before the repair 25.8 / 31.9 / 39.5 Å, E 0.938 / 0.872 / 0.768;
  corrected with R² 45.7 / 55.6 / 64.5 Å, E 0.678 / 0.487 / 0.326; the old program reaches these
  E at l_p 37 / 52 / 67 Å. They belong into the changelog (*Results that change*), not into the
  theory text. After the repair is merged: compare the program with the formula once more.
- **Stopped flow.** The experiment is hidden (`hidden: True`), so there is no user page. Facts for
  one: the scheme is integrated from the time of mixing; `timeshift` is that time on the axis of
  the data, negative when mixing came before zero; before mixing the scheme rests at its starting
  concentrations; the readers give sqrt(y) errors, which is wrong for a voltage trace.
- **Self-test.** `getting_started/index.md` (label `getting-started-self-test`) describes
  `python -m chisurf --self-test`. The self-test came into `release-merge` on 28 Dec (merge
  f2052dd25), after the last merge into this branch. The text was compared with
  `chisurf/startup/self_test.py` of that state: the six kinds of checks, the words `ok` and
  `FAILED`, the last line `ChiSurf works`, the exit code. Not run by me.
- **Every theory page has its Model summary now** (second block, 28 Dec). What each rests on, with
  the script of the scratch folder `home_checks/` that prints program against formula:

| Page | Script | What was compared; what stays open |
|---|---|---|
| `fret`, `accurate_fret` (FRET lines: section "The lines in closed form"; there is no page `fret_lines`) | `check_fret_basic.py`, `check_accurate_fret*.py`, `check_fret_lines*.py` | E, R, the correction factors and the static and dynamic line against numpy. The FRET calculator starts with κ² = 0.667 written as a number |
| `smfret_bursts`, `bva`, `burst_2cde`, `h2mm` | `check_burst_basics.py`, `check_bva*.py`, `check_2cde*.py`, `check_h2mm.py` | statistics against the equations on a simulated measurement. A FRET-2CDE threshold of 12 counts a third of static bursts as dynamic; the BVA example gives 10.6 % dynamic bursts for a static sample |
| `pda2c` | `check_pda.py`, `check_pda_axis3.py` | count matrix, two-state law, the four axes. `alpha` and `delta` are defined differently from accurate FRET; the measured P(S) is used as P(F); the E and R axes are corrected for γ only |
| `pch_fida` | `check_pch*.py`, `check_fida_*.py` | PCH and FIDA against their generating functions; the bias of a long bin time |
| `accessible_volume` | `check_av.py` | written for branch `r26-av`; repeat when it is merged |
| `mfd_fitting` | `check_mfd.py` | the static example returns a rate of 37 s⁻¹; half a channel offset in `chisurf/core/fluorescence/mfd/patterns.py` (`ChannelResponse._record`); the atoms of the occupation law are 3 to 5 % high (all reported) |
| `maximum_entropy` | `check_mem*.py`, `check_mem_errors.py` | objective, corner, error bars against 40 repeated decays (reported / scatter 0.7 to 1.4). At 10⁵ photons the intensity-weighted mean is 2.7 % low, seven of its listed errors: the weights 1/max(y,1), same for every ν |
| `global_analysis` | `check_global.py` | linked parameters against single fits |
| `pda3c` | `check_pda3c*.py` | probabilities = X·T·M to 1e-16, burst likelihood with background to 1e-13. 11 nodes are not enough for 8 Å and 250 photons (width 6.8 for 8.0). A static fit of 2000 bursts takes 10 minutes; an exchange fit of 4000 bursts did not end in 95 minutes |
| `imaging_flim_phasor`, `number_and_brightness` | `check_phasor*.py`, `check_nb*.py` | phasor of simulated pixels; dead time and background in the moments. Owner's list: the moving-average default, the reference-lifetime field |
| `image_correlation` | `check_ics.py` (parts A to T), `check_ics_form.py` | the repaired reader (release-merge dad8b909e): every number of the page. The page names the choice **Geometry** (**3D (solution)**, **2D (membrane)**) at the top of the model's form, which release-merge gets after 81528a734 (the view `chisurf/core/models/ics/image_correlation.view.json` had no choice for the equation); compare the two captions with the program at the next merge. No setting for a window of lags, no field for a background (owner's list) |
| `energy_migration` (+ `manual/partial_donordonor_energy_migration.md`) | `check_pddem*.py` | the PDDEM rate matrix; the two results are named "share of A/B in the emission" |
| `acceptor_density` | `check_acc.py`, `check_acc2.py` (modes `single`, `tau0`, `range`, `all`, `fixed`), `check_acc3.py`, `check_acc4.py`, `check_acc_form.py` | needs the repaired IMP.bff (c6d1e4c89 and 12c3e3341 of its branch `release-prep`): run with `BFF=<site folder> checks/pyd.sh`. With an older build C/C0 comes back 0.79 to 1.0. `tau0` (shown as τ_D(0) [ns]) is not tied to the donor's lifetime; the donor's lifetime is free at first, which hides the dimensionality |

  Patterns for a check without a window: the ICS reader is fed a stack with
  `ICSReader(reading_routine=None, …)` and `reader._load_images = lambda fn, ch, mtr: images`;
  a parameter is released with `find_parameter(model, name).fixed = False` followed by
  `model.find_parameters()`; a decay model without an IRF needs
  `model.set_scalar("generated_response", 1.0)`.

# Guides

Twenty guides have the box **At a glance** and the section **Check your result**:
`09_diffusion_fcs`, `10_lifetime_anisotropy_fitting`, `03_polymer_distance_distributions`,
`112_fret_check`, `08_burst_variance_analysis`, `115_excitation_windows`, `66_alex_suite`,
`117_burst_sva`, `121_deer_distance_distribution` (new; every concept page must point at a
guide, `test_docs_crosslinks.py`), and since the third block the guides a new user meets first:
`75_fcs_toolbox`, `04_fida_pch`, `24_scan_images`, `67_number_and_brightness`,
`13_burst_identification`, `19_h2mm_hidden_markov`, `23_accessible_volume`, `57_mfd_fitting`,
`60_global_analysis`, `62_maxent_decay`; `41_accurate_fret` has the box and points to its own
section *Trying it without data and checking it works*; `119_burst_variance` has the box and
points to guide 08. About 100 have not; 37 of
them end with a section *Result* and 11 with *Read the result*, which often does the same job.
`27_alex_smfret_workflow` points to guide 66, `11_pda2c` has no example in the tool.
The numbers of a "Check your result" must come from the example the tool loads itself and from
a run on the test machine, or from a test of the tool.

How the numbers of the burst guides were obtained without a window (scripts in the scratch
folder `home_checks/`, each a few lines):

| Guide | Example | Call |
|---|---|---|
| 66, 117, 119 | the ALEX Suite's **Load example** | `chisurf.plugins.burst.alex_suite.api.auto.run_auto([make_demo(folder)])`; its `choices` are the lines of the Results list |
| 115 | the Excitation Windows tool's **Load example** | `chisurf.plugins.core.excitation_windows.demo.make_demo(folder)`, then `detect_windows` and `check_setup` |
| 08 | `burst_selection/tests/data/bh_spc132_sm_dna/m000.spc` | the script of the guide's section *Headless* |
| 121 | the script of the guide's step 1 | `home_checks/check_guide121_deer.py` runs that script as printed, then `fit_create` + `run_fit` for the four models |

The guides of the third block (scripts in `home_checks/`, copied to the folder `checks` of the
test machine):

| Guide | Example | Call | Numbers |
|---|---|---|---|
| 75 | FCS workflow, **Load example** | `check_glance2.py F`: the workflow's own demo, correlated with the settings as they are | G at 0.01 / 0.42 / 10 ms: 2.08 / 1.50 / 1.00 for 2.06 / 1.52 / 1.00; half amplitude at 0.43 ms for 0.42 |
| 04 | PCH, **Load example** | `check_glance2.py P` (`pch/demo.py`) | ε 2.87 for 3.0 (one component), χ²ᵣ 1.81 |
| 67 | N&B, **Load example** | `check_glance2.py N` (`NBViewModel.load_demo()`) | ε 0.50 / 0.98, n 5.99 / 3.03 in the two halves |
| 24 | **6. Pixel-wise MLE**, **Load example**, **Run** | `check_glance.py` | 3456 fits, medians 1.50 and 3.53 ns for 1.5 and 3.5 |
| 13 | Burst Analysis, **Load example**, **Run remaining** | `EMTK=emtk-files checks/py_emtk.sh check_burst_example.py` drives the window (`create_app`, `Driver`) | after the repair of the example (9843d7a6d), `EMTK=emtk-063`: 607 bursts, G 1.143 for 1.15, w0 0.52 for 0.50, τ_D 154 ± 3 for 145 µs, Bg total 1.39 for 1.4 kHz, lifetime 2.97 ns for 3.0 |
| 57 | `examples/mfd_dynamics_timescales.py` (6 minutes) | `checks/py.sh` on the example | rates 37 / 80 / 1474 / 62 960 s⁻¹ for 0 / 50 / 1500 / 60 000 |
| 62 | MaxEnt, **Load example** of the analysis branch | `CODE=chisurf-analysis checks/py_code.sh check_maxent_example2.py`, `check_maxent_draws.py 60` | χ²ᵣ 1.09, peaks 1.02 ± 0.02 ns (60.5 %) and 4.54 ± 0.04 ns; 60 draws: medians 0.95 / 4.50 ns, 61 % |
| 19, 60, 23 | the scripts printed on the pages (guide 31 for H2MM) | run as printed | as on the pages |
| 50 | Particle Tracking, **Simulate**; **Particles** 20, **Spot amplitude** 30, **Seed** 1 to 3 | `EMTK=emtk-063 checks/py_emtk.sh check_tracking_gap.py` (view model of the window, `core.analyse`, the two command lines through `CliRunner`) | defaults: 8 tracks of 60 points, D 0.504 ± 0.10 for gap 0, 1, 2. Dim movies (5 to 6 % of the detections missed): gap 0: 74 to 83 tracks; gap 1: 22 to 24; gap 2: 20 to 21 |
| 49 | Kinetics (GS), **Use Simulation Mode** with its defaults | `check_gs_efficiencies.py` | empty **Efficiencies**: 2879 and 1018 s⁻¹, E 0.237 and 0.749; 0.25, 0.75 held: 2804 and 1019; 0.2, 0.8 held: 3882 and 1511; held without values: refused |
| 45 | RICS Precision, **Predict** with its defaults | `check_rics_precision.py` | *At 8 µs: 3.6 % error (good) — about 1.5x worse than the best dwell (15.8 µs).* Errors 234 / 2.4 / 8.0 / 6.8 % at 0.5 / 15.8 / 211 / 500 µs; D 100: 8.6 % at 37.5 µs, 4.4 % at 211 µs |

**The burst example did not give back its lifetime** (reported 28 Dec; repaired the same day in
9843d7a6d, `okf/references/known-issues.md`). `_polarised` sent every photon to VV or VH; without
the loss of the light polarised along the beam VV + 2G·VH is 3 f(t)/(2 + r(t)), and the window
found 3.14 ns for 3.0 ns. Now a photon is kept with the probability (2 + r)/3. Guide 13 has the
numbers of the repaired example (607 bursts, 2.97 ns for all bursts, median 2.97 ns per burst);
since 28 Dec they stand in one table (*Result of 3. Burst MLE*), so that a later repair of the
example exchanges the cells only.
Left to watch: the diffusion time of the reference dye is 154 ± 3 µs for a simulated 145 µs in this
draw (147 ± 4 µs before the repair); the guide says so. `guides/21_lifetime_from_bursts.md` quotes
the buffer rate of the example in a source line (1.39 kHz now).

**MaxEnt.** The limit "a decay without a response is solved wrongly" was written (a805aefec) and
taken out again (7817f2da6): the cause was the half weight of response channel 0 in IMP.bff,
repaired there. The example now has a response. With **Periodic convolution** on and a period of
10 ns the example's χ²ᵣ did not change on the test machine (1.086), only the shares (0.605 →
0.609): after the pulse the light of earlier pulses has the shape of the decay itself. The guide
therefore only says what the period is. Over 60 draws the row **Width (standard deviation)** had
the truth within two stated errors in 85 % only (median 1.77 for 1.715), and the stated errors of
the example's own draw are at the low end (0.02 ns; median of the draws 0.12 ns).

**Image correlation.** The numbers of the section *Errors of the parameters* (scatter against
stated error) are those of the analysis branch (53df317ee, `test/pipelines/test_image_correlation.py`
and its notes). The table of the six stacks (whole map, ±16, ±8) is from this branch's own runs.
Read against the merged program (release-merge bad1fce4d) on 28 Dec: the four captions, the
rectangle in every frame lag (`fit_set_grid_range` of `chisurf/server/services/fits.py`), the
zero lag at `nx // 2`, `ny // 2` (with **Center zero lag** on, the reader's start value; the page
says so now), the three notes of `Fit._error_note`, 5 pairs of frames and 50 parts
(`ics_core.py`). `check_ics_errors.py <scans> <D> <first seed>` repeats the three rows for
D = 2 µm²/s. The page and `pipelines-analysis.md` had two versions of the whole-map row
(1.97 ± 0.46, 0.45 and 1.96 ± 0.46, 0.44). Run again on 28 Dec with 16 scans of the seeds 21 to 36
(21 is the seed of `test/pipelines/test_image_correlation.py`): whole map 1.99 ± 0.46 (stated
0.44), ±10 pixels 2.00 ± 0.14 (0.13), ±4 pixels 2.00 ± 0.09 (0.09); both pages carry these now.
The row moves with the seeds by more than the two versions differ: seeds 100 to 115 gave
1.83 ± 0.48 (0.41), 2.00 ± 0.15 (0.13), 1.98 ± 0.09 (0.09), seeds 0 to 15 gave 2.17 ± 0.56 (0.47),
2.01 ± 0.17 (0.14), 2.00 ± 0.09 (0.10). The comment in the test still says 1.97 +- 0.46. The fit
of a 64 × 64 map shows *30 parts* for 60 frames and the range `[22, 42, 22, 42]` for ±10 pixels.

**The box in the lag map is the rectangle of the four fields** since the repair of 28 Dec
(`chisurf/emtk/fit_pages/pages/residual_image.py`, `_on_roi_changed`;
`chisurf/core/models/grid_images.py`, `set_grid_range`; `test/gui/test_fit_box_on_a_map.py`).
Before, the dragged box set the smallest and largest index of the fitted vector under it, a strip
of the carpet in one frame lag (`check_ics_box.py`: a box over 5 × 4 lags of 3 frame lags left 55
points, 36 of them outside the box). Now the box is the fit's mask in every frame lag, the fields
of **Analysis** follow it, and a saved project opens with it. `concepts/image_correlation.md`
("The lags that are fitted") and guide 57 (the plot tabs) say so; both sentences were read against
the code and the tests. For an MFD fit the rows of the grid are the proximity ratio and the
columns the micro-time (`test/gui/test_mfd_surface.py`).

**MaxEnt: the error of a single peak** (`check_maxent_peak_errors.py`, 28 Dec). The window's
note said "up to 2.5 times too large", the page "0.8 to 1.3 times the scatter". The first comes
from the analysis branch (`okf/workflows/pipelines-analysis.md`: 1.2 to 2.4, with the ν = 0.01 of
`maxent_decay/test/test_uncertainty.py`), the second from this branch's runs at ν = 10⁻³ and 10⁻⁵.
Measured with the helpers of that test (1024 channels of 25 ps, response of 0.08 ns, 56 grid
values, 40 decays; stated = median of the listed errors, scatter = standard deviation of the
values over the decays in which both peaks were listed), mean of peak 1, mean of peak 2, share:

| Case | Photons | ν = 10⁻² | ν = 10⁻³ | ν = 10⁻⁵ |
| --- | --- | --- | --- | --- |
| lifetimes 1.2 ± 0.15 and 4.0 ± 0.3 ns | 1.5·10⁶ | 1.67, 1.87, 1.69 | 1.18, 1.35, 1.19 | 0.76, 0.79, 0.69 |
| | 10⁵ (27 of 40) | 1.66, 2.07, 1.91 | 1.07, 0.94, 0.94 | 1.02, 1.01, 0.74 |
| distances 40 ± 3 and 60 ± 3 Å | 1.5·10⁶ | 1.39, 1.74, 2.07 | 0.98, 0.96, 1.09 | 0.78, 0.72, 0.62 |
| | 10⁵ (23 of 40) | 2.66, 1.97, 2.41 | 1.67, 1.40, 1.73 | 0.98, 1.18, 1.35 |

So the stated error of a peak follows ν: too large at a large ν, too small at a small one. The
note now says so with the two ends (2.7 at 0.01, 0.6 at 0.00001), help and page give the ranges.
A note that names the range for the ν of the run would be better; that is a change of the program.

**Image resolution (FRC).** `check_frc_window.py` (8 pairs of halves each, with the window of the
program and with `frc._tapered` replaced by the identity): the numbers of the section *The border
of the image*. The program takes off the mean value of each half, not a plane (the commit title
says "mean plane"). The docstring names Nieuwenhuizen et al. for the window; the open text of
that paper (PMC4149789) has no methods part, so the page names no source for the window and
describes what the program does.

Three things found on the way, for whoever writes the next burst guide:

- `demo_run` of `burst_variance/tests` searches the same example with a sliding window (462
  bursts, not the 491 of the CUSUM search of the Simple mode). Bursts and flanks then cover
  nearly the whole file: the strict background selection keeps 0.018 s and one photon, and
  stores 0 / 0.64 / 0 kHz (simulated 0.65 each) with a warning that no reader shows. Reported
  28 Dec; decided: a background that is not determined is no number, the program shows the
  reason and subtracts nothing. `guides/15_background_rates.md` says so already; compare its
  wording with the program when the repair is merged. With the CUSUM run of the Simple mode the
  rates are 0.66 / 0.66 / 0.67 kHz.
- **Cleanup keep** is 1 for every burst that passes the fences, also outside the S range (328
  of 491 in the example; 327 of them in the S range). The cleaned population is keep and
  selected together; `concepts/burst_cleanup.md` says so now.
- Static bursts above the mean shot-noise line: the share depends on how the SD is taken.
  BVA divides by the number of slices k (`ddof: 0` in `variance_analyses.yaml`): 10 to 25 % with
  three slices, about 40 % with thirty (binomial simulation, five photons per slice, p from 0.1
  to 0.9), 35 % on `m000.spc`. SVA and AVA divide by k - 1: 37 to 54 % with three slices, about
  47 % with thirty (ten photons per slice). `burst_variance()` itself defaults to k - 1; a check
  of BVA must pass `ddof=0`, or it reads "about half".

# The built site and the help viewer

State of 28 Dec (`sphinx -E -j 6 -b html`, 487 pages): no warning. 46 965 local links; 58
targets missing, all in the generated source listings (57 back-links to
`development/api.html#chisurf.server.<name>`, because the API page documents
`chisurf.server.app.<name>`; and `_modules/builtins.html`). Search index: lifetime, anisotropy,
FCS, pile-up, DEER, PELDOR, FRET, burst, PDA, glossary, symbol, install, startup, worm-like are
found on the expected page, most by title. Navigation: 9 entries at the top, two levels.

What the help viewer's own renderer cannot do, and how the pages avoid it:

| Construct | In the viewer | Write instead |
|---|---|---|
| `\begin{cases}` | falls back to text | the cases as sentences and separate equations |
| inline `\bmod` | becomes a picture | `\ \mathrm{mod}\ ` |
| inline `\lceil … \rceil` | becomes a picture | "rounded up" in words |
| inline `\otimes` | becomes a picture | the character ⊗ in the text |
| `\ddagger` (in `fundamentals/quenching_mechanisms.md`) | falls back to text | open |
| a MyST comment line (`% …`) | shown as text | no comments in pages |

How a wrapped line changes its meaning (found in the built pages, 28 Dec; all repaired):

| Line begins with | What happens | Where it was |
|---|---|---|
| `%` (a wrapped "… 0 % background") | Sphinx drops the line as a comment, the help viewer prints it | `guides/21_lifetime_from_bursts.md`, `concepts/particle_tracking.md`: half a sentence was missing on the site |
| `+ ` (a wrapped caption **Simulate + Correlate**) | the rest of the paragraph becomes a list item | `guides/18_tttr_simulation.md` |
| an asterisk inside bold (`**2I*: P+2S**`) | the bold ends early; write `2I\*` | `concepts/tcspc_lifetime.md`, `guides/21_lifetime_from_bursts.md` |

Two scripts find them: `percent_lines.py docs` and `line_start_hazards.py docs` (source), and
`raw_markup.py <site>` (asterisks, roles and links that reached the reader as text). Still
open, because the cause is in the program's formatter and not in a page: the reference list
wraps titles and notes in `*…*` without escaping (`chisurf/plugins/core/help/api/bibliography.py`
line 196, `build_tools/docs/make_bibliography.py` line 129), so the entries Maus et al. (2001)
(note "the 2I* statistic") and Kamlet et al. (1983) (title "… parameters pi*, …") show a stray
asterisk and lose their italics.

A test allows six inline formulas that become pictures (`test_render.py`); one is left
(`guides/fret_calibration.md`).

A `{src}` role warns at build time when the file does not exist. Text written against another
branch names such a file as plain code (`chisurf/core/fitting/repeats.py`) until the branch is in.

# The review registry

`python -m chisurf.core.cli help review-check` is the release gate and still fails:
424 pages signed, 2 stale, 6 unreviewed (432 tracked; state at the end of the third block).
The two stale ones (`reference/plugins/index.md`, `plugins/irf_estimator.md`) and the six
unreviewed ones are generated plugin pages, regenerated by the main session after the help
branch. A test demands in addition that no manual page is stale (`test_review_levels.py`); that
holds now. After the merge of release-merge 81528a734, which brought the interface branch's
edits of the pages, 56 were stale; they were read whole (guides, theory) or by their changed
lines (wording pass: 137 pages changed only by the replacement of single words, each changed
line read) and recorded in 6de5d65ed, c8e7e4e7f and the commit of the registers.

How a sign-off was recorded in this round, in two ways:

1. Read whole and checked: the new pages, the theory pages with a Model summary,
   `fundamentals/conventions.md`, `manual/fit_models.md`, the bibliography, `concepts/burst_variance.md`,
   `concepts/excitation_windows.md`, `guides/112_fret_check.md`, the DEER guide.
2. By the difference: a page that was signed whole on 25 Dec and whose text at the start of this
   branch (204280d08) still had the signed hash; every commit that touched it since is of this
   branch; every changed line was read (`git diff -U0 204280d08 HEAD -- <page>`). 9 pages differ
   only in the separator of menu paths (checked by a script), 89 in captions, links and checked
   additions. One commit holds the 77 of them outside the manual (cbee99ae7), one the 22 manual
   pages (0436d0df9); revert these two to take this kind of sign-off back.

After the second block the sixteen theory pages with a new summary and
`reference/file_formats/ics_files.md` are signed again (read whole, bdf99e907). The other 56 were
changed by this branch in single lines (captions, one corrected number) or by the interface
branch (units in round brackets, renamed buttons); each needs a whole read before it is signed.

The 33 stale pages of the first block:

| Kind | Pages | What a sign-off needs |
|---|---|---|
| changed by other branches after the December review | 27, among them `concepts/h2mm.md`, `pch_fida.md`, `parameter_uncertainty.md`, `irf_extraction.md`, `guides/21_lifetime_from_bursts.md`, `66_alex_suite.md`, `15_background_rates.md`, `concepts/terminal.md` | a reading of the whole page |
| generated: the registers `reference/code.md`, `figures.md`, `tables.md`, `parameters.md`, and `reference/plugins/index.md`, `reference/plugins/irf_estimator.md` | 6 | regenerate after the last merge, then sign |

Six entries of `docs/reference/review_status.json` name plugin pages that no longer exist
(`burstwise_import`, `calculators`, `fcs_toolbox`, `games`, `traj_tools`, `wizards`), and the six
generated pages `burst_cleanup`, `burst_variance`, `excitation_windows`, `formats`,
`pda_histogram`, `table_viewer` are unreviewed. They are generated; findings on them: the column
"Default" is empty in every parameter table; `formats.md` lists the panels of the staging
settings as its parameters; four pages say "without declarative parameter sections" although two
of them have a form. The registers (`reference/code.md`, `figures.md`, `tables.md`) are written
by `build_tools/docs/make_registers.py` and are stale after every run.

To see what changed on a stale page since its sign-off: the registry hash is the SHA-256 of the
text with `\n` line ends and without trailing newlines (`content_hash` in
`chisurf/plugins/core/help/api/review.py`); compare with the page at the commit the branch
started from.

# Found outside the pages, not changed here

Each of these belongs to another area; the place is given so that it can be taken up there.

| Place | Finding |
|---|---|
| `chisurf/plugins/core/help/api/bibliography.py` line 196, `build_tools/docs/make_bibliography.py` line 129 | title and note are wrapped in `*…*` without escaping an asterisk inside; two entries of the reference list lose their italics (see "The built site and the help viewer") |
| `chisurf/plugins/burst/burst_cleanup/manifest.json` | `menu_hidden: true`: the tool has no entry of its own in the menu; `concepts/burst_cleanup.md` names it as the step **Burst cleanup** of Burst Analysis and of the ALEX Suite |
| `chisurf/plugins/vv_vh_g_factor/gui/gfactor_emtk.view.json`, interface branch | the panel `mixing` (fields *Channel width (ns)*, *ρ (ns)*, *τ (ns)*, *Target rS*) is drawn by no call of `gui/app.py` (it draws `references`, `parameters`, `batch`, `sample`); the table of *Instrumental parameters* still has the row `dt`, the reference table the columns `rho (ns)`, `tau (ns)`. Read in the code, not seen in the window. `guides/91_vv_vh_g_factor.md` names the row `dt` |
| `chisurf/plugins/core/setup/gui/app.py`, interface branch | the button is **Step through**, the status line counts `Fast-forward n/m`: two words for one thing |
| `chisurf/core/experiments/tcspc/tcspc_sdt.view.json`, `chisurf/core/experiments/pda3c/simulator.view.json`, interface branch | units still in square brackets (`Channel width [ns]`, `R₀ BG [Å]`) |
| `docs/reference/plugins/*.md` (generated) | the column *Default* is empty in the parameter tables of the 93 pages that have one |
| emtk copy `emtk-release` of the test machine | has no `emtk/places.py`; two tests of the help browser fail there at import |
| `chisurf/core/models/ics/image_correlation.view.json` | five panels and no choice for the equation: *Image correlation (2D membrane)* could not be chosen in the fit window; a sample in a membrane fitted with the equation for solution gives N too small by √2. Reported 28 Dec; the choice **Geometry** is added in release-merge |
| `chisurf/core/models/views/tcspc_fret_acceptor_density.view.json` | the description of **Dimensionality** said the three cases "are distinguishable in the fit": only with the donor's lifetime fixed (numbers on `concepts/acceptor_density.md`). The description of the table said "R0 and tauD0 … define C0": only R0 does. Reported 28 Dec; both texts are replaced in release-merge. That the donor's lifetime is free at first is on the owner's list |
| `chisurf/plugins/burst/burst_analysis/sample_session.py`, `_polarised` | the example's sample came back with 3.14 ns for a simulated 3.0 ns; repaired in 9843d7a6d, see "Guides" |
| `chisurf/plugins/microscopy/imaging_tools/gui/app.py` line 267 | the text "Native migration pending for this tool." is shown to the user |
| `chisurf/emtk/fit_pages/pages/residual_image.py`, `_on_roi_changed` | the box dragged in the lag map of an image correlation set a strip of the carpet, not the rectangle it shows; repaired on 28 Dec (the box is the fit's mask in every frame lag), see "Guides", image correlation |
| `chisurf/plugins/fluorescence_decay/maxent_decay/gui/model.py`, `result_notes` | said "The ± of a single peak is up to 2.5 times too large", while `concepts/maximum_entropy.md` had 0.8 to 1.3 times the scatter. Both were measured, at different ν; note, help and page corrected on 28 Dec, see "MaxEnt: the error of a single peak" |
| `chisurf/core/fluorescence/burst/gopich_szabo.py`, `fit` | `fix_efficiencies=True` without `initial_efficiencies` still holds an even spread from 0.2 to 0.8 for a script (the docstring says so); the window and the command line refuse it since 696543b42 |
| `docs/guides/figures/precision_workspace.png` | taken before the noise estimate of the engine was corrected: the status line reads 3.6 % and 1.5x now (3.3 % and 1.4× in the old picture); taken again on 29 December |
| captions of the program | G factor is written "g-factor" (5), "G factor" (3), "G-factor" (2), "G-Factor" (1); micro time "Micro-time …" mostly, also "Micro time", "Micro times A/B", "Use the micro times", and the title "Microtime" |
| `docs/guides/34_exporting_burst_data.md` | names `okf/subsystems/burst-companions.md`, which is not part of the site |

# How the checks were run

On the test machine, outside the repository (folder `out-chisurf-docs`; the check scripts stay
in its folder `checks`, about 50 files of 0.5 MB, the rest is removed at the end):
a wrapper that sets the software graphics and thread variables of `t.sh`, puts the docs branch
(or the read-only copy of the analysis branch) first on `PYTHONPATH` and runs a script with the
release environment. A check script builds its data in a temporary folder, creates the fit as the
program does (`ensure_experiments_registered()`, `SessionState`, `fit_create(state,
dataset_index=0, model_name=…)`, `state.fits[-1]`, `run_fit(state, fit_index=0)`) and prints
program against formula. **A fit made this way is a `FitGroup`**, as in the program; a check that
builds `Fit(...)` directly can pass while the Fit button does not (DEER MaxEnt above).

The tests of the documentation and of the help viewer (`test/test_docs_*.py`,
`chisurf/plugins/core/help/test`): 1310 passed on the test machine on 28 Dec, with the emtk copy
that has `emtk/places.py`; 1323 passed on release-merge bad1fce4d with the emtk of the release
(`EMTK=emtk-063`). Give `t.sh` no `-q` of your own: with two of them pytest prints no summary
line, and the count has to be taken from the dots and "exit 0". With the copy `emtk-release` two tests of the help browser fail at
import ("cannot import name 'places' from 'emtk'"); that is the copy, not the documentation.

# Round of 29 December: every page against the program

Branch `r26-docs2`, from ebfd7e2f7. Aim: a new user can work from the pages, and nothing in them
is false or out of date. Only texts were changed; a fault of the program is listed, not repaired.

## How it was done

Nine parts, each with its own set of pages, in one worktree, commits by path: decays and the fit
manual; FCS and counting; the burst workflow; kinetics, PDA and photon tools; imaging; structure,
calculators and the shell; theory of decays, FRET and structure; theory of bursts, FCS and imaging;
the developer pages. One part held the shared files (index pages, glossary, registers, generated
pages, bibliography, release notes, README, this page).

For a page of a tool the names came from the program, not from another page:

- menus and ribbon from a dump of the running main window (menu bar: File, Spectroscopy, Structure,
  Tools, View, Macro, Settings, Help; a tool whose display name begins with `Setup:` is under
  **File → Setup**; Help holds AI Agent, About ChiSurf, Documentation);
- captions of buttons and fields from the `view.json` of the tool and its `gui/app.py`;
- commands from `csc … --help`;
- numbers from a run of the example on the test machine with the libraries of the release (about
  100 scripts; a fit is made with `fit_create` + `run_fit`, as the program does).

No window was opened by most parts: a statement about a window rests on its form file, the code
that draws it and the pictures. Theory pages were compared with the cited paper where it could be
read, and with the code.

What a tool takes as input was wrong on many pages in the same way: tools take rows of their
**Input** section (the Datasets workspace; a file dropped on the ChiSurf window lands there). A
tool with one input takes a click on the row, a tool with many has **Use selected**. "Browse…",
"Open folder…", "Add files…", "Load stack" do not exist in most tools.

## What changed

- **Order for a newcomer.** First page → installation → main window → first fit → map from data to
  path. `guides/index.md` has a table "Your data | First guide | Then" and the table "Where each
  guide starts" with the menu path, the step of a workflow or the script, for all 124 guides
  (checked by a script against the menu dump). `concepts/index.md` is grouped by field, each with
  its introduction and first guide. `manual/index.md` says what the manual covers.
- **Own data.** Each introduction (`getting_started/intro_*.md`) says how the own file gets into the
  tools. `intro_bursts.md` has the whole way photons → bursts → E–S → corrected E → lifetime per
  burst, with the three places where the program makes it hard (below).
- **Numbers from runs** replaced old ones in about 30 pages, among them: PCH help (mean count per
  bin 0.157·ε·⟨N⟩), guide 05 (V_eff 2.850 fL), guide 72 (251/182/184 nm), guide 82 (τ_F 2.1 ns at
  20 Å), guide 80 (41 of 151 sites without accessible volume), guide 78 (F-test numbers), guide 91
  (G 1.201 ± 0.004), guide 32 (rewritten on the workflow), guide 41 (report of the simulated
  calibration), the FCS walk-through of the manual.
- **Theory set right:** static orientations keep ⟨κ²⟩ = 2/3 but lower ⟨E⟩ (0.38 at R0); the pile-up
  sum; G of Schaffer 1999 is the inverse of the page's G; the time-resolved κ² regime; DEER range
  15–80 Å; the Costes rule as the program applies it; the kernel cut of 2CDE; Alexa 488 in the
  reference dyes (435 µm²/s at 22.5 °C, Petrášek & Schwille 2008).
- **`docs/development/`**: 19 plans and working papers of finished work are deleted (16 + 3); 17
  pages and `api.rst` describe the present program. `docs/conf.py` takes the version from
  `chisurf.core.info`.
- **Release notes** (`CHANGELOG.md`): regrouped from 1653 to about 980 lines. Summary, *Results that
  change* by field (which numbers of older versions were wrong and by how much), Added, Changed,
  Removed, Fixed in ten groups, *Known limits* (12 points from
  [known issues](../references/known-issues.md)). 175 entries of the time of the Qt windows are
  left out; the file before is in commit cbce39725.
- **README**: the source build needs tttrlib, mmfdb and chimol beside the checkout (the links in
  `modules/`); the Docker steps are gone (the Dockerfile is broken, below).

## Coverage

Of 452 pages under `docs/` (without `_old_manual`): 283 read whole and checked, 141 generated
(tool pages, registers, literature page, parameter glossary, flrCIF vocabulary), 29 read in part or
by their names only. Of 139 help pages of tools: 101 read whole.

Read in part or by captions, menu paths and commands only:

- guides 36, 44 (1986 lines; 102 command names checked, 30 run), 40, 50, 52, 53, 57, 59, 64, 65, 70,
  73, 90, 95, 96, 100, 102, 109, 113, 25, 37, 39 (§5–12), `fret_calibration`, `saving_projects`;
- manual `overview_2`, `fret_lines` (still writes τ_x/τ_f), `fcalculator`;
- `getting_started/browser_version.md` (tables of missing tools and timings not compared with a
  browser build);
- help of: acquisition (2), `flc_2d`, `fcs_filter_calculator`, `tr_anisotropy`, `vv_vh_anisotropy`,
  `burst_2cde`, `burst_variance`, `burst_bva`, `burst_fusion`, `setup_channel_definition`,
  `spectra_downloader`, `lightpath_simulator`, `plot_settings`, `style_manager`, `plugin_manager`,
  `plugin_check`, `project_browser`, `table_viewer`, `zenodo_deposit`, `metadata_editor`,
  `mmfdb_admin`, `user_editor`, `switch_user`, `updater` (2), `about`, `code_editor`, `terminal`,
  `ai_settings`, the five games, `quenching_estimator/gui/analysis_help.md`.

Numbers that were not run again are listed in the reports of the parts; the larger ones: guide 57
(timings), 120 (example), 116 (timing table), 118 (raw clock), 14 (script), 50 (tracking), the
stored runs quoted on `fitting_objectives`, `parameter_uncertainty`, `quenching_inference`,
`tac_linearization`, `irf_extraction`, `deconvolution`.

## Checks at the end

- Built site (sphinx 9.1, on the test machine, from the whole copy): succeeded, 0 warnings, 469
  pages. Build from a tree with its git history: the copy without it names itself 26.dev12.
- Rule tests on the laptop (`test/test_docs_*.py`, guides, help seam, okf, tooltips, nomenclature,
  i18n literals): 1427 passed, 12 skipped, 1 failed (three links in okf to a deleted page; repaired,
  then 85 passed, 2 skipped for the okf and history tests). `test_nomenclature.py` skips where
  `modules/ndxplorer` is not checked out; the audit was run by hand
  (`python -m build_tools.dev_utils.nomenclature_audit --hits`): no new hit, allowlist shrunk by five.
- `make_registers.py --check`, `make_bibliography.py --check`, `okf_frontmatter.py --check` (313
  pages), okf baseline (0 findings), ruff: pass.
- Links: 95 addresses outside DOIs answered (the PicoQuant note on diffusion coefficients leads to
  another page of the publisher; the bibliography links its archived copy). All 396 DOIs of the
  bibliography at the start resolve and 381 agree field by field with the registry (15 differ in
  typography, print year or subtitle); the 7 entries added in this round were compared with
  Crossref by the parts. The literature page lists 411 works.
- The 13 dyes of `chisurf/core/fluorescence/reference_diffusion.json` agree with the table of
  Kapusta 2010 (archived copy read).

## The review records are not renewed

`help review-check`: 169 signed, 264 stale, 0 unreviewed (433 tracked). Stale are the 179 pages
read whole in this round, 70 generated pages and 15 pages read in part (`browser_version`, guides
36, 39, 44, 50, 52, 53, 57, 73, 95, 100, 102, 109, `fret_calibration`, `saving_projects`). The four
records that were stale before (`acceptor_density`, `accessible_volume`, `kappa2_orientation`,
`reference/settings`) can be renewed: all four pages were checked whole against the program.

The sign-off was not written: the permission system of the agent session refused the command
twice as a sign-off by an agent that clears a release gate (once for all 264, once for the 179
pages read whole). It has to be run by the owner or with the owner's consent, through the laptop
queue:

    python -m chisurf.core.cli help review-set --ai <paths>

The 179 pages read whole are all stale pages of `docs/concepts` (without `flrcif_vocabulary.md`),
`docs/fundamentals`, `docs/getting_started` (without `browser_version.md`), `docs/guides` (without
the 14 named above), `docs/manual`, `docs/reference/file_formats`, and `docs/reference/settings.md`,
`parameter_linking.md`, `user_models.md`. The 70 generated pages are made again and signed after
the last merge anyway. For the 15 pages read in part, decide between a whole read and a sign-off
by the difference (see "The review registry" above for how that was done before).

Until then one test fails:
`chisurf/plugins/core/help/test/test_review_levels.py::test_the_shipped_manual_records_its_ai_review`
(20 pages of the manual are stale).

## Faults of the program found (not repaired here)

Where a user loses the way:

| Place | Fault |
|---|---|
| `chisurf/plugins/fluorescence_decay/lltf/gui/app.py` 584–586, `gui/model.py` 179–200 | Lazy Lifetime Analysis reads a workspace curve again from its file with its own reader: an IBH text file gives "Error loading decay data", or channel numbers are taken as ns |
| Burst Analysis, **Load example** | one colour: no E, no S; no 2-D E–S histogram in the tool; corrected E only behind **Advanced** → Accurate FRET → **Calibrate** |
| `chisurf/plugins/core/acq/gui/sim_setup.py` 520 | `SimulationSetupDialog` is opened by nothing; guide 18 and its picture describe it |
| `chisurf/plugins/tttr/tttr_image_browser/gui/browser_emtk.view.json` 77; `trace_browser_emtk.view.json` (Folder) | tooltips name "Open folder" / "Open" and dropping a folder; neither exists |
| `chisurf/plugins/burst/bid_to_analysis/__init__.py` 66 | a `.bst` per state of Intensity trace cannot be converted; `gui/app.py` 409–414 still shows "Unique output folder", "ZIP output" |
| `chisurf/plugins/vv_vh_g_factor/gui/model.py` 106, 1281, 1547 | `link_l1_l2` has no control: only **Load example** solves l1 and l2 apart |
| `csc proteinmc`, Docking & Screening | stop in the installed program (no RMF writer); `csc fret evaluate` / `screen` work, with a warning from `modelling/fret/core/screening.py` 54 on every run |

Wrong or doubtful values:

| Place | Fault |
|---|---|
| `chisurf/core/fluorescence/reference_diffusion.json` 348, 367 | Sucrose 458.6 and Ribonuclease A 119.0 are stored as values at 25 °C; they are the values at 20 °C of the cited table. No Alexa 488 or 568, the dyes of the manual's calibration. The 15 links to the PicoQuant note lead to another page |
| `docs/manual/fcs_calibration.md` | the example takes D = 414 µm²/s for Alexa 488; that is Rhodamine 6G at 25 °C. The page says so; the numbers of the example are unchanged (owner's decision) |
| `csc accurate-fret --simulate` | δ comes back 0.064–0.066 for a declared 0.060 in three seeds (σ 0.004) |
| `chisurf/plugins/burst/burst_analysis/api/workflow.py` 164–183 | the docstring example names the detectors "green"/"red"; `bva("G|G", "R|G")` then raises; `select_bursts` defaults give 73 bursts where the command line gives 71 |
| `chisurf/core/models/tcspc/parse/tcspc_model.yaml` 27, 44 | Transient-Quenching has `Nq**2/Vav`, Smoluchowski `Nq/Vav` (no effect at Nq = 1) |
| `chisurf/core/settings/constants/structure.json`, "Quencher" | a second table of quenching rates, read at `core/support/common.py` 11 and `core/structure/av/__init__.py` 705, not the one QuEst uses |
| IMP.bff `include/internal/DecayConvolution.h` 818 | the pile-up sum includes channel i (effect at most y_i/N_p; Coates 1968 could not be read) |
| mmfdb dictionaries `mmfdb_workflow_ext.dic` 2878, `mmfdb_flr_ext.dic` 2148 | text of `rapp` and of `r_ss_i` does not agree with what ndX computes and with `concepts/anisotropy.md` |
| `chisurf/core/registry/data_types.json` 31, `core/data_kinds.py` 128 | list `.xtc`, `.trr`, `.nc` as trajectories; only DCD, PDB and CIF are read |

Words and names in windows: "Warinng" (`burst_ebfret/gui/app.py` 399); "Native migration pending
for this tool." (`imaging_tools/gui/app.py` 267, 754); "Qt class is remaining migration debt"
(`model_manager/gui/models_emtk.view.json` 58); "without starting the Qt application"
(`chisurf/emtk/__main__.py` 1); "Record" for the tool the menu calls Acquisition
(`core/acq/gui/record.view.json` 2); "Parallel/Perpendicular" (`gfactor_emtk.view.json`,
`tcspc_csv.view.json`, `tcspc_tttr.view.json`, `burst_mle_analysis/state_split.py` 181–182); units
in square brackets (`classic_editor.py` 667–668, `tcspc.layout.json` 175, 195, 196, `deer/deer.py`
179–273); two names for one parameter (editor `τ_L,1`/`ts`/`bg`, Parameter scan `t0`/`timeshift`/
`background`); the file format in the captions of three buttons that add maps to the imaging file
(`img_pixel_nb/gui/nb.view.json` 25 and the micro-time and phasor steps); "Olga" as the name of a method in Pair Selection; "legacy" in tooltips
(`core/formats/burst_folders/gui/app.py` 160, 343); `boarding/app.py` 1 says eight steps, there
are seven.

For developers: `Dockerfile.linux` 41 runs pytest on the folder `unittests`, which is gone, and line
16 installs a package Debian 12 does not have (`pixi.toml` 389, task `test-linux`);
`.github/workflows/pixi-ci.yml` 6 has an input that is never read, line 23 builds on branches the
branch model does not name; `build_tools/dev_utils/export_fitting_parameters.py` 316,
`export_fcs_parameters.py` 176, `fill_fcs_descriptions.py` 221 have wrong default folders (a run
gives 297 parameters, the tracked registry has 179); `chisurf/plugins/README.md` is a PyQt5
recipe; `chisurf/plugins/chimol/test/test_mouse_mode.py` 9 names a deleted page;
`docs/development/licenses.md` is of 20 October (emtk 0.1.27, IMP.bff "not installed", one dead
link); a fresh public clone cannot be built, because `modules/chimol` points to a private folder.

## Decisions that wait for the owner

Each with the recommendation of the part that found it.

| Question | Recommendation |
|---|---|
| Review records: who signs the 264 stale pages, and the 15 read in part by the difference or after a whole read? | sign the 249 by the one command; whole read for guides 44 and 57, difference for the other 13 |
| FCS calibration chapter: recompute the example with the value of Alexa 488 (435 µm²/s at 22.5 °C; the volume becomes 1.87 fL instead of 1.74 fL)? | yes, with the temperature of the measurement; store each dye of the table with its temperature |
| Lazy Lifetime Analysis: take the workspace curve as it was read, not the file again? | yes, before the release: a BH/IBH text file is the first thing a user tries |
| Burst Analysis **Load example**: a two-colour PIE measurement in place of the one-colour one? | yes: with one colour a newcomer sees no E, no S and no correction |
| ProteinMC and Docking & Screening without the RMF writer: write PDB or DCD? | yes; until then the pages say that they stop |
| Simulation setup dialog (guide 18) has no way in | a button on File → Setup → Settings → Acquisition, or drop the section and the picture |
| Image Browser and Trace Browser cannot open a folder although the tooltips say so | correct the tooltips now, an "Open folder" action later |
| `Dockerfile.linux` and the task `test-linux` do not work | remove both |
| The source build needs the private viewer beside the checkout | make the viewer optional for a source build |
| `docs/_old_manual` (88 MB, the Word original) | remove once the pictures that name it as origin are made again |
| Release notes: 175 entries of the time of the Qt windows are left out | keep them out (git keeps them) |
| Costes thresholds in Colocalization: pixels below both (program) or below either (Fiji Coloc 2)? | either, as Coloc 2 |
| Acquisition or Record: one name for the tool | Acquisition, as the menu |
| G-Factor Calculator: a tick box "l1 = l2" | yes, so that the example and own data behave the same |
| One name per parameter in Parameter scan and Global View (`t0` or `τ_L,1`) | the label of the editor; short names only in scripts |
| Pair Selection shows a method under a first name | name it after the method |
| `concepts/quenching_inference.md` and `tac_linearization.md` read as diaries of runs and name own samples | keep the method, move the diaries here, neutral sample names |
| Guide 21: three pictures show the program before and after a repair | remove them |
| Guide 46 keeps anecdotes of the development in the past tense | one sentence each |
| `docs/development/benchmarks.md`: four sections on the inner working of the viewer | keep the numbers, cut the detail |
| Manifest keys `deprecated` / `deprecation_message` (23 manifests) | remove them with the retired tools |
| Axial ratio of a PSF: help says 2.5–3, guide 93 2.5–4, the example has 5.0 | one range in both and an example inside it |
| Rhodamine 110: 470 µm²/s at 25 °C against Gendron's 440 (probably the same value at 22.5 °C); ATTO 550 → ATTO 643 R0 = 65 Å has no source | confirm the temperature in the paper; compute R0 with the FRET Calculator and say so |
| δ of the simulated Accurate FRET example is 0.004 to 0.006 too large in three seeds | check the background of the simulated table before the release |

## Pictures to make again

`guides/figures/24_intensity_tool.png` (shows a temporary path), `88_microtime_shifter.png` (earlier
example), `21_burst_mle_irf_difference.png` (fields the tab does not have), `21_burst_fit_steps.png`,
`21_reference_fit_steps.png`, `21_mle_reference_before_after.png` (earlier versions of the
program), every picture with the ribbon entry "VV/VH Anisotropy Decay", `vv_vh_native_primary_window.png`,
`88_docking_results` (needs an IMP build); to look at: `alex_creator.png`,
`burst_fcs_native_primary_window.png`, `35_burst_selection_files.png`, `98_clsm_generator.png`,
`97_settings_*.png` (list with FRET distance axis and Zenodo), `fcs_saturation_tool.png` (caption
1.494 / 2.67, the command gives 1.492 / 2.68).

# State

| Part | State |
|---|---|
| Names and anchors | fixed, above |
| Reading notes | above; the guides were not read one by one |
| Introductions | written: `getting_started/` (scope, map, first hour, seven methods, glossary), `fundamentals/conventions.md#symbols-and-units`; DEER is in the map, the glossary and the symbols |
| Theory | Model summary on the 23 pages of an analysis (the five of the first block and the eighteen of the second), each compared with the program; table under "Theory" |
| Guides and manual | twenty guides with aim and result (every number of a *Check your result* from a run on the test machine; table under "Guides"); the wording pass of the third block (one word for one thing, no developer words, table under "Terms and symbols"); `manual/fit_models.md` lists the models of every experiment with theory and guide; menu paths use one separator (→) on all pages |
| Captions | blocks 1 to 7 of the interface round are written in (block 7: labels written out, units in round brackets, checked against the `view.json` files of `r26-ui`); the program of this branch still shows the old ones until `r26-ui` is merged. Old captions that stay because their tool was not renamed: `r_max[Å] (0=auto)` (DEER), *Min area (px)* (Regions), **Clear all** (FRET lines), **Output** (ALEX creator) |
| Pictures of windows | the five of the first pages made by `docs/guides/screenshots/first_pages.py` on the merged program (28 Dec); all others on 29 December, see "Pictures of windows" |
| Built site, help viewer | see "The built site and the help viewer" |
| Review registry | 264 stale after the round of 29 December; the sign-off is one command and waits for the owner (see "The review records are not renewed") |
| Every page against the program | done on 29 December for 283 of 452 pages and 101 of 139 help pages; the rest is generated or listed under "Coverage" |
