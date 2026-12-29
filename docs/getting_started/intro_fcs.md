---
type: Getting Started
title: Introduction to fluorescence correlation spectroscopy
description: What a correlation curve tells you (number of molecules, diffusion, fast reactions, binding), what you need to measure, the path through ChiSurf from photons to fitted parameters, and the usual mistakes.
tags: [getting-started, introduction, fcs, correlation, diffusion, brightness]
anchor: intro-fcs
---

(intro-fcs)=
# Introduction to fluorescence correlation spectroscopy

(intro-fcs-question)=
## The question

- How many fluorescent molecules are in the focus, that is, what is their
  concentration?
- How fast do they diffuse, and from that, how large are they?
- Do they blink or change state on a time scale between nanoseconds and
  milliseconds?
- Do two molecules with different colours move together?
- How bright is one particle: is it a monomer or an oligomer?

(intro-fcs-principle)=
## The principle

A confocal microscope observes about one femtolitre of a dilute solution. With
only a few molecules in this volume, their number changes all the time as
molecules diffuse in and out, and the count rate fluctuates. Fluorescence
correlation spectroscopy (FCS) analyses these fluctuations.

The correlation function compares the signal $F(t)$ with itself a lag time
$\tau$ later:

$$
G(\tau) = \frac{\langle F(t)\,F(t+\tau)\rangle}{\langle F(t)\rangle^2}.
$$

For lag times shorter than the time a molecule stays in the focus the signal is
still similar to itself and $G$ is above 1. For long lag times $G$ falls to 1.

```{figure} figures/principle_fcs.png
:name: fig-principle-fcs
:width: 100%

**Left:** the count rate of on average two molecules in the focus (simulated,
30 kHz per molecule). **Right:** the correlation curve of one diffusing species
for $N = 2$ and $N = 8$, computed with the model `3D Gauss` of ChiSurf. The
amplitude above the baseline is $1/N$; the curve has fallen to about half at
the diffusion time $\tau_D$.
```

Two numbers carry most of the information:

- **The amplitude is $1/N$.** The fewer molecules, the larger the relative
  fluctuations. $N$ is the mean number of molecules in the effective volume
  $V_\mathrm{eff}$, and the concentration is $c = N/(N_A V_\mathrm{eff})$.
- **The decay time is the diffusion time** $\tau_D = w_{xy}^2/(4D)$, with the
  lateral size of the focus $w_{xy}$ and the diffusion coefficient $D$.

Faster processes of the single molecule (triplet blinking, a conformational
change that alters the brightness) add further steps at shorter lag times.

Theory: {ref}`concept-fcs-correlation`. Related: {ref}`concept-filtered-fcs`
(species separated by their lifetime), {ref}`concept-pch-fida` (brightness from
the histogram of photon counts), {ref}`concept-fcs-saturation`.

(intro-fcs-measure)=
## What you need to measure

| Measurement | Why | Without it |
|---|---|---|
| The sample at 0.1 to 10 molecules in the focus (roughly 0.1 to 10 nM), for minutes | fluctuations are large only for few molecules; the noise falls with the measurement time | a flat or noisy curve |
| A reference dye with known diffusion coefficient, same day, same settings | it gives the size of the focus ($w_{xy}$, $w_z$, $V_\mathrm{eff}$) | diffusion times, but no diffusion coefficient and no concentration |
| The background count rate (buffer) | uncorrelated background lowers the amplitude | $N$ is overestimated |
| Two detectors behind a beam splitter, cross-correlated | detector afterpulsing and dead time distort the autocorrelation below about 10 µs | a false fast component |
| A low excitation power | saturation and bleaching deform the focus | apparent diffusion times and $N$ depend on the power |

(intro-fcs-path)=
## The path through the program

1. **Correlate.** Drop the photon file on the ChiSurf window and open
   *Spectroscopy → Correlation → FCS*. The tool turns the file into a
   correlation curve with error bars and adds it to **Datasets**
   ({doc}`/guides/75_fcs_toolbox`, {doc}`/manual/correlator`). A curve from a
   hardware correlator or another program is read in the **Read data** dock:
   **Experiment** `FCS`, **File type** the format of that program
   ({doc}`/reference/file_formats/fcs_files`). The lag time is in ms.
2. **Fit.** Select the curve in **Datasets**, choose a model, press
   **Add fit** and **Fit** ({doc}`/guides/09_diffusion_fcs`,
   {doc}`/manual/fit_of_a_fcs_curve`). The first
   fit of the {ref}`first hour <first-hour-first-fit>` is exactly this.
3. **Calibrate.** Fit the reference dye, then convert diffusion times and
   numbers into diffusion coefficients and concentrations
   ({doc}`/manual/fcs_calibration`;
   *Spectroscopy → Correlation → Diffusion/Volume Calculator*).
4. **Combine.** Average repeated curves and fit several curves with linked
   parameters ({doc}`/manual/correlation_merging`,
   {doc}`/guides/60_global_analysis`).
5. **Go further.** Species-selective correlation with lifetime filters
   ({doc}`/guides/17_filtered_fcs`), brightness from photon-counting histograms
   ({doc}`/guides/04_fida_pch`), FRET dynamics
   ({doc}`/manual/fcs_fret_dynamics`).

(intro-fcs-mistakes)=
## The usual mistakes

- **Taking $N$ from one program into the volume formula of another.** The
  meaning of $N$ depends on how the model is normalized. Two families of models
  in ChiSurf differ by a factor of $\sqrt{8} \approx 2.83$ in $N$; see
  {ref}`concept-fcs-correlation` before you compute a concentration.
- **Fitting the axial size of the focus on every curve.** A single curve
  contains little information about the ratio $s = w_z/w_{xy}$ (the first-hour
  example recovers 3.3 for a true 4). Determine it once with the reference dye
  and fix it.
- **Too much laser power.** Saturation makes the focus larger and adds triplet
  blinking; both change $\tau_D$ and $N$.
- **Interpreting the first microseconds of an autocorrelation.** Afterpulsing
  of the detector looks like a fast reaction. Cross-correlate two detectors.
- **A few bright aggregates.** One bright particle dominates the curve because
  each species contributes with the square of its brightness. Inspect the
  intensity trace and remove such stretches before correlating.
- **A model with more terms than the data can carry.** A triplet term and two
  diffusion times can describe almost any curve. Compare models
  ({doc}`/manual/model_scores`).

## Continue

- Theory, from the assumptions to the fitted equation:
  {ref}`concept-fcs-correlation`.
- Step by step: {doc}`/guides/09_diffusion_fcs`, {doc}`/guides/75_fcs_toolbox`.
- All models of the FCS experiment: {doc}`/manual/fit_models`.
- Symbols and units: {ref}`symbols-and-units`.
