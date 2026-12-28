---
type: Getting Started
title: Introduction to simulation
description: Why and how to test an analysis on simulated photons, decays and images whose true values are known, which simulators and examples ChiSurf offers, and the usual mistakes.
tags: [getting-started, introduction, simulation, validation, photons, planning]
anchor: intro-simulation
---

(intro-simulation)=
# Introduction to simulation

(intro-simulation-question)=
## The question

- Does my analysis return the right answer when the right answer is known?
- How many photons, how much time and how little background do I need so that
  the experiment can answer my question?
- Is the effect I see in my data produced by the molecule or by the analysis?

(intro-simulation-principle)=
## The principle

Every analysis in ChiSurf infers hidden quantities from noisy counts. The only
direct test of such an inference is to run it on data for which the hidden
quantities are known. A simulator produces such data: it starts from a model
with chosen parameters and writes photons, decays or images in the same form
as a measurement. The simulated data then go through *the same* analysis as a
measurement, and the result is compared with the chosen parameters.

```{figure} figures/principle_simulation.png
:name: fig-principle-simulation
:width: 100%

The loop of a simulation study. The experiment (number of photons, measurement
time, background, number of states) is changed until the analysis recovers the
known truth with the precision you need.
```

A simulation answers three kinds of questions:

- **Validation.** The fitted value agrees with the true value within its
  stated uncertainty, in most repetitions with different random numbers.
- **Bias.** The mean of many repetitions differs from the true value. This is
  a property of the analysis (for example, a burst search that prefers bright
  states) that a single fit cannot show.
- **Planning.** The precision as a function of the photon number or the
  measurement time, before the measurement is made.

For a photon stream, the simulator of ChiSurf moves molecules by Brownian
motion through a detection volume, lets them emit photons at a rate given by
their position and brightness, assigns each photon a detector and a micro-time
according to the state of the molecule, adds background, and writes the result
as a photon file.

Theory: {ref}`concept-photophysics-simulation`, {ref}`concept-tcspc-synthetic-decays`,
{ref}`concept-scan-precision`. Background: {ref}`fundamentals-photon-statistics`.

(intro-simulation-measure)=
## What you need

| Input | Why |
|---|---|
| The model you want to test, with realistic parameters | a simulation of an unrealistic sample validates nothing |
| The properties of your instrument: count rate per molecule, background, focus size, laser period, instrument response | the answer depends on them |
| A fixed random seed, written down | the result must be reproducible |
| Several repetitions with different seeds | one simulation shows one draw of the noise, not the bias and not the spread |

(intro-simulation-path)=
## The path through the program

| You want | Open | Guide |
|---|---|---|
| A correlation curve with known $N$ and $\tau_D$ | **Load example** on the Start page | {ref}`first-hour-example` |
| A single-molecule photon stream (continuous excitation, PIE or µs-ALEX) | *Spectroscopy → Single-Molecule → FRET check*, **Try it without a file** | {doc}`/guides/112_fret_check` |
| Photon streams of diffusing molecules with states and kinetics | the photon simulator, from Python | {doc}`/guides/18_tttr_simulation` |
| Two species with different lifetimes and exchange, correlated with lifetime filters | *Spectroscopy → Correlation → Lifetime-FCS Simulator* | {doc}`/guides/18_tttr_simulation` |
| A decay with known lifetimes | *Spectroscopy → Decay → Synthetic Decay Generator* | {doc}`/guides/76_decay_analysis_tools` |
| A scanned image with known brightness and lifetime maps | *Spectroscopy → Imaging → CLSM Simulator* | {doc}`/guides/98_clsm_generator` |
| The precision of a planned image correlation measurement | *Tools → Calculators → RICS Precision* | {doc}`/guides/45_scan_precision` |
| The cross-talk and the Förster radius of a planned optical setup | *Tools → Calculators → Light Path Simulator* | {doc}`/guides/104_lightpath_simulator` |
| A test of a hidden Markov analysis | simulation and analysis in one workflow | {doc}`/guides/31_h2mm_simulation_validation` |

Many tools also have a **Load example** button. It fills the tool with a
simulated or a small measured data set so that every control can be tried
before your own data are loaded.

(intro-simulation-mistakes)=
## The usual mistakes

- **Simulating with the model you fit.** If the simulation contains exactly
  the fit model and nothing else, the fit will always work. Add what a real
  measurement has: background, a second species, blinking, an imperfect
  instrument response.
- **One run.** A single simulation that "looks right" says little. Repeat it
  and look at the distribution of the results.
- **Unrealistic brightness.** The photon number per molecule decides what can
  be resolved. Take the count rate per molecule and the background from your
  own instrument.
- **Tuning the analysis on the simulation until the truth comes out.** Fix the
  analysis settings first, then compare.
- **Forgetting the seed.** Without the seed and the settings a simulation
  cannot be repeated.

## Continue

- Theory: {ref}`concept-photophysics-simulation`.
- Step by step: {doc}`/guides/18_tttr_simulation`.
- Symbols and units: {ref}`symbols-and-units`.
