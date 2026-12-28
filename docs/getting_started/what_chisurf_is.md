---
type: Getting Started
title: What ChiSurf is for, and what it is not
description: ChiSurf analyses fluorescence measurements in which single photons are counted — decays, correlation curves, single-molecule bursts and scanned images — by fitting models with physical parameters; this page says what it takes in, what comes out, and what it does not do.
tags: [getting-started, introduction, overview, scope]
anchor: intro-what-chisurf-is
---

(intro-what-chisurf-is)=
# What ChiSurf is for, and what it is not

ChiSurf analyses fluorescence measurements in which single photons are counted.
From such a measurement it takes the arrival times of the photons and returns
physical quantities: fluorescence lifetimes, rotation times, FRET efficiencies
and distances, numbers of molecules, diffusion coefficients, rate constants.
It does this by **fitting a model** whose parameters are those quantities, and
it reports how well each parameter is determined.

## What it takes in

| Data | Typical file | Where it comes from |
|---|---|---|
| Photon stream (every photon with its macro-time, micro-time and detector) | `.ptu`, `.ht3`, `.spc`, the photon files of phconvert, ChiSurf's own `.pto` | confocal microscope with time-correlated single-photon counting (TCSPC) |
| Decay histogram | text or CSV with counts per time channel, Becker & Hickl `.sdt` | cuvette lifetime spectrometer, or a photon stream histogrammed in ChiSurf |
| Correlation curve | `.cor`, ALV `.asc`, Zeiss `.fcs`, PyCorrFit | hardware or software correlator, or a photon stream correlated in ChiSurf |
| Image | photon stream with scanner markers, TIFF stack | laser-scanning or camera microscope |
| DEER trace | Bruker `.DSC` with `.DTA`, or text with time and signal | pulsed EPR spectrometer |
| Structure | PDB, mmCIF, trajectories (DCD and others) | structure determination, simulation |

The complete list with the reader settings is in {doc}`/reference/file_formats/index`.

## What comes out

- **Parameters with uncertainties.** A fit gives the value of each parameter,
  its uncertainty, and the quality of the fit ($\chi^2_r$ and residuals).
  The uncertainty can be an estimate from the curvature of $\chi^2$, a scan of
  $\chi^2$ along one parameter, or a sample of the posterior distribution
  ({ref}`concept-parameter-uncertainty`).
- **Tables per molecule or per pixel.** A burst analysis gives one row per
  single-molecule event (efficiency, stoichiometry, lifetime, anisotropy and
  more); an image analysis gives one value per pixel or per region.
- **A record of how each number was made.** Results are stored together with
  the settings that produced them, in the project file and, for photon data,
  in the measurement container (`.pto`), so an analysis can be repeated
  ({ref}`concept-photon-container`).

## The central idea: one model for several data sets

A fit minimises $\chi^2$, the weighted squared difference between data and
model. The values of $\chi^2$ over all parameter combinations form a surface;
its minimum is the best fit and its shape near the minimum is the uncertainty.
ChiSurf was developed to analyse several data sets jointly and to sample
$\chi^2$ surfaces and posterior densities of models {cite}`peulen2025`. A
parameter that is physically the same in two measurements (a donor lifetime, a
diffusion time, a correction factor) is declared once and *linked*, so that
every data set that contains information about it contributes
({ref}`concept-global-analysis`).

## What the methods have in common

All methods of ChiSurf start from counted photons, and the counts follow
Poisson statistics. This is why the documentation returns to the same three
points on almost every page:

1. **The model is compared with the data as measured.** Instrument effects
   (the instrument response function, background, detector cross-talk) are put
   into the model. The data are not "corrected" first, because that would
   destroy their known statistics.
2. **The number of photons limits the precision.** A lifetime from $N$ photons
   has a relative error of about $1/\sqrt{N}$; a FRET efficiency from a burst
   of 50 photons is known to about $\pm 0.07$.
3. **A good fit does not prove the model.** Different models often describe the
   same curve equally well. ChiSurf provides tests (residuals, model comparison,
   global fits, simulations with known truth), but the choice of the model is
   yours.

(intro-what-it-is-not)=
## What it is not

- **Not a black box.** ChiSurf does not choose the model, the fit range or the
  correction factors for you. Tools that propose values (the detector setup,
  the instrument response, starting values) show what they propose and let you
  change it.
- **Not for frequency-domain lifetime data or spectral relaxation.** Lifetime
  analysis works on time-domain photon counting data only. Absorption and
  emission spectra are used as input, for example to compute a Förster radius,
  but are not fitted.
- **Not a localization microscope's reconstruction software.** The image tools
  start from photon-counting scans, image stacks or tables of coordinates.
  Localizing single emitters in camera movies of a PALM or STORM experiment is
  done elsewhere ({ref}`concept-super-resolution`).
- **Not a molecular dynamics program, and not a general molecular viewer.**
  ChiSurf reads structures and trajectories, places dyes on them and compares
  them with measured distances. Its viewer, ChiMOL, is made for these tasks; it
  does not replace PyMOL or ChimeraX ({ref}`concept-molecular-viewer`).
- **Not a substitute for calibration measurements.** Accurate lifetimes, FRET
  efficiencies and concentrations need an instrument response, a background,
  and reference samples measured on your instrument. Where a tool can work
  without them it says so, and says what is then assumed.

## Where to go from here

- You have data and a question: {ref}`intro-choosing-a-path`.
- You want to try the program first: {ref}`intro-first-hour`.
- You want to understand a method before using it: the introductions to
  {ref}`decays <intro-decays>`, {ref}`FCS <intro-fcs>`,
  {ref}`single-molecule bursts <intro-bursts>`, {ref}`PDA <intro-pda>`,
  {ref}`imaging <intro-imaging>`, {ref}`structure and modelling <intro-structure>`
  and {ref}`simulation <intro-simulation>`.
- A word is unclear: {ref}`glossary`. A symbol is unclear: {ref}`symbols-and-units`.

If you use ChiSurf for published work, cite {cite}`peulen2025`.
