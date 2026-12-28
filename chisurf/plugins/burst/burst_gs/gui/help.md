# Photon-by-photon kinetics

Determine how fast molecules switch between FRET states, from the arrival time and colour of every photon in the bursts. Without time bins, exchange down to the mean time between two photons can be measured.

## What goes in

A burst run of the Datasets. To test the method, tick
[Use Simulation Mode](chisurf:tool/burst_gs#use_simulation).

Given bursts of donor and acceptor photons, it returns

* the **rate constants** between states, in s⁻¹;
* the **FRET efficiency** of each state;
* the equilibrium **population** of each state, implied by the rates;
* optionally, an upper bound (or a measurement) of how long a **transition
  itself** takes.

## When to use it rather than a histogram

A burst-wise FRET histogram shows a molecule that switches faster than the burst
duration as a single broadened peak, or a smear between two peaks. It cannot say
how fast. This method can, because the evidence it uses is the *pattern* of
colours in time, not their sum.

The practical range is set by two limits:

* **Fastest:** exchange faster than the interphoton time is invisible. At
  50 kHz detected photons that is roughly 20 µs.
* **Slowest:** exchange slower than a burst leaves no transition inside a burst
  to see. A static mixture is the right model there, and it will fit better.

## Steps

1. Pick a **burst run** in the **Input** section — the runs of the measurement
   containers in the Datasets workspace (drop the measurement on the ChiSurf
   window, run a burst search; the run shows under its photon stream). *Open in…*
   on a Datasets row, or dragging the row onto this window, does the same. Then
   check the **channels** and the **gates** of G|G and R|G. They come from the detector setup of the run.
2. Check the **macro-time tick**. Zero reads it from the file header. Every
   fitted rate is proportional to it, so a wrong value rescales the entire
   answer without any other symptom.
3. Choose the number of **states** and press **Fit Kinetics**.

If you have no data to hand, tick **Use Simulation Mode**: it generates photons from a
molecule with known rates, which is the only way to find out what your photon
budget can actually resolve.

## Results

**Rates and 1/k.** The waiting time `1/k` is usually the more intuitive number.
Compare it with the burst duration: if `1/k` is much longer than a burst, most
bursts contain no transition and the rate is poorly determined however confident
the fit looks.

**Relaxation time.** The observable combination. For two states it is
`1/(k₁₂ + k₂₁)` — the timescale a perturbed population returns to equilibrium,
and the one a correlation measurement would report.

**BIC.** Add a state only when the BIC clearly falls. An extra state always fits
a little better, because it always has more parameters.

**Cross-check with H2MM.** Fits the same photons with the discrete-time H2MM
engine. The two share no code, but they maximise the same likelihood: H2MM fits a
per-tick transition *probability* and this tool a *rate*, with
A = exp(K · tick). Agreement shows that the fit converged and the clock tick is
right. It does not test what both assume: no background, equal brightness of the
states, exponential dwell times. Disagreement beyond a few per cent points to a
fit that did not converge or a wrong tick.

## The transition-time scan

A two-state model assumes switching is instantaneous. It is not: crossing a
barrier takes a finite time, and for protein folding that transition-path time is
a quantity people want.

The scan inserts an explicit intermediate the molecule must pass through and
plots the log-likelihood against how long crossing takes, relative to the
instantaneous model.

**Expect an upper bound, not a measurement.** A crossing much faster than the
photon rate leaves no trace at all, so the curve is flat at zero for short
durations and falls for long ones.  The flat region means that the
crossing is faster than the point where the curve starts to fall. Only a clear
positive peak is a measurement, and it deserves a likelihood-ratio test before
you report it.

The intermediate's efficiency defaults to the mean of the two end states. That
is an assumption, not a derivation — a real transition path need not sit halfway.

## The state path

**Decode state path** computes the most likely state of every photon (Viterbi).
It is an illustration of the fitted model, not a measurement: it assigns a
definite state to every photon, including in bursts that contain no evidence for
any transition at all. Use it to look at examples; never to count transitions.

## Problems

* **“The detector setup has no acceptor (R|G) detector”.** The fit needs donor and acceptor photons.
  Add the missing detector to the setup and search the bursts again.
* **Efficiencies here are apparent**, not corrected for leakage, direct
  excitation or detection efficiency. Calibrate with the Accurate FRET tool and
  interpret the state efficiencies in the same frame.
* **The FRET efficiencies are too high with PIE or ALEX data.** The **R|G gates** are empty, so directly excited acceptor photons count as FRET. Enter the window of the donor excitation. Photons outside all channels and gates are dropped; the report gives the counts.
* **Two states closer together than the shot-noise width cannot be separated.**
  The fit will still return two, and they will still look precise.
* **Background photons are not modelled.** They act as an extra colour source
  with no state dependence and bias the efficiencies toward each other.

## Learn more

- Introduction: [Introduction to single-molecule burst analysis](docs/getting_started/intro_bursts.md)
- Theory: [Photon-by-photon kinetics (Gopich–Szabo)](docs/concepts/photon_by_photon_kinetics.md)
- Guide: [Photon-by-photon kinetics: rates without binning](docs/guides/49_photon_by_photon_kinetics.md)
