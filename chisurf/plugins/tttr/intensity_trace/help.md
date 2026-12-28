# Intensity trace

Show the count rate of a photon file over time, find the states between which a molecule switches, and measure how long it stays in each.

## What goes in

A photon file (TTTR) or a stream of a container, usually of immobilized molecules. There is one trace for each detector of the setup or for each routing channel, with a histogram of its counts beside it, and their sum.

## Steps

1. Pick a photon stream in the **Input** section: the workspace's photon data (files dropped on the ChiSurf window are added there; *Open in…* on a Datasets row, or dragging the row onto this tool, does the same). **Load example** loads a simulated molecule switching between two FRET states.
   **Setup** chooses which routing channels and micro-time ranges make each detector; *Routing channels* bins every
   routing channel on its own. **Detector Selection** ticks the traces to bin.
2. **Time Window**: the bin width. Short bins resolve fast switching but carry few photons (shot noise); long bins
   average short visits away. **Histogram Settings** (bins, min/max counts) shape the histograms only.
3. **HMM** tab: **Compute HMM** fits a hidden Markov model with the **Number of states** given to the binned counts (the
   states are numbered dimmest first) and writes, beside the file in `<file>_HMM#<n>_<ms>ms/`:
   `bst/` the burst IDs of each state (first/last photon of every visit), `traces/` the traces with the state, the state
   and FRET trajectories, `hist/` the count and FRET histograms. **BIC Elbow** fits 1 to 15 states: the number where the
   curve stops falling is what the data support.
4. **Results**: **HMM Matrix** (transition probability per bin, from → to), **Dwell Times** (how long each visit lasts,
   with a single-exponential fit; a visit shorter than a few bins is not resolved and lengthens the fitted time),
   **FRET Distributions** (first detector over the sum, per state; needs two detectors).

**Save Traces** writes the traces (and the state) as CSV.

## Problems

- The molecule seems to have one broad state: the bins are too long for its switching, or too short for its number of photons. Try half and twice the bin width.
- A state that appears once at the end of a trace is bleaching, not a conformation.

## Stopping a fit

**Cancel**, in the row of **Compute HMM** and **BIC Elbow**, stops the HMM fit or
the BIC scan of the number of states. It is enabled only while that computation is active.
The worker stops between EM maps; the last completed states, transition matrix
and BIC curve remain available. A cancelled HMM fit does not export partial
results. If one native numerical sweep is already running, cancellation takes
effect when that sweep returns. Closing the tool also requests cancellation.

## Learn more

- Introduction: [Introduction to single-molecule burst analysis](docs/getting_started/intro_bursts.md)
- Theory: [Intensity traces: counting photons in time bins](docs/concepts/intensity_traces.md)
- Guide: [Intensity traces and file tools](docs/guides/74_intensity_traces_and_file_tools.md)
- Guide: [States and rates from a binned trace (Hidden Markov model)](docs/guides/92_hmm_binned_traces.md)
