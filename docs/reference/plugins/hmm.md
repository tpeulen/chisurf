---
type: Plugin Reference
title: Hidden Markov model
description: 'Gaussian hidden Markov model for binned time traces: fits states and transitions by Baum-Welch, decodes the state path, and reports emissions, dwell times, transition rates and an AIC/BIC state-count scan. The shared HMM seam of ChiSurf — the same analysis is reachable from the GUI, the CLI and over RPC, and other plugins call its Qt-free core instead of fitting their own.'
resource: chisurf/plugins/core/hmm/
tags: [reference, plugins, hmm, spectroscopy, kinetics]
anchor: plugin-hmm
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-hmm)=
# Hidden Markov model

**In ChiSurf:** [Spectroscopy → Kinetics → Hidden Markov model](chisurf:tool/hmm) · [load the example](chisurf:example/hmm) · [guided tour](chisurf:guide/hmm)

Find the states between which a molecule switches in a trace of counts, how bright each state is, and how fast it switches.

## What goes in

One or more traces with counts in time bins, as text files. Each column is a channel; a first line with names is allowed, and the columns `time_s` and `HMM_State` that Intensity trace and the Trace Browser write are left out. [Load example](chisurf:example/hmm) brings simulated ones. Make traces from a photon file, and save them, with [Intensity trace](chisurf:tool/intensity_trace).

## Steps

1. Load the traces and enter the **Bin width (s)**, which turns probabilities into rates: 0.001 for bins of 1 ms.
2. Press [Scan states](chisurf:tool/hmm#request_scan) and find the number of states with the lowest BIC.
3. Set this number and press [Fit](chisurf:tool/hmm#request_run).
4. Check the intensity histogram and the dwell times.

## The model

A hidden Markov model explains a binned trace as a molecule hopping between a
small number of **states**. Each state emits counts around its own mean, and
the hopping is memoryless: where the system goes next depends only on where it
is now.

Fitting recovers three things at once:

* **emissions** — the mean and width of each state, per detection channel;
* **transitions** — the probability of each hop per time bin, which becomes a
  rate once the bin width is set;
* **the state path** — which state the molecule was in during each bin, from
  which dwell times follow.

## Choosing the number of states

The likelihood always improves when states are added, so it cannot choose for
you. Use **Scan states** and take the *minimum* of BIC (or AIC), not the elbow
of the likelihood. BIC charges more per parameter and usually returns the model
that a kinetic interpretation can carry. If BIC keeps falling out to the end of
the range, the trace probably has structure the model does not describe —
bleaching, drift, or a continuum of states rather than discrete ones.

## Results

* **Overlapping emission densities** in the intensity histogram mean intensity
  alone does not separate the states; the fit is then leaning on the transition
  structure, and the state assignment is correspondingly less certain.
* **Dwell-time histograms** should be single exponentials — straight on the
  logarithmic axis. Curvature says the state hides substructure, i.e. what is
  drawn as one state is really two with similar brightness.
* **A state with almost no occupancy** or a mean dwell of one bin is usually
  noise, not a state; fit again with fewer states.

## Problems

* **A state is visited for less than about three bins**: its rate cannot be read from binned data. Use smaller bins, or [H2MM](chisurf:tool/burst_h2mm), which uses single photons.
* **Bleaching is found as a state**: cut the traces before the bleaching step.

## Settings that matter

* **Covariance** — `full` allows the channels of a state to co-vary, `diag`
  does not, `spherical` uses one width per state, `tied` shares one matrix
  across all states. On short traces, fewer parameters fit more stably.
* **Decoder** — `viterbi` returns the most probable *path* and is what dwell
  times require; `map` takes the most probable state in each bin
  independently, which can produce a path the model itself considers
  impossible.
* **Accelerate (SQUAREM)** — extrapolates the EM iteration to the same optimum
  in far fewer steps when the states overlap. Turn it off only to reproduce a
  textbook Baum-Welch run.
* **Seed** — EM finds a *local* optimum. The initialisation is data-driven
  (k-means on the bins), so results are stable, but changing the seed and
  seeing the same answer is a cheap sanity check.

## Where else this lives

The same analysis is available without the window:

* `csc hmm fit trace.csv --states 3` on the command line,
* the `hmm.fit` / `hmm.scan`  calls of the server,
* `chisurf.plugins.core.hmm.core.fit_traces` in Python. For photon-by-photon
kinetics (no binning) use **H2MM**; for an empirical-Bayes treatment of many
short FRET traces use **ebFRET**.

## Learn more

- Introduction: [Introduction to single-molecule burst analysis](/getting_started/intro_bursts.md)
- Theory: [Hidden Markov models of binned traces](/concepts/hidden_markov_models.md)
- Guide: [Hidden Markov models of binned traces](/guides/54_hidden_markov_models.md)
- Guide: [States and rates from a binned trace (Hidden Markov model)](/guides/92_hmm_binned_traces.md)
- Guide: [Hidden Markov analysis of binned FRET traces (ebFRET)](/guides/20_ebfret_binned_hmm.md)
- Guide: [Photon-by-photon hidden Markov models (H2MM)](/guides/19_h2mm_hidden_markov.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `hmm` |
| Menu path | Spectroscopy → Kinetics → **Hidden Markov model** |
| Categories | Spectroscopy, Kinetics |
| Version | 0.1.0 |
| Surfaces | cli, emtk, services |
| State namespace | `hmm` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Model

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Traces | `sel_files` | path_list |  |  | Binned trace files: rows are time bins, columns are detection channels. Several files are fitted jointly as separate sequences. |
| States | `n_states` | int |  | 1 … 32 | Number of hidden states. Use the state scan below rather than guessing — the likelihood always improves with more states, the information criteria do not. |
| Covariance | `covariance_type` | choice |  | choices: full, diag, spherical, tied | Shape of the emission covariance: full = an unrestricted matrix per state; diag = one variance per channel; spherical = one variance per state; tied = one matrix shared by all states. Fewer parameters are more stable on short traces. |
| Bin width (s) | `time_step` | float |  | 0.0 … 1000.0 | Duration of one time bin. Dwell times and transition rates are reported in these units; leave at 1 to report them in bins. |

### Fitting

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Max EM maps | `n_iter` | int |  | 1 … 100000 | Upper bound on Baum-Welch maps. With acceleration, one SQUAREM cycle spends three. |
| Tolerance | `tol` | float |  | 0.0 … 1000.0 | Stop once the log-likelihood gain per iteration falls below this. |
| Accelerate (SQUAREM) | `accelerate` | bool |  |  | Extrapolate the EM fixed-point iteration (Varadhan & Roland scheme S3). Same optimum, far fewer maps when the states overlap. |
| Decoder | `decode` | choice |  | choices: viterbi, map | viterbi = the single most probable state path (self-consistent, what dwell times need); map = the most probable state in each bin taken independently. |
| Seed | `random_state` | int |  | 0 … 1000000 | Seed of the k-means initialisation. A fixed seed makes the fit reproducible. |

### State scan

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| From | `min_states` | int |  | 1 … 32 | Smallest state count to score. |
| To | `max_states` | int |  | 1 … 32 | Largest state count to score. |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `hmm.fit` | no | Fit a Gaussian hidden Markov model to binned trace(s) and return states, dwell times and transitions. |
| `hmm.scan` | no | Fit a range of state counts and score each by AIC and BIC. |

## Source

- Plugin package: `chisurf/plugins/core/hmm/`
- Manifest: {src}`chisurf/plugins/core/hmm/manifest.json`
- UI spec: {src}`chisurf/plugins/core/hmm/gui/hmm.view.json`
- UI spec: {src}`chisurf/plugins/core/hmm/gui/hmm_emtk.view.json`
