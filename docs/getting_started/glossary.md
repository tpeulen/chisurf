---
type: Getting Started
title: Glossary
description: The terms used in ChiSurf and in this documentation, one definition per term, each with the page that explains it; terms of the program's interface are written as the interface shows them.
tags: [getting-started, glossary, terminology, reference]
anchor: glossary
---

(glossary)=
# Glossary

One term per thing. Where the literature uses several words for the same
thing, the other words are named in the entry and not used elsewhere in this
documentation. Symbols and units are in {ref}`symbols-and-units`.

## Measurement

(term-photon-stream)=
**Photon stream.** The list of all detected photons of a measurement. Each
photon has a macro-time, a micro-time and a channel. Also called TTTR data
(time-tagged time-resolved). {ref}`concept-photon-container`

(term-macro-time)=
**Macro-time.** The time of a photon since the start of the measurement,
counted in periods of the laser or of a clock (resolution typically tens of
nanoseconds). It orders the photons and is used for traces, bursts and
correlation.

(term-micro-time)=
**Micro-time.** The delay of a photon after the laser pulse that excited it
(resolution typically picoseconds). The histogram of the micro-times is the
decay histogram. Hardware manuals call it the TAC or TDC value.
{ref}`concept-tcspc-lifetime`

(term-channel)=
**Channel.** The routing number that the counting electronics give to a photon
to say on which input it arrived. A channel is a number in the file, not yet a
physical meaning. Not to be confused with a *time channel*, one bin of a decay
histogram.

(term-detector)=
**Detector.** A named entry of the detector setup that gives channels a
meaning: which colour, which polarization, and which excitation window.
Detectors are named *emission|excitation*, for example `G|G` (green emission
after green excitation), `R|G` and `R|R`. {ref}`concept-detector-setup`

(term-detector-setup)=
**Detector setup.** The description of an instrument that all tools share: the
detectors, their channels, their micro-time windows and their calibration.
{ref}`concept-detector-setup`

(term-tcspc)=
**TCSPC.** Time-correlated single-photon counting: measuring the micro-time of
single photons to build a decay histogram. {ref}`fundamentals-photon-counting`

(term-decay-histogram)=
**Decay histogram.** The number of photons per micro-time channel. It is the
fluorescence decay as measured, including the instrument response, scattered
light and background. {ref}`intro-decays`

(term-irf)=
**IRF.** Instrument response function: the decay histogram the instrument
records for a sample that emits without delay (scattered laser light). Every
measured decay is the true decay convolved with the IRF.
{ref}`concept-irf-extraction`

(term-background)=
**Background.** Counts that do not come from the molecules of interest:
detector dark counts, buffer fluorescence, room light. In a decay it is a
constant level; in a burst analysis it is a count rate per detector in kHz.

(term-scatter)=
**Scatter.** Laser light scattered by the sample that reaches the detector. In
a decay it has the shape of the IRF.

(term-pile-up)=
**Pile-up.** The loss of late photons in TCSPC when more than one photon
arrives per laser period and only the first is timed. It shortens the apparent
lifetime. {ref}`fundamentals-photon-counting`

(term-dead-time)=
**Dead time.** The time after a detected photon during which the detector or
the electronics cannot register another one.

(term-afterpulsing)=
**Afterpulsing.** A false count that a detector produces some hundred
nanoseconds to microseconds after a real photon. It adds a fast component to an
autocorrelation. {ref}`concept-fcs-correlation`

(term-pie)=
**PIE.** Pulsed interleaved excitation: two pulsed lasers alternate within
nanoseconds, so the micro-time tells which laser excited a photon. Also called
ns-ALEX. {ref}`concept-us-alex`

(term-alex)=
**µs-ALEX.** Alternating laser excitation with periods of tens of
microseconds. The position of a photon within the alternation period tells
which laser was on. {ref}`concept-us-alex`

(term-excitation-window)=
**Excitation window.** The part of the micro-time (PIE) or of the alternation
period (µs-ALEX) that belongs to one laser. {ref}`concept-excitation-windows`

(term-g-factor)=
**G-factor.** The ratio of the detection sensitivities for the two
polarization directions. It is needed to compute an anisotropy from the two
polarized signals. {ref}`concept-anisotropy`

(term-vv-vh)=
**VV, VH.** The two polarized decays: vertical excitation with vertical (VV,
parallel) and with horizontal (VH, perpendicular) detection.

## Photophysics

(term-lifetime)=
**Fluorescence lifetime.** The mean time a molecule stays in the excited state,
$\tau$, in nanoseconds. {ref}`fundamentals-lifetime-quantum-yield`

(term-quantum-yield)=
**Fluorescence quantum yield.** The fraction of excited molecules that emit a
photon. {ref}`fundamentals-lifetime-quantum-yield`

(term-species)=
**Species.** A group of molecules with the same photophysical properties, for
example one lifetime. A sample is a mixture of species with fractions $x_i$.

(term-state)=
**State.** A conformation or condition of a molecule that it can leave and
enter during the measurement. Species do not interconvert on the time scale of
the measurement; states may.

(term-anisotropy)=
**Anisotropy.** A measure of the polarization of the emission, $r$, between
$-0.2$ and $0.4$ for one-photon excitation. Its decay reports the rotation of
the dye. {ref}`concept-anisotropy`

(term-rotational-correlation-time)=
**Rotational correlation time.** The time constant $\rho$ with which the
anisotropy decays, in nanoseconds. {ref}`concept-anisotropy`

(term-quenching)=
**Quenching.** Any process that lowers the quantum yield and, if it acts
during the excited state, the lifetime. {ref}`fundamentals-quenching`

(term-triplet)=
**Triplet.** A dark state that a dye enters from the excited state and leaves
after microseconds. It appears in a correlation curve as a step at short lag
times. {ref}`concept-fcs-correlation`

(term-brightness)=
**Brightness.** The count rate of one molecule in the centre of the focus, in
kHz per molecule.

## FRET

(term-fret)=
**FRET.** Förster resonance energy transfer: the radiationless transfer of the
excitation energy from a donor dye to an acceptor dye over 20 to 100 Å.
{ref}`fundamentals-energy-transfer`, {ref}`concept-fret`

(term-fret-efficiency)=
**FRET efficiency.** The fraction $E$ of donor excitations that are
transferred to the acceptor. The word is used only for the corrected quantity.
{ref}`concept-fret`

(term-proximity-ratio)=
**Proximity ratio.** The uncorrected ratio of the acceptor signal to the sum of
donor and acceptor signal after donor excitation, $E_\mathrm{PR}$. It becomes
the FRET efficiency after the corrections. {ref}`concept-smfret-bursts`

(term-stoichiometry)=
**Stoichiometry.** The fraction $S$ of the signal of a burst that follows donor
excitation. It separates molecules with donor only ($S \approx 1$), with
acceptor only ($S \approx 0$), and with both. {ref}`concept-smfret-bursts`

(term-forster-radius)=
**Förster radius.** The distance $R_0$ at which the FRET efficiency is 0.5 for
a given pair of dyes in a given environment, in ångström. {ref}`concept-fret`

(term-kappa2)=
**Orientation factor.** The factor $\kappa^2$ between 0 and 4 that describes
the relative orientation of the two dyes; 2/3 for freely rotating dyes.
{ref}`concept-kappa2-orientation`

(term-cross-talk)=
**Cross-talk.** Donor emission that is counted by the detector of the acceptor,
described by the factor $\alpha$. Also called leakage or bleed-through.
{ref}`concept-accurate-fret`

(term-direct-excitation)=
**Direct excitation.** Excitation of the acceptor by the donor laser, described
by the factor $\delta$. {ref}`concept-accurate-fret`

(term-donor-only)=
**Donor-only, acceptor-only.** Molecules that carry only one of the two dyes,
or whose other dye is bleached.

(term-fret-line)=
**FRET line.** The expected relation between the FRET efficiency and the donor
lifetime of a burst. Static molecules lie on the static line; molecules that
change state during a burst lie off it. {ref}`concept-accurate-fret`

(term-accessible-volume)=
**Accessible volume.** All positions that a dye on its linker can reach on a
given structure. {ref}`concept-accessible-volume`

(term-deer)=
**DEER.** Double electron-electron resonance, a pulsed EPR experiment that
measures the dipolar coupling of two spin labels and from it their distance
distribution, typically between 15 and 60 Å. Also called PELDOR. It is not a
fluorescence measurement; ChiSurf fits it because it gives a second kind of
distance for the same structures. {ref}`concept-deer`

## Single molecules

(term-burst)=
**Burst.** The photons of one molecule during one passage through the focus.
{ref}`concept-smfret-bursts`

(term-burst-search)=
**Burst search.** The rule that decides which photons belong to a burst,
usually a minimal number of photons within a time window.
{ref}`concept-smfret-bursts`

(term-burst-run)=
**Burst run.** The result of one burst search on one photon stream: the table
of bursts with their properties. It is stored beside the photons.

(term-gate)=
**Gate.** A range of a quantity (for example $0.3 \le S \le 0.75$) used to
select bursts. The selected bursts are a *selection*.
{ref}`concept-multidimensional-exploration`

(term-mfd)=
**MFD.** Multiparameter fluorescence detection: recording colour, polarization,
micro-time and macro-time of every photon, so that efficiency, lifetime and
anisotropy are known for each burst. {ref}`concept-mfd-fitting`

(term-bva)=
**BVA.** Burst variance analysis: a test whether the proximity ratio varies
within a burst more than shot noise allows. {ref}`concept-bva`

(term-2cde)=
**2CDE.** Two-channel kernel density estimator: a test for bursts in which the
two colours do not arrive evenly mixed. {ref}`concept-burst-2cde`

(term-pda)=
**PDA.** Photon distribution analysis: fitting the histogram of photon counts
of many bursts with a model that includes the shot noise. {ref}`concept-pda2c`

(term-hmm)=
**Hidden Markov model.** A model in which a molecule jumps between a few states
with rate constants, and the states are seen only through the photons they
emit. H2MM applies it photon by photon. {ref}`concept-hidden-markov-models`,
{ref}`concept-h2mm`

(term-shot-noise)=
**Shot noise.** The statistical scatter of a number of counted photons. A
count with the mean $n$ scatters by $\sqrt{n}$.
{ref}`fundamentals-photon-statistics`

## Correlation

(term-correlation-curve)=
**Correlation curve.** The correlation function $G(\tau)$ of a fluctuating
signal against the lag time $\tau$. An *autocorrelation* compares a signal with
itself, a *cross-correlation* two signals. {ref}`concept-fcs-correlation`

(term-lag-time)=
**Lag time.** The time shift $\tau$ between the two signals that are
correlated, in milliseconds.

(term-diffusion-time)=
**Diffusion time.** The mean time $\tau_D$ a molecule needs to cross the focus,
in milliseconds. {ref}`concept-fcs-correlation`

(term-effective-volume)=
**Effective volume.** The volume $V_\mathrm{eff}$ that relates the number of
molecules of a correlation curve to a concentration. {ref}`concept-fcs-correlation`

(term-fcs)=
**FCS, FCCS.** Fluorescence correlation spectroscopy and its two-colour
cross-correlation variant. {ref}`intro-fcs`

## Imaging

(term-flim)=
**FLIM.** Fluorescence lifetime imaging: a lifetime for every pixel of an
image. {ref}`concept-imaging-flim-phasor`

(term-phasor)=
**Phasor.** Two numbers $(g, s)$ that summarize a decay without a fit: the
cosine and sine transform of the decay at the laser repetition frequency.
{ref}`concept-imaging-flim-phasor`

(term-dwell-time)=
**Pixel dwell time.** The time the scanner spends on one pixel.

(term-psf)=
**Point spread function.** The image of a point emitter, which describes the
size and shape of the focus. {ref}`concept-point-spread-function`

## Fitting

(term-dataset)=
**Dataset.** One loaded object in the **Datasets** dock: a photon stream, a
decay, a correlation curve, a histogram, a burst run, an image or a structure.
{doc}`/manual/data_import`

(term-experiment)=
**Experiment.** In the program: the kind of data a reader produces and a model
describes (`TCSPC`, `FCS`, `PDA`, and others). It decides which readers and
which models are offered. {doc}`/manual/creating_fits`

(term-model)=
**Model.** A function that computes the expected data from parameters.
{doc}`/manual/fit_models`

(term-fit)=
**Fit.** A dataset, a model, a fit range and the parameter values together. In
the program a fit has its own window. {doc}`/manual/creating_fits`

(term-parameter)=
**Parameter.** A number of a model. It is *free* (changed by the fit), *fixed*
(kept), or *linked* (always equal to another parameter).
{doc}`/manual/parameters`, {doc}`/manual/linking_parameters`

(term-nuisance)=
**Nuisance parameter.** A parameter that is needed to describe the measurement
but is not of interest itself: background, scatter, time shift of the IRF.
{doc}`/manual/nuisances`

(term-global-fit)=
**Global fit.** A fit of several datasets at once in which some parameters are
linked between the datasets. {ref}`concept-global-analysis`

(term-fit-range)=
**Fit range.** The part of the data that enters the fit, given as first and
last point.

(term-residuals)=
**Weighted residuals.** The difference between data and model divided by the
expected noise of each point. For a good fit they scatter around zero with a
standard deviation of 1 and without a pattern. {ref}`concept-fitting-objectives`

(term-chi2)=
**χ², reduced χ².** The sum of the squared weighted residuals, and this sum
divided by the number of data points minus the number of free parameters,
$\chi^2_r$. For a correct model and correct noise $\chi^2_r \approx 1$.
{ref}`concept-fitting-objectives`

(term-mle)=
**Maximum likelihood.** Choosing the parameters under which the measured
counts are most probable. For few counts per channel it replaces least squares.
{ref}`concept-fitting-objectives`

(term-posterior)=
**Posterior.** The probability distribution of the parameters given the data
and the prior knowledge. Sampling it gives uncertainties and correlations of
the parameters. {ref}`concept-parameter-uncertainty`

(term-reconvolution)=
**Reconvolution.** Fitting a decay by convolving the model with the IRF and
comparing with the measured counts, instead of removing the IRF from the data.
{ref}`concept-tcspc-lifetime`

## Program

(term-tool)=
**Tool.** A window of ChiSurf for one task, opened from the ribbon, the menu
or the **Tools** dock. In the source code a tool is a *plugin*.

(term-dock)=
**Dock.** A panel of the main window that can be moved, stacked and closed:
**Tools**, **Read data**, **Datasets**, **Analysis**, **Plot settings**,
**Log**, **Console**. {doc}`index`

(term-ribbon)=
**Ribbon.** The band of buttons at the top of the main window, with the tabs
**File**, **Main**, **Spectroscopy**, **Structure** and **Tools**. A path such
as *Spectroscopy → Decay → IRF Estimation* names the tab, the group and the
button; the menu bar has the same entries. {doc}`index`

(term-workspace)=
**Workspace.** The data of the session, as the **Datasets** dock lists them;
every tool takes its input from there. Also the middle of the main window,
where the *Start* page and the fit windows open.
{ref}`getting-started-main-window`

(term-project)=
**Project.** The saved session: datasets, fits, parameters and links, in one
file `.cs.pto`. {doc}`/guides/saving_projects`

(term-container)=
**Measurement container.** A file `.pto` that holds the photons of a
measurement together with everything computed from them (burst runs,
selections, settings). {ref}`concept-photon-container`

(term-linked-embedded)=
**Linked, embedded.** A project either *links* a data file (it records path,
size and checksum) or *embeds* it (it stores a copy).
{doc}`/guides/114_project_data`
