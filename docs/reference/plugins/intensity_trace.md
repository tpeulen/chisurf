---
type: Plugin Reference
title: Intensity trace
description: Bin a TTTR photon stream into intensity traces per detector, histogram the counts per bin, and find discrete states with a hidden Markov model, with dwell-time histograms of each state.
resource: chisurf/plugins/tttr/intensity_trace/
tags: [reference, plugins, intensity-trace, spectroscopy, single-molecule]
anchor: plugin-intensity_trace
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-intensity_trace)=
# Intensity trace

**In ChiSurf:** [Spectroscopy → Single-Molecule → Intensity trace](chisurf:tool/intensity_trace) · [load the example](chisurf:example/intensity_trace) · [guided tour](chisurf:guide/intensity_trace)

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

**Cancel** in the top toolbar requests a cooperative stop for HMM fitting or
the BIC state-count scan. It is enabled only while that computation is active.
The worker stops between EM maps; the last completed states, transition matrix
and BIC curve remain available. A cancelled HMM fit does not export partial
results. If one native numerical sweep is already running, cancellation takes
effect when that sweep returns. Closing the tool also requests cancellation.

## Learn more

- Introduction: [Introduction to single-molecule burst analysis](/getting_started/intro_bursts.md)
- Theory: [Intensity traces: counting photons in time bins](/concepts/intensity_traces.md)
- Guide: [Intensity traces and file tools](/guides/74_intensity_traces_and_file_tools.md)
- Guide: [States and rates from a binned trace (Hidden Markov model)](/guides/92_hmm_binned_traces.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `intensity_trace` |
| Menu path | Spectroscopy → Single-Molecule → **Intensity trace** |
| Categories | Spectroscopy, Single-Molecule |
| Version | 1.0.0 |
| Surfaces | emtk, script |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### General

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| File | `path` | str |  |  | The photon stream being shown: pick another in the Input section (files dropped on ChiSurf are added to the workspace). |
| Setup | `setup_name` | choice |  | choices: `setup_names` | The detector setup: which routing channels (and micro-time ranges) make each detector. 'Routing channels' bins every routing channel on its own. |
| Min Bin | `dwell_min` | float |  | 0.0 … 90000.0 | Shortest dwell time in the histograms. |
| Max Bin | `dwell_max` | float |  | 0.1 … 90000.0 | Longest dwell time in the histograms. |
| Number of Bins | `dwell_bins` | int |  | 10 … 200 | Number of bins of each dwell-time histogram. |
| Normalize Histogram | `dwell_normalize` | bool |  |  | Show each histogram as fractions of its dwells. |

### Time Window

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Bin width (ms) | `window_ms` | float |  | 0.1 … 999.0 (step 0.5) | Width of one bin of the trace, in milliseconds; the file is binned again when it changes. |

### Histogram Settings

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Bins | `n_bins` | int |  | 10 … 500 | Number of bins of the count histograms beside the traces. |
| Min Counts | `hist_min` | float |  | 0.0 … 10000.0 | Lowest count per bin included in the histograms. |
| Max Counts | `hist_max` | float |  | 0.0 … 10000.0 | Highest count per bin included in the histograms. |

### HMM Settings

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Number of states | `n_states` | int |  | 1 … 15 | Number of hidden states of the model. BIC Elbow suggests one. |

## Source

- Plugin package: `chisurf/plugins/tttr/intensity_trace/`
- Manifest: {src}`chisurf/plugins/tttr/intensity_trace/manifest.json`
- UI spec: {src}`chisurf/plugins/tttr/intensity_trace/gui/intensity_trace.view.json`
