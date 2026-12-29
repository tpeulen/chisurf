# Hidden Markov model

Find the states between which a molecule switches in a trace of counts, how bright each state is, and how fast it switches.

## What goes in

One or more traces with counts in time bins, as text files. Each column is a channel; a first line with names is allowed, and the columns `time_s` and `HMM_State` that Intensity trace and the Trace Browser write are left out. [Load example](chisurf:example/hmm) brings simulated ones. Make traces from a photon file, and save them, with [Intensity trace](chisurf:tool/intensity_trace).

## Steps

1. Select the traces in the **Input** table and press **Use selected**. Enter the **Bin width (s)**, which turns probabilities into rates: 0.001 for bins of 1 ms.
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

- Introduction: [Introduction to single-molecule burst analysis](docs/getting_started/intro_bursts.md)
- Theory: [Hidden Markov models of binned traces](docs/concepts/hidden_markov_models.md)
- Guide: [Hidden Markov models of binned traces](docs/guides/54_hidden_markov_models.md)
- Guide: [States and rates from a binned trace (Hidden Markov model)](docs/guides/92_hmm_binned_traces.md)
- Guide: [Hidden Markov analysis of binned FRET traces (ebFRET)](docs/guides/20_ebfret_binned_hmm.md)
- Guide: [Photon-by-photon hidden Markov models (H2MM)](docs/guides/19_h2mm_hidden_markov.md)
