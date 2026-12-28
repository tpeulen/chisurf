---
type: Plugin Reference
title: Burst Selection
description: Burst selection and FRET analysis for single-molecule fluorescence data.
resource: chisurf/plugins/burst/burst_selection/
tags: [reference, plugins, burst-selection, spectroscopy, single-molecule]
anchor: plugin-burst_selection
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-burst_selection)=
# Burst Selection

**In ChiSurf:** [Open the tool](chisurf:tool/burst_selection) · [load the example](chisurf:example/burst_selection) · [guided tour](chisurf:guide/burst_selection)

Find the bursts of photons that single molecules emit while they cross the focus. Every later step of a burst analysis uses this selection.

## What goes in

Photon files (TTTR) of a diluted solution (much less than one molecule in the focus) and a detector setup. [Load example](chisurf:example/burst_selection) brings a stream with known bursts.

## Steps

1. Choose the detector setup and check the [detectors](chisurf:tool/burst_selection#detectors).
2. Choose the [search](chisurf:tool/burst_selection#algorithm_choice) and its threshold.
3. Press [Run](chisurf:tool/burst_selection#toolAction_run).
4. Look at the [count rate](chisurf:tool/burst_selection#trace): the marked bursts must be the peaks that you would mark.
5. Set the smallest [number of photons](chisurf:tool/burst_selection#min_photons) and look at the [histogram](chisurf:tool/burst_selection#histogram).
6. Go on with **Next**, or [export](chisurf:tool/burst_selection#export_cif) the bursts.

The plots show a **window of the active file**: set its **Start** and **Length**
above the plots (any tab, Simple mode too). In the Burst Analysis pipeline the
search runs **ahead**, in the background, as soon as the files, the setup and the
settings are known: a line above the search settings shows it, and **Next**
with the same settings only writes the bursts it found.

## How a burst is found

A measurement is a long timestamp stream that is mostly background. The
**sliding-window** search runs a window of *m* consecutive photons along it. A
burst opens where these *m* photons fall inside a time *T*, that is where the
local count rate exceeds *m*/*T* (default 10 photons in 0.5 ms = 20 kHz), and
closes when the rate falls back.

*m*/*T* is **one fixed threshold for the whole measurement**. Set *T* so that
*m*/*T* is several times the background rate (about six times is common), and
check it again when the background or the laser power drifts over a long
acquisition. **Max-tree**, **Kalman**, **Bayesian changepoint (BOCPD)** and
**Bayesian Blocks** in the same list have no global rate threshold; they
follow the local rate.

**Search detectors** selects the photons that drive burst detection. Check one
or several detectors; each uses its routing channels and its own PIE gate.
**All** uses the full photon stream.
The default minimum burst size is 60 photons, adjustable in the filter.

**Dual-color burst search (DCBS)** requires overlapping bursts found
independently in each checked detector. With **All** selected it uses G|G and
R|G: donor and acceptor emission under donor excitation. It uses each detector's PIE gate, including when detectors share
the same physical routing channel. The resulting burst spans retain photons
from all channels for downstream analysis. Select at least two detectors.

## The size cut comes last

**Do not put the size cut inside the search.** Search permissively (*L* = *m*)
and apply the real minimum-photon cut afterwards, on the **background-corrected**
size. A size cut applied during the search interacts with the threshold and
biases *which molecules you ever see* — dim molecules are removed preferentially,
and dim usually correlates with something you care about.

## The detector setup

The detector setup says which physical channel is donor, which is acceptor, and
which excitation period each belongs to. Nothing downstream re-checks it. A
swapped assignment produces a complete, plausible analysis with *E* reflected
about ½, and there is no fit statistic anywhere that reports it. Set it once,
against the hardware, and confirm it on a sample whose answer you know.

## Results

**dT** — inter-photon times. The background shows as a broad exponential; bursts
are the short-time excess. If there is no clear excess, the search has nothing to
find, whatever the threshold.

**Burst length** — how many photons per burst. Should fall smoothly. A spike at
the minimum means the cut is doing the selecting.

**MCS** — the intensity trace over time. This is where you see photobleaching,
a drifting focus, or an aggregate crossing.

**Decay** — the micro-time histogram of the selected photons, which is what any
lifetime fit will be run on.

**Summary** — counts and rates for the whole run.

**Runs** — the analyses stored in the file's `.pto` (one per search setting). Pick one,
then **Decay from selected bursts** pools the micro times of the bursts inside the
histogram range into one TCSPC decay, stores it beside that run and offers it to the
TCSPC fit window.

## Problems

1. **Vary the threshold by a factor of two.** A real population survives it. If
   the burst count and the histogram both move a lot, you are selecting the
   threshold, not the sample.
2. **Look at MCS across the whole file** before trusting any average over it.
3. **Check the donor-only population lands where it should** once corrections are
   applied downstream — the earliest sign that the detector setup is wrong.

On the command line: `csc burst-selection --help`.

## Learn more

- Introduction: [Introduction to single-molecule burst analysis](/getting_started/intro_bursts.md)
- Theory: [Single-molecule FRET: burst analysis (E, S, corrections)](/concepts/smfret_bursts.md)
- Guide: [Photon burst identification and the burst list](/guides/13_burst_identification.md)
- Guide: [Selecting and comparing FRET populations](/guides/28_selecting_fret_populations.md)
- Guide: [Background rates](/guides/15_background_rates.md)
- Guide: [Working with timestamps and bursts (the data model)](/guides/33_timestamps_and_bursts.md)
- Guide: [Exporting burst data](/guides/34_exporting_burst_data.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `burst_selection` |
| Menu path | not in the menus (opened from a hub or another tool); display name Spectroscopy → Single-Molecule → **Burst Selection** |
| Categories | Spectroscopy, Single-Molecule |
| Version | 2.1.0 |
| Surfaces | cli, emtk, services |
| State namespace | `burst_selection` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Output

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Zip output | `zip_output` | bool |  |  | Zip the companion folder after the run (vendor files only; a .pto has no folder). |
| Remove folder | `remove_folder` | bool |  |  | Delete the unzipped companion folder once it is zipped. |
| MMFDB | `mmfdb_output` | bool |  |  | Also register the raw files and the burst selection in the MMFDB, linked to a sample. |
| Sample | `sample_id` | choice |  | choices: `sample_options` | The MMFDB sample the raw files belong to. From the raw files: use the sample they are already registered with. |

### Burst search

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Search | `algorithm_choice` | choice |  | choices: `algorithm_options` | The burst search, from tttrlib's registry. Changing it starts the parameters from that search's defaults. |

### Channel selection

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Detector | `detector` | choice |  | choices: `detector_options` | Search this detector's routing channels and micro-time gate. All: every photon. |
| Micro-time window | `window` | choice |  | choices: `window_options` | Search only photons inside this PIE window. All: the full decay. DCBS uses each checked detector's gate. |

### Macro time interval

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Use min dT | `dt_min_active` | bool |  |  | Drop photons that follow the previous one sooner than the minimum. |
| Min dT | `dt_min` | float |  | 0.0 … 1000.0 | Minimum inter-photon time in milliseconds (active when Use min dT is on). |
| Use max dT | `dt_max_active` | bool |  |  | Keep only photons that follow the previous one within the maximum: the burst photons. |
| Max dT | `dt_max` | float |  | 0.0 … 1000.0 | Maximum inter-photon time in milliseconds (active when Use max dT is on). It also names the output folder. |
| Fill gaps | `use_gap_fill` | bool |  |  | Merge selections separated by a few unselected photons. |
| Merge gap | `merge_gap` | int |  | 0 … 1000 | Largest run of unselected photons that is filled (when Fill gaps is on). |

### Filter

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Filter on | `filter_active` | bool |  |  | Apply the photon filter. Off: every photon goes to the search. |
| Invert | `invert` | bool |  |  | Invert the filter selection. |
| Min photons per burst | `min_photons` | int |  | 2 … 1000000 | A burst with fewer photons is dropped after the search (every search). It names the output folder. |
| Count-rate photons | `photon_window` | int |  | 2 … 999 | Photons used to compute a count rate (recorded with the run). |

### Display

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Start | `window_start_s` | float |  | 0.0 … 100000.0 | Start of the visible window in the active file (s). The count rate, the inter-photon times, the decay, the preview and the histogram are computed for this slice only. |
| Length | `window_length_s` | float |  | 0.0 … 100000.0 | Length of the visible window (s); 0 shows the whole file (slow on a large file). |
| Bin | `trace_bin_ms` | float |  | 0.05 … 9999.0 | Bin width of the count-rate trace (ms). |
| All photons | `show_all_photons` | bool |  |  | Draw the layers computed from every photon in the visible window. |
| Selected photons | `show_selected_photons` | bool |  |  | Draw the layers computed from the photons the search kept. |

### Histogram

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Feature | `hist_feature` | choice |  | choices: `feature_options` | The burst-table column histogrammed (the proximity ratio is computed from the green and red photons). |
| Bins | `hist_bins` | int |  | 1 … 999 | Number of histogram bins. |
| Range from | `hist_min` | float |  | -9999.0 … 9999.0 | Lower histogram bound (a range with from >= to uses the data range). |
| Range to | `hist_max` | float |  | -9999.0 … 9999.0 | Upper histogram bound. |
| Log counts | `hist_log` | bool |  |  | Logarithmic count axis. |
| GMM components | `gmm_components` | int |  | 0 … 10 | Gaussians fitted by Fit GMM (0 with Auto components: chosen by BIC). |
| Auto components | `gmm_auto_components` | bool |  |  | With 0 components, choose the number by the Bayesian information criterion. |

### Scatter

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| X | `scatter_x` | choice |  | choices: `feature_options` | Feature on the horizontal axis. |
| Y | `scatter_y` | choice |  | choices: `feature_options` | Feature on the vertical axis. |

### GMM settings

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Covariance type | `covariance_type` | choice |  | choices: full, tied, diag, spherical | Covariance model of the mixture. |
| Random state | `random_state` | int |  | 0 … 1000000 | Seed of the initialisation (fixed for reproducible fits). |
| Max iterations | `max_iter` | int |  | 1 … 100000 | Expectation-maximisation iterations per start. |
| Starts | `n_init` | int |  | 1 … 1000 | Random starts; the best is kept. |
| Tolerance | `tol` | float |  | 1e-12 … 1.0 | Convergence threshold of the log-likelihood gain. |
| Max components | `max_components` | int |  | 1 … 50 | Largest number of components tried by Auto components. |
| Covariance regularisation | `reg_covar` | float |  | 0.0 … 1.0 | Added to the covariance diagonal for stability. |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `burst_selection.jobs.analyze_files` | yes | Run burst selection analysis over TTTR files. |
| `burst_selection.jobs.store_results` | no | Write the bursts of a search that wrote nothing (run ahead of time) into the measurements' containers. |
| `burst_selection.results.inspect_bur` | no | Inspect a saved ChiSurf .bur file. |
| `burst_selection.gmm.fit` | no | Fit a GMM to features extracted from a .bur file. |
| `burst_selection.diagnostics.load` | no | Run photon filtering and burst finding for diagnostic plots. |
| `burst_selection.contract.describe` | no | Return the Burst Selection workflow contract. |

## Source

- Plugin package: `chisurf/plugins/burst/burst_selection/`
- Manifest: {src}`chisurf/plugins/burst/burst_selection/manifest.json`
- UI spec: {src}`chisurf/plugins/burst/burst_selection/gui/native.view.json`
