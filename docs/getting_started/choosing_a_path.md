---
type: Getting Started
title: Which measurement answers which question
description: A map from the question you have to the measurement that answers it, and from the data you have to the tool of ChiSurf to open first, with the introduction, theory and guide for each path.
tags: [getting-started, introduction, overview, workflow, decision]
anchor: intro-choosing-a-path
---

(intro-choosing-a-path)=
# Which measurement answers which question

This page has two tables. The first starts from a question and names the
measurement that answers it. The second starts from the data you already have
and names the tool to open first. Each row links to the introduction of the
method; the introduction links on to the theory and to the step-by-step guide.

(intro-which-measurement)=
## From the question to the measurement

| You want to know | Measure | ChiSurf determines | Introduction |
|---|---|---|---|
| How long the excited state lives; how many species with different lifetimes there are | fluorescence decay by TCSPC, with an instrument response | lifetimes $\tau_i$ (ns) and their fractions $x_i$ | {ref}`intro-decays` |
| How fast a dye or a molecule rotates; whether a dye is free or stuck | decays polarized parallel (VV) and perpendicular (VH) to the excitation | rotational correlation times $\rho_i$ (ns), anisotropies $r_0$, $r_\infty$ | {ref}`intro-decays` |
| The distance between two dyes in the whole sample, and how broadly it is distributed | donor decay without and with acceptor | FRET efficiency $E$, distance $R_{DA}$ (Å), width of the distance distribution | {ref}`intro-decays` |
| How many molecules are in the focus, how fast they diffuse, how bright they are | intensity fluctuations of a nanomolar solution (FCS) | number $N$, diffusion time $\tau_D$ (ms), diffusion coefficient $D$ (µm²/s), brightness | {ref}`intro-fcs` |
| Whether two molecules move together (binding) | two-colour cross-correlation (FCCS) | amplitude of the cross-correlation relative to the autocorrelations | {ref}`intro-fcs` |
| Whether a molecule is a monomer or an oligomer | distribution of photon counts (PCH, FIDA), or number and brightness in an image | brightness per particle and number of particles | {ref}`intro-fcs`, {ref}`intro-imaging` |
| Which FRET states a mixture contains, molecule by molecule | photon bursts of freely diffusing single molecules, best with alternating excitation (PIE or µs-ALEX) | $E$ and stoichiometry $S$ per burst, lifetime and anisotropy per burst | {ref}`intro-bursts` |
| Whether a broad FRET peak is one state, several states or a molecule that changes during the burst | the same bursts | variance tests (BVA, 2CDE), FRET lines, the shape of the histogram (PDA) | {ref}`intro-bursts`, {ref}`intro-pda` |
| How fast states interconvert | bursts (µs to ms), traces of immobilized molecules (ms to s), or FCS (ns to ms) | rate constants from hidden Markov models, dynamic PDA, filtered FCS | {ref}`intro-bursts`, {ref}`intro-pda`, {ref}`intro-fcs` |
| Where in a cell a species is, and what its lifetime is there | laser-scanning image with TCSPC (FLIM) | intensity, lifetime and phasor per pixel or region | {ref}`intro-imaging` |
| How molecules move in an image | image series or scan with known pixel times | diffusion and flow from image correlation, tracks of single particles | {ref}`intro-imaging` |
| The distance between two spin labels, as a second kind of distance for the same structure | four-pulse DEER (PELDOR) trace from a pulsed EPR spectrometer | distance distribution $P(r)$ (Å), modulation depth, background | {ref}`concept-deer` |
| Which structure agrees with the measured distances | distances from decays or bursts, and structural models | the volume each dye can reach, predicted distances, ranking of models | {ref}`intro-structure` |
| Whether a planned experiment can answer the question at all | nothing yet | simulated data with known truth, analysed like a measurement | {ref}`intro-simulation` |

(intro-data-to-path)=
## From the data to the tool

```{figure} figures/path_map.png
:name: fig-path-map
:width: 100%

**From data to result.** Left: what you have. Middle: what to open in ChiSurf.
Right: what you get. A photon file of a solution measurement first becomes a
decay or a correlation curve and is then fitted like any other.
```

Files enter ChiSurf in one way: drop them on the window, or use the **Read data**
dock. They appear in the **Datasets** dock, and every tool takes its input from
there ({doc}`/manual/data_import`).

| You have | You want | Open | Then read |
|---|---|---|---|
| A decay as text (counts per channel), with an instrument response | lifetimes | **Read data** with *Experiment* TCSPC, then a fit with the model *Lifetime* | {doc}`/guides/10_lifetime_anisotropy_fitting`, {doc}`/manual/fluorescence_lifetime` |
| A decay without an instrument response | an instrument response | *Spectroscopy → Decay → IRF Estimation* | {doc}`/guides/irf_estimation` |
| Decays VV and VH | rotation times, anisotropy | *Tools → Wizards → Anisotropy Wizard* | {doc}`/manual/anisotropy_wizard` |
| One decay, and no model in mind | a first answer: how many lifetimes | *Spectroscopy → Decay → Lazy Lifetime Analysis* | {doc}`/guides/76_decay_analysis_tools` |
| Donor decays with and without acceptor | a distance distribution | a TCSPC fit with a FRET model (*FRET: Gaussian distances* and others) | {ref}`concept-distance-distributions` |
| A photon file of a solution or cuvette measurement | a decay to fit | *Spectroscopy → Decay → Histogram-Microtime* | {doc}`/guides/89_microtime_histogram` |
| A photon file of a nanomolar solution | a correlation curve | *Spectroscopy → Correlation → FCS* | {doc}`/guides/09_diffusion_fcs`, {doc}`/manual/correlator` |
| A correlation curve | $N$, $\tau_D$, concentration, $D$ | **Read data** with *Experiment* FCS, then a fit | {doc}`/manual/fit_of_a_fcs_curve`, {doc}`/manual/fcs_calibration` |
| A photon file of single molecules, pulsed interleaved excitation (PIE) | whether the measurement is usable | *Spectroscopy → Single-Molecule → FRET check* | {doc}`/guides/112_fret_check` |
| The same file | bursts with $E$, $S$, lifetime | *Spectroscopy → Single-Molecule → Burst Analysis* | {doc}`/guides/27_alex_smfret_workflow` |
| Photon files with µs-ALEX | bursts with $E$, $S$ | *Spectroscopy → Single-Molecule → ALEX Suite* | {doc}`/guides/66_alex_suite` |
| A table of bursts | populations, gates, correction factors | *Tools → Views → ndX* | {doc}`/guides/46_ndxplorer`, {doc}`/guides/41_accurate_fret` |
| Bursts of one population | distances from the shape of the histogram | *Spectroscopy → Single-Molecule → PDA histograms*, then a PDA fit | {doc}`/guides/120_pda_histograms`, {doc}`/guides/11_pda2c` |
| Bursts that seem to change state | rate constants | *Burst Analysis*, step *Burst segmentation (H2MM)* | {doc}`/guides/19_h2mm_hidden_markov` |
| Binned traces of immobilized molecules | states and rate constants | *Spectroscopy → Kinetics → Hidden Markov model* | {doc}`/guides/54_hidden_markov_models` |
| A scanned image as photon file | intensity, lifetime and phasor images | *Spectroscopy → Imaging → Image Tools* | {doc}`/guides/24_scan_images` |
| An image stack (TIFF) | tracks of particles | *Spectroscopy → Imaging → Particle Tracking* | {doc}`/guides/50_particle_tracking` |
| A DEER trace (Bruker `.DSC` with `.DTA`, or text) | the distance distribution of two spin labels | **Read data** with *Experiment* DEER, then a fit with a DEER model | {ref}`concept-deer`, {doc}`/guides/121_deer_distance_distribution` |
| A structure and labelling positions | where the dyes can be, expected distances | *Structure → Modelling → ChiMOL* | {doc}`/guides/23_accessible_volume` |
| Measured distances and many structural models | the models that agree | *Structure → FRET → Docking & Screening* | {doc}`/guides/88_fret_docking` |
| Burst folders or tables written by other programs | the same data in ChiSurf | *File → Data → Formats* | {doc}`/guides/12_handling_tttr_files` |
| No data yet | a test of the planned analysis | the simulators, see {ref}`intro-simulation` | {doc}`/guides/18_tttr_simulation` |

## If two paths fit

- **Ensemble decay or single molecules for a FRET distance?** A decay of the
  whole sample has many photons and resolves distance distributions, but it
  averages over everything in the sample, including molecules without
  acceptor. Bursts sort the molecules first and then have few photons per
  molecule. Many studies use both: bursts to find and select the species, the
  pooled photons of a selected species for the decay.
- **FCS or bursts?** FCS needs several molecules in the focus at any time
  (about 0.1 to 10) and gives averages over all of them. Burst analysis needs
  a sample so dilute that the focus is empty most of the time, and gives a
  value per molecule. The same instrument records both; only the
  concentration differs.
- **PDA or a hidden Markov model for dynamics?** PDA uses the histogram of
  many time windows and needs correct brightness and background; a hidden
  Markov model uses the order of the photons inside each burst. They are
  sensitive to similar time scales and should agree.

## See also

- {ref}`intro-what-chisurf-is` for the scope of the program.
- {ref}`intro-first-hour` to try a first fit and a first burst analysis without
  your own data.
- {doc}`/guides/index` for the complete list of guides.
