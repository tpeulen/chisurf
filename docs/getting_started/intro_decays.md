---
type: Getting Started
title: Introduction to fluorescence decays
description: What a fluorescence decay measured by time-correlated single-photon counting tells you (lifetimes, rotation, FRET distances), what you need to measure, the path through ChiSurf, and the usual mistakes.
tags: [getting-started, introduction, tcspc, lifetime, anisotropy, fret, decay]
anchor: intro-decays
---

(intro-decays)=
# Introduction to fluorescence decays

(intro-decays-question)=
## The question

- How long does the excited state of my dye live, and is there more than one
  species?
- How fast does the dye, or the molecule it is attached to, rotate?
- How far is the acceptor from the donor, and how broadly is this distance
  distributed in the sample?

(intro-decays-principle)=
## The principle

A short laser pulse excites the sample. Each excited molecule emits its photon
after a random delay; for one species the delays follow an exponential
distribution whose mean is the fluorescence lifetime $\tau$. Time-correlated
single-photon counting (TCSPC) measures the delay between the pulse and the
photon, the **micro-time**, for millions of photons and counts them in
channels. The result is the **decay histogram**.

```{figure} figures/principle_decays.png
:name: fig-principle-decays
:width: 100%

**Left:** two decays in a logarithmic plot. The slope is $-1/\tau$; the rise at
the start is the instrument response function (IRF). **Right:** the anisotropy
$r(t)$ starts at $r_0$ and decays with the rotational correlation time $\rho$:
fast for a free dye, slowly for a dye that rotates with a protein. Both panels
are computed with the functions ChiSurf fits with.
```

Three effects are read from a decay:

- **Lifetime.** A mixture of species gives a sum of exponentials,
  $F(t) = \sum_i x_i\,e^{-t/\tau_i}$, with species fractions $x_i$.
- **Rotation.** After polarized excitation the emission is polarized at first
  and loses its polarization as the molecules rotate. Two decays, polarized
  parallel (VV) and perpendicular (VH) to the excitation, give the anisotropy
  $r(t)$.
- **FRET.** An acceptor at the distance $R_{DA}$ opens a further way out of the
  donor's excited state and shortens the donor lifetime:
  $\tau_{DA} = \tau_{D(0)}\,(1-E)$ with $E = 1/\big(1+(R_{DA}/R_0)^6\big)$. A
  distribution of distances gives a distribution of lifetimes, and the *shape*
  of the donor decay reports the shape of the distance distribution.

The detector and the electronics blur every decay with the instrument response
function. ChiSurf does not remove the IRF from the data. It convolves the model
with the measured IRF and compares the result with the counts
(*reconvolution*), because only the raw counts have known (Poisson) statistics.

Theory: {ref}`concept-tcspc-lifetime`, {ref}`concept-anisotropy`,
{ref}`concept-fret`, {ref}`concept-distance-distributions`. Background:
{ref}`fundamentals-lifetime-quantum-yield`, {ref}`fundamentals-polarization`,
{ref}`fundamentals-energy-transfer`.

(intro-decays-measure)=
## What you need to measure

| Measurement | Why | Without it |
|---|---|---|
| The sample decay, at least $10^4$ counts in the peak channel | the counts set the precision | a second lifetime or a distance width cannot be resolved |
| An instrument response function (scattering sample, same settings, same day) | the model is convolved with it | lifetimes below about 1 ns are biased; *IRF Estimation* can reconstruct one from the decay |
| For anisotropy: VV and VH, and the G-factor from a reference dye | the two detection paths differ in sensitivity | $r_0$ and $r_\infty$ are shifted |
| For FRET: the donor-only sample under the same conditions | it gives the donor decay without transfer | a distance cannot be separated from donor quenching |
| Count rate below a few percent of the laser repetition rate | at higher rates early photons are over-counted (pile-up) | lifetimes come out too short |

(intro-decays-path)=
## The path through the program

1. **Get a decay.** A decay as text or a Becker & Hickl `.sdt` file is read in
   the **Read data** dock with *Experiment* `TCSPC`
   ({doc}`/manual/data_import`). A photon file is histogrammed first with
   *Spectroscopy → Decay → Histogram-Microtime*
   ({doc}`/guides/89_microtime_histogram`).
2. **Get an IRF.** Read the measured IRF the same way, or estimate it with
   *Spectroscopy → Decay → IRF Estimation* ({doc}`/guides/irf_estimation`).
3. **Look first.** *Spectroscopy → Decay → Lazy Lifetime Analysis* fits one
   decay file and chooses the fit range, the background, the IRF shift and the
   number of lifetimes by rules ({doc}`/guides/76_decay_analysis_tools`).
4. **Fit.** Select the decay in **Datasets**, choose the model (`Lifetime`, or a
   FRET model such as `FRET: Gaussian distances`), press **+ Analysis**, select
   the IRF in the model editor, and press **Fit**
   ({doc}`/guides/10_lifetime_anisotropy_fitting`,
   {doc}`/manual/fluorescence_lifetime`).
5. **Anisotropy.** *Tools → Wizards → Anisotropy Wizard* builds the linked fit
   of VV and VH ({doc}`/manual/anisotropy_wizard`); the G-factor comes from
   *Spectroscopy → Decay → VV/VH G-Factor Calculator*
   ({doc}`/manual/anisotropy_g_factor`).
6. **Several decays at once.** Link the parameters that are the same in all
   decays and fit globally ({doc}`/guides/60_global_analysis`,
   {doc}`/manual/linking_parameters`).
7. **Judge the result.** Residuals, $\chi^2_r$, model comparison and the
   uncertainty of each parameter ({ref}`concept-tcspc-model-selection`,
   {ref}`concept-parameter-uncertainty`).

(intro-decays-mistakes)=
## The usual mistakes

- **Adding exponentials until $\chi^2_r$ is 1.** Three or four lifetimes
  describe almost any decay. Without a physical reason and a model comparison
  the extra components mean nothing ({ref}`concept-tcspc-model-selection`).
- **An IRF from another day or another wavelength.** The IRF shifts with the
  detector's count rate and colour. Measure the IRF with the sample, and let
  the fit find the time shift of the IRF (`ts`).
- **Fitting the ratio $r(t)$.** The ratio of two noisy curves has no simple
  statistics. Fit VV and VH themselves, linked. The Anisotropy Wizard does this.
- **Reading a mean distance from a mean lifetime.** The efficiency is a strongly
  curved function of the distance, so the distance of the average is not the
  average of the distances. Fit a distance distribution to the decay
  ({ref}`concept-distance-distributions`).
- **Forgetting the molecules without acceptor.** A fraction of donor-only
  molecules adds an unquenched component. If it is not in the model, it appears
  as a long distance.
- **Ignoring the background and the scattered light.** Both are parameters of
  the model (`bg`, `sc`), not something to subtract by hand.

## Continue

- Theory, from the assumptions to the fitted equation:
  {ref}`concept-tcspc-lifetime`.
- Step by step: {doc}`/guides/10_lifetime_anisotropy_fitting`.
- All models of the TCSPC experiment: {doc}`/manual/fit_models`.
- Symbols and units: {ref}`symbols-and-units`.
