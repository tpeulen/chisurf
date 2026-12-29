---
type: Guide
title: 'FCS toolbox: from photon stream to a curve worth fitting'
description: Correlating TTTR photon streams in the FCS tool (Spectroscopy → Correlation → FCS) — channel definitions, photon filtering, chunked multi-tau correlation, merging repeats with error bars — and converting correlation files between formats.
tags: [guides, fcs, photons, fitting, tttr, correlation, uncertainty, file-formats]
---

# FCS toolbox: from photon stream to a curve worth fitting

A correlation curve is only as good as three choices made before any fit:
which photons are correlated with which, which stretches of the measurement are
kept, and how the error bars were obtained. The **FCS** tool makes those choices
explicit, one step at a time, and ends with a `.cor` file the FCS fit reads.

For what the curve means and how its error bars are estimated, see
{ref}`concept-fcs-correlation` and in particular
{ref}`concept-fcs-error-bars`. Fitting the result is
{doc}`09_diffusion_fcs`.

:::{admonition} At a glance
:class: tip
**Aim.** A correlation curve with error bars from a photon file, saved as a
`.cor` file that the FCS fit reads.

**Data.** One or more photon files and the routing channels of the detectors.
Without a file of your own: **Load example** at the top left of the window adds
a simulated measurement.

**Time.** About 10 minutes.

**Result.** For the example the numbers are given in
[Check your result](#check-your-result).
:::

## Open the tool

**Spectroscopy → Correlation → FCS**. The window is a left rail holding the
five-step workflow this guide walks through:

* **Correlator** —
  *Detector setup → Files & Steps → Photon / Burst Filter → Correlator →
  FCS Merger*. It opens on *Files & Steps*. **Load example** at the top left of the
  window adds a simulated measurement whose curve falls near 0.5 ms. Its photon file and JSON
  parameters live in `demos/fcs_correlator` under the ChiSurf settings folder;
  `make_demo()` from `chisurf.plugins.fcs.fcs_correlator.demo` returns the
  primary SPC path (`overwrite=True` regenerates it). The tour first reveals
  the Files page and waits for your **Load example** click. **Next** runs the open step where
  it has a run (the Correlator correlates) and then moves on, **Back** goes back,
  and **Run remaining** runs the open step and those after it in order (press it
  again, now **Stop**, to stop); the status line then says which steps ran and why one could not. A step
  switched off in *Files & Steps* is grey and skipped. **Help** and **Guide** at
  the top of the rail open a short help (linking back here) and a guided tour.

The other FCS tools are buttons of their own in the same ribbon group, each in its
own dock with its own **Help** and **Guide**: *2D-FLCS* and *FCS Filter
Calculator* ({doc}`17_filtered_fcs`), *Lifetime-FCS Simulator*, *Burst-wise FCS*
({doc}`16_fret_fcs`) and the *Diffusion/Volume Calculator* (the
$\tau_D \leftrightarrow D$, volume and concentration calculator,
{ref}`concept-fcs-correlation`). A ⚠ marks a tool flagged experimental.

The workflow window is the same whether it is opened from the menu or on its own. Closing it
closes its steps.

To open the workflow on its own, from the command line:

```bash
python -m chisurf.emtk --plugin fcs_correlator --size 1200x800
```

The same command accepts `fcs_merger` for the merger alone,
`fcs_filter_calculator`, `flc-2d`, `fcs-lfcs-sim`, `fcs_calculator` and
`burst_fcs_correlator` for the other FCS tools.
The command needs a display. The Python calculations
below run without a window.

## 1. Detector setup

A *detector setup* names groups of routing channels (and micro-time ranges) as
logical detectors, for example `G|G` for green emission after green
excitation and `R|G` for red emission after green excitation. This step pairs
those detectors for correlation.

```{figure} figures/fcs_toolbox_channels.png
:name: fig-fcs-toolbox-channels
:width: 100%

Channel pairs of the setup *MFD green/red*: the two autocorrelations and the
cross-correlation `G|G×R|G`, each with its own multi-tau settings; the
selected pair is edited under the table.
```

* **Detector setup** — the setup to pair. Setups themselves are made in
  **Channel Definition** ({doc}`87_channel_definition`); **Reload** reads them
  again and drops what was not saved.
* **Channel A / Channel B / Name / Add** — pick two logical channels and add the
  pair. Equal channels make an autocorrelation (named `<A>_ACF`), different
  ones a cross-correlation (`<A>×<B>`); the name is optional.
* **Bins**, **Cascades** and **Fine** per pair, under the table **Channel
  pairs** — they start at the values of the Correlator (there: **Bins per
  cascade**, **Cascades**, **Use the micro times**). **Remove this pair** takes
  the selected pair out.
* **Public** — share the setup's pairs with every user of the metadata database;
  only the owner can change it.
* **💾 Save** stores the pairs per setup (in the metadata database, or
  `fcs_channel_setups.json` in the settings folder when none is configured). The
  Burst-wise FCS tool reads the same pairs. **Apply** saves and hands them to
  the Correlator, **Delete preset** removes the pairs and keeps the detector
  setup. **Export JSON** writes all pairs to a file for another computer; there,
  drop that file on the ChiSurf window and pick it under **Import a library**.

In the Correlator the pairs are offered under **FCS Preset:** and the logical
detectors under **Detector A:** and **Detector B:**. Each choice fills
**Channels A**, **Channels B** and the micro-time ranges. Check these fields
before you correlate, especially after a change of the detector or PIE
selection.

## 2. Files & Steps

```{figure} figures/fcs_toolbox_files.png
:name: fig-fcs-toolbox-files
:width: 100%

One photon file in the list (the BH SPC-132 test file); **Photon / Burst
Filter** is off and **FCS Merger** on, as at the start.
```

* **Files to correlate** — the table at the top lists the photon data of the
  **Datasets** workspace. Drop photon files (`.ptu`, `.ht3`, `.spc`, Photon-HDF5,
  `.pto`) on the ChiSurf window or use **File → Add data…**, select their rows
  and press **Use selected**: they appear in the table below it. Untick
  **Use** to leave a file out; **All** and **None** tick or untick every file,
  **Remove** and **Clear** take files out of the list (no file is deleted).
  Several ticked files are joined into one stream before correlating (unless
  **Correlate files separately** is on, below), so they must come from the
  same instrument settings. The file type is recognised per file.
* **Photon / Burst Filter** — switches step 3 on. Off at the start: diffusion
  FCS of a homogeneous solution wants every photon. It cannot be ticked when a
  burst-ID (`.bst`) file is selected, because the bursts are already chosen.
* **FCS Merger** — switches step 5 on. On at the start.
* **Correlate files separately** — with two or more ticked files: each file is
  correlated on its own (**Splits** cut each file), its pieces reach the merger
  as `<file>-00`, `<file>-01`, … and the merged curve averages them, so a file
  that differs (another sample, a drifted focus) shows as its own curve and can
  be unticked. Off (default), the files' photons are stacked into one stream
  that is then split and correlated. The choice is recorded in the settings
  file (`combine`: `per_file` or `stacked`).

A disabled step is greyed out in the rail.

### Time regions

```{figure} figures/fcs_toolbox_regions.png
:name: fig-fcs-toolbox-regions
:width: 100%

The example measurement with two drawn regions: 3.5 s of its 5 s are correlated.
```

Below the step switches is the count-rate trace of one file. Which photons
enter the correlator is drawn on it, per file:

* **The file table** — one row per added file or folder, a folder's files under
  it; **Use** ticks a row in or out, **Regions** counts the time regions drawn
  on each file (a folder: on its files; 0 is the whole file). The selected row
  is the file whose trace is drawn, one file at a time — a folder row shows
  its first file.
* **✏ Draw** — drag across the trace to add a region, drag a region's edge to
  move it, right-click a region to remove it. Off, the trace pans and zooms as
  any plot; drawing keeps the view you left it at.
* **Clear regions** — the file is used whole again. **To all files** gives
  every other file the regions of this one (repeats of one measurement series).

A photon is kept when its macro-time lies inside one of its file's regions
(start inclusive, stop exclusive, seconds from macro-time 0). A file without
regions is used whole, so drawing nothing changes nothing. The regions cut the
stream *before* the photon filter of step 3 and after it alike: neither
**Keep the rejected photons** nor gap filling there reaches outside them. Use them to drop what the
burst filter cannot judge: an aggregate crossing, a bubble, the first seconds
of photobleaching, a stretch where the focus drifted.

## 3. Photon / Burst Filter

Selects which photons reach the correlator. Every change recomputes the
selection and the "*kept / total*" line at once.

```{figure} figures/fcs_native_bh132_filter.png
:name: fig-fcs-toolbox-filter
:width: 100%

The complete measured BH132 stream (183 657 photons) in the filter:
burst mode, minimum ten photons, photon window five, maximum inter-photon time
1.5 ms. The selection keeps 100 163 photons (54.5%). The upper plot shows
selected and removed photon intervals; the lower plot shows the count-rate
traces. No photon-index truncation was used for this render.
```

* **Channels / Micro-time range** — routing channels and micro-time windows to keep
  (`0:2048;3000:4095`; the end of a range is not in it); empty channels means all.
* **Min dMT (ms) / Max dMT (ms)** with **Use min / Use max** — thresholds on the time between
  consecutive photons. *Max dMT* is also the time window of the burst and
  count-rate modes.
* **Mode**
  * *burst* — keep runs of at least **Min photons** whose local rate, over a
    **Photon window** of photons, beats *Max dMT*: FCS inside bursts.
  * *count_rate* — reject windows with more than **Min photons** photons in
    *Max dMT*: removes aggregates and bright spikes, the usual reason to filter a
    solution measurement.
  * *bocpd*, *kalman*, *cusum* — change-point burst detection on a binned trace;
    their parameters appear when selected. CUSUM defaults: background 1000 photons/s
    (Hz, not kHz; set it near the measured background), s/b ratio 0 (estimated
    from the data), alpha = beta = 0.05 (false-alarm and missed-detection
    probabilities). **Fill gaps** bridges short
    rejections.
* **Apply the filter**, when unticked, switches the burst/count-rate part off while keeping the channel,
  micro-time and dMT selections. **Keep the rejected photons** keeps the photons this filter rejects;
  the channel, micro-time and dMT selections still apply.
* **Plot settings** — *Bin of the count-rate trace (ms)*, and the photons the inter-photon-time plot
  shows (*Plot from photon*, *Plot up to photon (0 = all)*, counted from 0). The two numbers limit
  only the plot; the filter always uses every photon.

With the filter on, step 4 correlates only the kept photons of every file.

## 4. Correlator

```{figure} figures/fcs_toolbox_correlator.png
:name: fig-fcs-toolbox-correlator
:width: 100%

The BH SPC-132 test file correlated green × red (**Channels A** `0, 8`, **Channels B** `1, 9`),
4 bins, 26 cascades, 10 splits, Laurence normalization: one curve per chunk.
The lag axis is in ms; these are measured photons, not the **Load example** simulation.
```

* **Channels A / Channels B** — routing channels of the two streams, comma- or
  space-separated. Equal channels give an autocorrelation. Empty fields mean all
  channels.
* **Micro times A / Micro times B** — micro-time windows per stream, `start:end;start:end`, in
  micro-time bins; the end of a range is not in it. This is how PIE/ALEX windows are selected, and how a
  cross-correlation between two halves of one detector's decay is set up.
* **Bins per cascade** — lag channels per cascade; **Cascades** — number of multi-tau
  cascades (each doubles the lag spacing). The longest lag is about
  $\text{Bins per cascade}\times 2^{\text{Cascades}}$ macro-time ticks; set it past the
  slowest process but not past a chunk.
* **Splits** — cut the stream into this many equal-photon chunks and correlate
  each. This is what gives the merger repeats to average and to reject; one split
  means one curve and no error bars.
* **Use the micro times** / **Micro-time binning** — correlate on the micro-time grid for ns-FCS
  (antibunching, rotation; {ref}`concept-fcs-correlation`); **Micro-time binning** coarsens the
  micro-time axis first.
* **Method** — how the pairs of photons are counted and normalized: *Laurence*
  (at the start), *Wahl* or *Felekyan*.
* **Lifetime filters** (the tab beside **Controls**) / **Unload filters** /
  **Filter Calc...** — switch to lifetime-filtered correlation: in the tab, pick
  a Filter Calculator export (`.json`) or a `.npy`/`.npz` matrix
  `(n_species, n_bins)` from the Datasets workspace. **Species A:** and
  **Species B:** then replace the detector choices. Equal species give that
  species' autocorrelation, different ones the species cross-correlation
  ({doc}`17_filtered_fcs`). **Filter Calc...** opens the FCS Filter Calculator
  in its own dock with the ticked files as its mixed decay, on the correlator's
  micro-time binning (a mixed decay loaded there by hand is kept). It is grey
  when no ChiSurf window is open to host it.

Press **Correlate**. The status line beside the button counts the pieces
(*6 chunk(s) correlated.*), and the mean of all pieces is added to **Datasets**
as `FCS · <file>`, ready to fit; the merger of step 5 lets you leave pieces out
first. With the method *Laurence* each chunk is normalized per lag by the count
rates in the overlapping stretches of the two streams rather than by the global
mean {cite}`laurence2006`, which removes the upturn at lags approaching the
chunk length. Lags longer than the chunk's own duration carry no photon pairs worth
the name and are set to $G = 1$, so all chunks keep one lag grid and stay
averageable. The curves plateau at $G = 1$ (the $\langle II\rangle/\langle
I\rangle^2$ convention), lags are in ms.

## 5. FCS Merger

The chunks of step 4 arrive here directly.

```{figure} figures/fcs_native_bh132_merger.png
:name: fig-fcs-toolbox-merger
:width: 100%

Six repeats produced from the measured file `BH_SPC132.spc`, with the third excluded;
the merger averages the remaining five. The lag time is in ms.
```

* The table lists each curve with the count rate of both streams and its
  duration. **Use** includes or excludes it; selecting a row highlights its
  curve. A chunk whose count rate stands out is where an aggregate or a
  focus jump went through — untick it.
* The merged curve is the point-by-point **mean** of the ticked curves, with the
  standard error of the mean as its uncertainty; acquisition times add and the
  count rate is duration-weighted (see {ref}`concept-fcs-error-bars`). The first
  lag point is dropped. With a single curve there is no spread and no
  uncertainty column is written; the fit then falls back to the photon-noise
  model. A fit of a curve merged from at least five pieces takes the errors of
  its parameters from the scatter of the pieces
  ({ref}`concept-fcs-parameter-errors`); merge five or more.
* **💾 Save** writes the file named in **Target** (**Save as…** elsewhere) — for a
  correlated stream, `cr5.cor` beside the data file.
* **🚀 Add to ChiSurf** saves and loads that file as an FCS dataset,
  ready for {doc}`09_diffusion_fcs`.

### The settings file beside every `.cor`

Every saved `.cor` gets `<name>.cor.json` beside it: what computes the same
curve again from the raw photon streams.

| Key | What it holds |
|---|---|
| `inputs` | each raw file: path, size, SHA-256 and its time regions |
| `reading` | container type, detector setup and channel definitions |
| `photon_filter` | the step-3 settings, `null` when the raw photons were correlated |
| `correlator` | bins, cascades, splits, method, channels, micro-time ranges, lifetime filters (path and checksum) |
| `combine` | `stacked` (one stream) or `per_file` (each file correlated on its own) |
| `merge` | which correlated pieces (`chunks`) the mean averaged |
| `repeats` | the averaged curves themselves, one row each; a fit takes the errors of its parameters from their scatter |
| `output` | the `.cor` file name and its SHA-256 |

The settings are those at **Correlate**: changing a field afterwards does not
change what the record says was used. A `.cor` merged from a folder of
correlation files names those files instead (`"source": "correlations"`); it can
be re-merged, not re-correlated.

Reproduce a curve from the command line:

```bash
python -m chisurf.plugins.fcs.fcs_correlator.provenance merged.cor.json -o again.cor
```

It refuses a raw file whose checksum differs from the record's, prints the
largest difference to the recorded `.cor` (`max |ΔG|`, 0 when nothing changed)
and writes `again.cor` with its own settings file. From Python:

```python
from chisurf.plugins.fcs.fcs_correlator.provenance import reproduce

merged, pieces = reproduce("merged.cor.json")  # merged["x"] in ms, merged["y"] = G
```

The Kristine `.cor` writer, reader and FCS fit all use lag time in
milliseconds; the correlator converts its axis (macro-time ticks, 13.5 ns for
this file) to ms before writing.

The **FCS-Merger** also works alone, on correlation curves you already have
(`.cor` files, one per repeat). Drop the files on the ChiSurf window, select
them in **Datasets**, right-click and choose **Open in… → FCS-Merger**; or, in
the open merger, select their rows in the table at the top and press **Use
selected**. A click on **Use** or a double click on a row includes or excludes
a curve, and the Delete key removes the selected row from the list (not from
disk). **Target** is the file **💾 Save** writes, `<folder>.cor` beside the
folder of the curves at the start; **Save as…** writes elsewhere. **🧹 Clear**
empties the list. Check the **Use** ticks before you save a merge.

```{figure} figures/fcs_merger_primary_window.png
:name: fig-fcs-merger-primary-window
:width: 100%

The merger alone: six measured BH132 repeats, the third excluded (its curve is
the dashed one), the remaining five averaged.
```

Averaging assumes every ticked curve measures the same thing: the same
concentration (the mean of $1/N$ is not $1/\bar N$), the same focus (a drifting
$\tau_D$ broadens the mean) and no bleaching trend (a slow component every chunk
shares survives the average).

## The `.cor` file

The merger writes the Kristine layout, one row per lag, tab-separated:

| Column | Content |
|---|---|
| 1 | lag time $\tau$ in ms |
| 2 | $G(\tau)$ |
| 3 | row 1: acquisition time in s; row 2: mean count rate per stream in kHz; zeros below |
| 4 | uncertainty $\sigma(\tau)$ (optional) |
| 5 | mask (optional; needs column 4) |

On reading, rows with $\tau \le 0$ are skipped, and a missing column 4 — or a
zero, negative or non-finite entry in it — is replaced by the Koppel
photon-noise estimate computed from columns 1–3 {cite}`koppel1974`. That is why
the acquisition time and count rate travel in the file.

## Converting correlation files

Curves from other correlators and fitting programs are converted with
`fcs-convert` (a `csc` subcommand; there is no window for it):

```bash
csc fcs-convert -i ALV-7004USB_ac01_cc01_10.ASC -it alv -o alv.cor -ot kristine
csc fcs-convert -i PyCorrFit_CC_A488.csv -it pycorrfit -o a488.yaml -ot yaml
```

| Readers (`-it`) | Writers (`-ot`) |
|---|---|
| `alv` (ALV `.ASC`), `confocor3` (Zeiss `.fcs`), `pqres` (SymPhoTime), `pq.dat` (PicoQuant `.dat`), `pycorrfit` (`.csv`), `china-mat` and `ries-mat` (MATLAB `.mat`; the latter from Ries' scanning-FCS tools), `sin` (correlator.com), `kristine` (`.cor`), `csv`, `yaml` | `kristine`, `yaml` |

What survives:

* **Lag, $G$, uncertainty, mask** — exactly, in both writers (checked by
  round-tripping the test files through `kristine`).
* **Several curves per file** (ALV auto + cross, SymPhoTime groups) —
  `kristine` holds one curve per file and writes `<name>_00.cor`, `_01`, …;
  `yaml` keeps them together.
* **Acquisition time and count rate** — kept if the source has them. If not
  (`.pqres` lacks the count rate, `pq.dat` both), `kristine` writes $1$ in their
  place with a warning, and any later fallback noise estimate is then wrong.
* **Intensity traces, headers, measurement names** — dropped by `kristine`
  (the file name becomes the curve name); `yaml` keeps the metadata.
* **The offset convention is not harmonized.** The ALV reader adds 1, so ALV
  curves plateau at 1 like ChiSurf's own; PyCorrFit, SymPhoTime and PicoQuant
  `.dat` curves plateau at 0 and stay that way. Fit the offset (`b`) or know
  which convention you compare.
* **Uncertainties** — taken from the file where it has them; otherwise the
  photon-noise model fills them in on reading, and that model then travels into
  the written file as if measured.

## From a script

The workflow in Python: correlate ten chunks of a stream, merge them and write the
`.cor` file of the merger. The settings are those of the Correlator figure above
(ten chunks, four bins, twenty-six cascades).

```python
import numpy as np
import tttrlib
from chisurf.core.fluorescence.fcs.merge import (
    compute_average_correlations, save_mean_correlation)

tttr = tttrlib.TTTR("test/data/tttr/BH/132/BH_SPC132.spc")
green, red, n_chunks = [0, 8], [1, 9], 10
size = len(tttr) // n_chunks
curves = []
for k in range(n_chunks):
    t = tttr[k * size:(k + 1) * size]
    w_a = np.isin(t.routing_channels, green).astype(float)
    w_b = np.isin(t.routing_channels, red).astype(float)
    corr = tttrlib.Correlator(n_bins=4, n_casc=26, make_fine=False)
    corr.method = "laurence"                 # per-lag normalization
    corr.set_macrotimes(t.macro_times, t.macro_times)
    corr.set_weights(w_a, w_b)
    dt_ms = t.header.macro_time_resolution * 1e3
    x = corr.x_axis * dt_ms
    y = np.asarray(corr.correlation, dtype=float)
    mt = t.macro_times
    duration_ms = (np.percentile(mt, 99.9) - np.percentile(mt, 0.1)) * dt_ms
    y[x > duration_ms] = 1.0                 # lags longer than the chunk
    curves.append({"x": x, "y": y, "duration": duration_ms / 1e3,
                   "channel_a": {"counts": w_a.sum()},
                   "channel_b": {"counts": w_b.sum()}})

merged = compute_average_correlations(curves)   # mean, SEM, summed duration
save_mean_correlation(merged, "cr5.cor")
```

Merging a folder of chunk files, and converting, are one call each:

```python
from chisurf.core.fluorescence.fcs.merge import merge_folder
from chisurf.plugins.fcs.fcs_convert.cli import convert_fcs

merge_folder("path/to/cr5", output="path/to/cr5.cor")
convert_fcs(input_filename="scan.ASC", input_type="alv",
            output_filename="scan.cor", output_type="kristine")
```

Reading any supported file, with a chosen noise model for curves that carry no
uncertainty (`"file"` keeps what the file has; `"suren"` is the Koppel-type
photon-noise model, `"starchev"` the empirical one {cite}`starchev2001`,
`"spline5"` a spline-residual estimate {cite}`mueller2014`, `"uniform"` unit
weights):

```python
from chisurf.plugins.core.formats.fluorescence.fcs import read_fcs

curves = read_fcs("scan.cor", reader_name="kristine", weight_mode="file")
```

:::{admonition} Known deviation
:class: warning
The `suren` model is Koppel's formula ({ref}`concept-fcs-error-bars`) up to
`time_upper` (10 ms); above it the variance is additionally scaled by
$10\,\text{ms}/\tau$, so long lags count more than photon statistics allow.
Error bars from repeats (the merger's column 4) are unaffected.
:::

## Using it well

**Split, then look.** Ten chunks cost nothing and turn one curve into a mean
with an honest error bar and a list of repeats to inspect. Keep each chunk long
compared with the slowest correlation time you want to fit.

**Filter for aggregates, not for signal.** A count-rate filter that removes rare
bright spikes rescues a solution measurement; a burst filter changes what is
measured (only molecules bright enough to make a burst) and belongs to
burst-wise FCS.

**Carry the metadata.** A curve without acquisition time and count rate cannot
get model error bars later. Prefer the merger's `.cor` or `yaml` to exports that
strip them.

**Check the convention before comparing amplitudes.** $G(0)-1$ and $G(0)$
differ by one; $N = 1/(G(0)-1)$ on one and $N = 1/G(0)$ on the other.

## Check your result

**Load example** adds a simulated measurement of 5 s. Molecules cross the focus
at random, 1000 per second. Each crossing gives 30 photons on average, spread in
time as a Gaussian with a standard deviation $\sigma$ = 0.25 ms. The background
is 1000 counts per second. For this stream the correlation is known:

$$
G(\tau) = 1 + 1.057\,\exp\!\left(-\frac{\tau^2}{4\sigma^2}\right) .
$$

Press **Run remaining** with the settings as they come (**Channels A** and
**Channels B** empty, **Bins per cascade** 9, **Cascades** 20, **Splits** 6).
The status line reads *6 chunk(s) correlated.*, and the FCS Merger lists six
curves. Their mean, with the standard error of the six:

| Lag (ms) | $G$ of the merged curve | Expected |
|---|---|---|
| 0.01 | 2.08 ± 0.05 | 2.06 |
| 0.1 | 2.00 ± 0.02 | 2.02 |
| 0.42 | 1.50 ± 0.02 | 1.52 |
| 1 | 1.01 ± 0.01 | 1.02 |
| 10 | 1.00 ± 0.01 | 1.00 |

The curve falls to half of its amplitude at 0.43 ms (expected
$2\sigma\sqrt{\ln 2}$ = 0.42 ms). The amplitude 1.057 is
$\nu n^2 / \bigl(2\sigma\sqrt{\pi}\,(\nu n + b)^2\bigr)$ with the rate of crossings
$\nu$ = 1000 s⁻¹, $n$ = 30 photons per crossing and the background $b$ = 1000 s⁻¹.

## See also

- Concept: {ref}`concept-fcs-correlation` · error bars:
  {ref}`concept-fcs-error-bars` · filtered FCS: {ref}`concept-filtered-fcs`.
- Guides: {doc}`09_diffusion_fcs` (fitting the curve) ·
  {doc}`73_tttr_decay_and_correlation` (quick one-file correlation) · {doc}`17_filtered_fcs`
  · {doc}`06_nsfcs_second_order` · {doc}`12_handling_tttr_files` ·
  {doc}`35_combining_repeats`.
- Tools: **FCS** (`chisurf/plugins/fcs/fcs_correlator/`); channel pairs
  (`chisurf/plugins/fcs/fcs_channel_preset/`); converter
  (`chisurf/plugins/fcs/fcs_convert/`).
