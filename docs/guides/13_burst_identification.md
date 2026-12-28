---
type: Guide
title: Photon burst identification and the burst list
description: In a confocal single-molecule experiment the focus is mostly empty; a molecule crossing it produces a short, intense burst of photons above the diffuse background.
tags: [guides, bursts, photons, corrections]
---

# Photon burst identification and the burst list

:::{admonition} Theory
:class: seealso
See {ref}`concept-smfret-bursts` for burst search and the per-burst observables.
:::

## What it does

In a confocal single-molecule experiment the focus is mostly empty; a molecule
crossing it produces a short, intense **burst** of photons above the diffuse
background. Identifying those bursts — and building the **burst list** (the
photon-index ranges of each burst) — is the first step of every burst analysis
([2CDE](01_fret_2cde.md), [BVA](08_burst_variance_analysis.md),
[PDA](11_pda2c.md), MLE lifetimes, HMM).

A **sliding-window** search flags photons whose local count rate (photons per
short window, or the inverse inter-photon time) exceeds a threshold; contiguous
flagged photons that also satisfy a minimum-photon count form a burst. The
other searches — CUSUM/SPRT, a Kalman rate-change detector, Bayesian
change-point detection (BOCPD), coincidence across detectors, a threshold-free
max-tree and Bayesian Blocks — trade sensitivity against false positives.

:::{admonition} At a glance
:class: tip
**Aim.** Find the bursts of single molecules in a photon file and write the
burst list that every later burst analysis reads.

**Data.** One photon file of a single-molecule measurement. A buffer, an IRF
and a reference dye calibrate the detectors, but they are not needed. Without
data of your own: **Load example** in the Burst Analysis window loads a
simulated session of four files.

**Time.** About five minutes. The example takes a few seconds.

**Result.** The burst list of every measurement, the calibration of the
detectors and one lifetime per burst; the numbers of the example are in
[Check your result](#check-your-result).
:::

## In ChiSurf

### What the workflow works on (1. Data Selection)

A session has more files than the sample: the **buffer**, an **IRF** (water, scatter) and a
**reference dye** per colour (Rh110, Alexa 647). *1. Data Selection* lists the Datasets
workspace on top and, under it, the table **Files of this workflow** with one row per role, made from
the detector setup of step 0:
**Measurement** and **Buffer**, then an **IRF** and a **Reference dye** row for every emission
colour (a two-colour PIE setup: green, red). Drag a workspace row — a group of files dropped
together is one row — onto the role it is; the role row under the pointer lights up. Drag an
entry to another row, or right-click it → *Move to*, to change it; right-click a workspace row →
*Add to* does the same without dragging. A file dropped on the window lands on the row under the
pointer; *Use selected* and other hand-overs guess from the name (`buffer`, `H2O`/`irf`,
`Rh110`/`A647`, …) and otherwise take Measurement.

A measurement brings its session with it. Files in its folder (or, if that folder has none, in
the folder above) that are named like a buffer, a scatter measurement or a reference dye are put
into their rows; their **Status** is *found*. Move such a file to another row or delete it; a
deleted file is not proposed again.

Only the Measurement row goes to Burst Selection. The others calibrate, in the background:

- **Buffer**: the background rate of every detector, `Bg_<detector>` in kHz.
- **IRF**: Burst MLE's measured IRF of that colour's detectors (corrected with the buffer).
- **Reference dye**: the G-factor of the colour's detectors (tail ratio VV/VH), written into the
  setup as it is computed (a value you then edit by hand is kept), and the confocal volume from
  the dye's correlation and its diffusion coefficient. The **Dye** cell picks the dye from the
  dye database — found in the file's header or name, else the colour's usual dye; the Calibration
  window (Advanced) takes the temperature D is corrected to, or your own D.

Each role row shows its key numbers, in Simple and Advanced alike, so the setup's quality reads
at a glance: G, V_eff, τ_D, w0, z0/w0 and the brightness per molecule of each reference dye, the
background of the buffer, the IRF's width; the column headers' tooltips say what a good value is.
In Advanced the table shares the window with **Details**, **Summary** and **Calibration**; the
columns that do not fit are left out then, and the tooltip of the row gives their numbers. The full
record (files and hashes, fit parameters with uncertainties, D and its source) is the
calibration report, written into each measurement's container with the bursts.

```{figure} figures/13_data_selection_roles.png
:name: fig-data-selection-roles
:width: 100%

Advanced mode, two-colour PIE setup: a workspace group of three dsDNA measurements, the buffer,
a water IRF for green and Rh110 / Alexa 647 for green and red (simulated, `burst_analysis/sample_session.py`).
The group came from the workspace; the buffer, the IRF and the two dyes were found beside it
(*found*). At this width the table shows G, V_eff and the background; the Calibration window
shows the dye's temperature, its D (the source in the tooltip) and the fitted correlation.
```

```{figure} figures/13_data_selection_roles_simple.png
:name: fig-data-selection-roles-simple
:width: 100%

The same in Simple mode: the roles, the dye of each reference row and all columns of numbers
(G, V_eff, τ_D, w0, z0/w0, brightness, background, IRF width).
```

No row but Measurement is needed. Without a buffer the background is estimated from the photons
outside the bursts, without an IRF from the non-burst photons, without a reference dye G is the
setup's — the step says so in one warning line and the workflow records what was estimated.
Theory: {ref}`concept-reference-dye-calibration`.

### Choosing and checking a burst search

In **2. Burst Selection**, check the detectors whose photons should drive the search. A detector
uses the routing channels and excitation gate recorded in the setup; **All** searches the full
stream. For a two-colour burst search, select **Coincident (multi-detector)** and at least two
detectors: the resulting bursts require overlapping detections in those streams. The selected
burst intervals retain the other channels for subsequent analysis.

The search finds candidate intervals; the **Filter → Min photons** setting then limits which
bursts are kept. The default is 60 photons. The search's own minimum and threshold control its
sensitivity and are separate from that final size filter. CUSUM/SPRT compares an estimated
background rate with a higher signal rate; increasing its signal/background ratio makes the
search more selective. The proper settings depend on the sample and detector background.

The search can run ahead while you adjust the workflow. Move **Start** or the time slider to
inspect another part of the measurement. **Count rate**, **Inter-photon time**, and **Micro-time
decay** use that visible time window; the orange trace shows photons in the selected bursts.
Compare them with the blue trace before continuing. **Next** stores the accepted burst run in
the measurement's `.pto`, together with its search settings and setup provenance.

From a script:

```python
from chisurf.plugins.burst.burst_analysis import samples
rows = {"buffer.ptu": "buffer", "Rh110_ref.ptu": "reference:G"}
result = samples.calibrate(rows, setup)          # setup: the step-0 definition
result["buffer"]["rates"]["G|G"]["B_kHz"]
result["colours"]["G"]["g_factor"]["G|G"]["g"], result["colours"]["G"]["volume"]["veff_fl"]
```

### Open the tool

The Burst Selection panel is step 2 of the Burst Analysis workflow and also opens
as a window of its own.

```{figure} figures/burst_native_selection_verified.png
:name: fig-burst-native-selection-verified
:width: 100%

The **Burst Selection** tab after **Run** on copies of `m000.spc` and `m001.spc`:
198 bursts (71 and 127), 45 868 of 353 909 photons selected. Right: the count rate of the first 10 s of
`m000.spc` and the proximity-ratio histogram of its 71 bursts.
```

**Spectroscopy → Single-Molecule → Burst Analysis → 2. Burst Selection**. The panel has no
menu entry of its own (`python -m chisurf.emtk --plugin burst_selection` opens it
alone); in the workflow the files of step 1 carry over. In step 1 drop the photon files on the
file list (they enter the Datasets workspace and the list at once) or pick them in its **Input**
table, pick the detectors on the **Detector setup** tab,
then **Run**. **Restart** searches again even when nothing changed.

```{figure} figures/13_burst_selection_filter.png
:name: fig-burst-selection-filter
:width: 100%

Burst Selection with the ten bundled SPC-132 dsDNA measurements
(`chisurf/plugins/burst/burst_selection/tests/data/bh_spc132_sm_dna/`) and a
two-detector setup (green 0/8, red 1/9). Left: the **Filter settings** tab;
top right: the inter-photon time dT against photon index for the first 10 s of
`m000.spc`, all photons (blue) and the selected, burst photons (orange); the
white line is the accepted maximum dT of the **Macro time interval**. Bottom
right: the proximity-ratio histogram of that window's eight preview bursts.
```

The **Filter settings** tab holds:

| Control | Default | Meaning |
|---|---|---|
| **Search** | Sliding window | The search: Sliding window, Cumulative (CUSUM / SPRT), Kalman (rate change), Bayesian changepoint (BOCPD), Coincident (multi-detector), Max-tree (threshold-free), Bayesian Blocks (optimal segmentation). Its parameters appear below the choice. |
| **Sliding window** → **Min photons (L)**, **Photons per window**, **Window duration (T)** | 20, 10, 0.0005 s | A burst is where `m` consecutive photons fall inside `T`, at least `L` photons long. |
| **Cumulative (CUSUM / SPRT)** → **Min photons (L)**, **Signal/background ratio**; Advanced: **Background rate** | 20, 4; the Background tool's estimate | A sequential likelihood-ratio test between the background rate and a rate that many times higher. It reads the photons of the **detectors the bursts are selected on**: the detector picked in Channel selection, else all of the setup's, inside their micro-time gates. The Background rate is prefilled with those detectors' background as the Background tool estimates it: each of their routing channels gets an exponential fit to the tail of its interphoton times, in one shared fit window, and the channels are summed. On a measured FRET sample (channels 0:3) that is 1.230 + 0.499 + 0.392 + 1.196 = 3.317 kcps, the Background tool's numbers, however the setup groups the channels into detectors. The field follows the active file and the detectors until you type your own rate. Advanced mode shows the field and the per-detector values; Simple mode shows only Min photons and the ratio. |
| **Save as setup default** | — | Stores the burst parameters as the selected detector setup's defaults. |
| **Channel selection** → **Detector**, **Micro-time window** | All | Detector and PIE-window gate applied before the search. |
| **Macro time interval** | upper bound 0.15 ms, merge gap 3 | Accepted inter-photon times dT (**Use min dT** / **Use max dT**); gaps of up to **Merge gap** photons are bridged (**Fill gaps**). |
| **Filter** → **Filter on** / **Invert**, **Min photons**, **Count-rate photons** | on / off, 60, 5 | Apply the search; **Invert** keeps the photons it rejects. |

The visible window is not a filter setting: **Start**, **Length** and the count-rate **Bin**
(with the **All photons** / **Selected photons** layers) sit above the plots of the
**Count rate**, **Inter-photon time** and **Micro-time decay** tabs, in Simple mode too
(default: a 10 s window, 1 ms bins). The count-rate trace is in kHz. The **histogram** shows
the bursts of the visible window (its title gives their number); burst duration is one of its
features, so there is no separate duration tab. A range set for another feature resets to the
data. The decay is binned as the setup reads the micro-times (its micro-time binning); the
histogram's **Bins** sit in the **Histogram** panel.

The **Burst Selection** tab lists the inputs and says where results go. The window stores the
burst runs in the project, beside the photons of each measurement; they are saved with it. From
the command line, `csc burst-selection analyze *.spc` writes them into `m000.pto` beside
`m000.spc`. The old `bi4_bur/` folder is written only when you ask for it
([Exporting burst data](34_exporting_burst_data.md)).
The ten files above gave 1130 bursts from 1 791 775 photons (264 806
selected) in `sliding_window_All 0.1500#60/`; `m000.spc` alone gives 71 bursts
(mean 4.28 ms, 211 photons). **Summary** shows the figures of the run; on the right, **Bursts** is the
per-burst table, **Histogram** a feature histogram with an optional GMM,
**Scatter** two features against each other, and **Count rate**,
**Inter-photon time** and **Micro-time decay** are the
diagnostics.

```{figure} figures/13_burst_selection_mcs.png
:name: fig-burst-selection-mcs
:width: 100%

The **Count rate** tab: count rate in 0.25 ms bins over the same 10 s window, all
photons (blue) and burst photons (orange).
```

### From a script

```python
import tttrlib

d = tttrlib.TTTR("m000.spc", "SPC-130")
# sliding-window search: L min photons, m photons per window, T window time (s)
bursts = d.burst_search(L=20, m=10, T=0.5e-3).reshape(-1, 2)   # (first, last) photon rows
```

`burst_search` returns the start and stop photon indices as one flat array;
reshape it to rows. On `m000.spc` it finds 223 bursts, directly on all
channels and without the dT pre-filter of the panel.

(burst-search-command-line)=

The `burst-selection` command (`analyze`, `inspect`, `fit-gmm`) searches files without
the window, with the panel's search and settings by default. Name the detectors in a small
file:

```bash
echo '{"green": {"chs": [0, 8], "micro_time_ranges": [[0, 4096]]}, "red": {"chs": [1, 9], "micro_time_ranges": [[0, 4096]]}}' > detectors.json
csc burst-selection analyze --detectors-json detectors.json *.spc
```

Each `m000.spc` gets a container `m000.pto` with the run `sliding_window_All 0.1500#60`;
the printed `output_folder` gives the name. The ten files give 1130 bursts, as in the window.
`--search` picks another search by its registry name (`maxtree`, `cusum_sprt`, …),
`count_rate` or `lee`; `--photon-window`, `--time-window` and `--min-photons` set the window
and the size limit. All other settings go into a JSON file given with `--settings-file`; an
option on the command line wins over the file.

With `BurstWorkflow`, bursts are selected on registered
datasets:

```python
from chisurf.plugins.burst.burst_analysis.api.workflow import BurstWorkflow

wf = BurstWorkflow.demo()                                  # private local MMFDB
handles = wf.register_all(["m000.spc", "m001.spc", "m002.spc"])
bursts = wf.select_bursts(handles, method="burst", min_photons=20)
bursts.table                                               # one row per burst
```

### Speed on large batches

A batch of large files is searched in parallel: one worker process per file, as
many as there are cores (at most 8). The results are merged in file order, so
they match a sequential run exactly. Files averaging under 32 MB are searched
one after the other, because starting a worker (about 1 s) would cost more
than the search. So is a batch writing the legacy burstwise folder.
`CHISURF_BURST_WORKERS=1` turns the parallel search off; any other number caps
the workers.

The photon file is read only once for the whole pipeline. BVA, 2CDE, H2MM and
Burst MLE take the reading the search made, even though each of them writes
its results into the analysis container. A new container is created while the
search runs (linking the photon file means hashing it), not after it.

On a 12 M-photon, 311 MB PTU file one search takes 2.1 s. Four such files take
5.7 s in parallel and 7.4 s one after the other.

The standard pipeline (Simple mode: files in, **Run remaining**) goes from files to
fitted burst lifetimes in about 6 s on that file, and no single frame of the
window takes longer than about 0.25 s. Four things make that possible:

- Each step's work starts ahead of time:
  - the burst search itself: as soon as the step knows the files, the setup and
    the settings, Burst Selection searches in the background and writes nothing.
    The bursts it finds are on show at once (table, histogram, summary), before
    anything is stored; CUSUM's background rate is estimated for it from the
    file, without waiting for the settings to be drawn.
    A changed setting searches again once the settings have been still for
    0.8 s (the search of the old settings is dropped). **Next** with the same
    settings only writes the bursts found (a few seconds on the 311 MB file
    instead of a search plus the write); pressed while the search still runs, it waits for that
    search instead of starting another. No blur covers the window meanwhile: a
    line with a bar above the search settings (and in Summary) says what is
    running, and the settings stay editable;
  - the burst lifetimes: as soon as the bursts found ahead are on show, Burst MLE
    prepares them in the background -- the IRF from the reference dye, the strict
    background, the time-shift calibration and the reference fits -- and then fits
    every burst on half the fit's threads. A changed search setting drops that and
    starts on the new bursts. **Next** stores the bursts and hands the prepared
    state to the run it wrote: Burst MLE opens fitted and its lifetimes are written
    into the run then (never before the run exists). See
    [Lifetimes from bursts](21_lifetime_from_bursts.md);
  - the photon file is read in the background as soon as Data Selection has it;
  - the modules the steps need are loaded in the background when the window
    opens;
  - Burst MLE takes the new bursts in its background job, with its setup and
    its IRF and background prepared in the same job.
- The burst fit splits each measurement's bursts into chunks and spreads them
  over every core. Its worker processes stay alive between fits and are
  started while MLE prepares.
- **Run remaining** runs Burst MLE's fit as well: once the preparation is done, the
  fit starts.
- The project's analysis container is created while the file sits in Data
  Selection. Linking the photons hashes the whole file (1.5 s for 300 MB), and
  the first search used to wait for that.
- In Simple mode, BVA and 2CDE start as soon as the bursts are there, each in
  a worker process of its own, so they compute while you set up Burst MLE. They
  write into the container exactly what the step computes itself, and the step
  then shows the result.
- The photon file is read once for the whole pipeline (see above).

## Result

A simulated photon stream (diffuse background with occasional bright transits)
and its count rate in 0.5 ms windows; the windows above the threshold (red) are
the detected bursts.

```{figure} figures/burst_search.png
:name: fig-burst-search
:width: 90%

Burst identification.
```

### The runs in the Datasets workspace

Each search is a **run** in the photon dataset's analysis container, and the
Datasets workspace shows it as a child of its photons. Everything computed from
a run hangs under it: BVA, 2CDE, burst-wise lifetimes, H2MM (one 🧮 row per
analysis), and a fusion of its bursts (a run of its own). Anything computed
from one of those hangs under that one in turn. The tree follows the parents
each table records in the container, so it is the dependency graph of the
analysis. A row unfolds when a new result of it arrives.

Deleting a row (the **Delete** key, or **Remove** in the context menu) removes
that analysis from the container, together with everything computed from it,
directly or through another analysis. Before anything is removed, a warning
names those analyses, and **Cancel** keeps everything. Deleting a 2CDE row
leaves its run; deleting a run takes its companions and fusions with it. The
photons are never removed.

## Reading the diagnostic plots

The plots draw a **window of the active file**, not all of it. Ten seconds by
default: a long measurement is millions of photons, and drawn whole it is an
envelope with no individual burst visible in it.

**Length** (above the plots) sets the length and **Start** walks it through the
file; a length of 0 draws the whole file. Select another
file in the file list to look at that one. The bursts of the window are previewed
before any search has run; **Run** searches every photon of every file.

The burst table, the histogram, the scatter plot and the summary always show the
bursts of every searched file together: the files are one measurement, and that
is what fitting its proximity-ratio histogram needs
([FRET-histogram fitting](29_fret_histogram_fitting.md)). The diagnostic plots
stay on the active file.

The count-rate trace is a **count rate**, in kHz, not counts per bin — so changing the
bin width sharpens or smooths the trace without moving it up and down, and a burst can
be compared against the background rate (the **Background** step of Burst Analysis)
directly. With 0.25 ms bins one photon is 4 kHz, which is why the background in
{numref}`fig-burst-selection-mcs` sits in 4 kHz steps.

The trace is drawn as stairs, one step per bin, and the bursts of the table are shaded
behind it; "burst photons" are the photons of those bursts (gap fill and the photon
minimum applied), not every fragment the search proposed. Zooming in redraws the bins
of the range on screen, so at a few seconds you see each bin rather than the minimum
and maximum of a block: two shaded spans are two bursts,
and one shaded span with a ragged top is one burst whose bins fluctuate.

## Check your result

**Load example** in the Burst Analysis window loads four simulated files: the
sample `sample_dsDNA.ptu`, `buffer.ptu`, `water_irf.ptu` and the reference dye
`Rh110_ref.ptu`. **Run remaining** runs the steps with their settings as they
are. The table **Files of this workflow** of step 1 then shows the calibration:

| Row | Column | Shown | Simulated |
| --- | --- | --- | --- |
| Buffer | **Bg total (kHz)** | 1.39 | 0.8 + 0.6 = 1.4 |
| IRF · green | **IRF width (ps)** | 194 | 188 |
| Reference · green | **G** | 1.143 | 1.15 |
| Reference · green | **w0 (µm)** | 0.52 | 0.50 |
| Reference · green | **z0/w0** | 2.9 | 3.0 |
| Reference · green | **V_eff (fL)** | 2.26 | 2.09 |
| Reference · green | **τ_D (µs)** | 154 | 145 |

The focus comes from one correlation curve of 13 s. Simulated again with twenty
other sets of random numbers, the diffusion time scatters by 5 µs, z0/w0 by 0.7
and the volume by 0.4 fL: more than the errors that the fit states (3 µs, 0.2
and 0.2 fL). So 154 µs agrees with the simulated 145 µs, and 2.26 fL with
2.09 fL. w0 is on average 1 % too large, because the window calculates it with
the literature value of the dye's diffusion coefficient (440 µm²/s at 22.5 °C)
and the simulation uses 430 µm²/s.

*2. Burst Selection* reports on its **Summary** tab *607 bursts in 1 file(s);
100891 of 436182 photons selected.* *3. Burst MLE* reports *Fitted 607
bursts.* With **Advanced** on, the line reads *Fitted 607 bursts (1 lifetime
series). Written into 1 container(s).* The lifetimes of step 3, beside the
values the sample was simulated with:

| Result of *3. Burst MLE* | Value | Simulated |
|---|---|---|
| Lifetime, decay of all bursts together (ns): row **tau**, column **Result** | 3.00 | 3.0 |
| $\chi^2_r$ of that fit, above the residuals | 0.94 | |
| Rotational correlation time, decay of all bursts together (ns): row **rho** | 1.56 | 1.5 |
| Lifetime of the single bursts, median (ns): **Lifetime table** | 2.99 | 3.0 |
| Lifetime of the single bursts, mean (ns): **Lifetime table** | 3.02 | 3.0 |
| Lifetime of the single bursts, standard deviation (ns) | 0.36 | |
| Photons of a burst in the fit window, median | 110 | |

The **Lifetime table** is shown with **Advanced** on. The window writes the
lifetime of the first row with four significant digits, as 3. The standard
deviation and the number of photons are not shown in the window; they are
calculated from the columns `Tau (G|G)` and `Number of Photons (fit window)
(G|G)` that the step writes for every burst.

Numbers that differ from these by more than the last digit point to changed
settings of the search (**Min photons (L)** 20, **Photons per window** 10,
**Window duration (T)** 0.500 ms, **Min photons per burst** 60) or to another
detector setup.

## See also

- `chisurf/plugins/burst/burst_selection/`; `chisurf/core/fluorescence/burst/`.
