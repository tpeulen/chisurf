---
type: Getting Started
title: Introduction to photon distribution analysis
description: What the shape of a single-molecule FRET histogram tells you once the shot noise is modelled (one distance, a distribution, several states, exchange between states), what you need to measure, the path through ChiSurf, and the usual mistakes.
tags: [getting-started, introduction, pda, smfret, bursts, fret, histogram]
anchor: intro-pda
---

(intro-pda)=
# Introduction to photon distribution analysis

(intro-pda-question)=
## The question

- Is the broad peak in my FRET histogram one distance, a distribution of
  distances, or several states?
- What are the distances and the fractions of the states?
- Do the states exchange while a molecule crosses the focus, and with which
  rate constants?

(intro-pda-principle)=
## The principle

A burst has few photons. If the probability that a photon is counted by the
detector of the acceptor is $p$, a burst of $N$ photons shows $N_A$ acceptor photons
with the binomial probability

$$
P(N_A \mid N, p) = \binom{N}{N_A}\,p^{N_A}\,(1-p)^{N-N_A}.
$$

The measured ratio $N_A/N$ therefore scatters around $p$ with a standard
deviation of $\sqrt{p(1-p)/N}$: 0.07 for 50 photons at $p = 0.5$. A sample with
**one** distance already gives a broad peak. This width is *shot noise*; it
depends on the number of photons and not on the molecule.

Photon distribution analysis (PDA) predicts the complete histogram for a model
of the sample: it takes the measured distribution of photon numbers per burst,
the background, the cross-talk and the detection efficiencies, and computes how
often each pair of counts (donor photons, acceptor photons) must occur. The
prediction is compared with the measured two-dimensional histogram of counts
(the *S1S2 histogram*). Any width beyond shot noise then has to be explained by
the model: a distribution of distances, several states, or exchange between
states during the observation.

```{figure} figures/principle_pda.png
:name: fig-principle-pda
:width: 100%

**Left:** simulated bursts of one distance ($p = 0.5$). The histogram has the
width of the binomial distribution. **Right:** the same number of bursts for a
5 Å wide distance distribution and for two states. Both are broader than shot
noise, and they differ in shape. PDA fits that shape.
```

Dynamics become visible because the observation time can be chosen: the bursts
are cut into time windows of, for example, 0.5, 1 and 2 ms. A molecule that
changes state during a window gives an intermediate ratio. The longer the
window, the more of the histogram moves between the two states. Fitting the
histograms of several window lengths together gives the rate constants.

Theory: {ref}`concept-pda2c`, {ref}`concept-pda3c` (three colours). Related:
{ref}`concept-bva` (a test for dynamics without a model),
{ref}`concept-photon-by-photon-kinetics`.

(intro-pda-measure)=
## What you need to measure

| Measurement | Why | Without it |
|---|---|---|
| Bursts of the population of interest, selected and cleaned | PDA models one sample, not the donor-only molecules and aggregates around it | impurities are fitted as states |
| The background count rate of each detector (buffer) | background photons add their own noise to every burst | too narrow a prediction; false heterogeneity |
| Cross-talk $\alpha$, direct excitation, and the detection ratio $\gamma$ | they connect the count ratio with the FRET efficiency | wrong distances |
| The Förster radius $R_0$ and the donor quantum yield | they connect the efficiency with the distance | efficiencies only |
| Some thousand bursts or time windows | the histogram itself has counting noise | states cannot be separated |

(intro-pda-path)=
## The path through the program

1. **Find and select the bursts** as described in {ref}`intro-bursts`.
2. **Send the selection to PDA.** In *ndX*, gate the population and use
   **Send selection to → PDA**. Without ndX: in **Datasets**, right-click the
   photon stream, the burst run or its Burst IDs and choose
   **Open in… → PDA histograms**.
3. **Build the histograms.** *Spectroscopy → Single-Molecule → PDA histograms*
   counts the photons of both colours per burst or per time window and adds the
   histograms to **Datasets** ({doc}`/guides/120_pda_histograms`).
4. **Fit.** Select a histogram, choose a model of the `PDA` experiment
   (`PDA2c-discrete`, `PDA2c-Gaussian-distance`, `PDA2c-dynamic-2-state` and
   others), press **Add fit** and **Fit** ({doc}`/guides/11_pda2c`).
5. **Fit several window lengths together** with linked parameters to obtain
   rate constants ({doc}`/guides/60_global_analysis`).
6. **Three colours:** {doc}`/guides/42_pda3c`.

(intro-pda-mistakes)=
## The usual mistakes

- **Fitting a histogram that still contains donor-only bursts.** They sit at
  low efficiency and are fitted as a long distance. Select on the stoichiometry
  first.
- **Wrong background.** PDA takes the shot noise as known. An underestimated
  background makes the predicted histogram too narrow, and the fit answers with
  a distance distribution that is not there.
- **More states than the histogram can carry.** Two states and a width describe
  most histograms. Compare models, and use the window-length series: a static
  mixture does not change with the window length, exchange does.
- **Reading the width of a Gaussian distance distribution as flexibility.** A
  width of a few ångström is also produced by acceptor photophysics and by
  different dye environments. Measure a rigid reference with the same dyes.
- **Ignoring that dyes blink and bleach.** Acceptor blinking moves windows
  towards low efficiency and looks like exchange with a dark state.

## Continue

- Theory, from the assumptions to the fitted equation: {ref}`concept-pda2c`.
- Step by step: {doc}`/guides/120_pda_histograms`, {doc}`/guides/11_pda2c`.
- Symbols and units: {ref}`symbols-and-units`.
