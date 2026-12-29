---
type: Getting Started
title: Introduction to single-molecule burst analysis
description: What photon bursts of freely diffusing single molecules tell you (FRET states molecule by molecule, their stoichiometry, lifetime and exchange), what you need to measure, the path through ChiSurf, and the usual mistakes.
tags: [getting-started, introduction, smfret, bursts, fret, alex, pie, mfd]
anchor: intro-bursts
---

(intro-bursts)=
# Introduction to single-molecule burst analysis

(intro-bursts-question)=
## The question

- Which FRET states does my sample contain, and in which proportions?
- Does every molecule carry one donor and one acceptor?
- Is a state rigid, or does the molecule change its conformation while it is
  observed, and how fast?
- What are the lifetime and the anisotropy of each state?

An ensemble measurement averages over all molecules. A single-molecule
measurement looks at one molecule at a time and so can *sort* the molecules
before averaging.

(intro-bursts-principle)=
## The principle

The sample is diluted until the confocal volume is empty most of the time. When
a molecule diffuses through the focus it emits a **burst** of some tens to
hundreds of photons within about a millisecond. Each photon is stored with its
arrival time and its detector, so each burst can be analysed on its own.

With two lasers that alternate (nanosecond pulses in pulsed interleaved
excitation, PIE; microsecond periods in µs-ALEX) three signals are available
per burst. The program names them *emission|excitation*:

- $I_{DD}$, shown as `G|G`: donor emission after donor excitation.
- $I_{DA}$, shown as `R|G`: acceptor emission after donor excitation, the FRET signal.
- $I_{AA}$, shown as `R|R`: acceptor emission after acceptor excitation. It tells whether
  an acceptor is there at all.

Two ratios sort the bursts:

$$
E_\mathrm{PR} = \frac{I_{DA}}{I_{DD}+I_{DA}}, \qquad
S_\mathrm{PR} = \frac{I_{DD}+I_{DA}}{I_{DD}+I_{DA}+I_{AA}} .
$$

The proximity ratio $E_\mathrm{PR}$ rises with the FRET efficiency. The
stoichiometry $S_\mathrm{PR}$ is near 1 for a molecule without acceptor, near 0
for a molecule without donor, and in between for a molecule with both.

```{figure} figures/principle_bursts.png
:name: fig-principle-bursts
:width: 100%

**Left:** a simulated trace. Each molecule gives one burst; the ratio of the
two colours differs from burst to burst. **Right:** the histogram of
$E_\mathrm{PR}$ against $S_\mathrm{PR}$ for 1500 simulated bursts: donor-only
molecules at the top, acceptor-only molecules at the bottom, and two FRET
states in the middle.
```

Two more steps turn these ratios into physical quantities:

- **Corrections.** Background, donor light in the detector of the acceptor
  (cross-talk, $\alpha$), acceptor excitation by the donor laser (direct
  excitation, $\delta$), and the different detection efficiencies and quantum
  yields ($\gamma$, $\beta$) are corrected in this order. Only then is
  $E_\mathrm{PR}$ a FRET efficiency $E$ ({ref}`concept-accurate-fret`).
- **Tests for dynamics.** A burst has few photons, so every population is
  broadened by shot noise. Whether a broad or shifted population is one rigid
  state or a molecule that changes during the burst is decided by tests that
  use the photons *inside* each burst: the variance of $E$ (BVA), the photon
  density of both colours (2CDE), the relation between $E$ and the donor
  lifetime (FRET lines), and hidden Markov models (H2MM).

Theory: {ref}`concept-smfret-bursts`, {ref}`concept-accurate-fret`,
{ref}`concept-us-alex`, {ref}`concept-bva`, {ref}`concept-burst-2cde`,
{ref}`concept-h2mm`. Background: {ref}`fundamentals-energy-transfer`,
{ref}`fundamentals-photon-statistics`.

(intro-bursts-measure)=
## What you need to measure

| Measurement | Why | Without it |
|---|---|---|
| The sample so dilute that fewer than about 5 % of the bursts contain two molecules, measured until some thousand bursts are collected | one molecule per burst; enough bursts for a histogram | mixed bursts appear as a false intermediate state |
| Alternating excitation (PIE or µs-ALEX) | gives $I_{AA}$ and with it $S$ | donor-only molecules cannot be removed and appear at $E \approx 0$ |
| Buffer | the background count rate of each detector | $E$ and $S$ of small bursts are biased |
| Donor-only and acceptor-only molecules (usually present in the sample) | they give $\alpha$ and $\delta$ | no accurate $E$ |
| At least two FRET states with different $E$, or known dye properties | they give $\gamma$ and $\beta$ | $E$ is only a proximity ratio |
| For lifetimes: an instrument response function | the burst-wise lifetime is found by reconvolution | no lifetime, no FRET lines |
| For anisotropy: the G-factor from a reference dye | the two polarization paths differ in sensitivity | biased anisotropy |

(intro-bursts-path)=
## The path through the program

1. **Check the measurement.** *Spectroscopy → Single-Molecule → FRET check*
   detects the kind of experiment, finds the bursts and grades the quality in
   one pass ({doc}`/guides/112_fret_check`). The second example of the
   {ref}`first hour <first-hour-first-bursts>` uses it.
2. **Describe the instrument once.** Which routing channel is which detector,
   and which part of the micro-time belongs to which laser
   ({doc}`/guides/87_channel_definition`,
   {doc}`/guides/115_excitation_windows`).
3. **Run the analysis.** *Spectroscopy → Single-Molecule → Burst Analysis* is a
   numbered list of steps: setup, data, burst search, variance tests, lifetime
   per burst, hidden states, cleanup ({doc}`/guides/27_alex_smfret_workflow`,
   {doc}`/guides/13_burst_identification`). For µs-ALEX files use
   *Spectroscopy → Single-Molecule → ALEX Suite* ({doc}`/guides/66_alex_suite`).
4. **Look and select.** *Tools → Views → ndX* shows any two quantities of the
   bursts against each other and lets you gate populations
   ({doc}`/guides/46_ndxplorer`, {doc}`/guides/28_selecting_fret_populations`).
5. **Correct.** Determine $\alpha$, $\delta$, $\gamma$ and $\beta$ from the
   populations and apply them ({doc}`/guides/41_accurate_fret`,
   {doc}`/guides/fret_calibration`).
6. **Test for dynamics.** {doc}`/guides/119_burst_variance`,
   {doc}`/guides/01_fret_2cde`, {doc}`/guides/82_fret_lines`,
   {doc}`/guides/19_h2mm_hidden_markov`.
7. **Continue with a selected population.** Fit the shape of its histogram
   ({ref}`intro-pda`), fit the decay of its pooled photons
   ({ref}`intro-decays`), or correlate its photons
   ({doc}`/guides/16_fret_fcs`).

(intro-bursts-own-data)=
## With a file of your own

You have a photon file of freely diffusing molecules (`.ptu`, `.ht3`, `.spc`,
`.sm`, …). Drop it on the ChiSurf window, or use **File → Add data…**: it is
then listed in the **Input** section of every tool that reads photons. Which
tool you open depends on how the lasers alternate:

| Your file | Tool | What you get |
|---|---|---|
| any, for a first look | *Spectroscopy → Single-Molecule → FRET check* | the kind of experiment, the bursts, a verdict, and the uncorrected $E$–$S$ plot |
| µs-ALEX (lasers alternate every 10 to 100 µs; `.sm`, or `.ptu` without pulses) | *Spectroscopy → Single-Molecule → ALEX Suite* | bursts, background, correction factors, the corrected $E$–$S$ histogram |
| PIE or one pulsed laser (TCSPC with micro-times) | *Spectroscopy → Single-Molecule → Burst Analysis* | bursts and one lifetime per burst and detector; the corrected $E$ with its side tool *Accurate FRET* |

**µs-ALEX, ALEX Suite.** In step **1. Files** select your files in **Input** and
press **Use selected**. The
suite finds the alternation and the detectors, searches the bursts, takes the
background, determines $\alpha$, $\beta$, $\gamma$, $\delta$ and shows the
result in **2. Results**: the list of what it chose and the plot **E–S map**
with the corrected values. Tick **Advanced** to see and change every step
({doc}`/guides/66_alex_suite`). A µs-ALEX file has no micro-times, so it gives
no lifetimes.

**PIE, Burst Analysis.**

1. Step **0. Setup Selection**: press **Choose photon files**. This leads to
   step **1. Data Selection**.
2. Drag your file from *Workspace data* onto the row **Measurement** of *Files
   of this workflow*. A detector setup is proposed from the first file; go
   **Back** to step 0 to check which routing channel is which detector and
   where the windows of the two lasers are
   ({doc}`/guides/87_channel_definition`, {doc}`/guides/115_excitation_windows`).
   A buffer, an IRF measurement and a reference dye go onto their own rows, if
   you have them.
3. **Next** opens **2. Burst Selection**: check in the count-rate trace that the
   marked bursts are the bursts you see, then press **Next**
   ({doc}`/guides/13_burst_identification`).
4. **3. Burst MLE** fits one lifetime per burst
   ({doc}`/guides/21_lifetime_from_bursts`).
5. For the $E$–$S$ histogram press **Open in ndX** in step 2 and plot the
   stoichiometry against the proximity ratio ({doc}`/guides/46_ndxplorer`).
6. For the corrected $E$ tick **Advanced** (top left) and open the side tool
   **Accurate FRET** below the steps. Press **Calibrate**: it finds the
   correction factors and stores the corrected $E$ and $S$ of every burst with
   the bursts ({doc}`/guides/41_accurate_fret`).

All results are tables in the container (`.pto`) of the measurement, listed
under the photon file in the **Datasets** dock; ndX shows them as columns of one burst table (`Tau (G|G)`, `E`,
`S`, …). To give them to another program, see
{doc}`/guides/34_exporting_burst_data`.

Three things to know before you start:

- **Load example** of *Burst Analysis* is a measurement with one colour. It
  shows the burst search and the lifetimes, but no $E$ and no $S$. For those,
  use **Load example** of the *ALEX Suite* or the examples of *FRET check*.
- The steps of *Burst Analysis* in Simple mode end with the lifetimes. The
  corrections, the browser of the burst table and the background tool are side
  tools, shown in Advanced mode.
- The ALEX Suite also reads PIE files: in Advanced mode, pick your detector
  setup in its step **1. Setup** and skip the alternation step.

(intro-bursts-mistakes)=
## The usual mistakes

- **Too concentrated.** Two molecules in one burst give an average of their
  $E$ and $S$. *FRET check* estimates the fraction of such bursts.
- **A burst search tuned to the wanted result.** A high threshold keeps only
  bright bursts and can remove a dim state. Decide the settings on the trace,
  not on the histogram.
- **Reading widths without the shot noise.** A population of bursts with 50
  photons is about 0.14 wide in $E$ even for a single distance. Compare the
  width with the expected shot noise before you call a state heterogeneous
  ({ref}`intro-pda`).
- **Corrections in the wrong order, or with factors from another day.**
  Background first, then $\alpha$ and $\delta$, then $\gamma$ and $\beta$
  ({ref}`concept-accurate-fret`).
- **Mistaking blinking or bleaching for a FRET state.** An acceptor that
  bleaches during the burst moves the burst towards the donor-only
  population. The tests with both excitation colours find such bursts
  ({ref}`concept-sva`, {ref}`concept-burst-cleanup`).
- **Naming a state by its position alone.** Check the ratio of the colours,
  the brightness and the lifetime of a population before you assign it.

## Continue

- Theory, from the assumptions to the fitted equation:
  {ref}`concept-smfret-bursts`, {ref}`concept-accurate-fret`.
- Step by step: {doc}`/guides/27_alex_smfret_workflow`.
- Symbols and units: {ref}`symbols-and-units`.
