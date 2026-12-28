---
type: Plugin Reference
title: Photon-by-photon kinetics
description: 'Gopich-Szabo photon-by-photon maximum likelihood: continuous-time rate constants and per-state FRET efficiencies fitted directly to photon arrival times and colours, for two- and three-colour data, with a transition-time scan and an H2MM cross-check.'
resource: chisurf/plugins/burst/burst_gs/
tags: [reference, plugins, burst-gs, spectroscopy, single-molecule, fret]
anchor: plugin-burst_gs
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-burst_gs)=
# Photon-by-photon kinetics

**In ChiSurf:** [Open the tool](chisurf:tool/burst_gs) · [load the example](chisurf:example/burst_gs) · [guided tour](chisurf:guide/burst_gs)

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

- Introduction: [Introduction to single-molecule burst analysis](/getting_started/intro_bursts.md)
- Theory: [Photon-by-photon kinetics (Gopich–Szabo)](/concepts/photon_by_photon_kinetics.md)
- Guide: [Photon-by-photon kinetics: rates without binning](/guides/49_photon_by_photon_kinetics.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `burst_gs` |
| Menu path | not in the menus (opened from a hub or another tool); display name Spectroscopy → Single-Molecule → **Photon-by-photon kinetics** |
| Categories | Spectroscopy, Single-Molecule, FRET |
| Version | 1.0.0 |
| Surfaces | cli, emtk, services |
| State namespace | `burst_gs` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Photons

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Container | `file_type` | choice |  | choices: `file_type_options` | TTTR container type of the raw files, or Auto to detect it. |
| G\|G channels | `donor_channels` | str |  |  | Routing channels of G\|G, counted as donor photons, comma separated. This is colour 0. |
| G\|G gates | `donor_gates` | str |  |  | Micro-time gates of G\|G in channels, start:stop with stop excluded, comma separated. Empty: every photon of the G\|G channels. |
| R\|G channels | `acceptor_channels` | str |  |  | Routing channels of R\|G, counted as acceptor photons, comma separated. This is colour 1. Photons in neither stream are dropped. |
| R\|G gates | `acceptor_gates` | str |  |  | Micro-time gates of R\|G in channels, start:stop with stop excluded, comma separated. With PIE or ALEX the donor-excitation window; without it the directly excited acceptor counts as FRET. Empty: every photon of the R\|G channels. |
| Macro-time tick (ns) | `macro_time_resolution_ns` | float |  | 0.0 … 1000000.0 | Seconds per macro-time tick, in nanoseconds. Zero reads it from the file header. Every fitted rate is proportional to this, so a wrong value rescales the whole answer silently. |
| Min photons/burst | `min_photons` | int |  | 2 … 10000 | Bursts with fewer photons are dropped. A burst too short to show a spread of interphoton gaps contributes nothing to the kinetics and only costs time. |
| Max bursts | `max_bursts` | int |  | 0 … 1000000 | Keep at most this many bursts; 0 uses all of them. Lower it for a quick first look. |

### Simulate instead

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Simulate | `use_simulation` | bool |  |  | Fit simulated photons instead of the loaded files. |
| k(1→2) (1/s) | `sim_k_forward` | float |  | 0.1 … 10000000.0 | True forward rate of the simulated molecule. |
| k(2→1) (1/s) | `sim_k_backward` | float |  | 0.1 … 10000000.0 | True backward rate. |
| E state 1 | `sim_e1` | float |  | 0.0 … 1.0 | True FRET efficiency of state 1. |
| E state 2 | `sim_e2` | float |  | 0.0 … 1.0 | True FRET efficiency of state 2. States closer together than the shot noise cannot be separated however many photons you collect. |
| Photon rate (kHz) | `sim_photon_rate_khz` | float |  | 0.1 … 100000.0 | Detected photons per second within a burst. This sets the fastest exchange that can be resolved at all: nothing faster than the interphoton time is visible. |
| Bursts | `sim_n_bursts` | int |  | 1 … 100000 | Number of simulated bursts. |
| Photons/burst | `sim_photons_per_burst` | int |  | 5 … 100000 | Photons in each simulated burst. |
| Seed | `sim_seed` | int |  | 0 … 1000000 | Random seed, so a simulation can be reproduced. |

### Model

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| States | `n_states` | int |  | 2 … 5 | Number of kinetic states. Add one only when the BIC clearly falls: every extra state costs n more rates and always fits a little better. |
| Initial rate (1/s) | `initial_rate` | float |  | 0.1 … 10000000.0 | Starting value for every rate. Rates are optimised in log space, so this only needs to be the right order of magnitude. |
| Efficiencies | `efficiencies` | str |  |  | FRET efficiency of every state, comma separated (0.25, 0.75): where the fit starts, or the values it holds with Fix efficiencies. Empty: the start is taken from the bursts. |
| Fix efficiencies | `fix_efficiencies` | bool |  |  | Hold the efficiencies given above and fit only the rates. Worth doing when the efficiencies are known from a static measurement: rates and efficiencies are the most strongly correlated pair in this problem. |
| Optimiser | `method` | choice |  | choices: `method_options` | Nelder-Mead is derivative-free and robust; L-BFGS-B is faster but leans on finite differences of a likelihood that is only piecewise smooth. |
| Max iterations | `max_iterations` | int |  | 50 … 100000 | Optimiser iteration cap. |

### Extras

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Scan transition time | `scan_transition_time` | bool |  |  | After fitting, insert an explicit intermediate the molecule must cross and scan how long it takes. Two states only. Usually this returns an upper bound rather than a measurement, which is itself the useful answer. |
| Scan points | `transit_points` | int |  | 5 … 200 | Points in the transition-time scan, spread logarithmically from 1 µs to 1 ms. |
| Decode state path | `decode_states` | bool |  |  | Compute the most likely state of every photon (Viterbi). An illustration of the fitted model, not a measurement: it draws a definite path even where the photons support none. |
| Cross-check with H2MM | `cross_check_h2mm` | bool |  |  | Fit the same photons with the discrete-time H2MM engine and compare. Both maximise the same likelihood with independent code: agreement shows that the fit converged and the clock tick is right. It does not test what both assume (no background, equal brightness of the states). |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `burst_gs.jobs.fit` | yes | Fit a continuous-time kinetic scheme to coloured photons. |
| `burst_gs.jobs.log_likelihood` | no | Evaluate the Gopich-Szabo log-likelihood of a given scheme. |
| `burst_gs.jobs.transition_time_scan` | yes | Scan the log-likelihood against the duration of a transition. |

## Source

- Plugin package: `chisurf/plugins/burst/burst_gs/`
- Manifest: {src}`chisurf/plugins/burst/burst_gs/manifest.json`
- UI spec: {src}`chisurf/plugins/burst/burst_gs/gui/burst_gs.view.json`
