---
type: Plugin Reference
title: ebFRET
description: 'ebFRET, ported from its MATLAB GUI: empirical-Bayes hidden Markov analysis of binned donor/acceptor smFRET time series. The same window -- time series with the Viterbi path, the ensemble histograms and parameter distributions, series/crop/state controls -- the same menus (load/save session, raw/SF-Tracer/SMD import, photobleaching and outlier removal, priors, summary/trace/SMD export) and the same analysis loop, run on the backend. Ships a simulated four-state demo.'
resource: chisurf/plugins/burst/burst_ebfret/
tags: [reference, plugins, burst-ebfret, spectroscopy, single-molecule]
anchor: plugin-burst_ebfret
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-burst_ebfret)=
# ebFRET

**In ChiSurf:** [Spectroscopy → Single-Molecule → ebFRET](chisurf:tool/burst_ebfret) · [load the example](chisurf:example/burst_ebfret) · [guided tour](chisurf:guide/burst_ebfret)

Find the FRET states of many short traces of single molecules, their dwell times and the rates between them, from all traces together.

The tool follows the program **ebFRET** (van de Meent, Bronson, Wiggins and Gonzalez) with the same panels and menus. A hidden Markov model describes each trace; what is common to all traces, the prior, is learned from all of them (empirical Bayes). This helps when a single trace is too short to show every state.

## What goes in

Traces of donor and acceptor counts of immobilized molecules in equal time steps. [Load example](chisurf:example/burst_ebfret) loads simulated traces with four states.

## The window

**Time Series** (top) shows the current series: the signal
`E = acceptor / (donor + acceptor)` above, donor (G|G) and acceptor (R|G)
below. Once analysed, the **Viterbi path** — the most likely state per frame —
is drawn over both, coloured by state. The dashed stretches are frames outside
the crop range.

**Select Series** picks the series (edit box or slider). **Crop** sets the
frames that enter the analysis (*Min*, *Max*); **Exclude** leaves the series
out entirely. Both reset that series' result.

**Ensemble** (middle) describes all included series for the model selected in
**Select States**:

- *Histograms* — the observed signal, split by Viterbi state;
- *Centers* — the distribution of state means `μ`;
- *Noise* — the distribution of state noise `σ`;
- *Dwell Time* — the distribution of state dwell times `τ` (log axis).

Dashed curves are the **prior**, solid curves the average **posterior** of the
series. *View → Normalize by Occupancy* scales each state's curve by how much
it is occupied; *View* also hides the Viterbi paths, the prior or the
posterior.

## Steps

1. **File → Load** — pick the file type in the dialog's filter list: a saved
   session (`.mat`), raw donor/acceptor `.dat` (stacked `[series donor
   acceptor]` or unstacked columns, first row of each series a label),
   SF-Tracer `.tsv`, or an SMD (`.mat`, `.json`, `.json.gz`). Loading while
   data is loaded asks whether to *Keep* it (the new files become a new group)
   or *Replace* it.
2. **Analysis → Remove Photo-bleaching** crops every series where it bleaches
   (thresholds set *By hand* on donor, acceptor, their sum or FRET, with padding; or
   *Auto* detection). **Analysis → Clip Outliers** clips the signal to a range
   and excludes series with too many outliers. Both are non-destructive and
   offer to re-guess the priors afterwards.
3. **Analysis → Set Priors** sets the priors by hand: expected state centers
   (spread evenly from *Min* to *Max Center*), noise and dwell time, and how
   strongly the prior holds each (*Prior Strength*, in observations). A low
   *Center* strength leaves superfluous states empty.
4. **States → Min, Max** — the numbers of states to analyse.
5. **Analysis** — *States* **All** analyses every number from *Min* to *Max*,
   **Current** only the one in *Select States*. *Restarts* is the number of
   re-initialisations per series per iteration (0: continue from the last
   result; 1: plus an uninformative start; more: random starts drawn from the
   prior). *Precision* is the convergence threshold — `1e-3` for exploring,
   `1e-6` for results you publish. **Run** starts, **Stop** stops, **Reset**
   discards the result and re-guesses the prior.

The run happens on the backend; the window keeps redrawing while it works and
jumps to the series and state count being analysed.

## Results

Compare the **lower bound** of the analyses (File → Export → Analysis Summary,
*Lower_Bound*). It penalises superfluous states, so the model with the largest
bound is preferred — when two differ by less than the precision, run longer.

## Saving and exporting

- **File → Save** — the whole session (data, crops, exclusions, priors,
  posteriors, Viterbi paths) as a `.mat` ebFRET itself reads.
- **File → Export → Analysis Summary** — a `.csv` per number of states and per
  group: series statistics, lower bound, state occupancy and observation
  statistics, and the prior's centers, precisions, dwell times and transition
  matrix.
- **Export → Traces** — a `.dat`/`.mat` table of the chosen channels (donor,
  acceptor, FRET, Viterbi state, Viterbi mean) per included series.
- **Export → Single-molecule Dataset (SMD)** — the chosen model and traces as
  `.mat`, `.json` or `.json.gz`.

## Problems

- A state with almost no **Occupancy** is not needed: choose fewer states.
- One more state appears at *E* near 0 in every trace: bleaching. Remove it with **Analysis → Remove Photo-bleaching**.
- The result changes from run to run: use more **Restarts** and a smaller **Precision**.
- Dwell times near the length of a frame, or of a trace, are not reliable.

## Learn more

- Introduction: [Introduction to single-molecule burst analysis](/getting_started/intro_bursts.md)
- Theory: [ebFRET: variational-Bayes HMM of binned traces](/concepts/ebfret.md)
- Guide: [Hidden Markov analysis of binned FRET traces (ebFRET)](/guides/20_ebfret_binned_hmm.md)
- Literature: {cite}`vandemeent2014`; {cite}`bronson2009`

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `burst_ebfret` |
| Menu path | Spectroscopy → Single-Molecule → **ebFRET** |
| Categories | Spectroscopy, Single-Molecule |
| Version | 0.2.0 |
| Surfaces | cli, emtk, services |
| State namespace | `burst_ebfret` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### General

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Signal Type | `signal_type` | choice |  | choices: Donor-Acceptor, FRET | Donor-Acceptor: compute the signal from two columns. FRET: take the signal from one column. |
| Donor | `donor` | choice |  | choices: `column_labels` | Column holding the donor intensity. |
| Acceptor | `acceptor` | choice |  | choices: `column_labels` | Column holding the acceptor intensity. |
| FRET | `fret` | choice |  | choices: `column_labels` | Column holding the FRET signal. |
| Clip at Minimum: | `clip_min` | float |  |  | Signal values below this are clipped to it before analysis. |
| Clip at Maximum: | `clip_max` | float |  |  | Signal values above this are clipped to it before analysis. |
| Exclude when number of Outliers exceeds: | `max_outliers` | int |  | 0 … | A series with more points outside the range than this is excluded. |
| Threshold | `method` | choice |  | choices: Manual, Auto | By hand: crop where a smoothed channel first falls below its threshold. Auto: detect the bleaching step in donor and acceptor. |
| Donor | `don` | bool |  |  | Crop where the donor intensity falls below the value. |
| don_value | `don_value` | float |  |  | Donor intensity threshold in counts per frame. |
| Acceptor | `acc` | bool |  |  | Crop where the acceptor intensity falls below the value. |
| acc_value | `acc_value` | float |  |  | Acceptor intensity threshold in counts per frame. |
| Don + Acc | `sum` | bool |  |  | Crop where donor plus acceptor falls below the value. |
| sum_value | `sum_value` | float |  |  | Threshold on donor plus acceptor intensity in counts per frame. |
| fret_value | `fret_value` | float |  |  | FRET threshold (efficiency, 0 to 1). |
| Padding | `pad` | bool |  |  | Frames removed before the detected point. |
| pad_value | `pad_value` | float |  |  | Number of frames removed before the detected point. |
| Viterbi State | `viterbi_state` | bool |  |  | Most likely state number per frame. |
| Viterbi Mean | `viterbi_mean` | bool |  |  | Center of the most likely state per frame. |

### Select Series

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| series_value | `series_value` | int |  | 0 … | The time series shown in the Time Series panel (ebFRET's IndexControl: edit box and slider). The slider's range is the number of loaded series. |

### Crop

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Min | `crop_min` | int |  | 1 … | First frame of the current series that enters the analysis. Changing the crop resets this series' result. |
| Max | `crop_max` | int |  | 1 … | Last frame of the current series that enters the analysis. Frames past it are drawn dashed. |
| Exclude | `exclude` | bool |  |  | Leave the current series out of the analysis entirely. |

### Select States

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| ensemble_value | `ensemble_value` | int |  | 1 … | The number of states whose model the Ensemble panel and the Viterbi overlay show. Its range is States Min to Max. |

### States

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Min | `min_states` | int |  | 1 … | Smallest number of states analysed. |
| Max | `max_states` | int |  | 1 … | Largest number of states analysed. |

### Analysis

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| States | `run_scope` | choice |  | choices: All, Current | All: analyse every number of states from Min to Max. Current: only the one selected in Select States. |
| Restarts | `restarts` | int |  | 0 … | Re-initialisations of each series' variational fit per iteration. 0 continues from the last result, 1 adds an uninformative start, more add random starts drawn from the prior. 2 suffices for most datasets. |
| Precision | `run_precision` | float |  | 0 … | Convergence threshold of the lower bound, relative. 1e-3 for exploring, 1e-6 for results you publish. |

### Number of States

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| states | `states` | choice |  | choices: `state_options` | Which model to export. |
| scope | `scope` | choice |  | choices: All, Current | All: set the priors of every number of states from Min to Max. Current: only the selected one. |

### Time Series Group

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| group | `group` | choice |  | choices: `group_options` | Export every series (all) or one group; for a group the prior is re-estimated from its series. |

### Expected Parameters

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Min Center | `mu_min` | float |  |  | Mean signal of the lowest state; the states' centers are spread evenly from Min to Max Center. |
| Max Center | `mu_max` | float |  |  | Mean signal of the highest state. |
| Noise | `sigma` | float |  | 0 … | Expected standard deviation of the signal around a state's center. |
| Dwell | `tau` | float |  | 0 … | Expected number of frames spent in a state before a transition. |

### Prior Strength

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Center | `count_mu` | float |  | 0 … | How many observations the center prior is worth. Low values let superfluous states stay empty. |
| Noise | `count_sigma` | float |  | 0 … | How many observations the noise prior is worth. |
| Dwell | `count_tau` | float |  | 0 … | How many observations the dwell-time prior is worth. |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `burst_ebfret.jobs.compute` | yes | Fit an empirical-Bayes Gaussian HMM over a set of binned FRET traces. |
| `burst_ebfret.session.open` | no | Open an ebFRET session (one main window). |
| `burst_ebfret.session.close` | no | Stop and release a session. |
| `burst_ebfret.session.status` | no | Revision, running flag, controls and messages. |
| `burst_ebfret.session.view` | no | Plot lines, limits and control values to draw. |
| `burst_ebfret.session.series_table` | no | Label, file, group, crop and exclusion of every series. |
| `burst_ebfret.session.load` | no | File > Load: session, raw .dat, SF-Tracer .tsv or SMD .mat/.json/.json.gz. |
| `burst_ebfret.session.smd_columns` | no | Column labels of SMD files, for Assign Channels. |
| `burst_ebfret.session.save` | no | File > Save the session .mat. |
| `burst_ebfret.session.set` | no | Set one control (series, crop, states, restarts, precision, view flags). |
| `burst_ebfret.session.run` | yes | Run the empirical-Bayes analysis on the backend. |
| `burst_ebfret.session.stop` | no | Stop the running analysis. |
| `burst_ebfret.session.reset` | no | Reset the analysis (All or Current). |
| `burst_ebfret.session.remove_bleaching` | no | Analysis > Remove Photo-bleaching. |
| `burst_ebfret.session.clip_outliers` | no | Analysis > Clip Outliers. |
| `burst_ebfret.session.update_priors` | no | Re-guess the priors (Auto). |
| `burst_ebfret.session.init_priors` | no | Analysis > Set Priors. |
| `burst_ebfret.session.export_summary` | no | File > Export > Analysis Summary (.csv). |
| `burst_ebfret.session.export_traces` | no | File > Export > Traces (.dat/.mat). |
| `burst_ebfret.session.export_smd` | no | File > Export > Single-molecule Dataset (.mat/.json/.json.gz). |

## Source

- Plugin package: `chisurf/plugins/burst/burst_ebfret/`
- Manifest: {src}`chisurf/plugins/burst/burst_ebfret/manifest.json`
- UI spec: {src}`chisurf/plugins/burst/burst_ebfret/gui/assign_smd_channels.view.json`
- UI spec: {src}`chisurf/plugins/burst/burst_ebfret/gui/clip_outliers.view.json`
- UI spec: {src}`chisurf/plugins/burst/burst_ebfret/gui/main.view.json`
- UI spec: {src}`chisurf/plugins/burst/burst_ebfret/gui/remove_bleaching.view.json`
- UI spec: {src}`chisurf/plugins/burst/burst_ebfret/gui/select_analysis.view.json`
- UI spec: {src}`chisurf/plugins/burst/burst_ebfret/gui/select_channels.view.json`
- UI spec: {src}`chisurf/plugins/burst/burst_ebfret/gui/set_priors.view.json`
