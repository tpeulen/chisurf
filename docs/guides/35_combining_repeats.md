---
type: Guide
title: Combining measurements / technical repeats
description: Single-molecule datasets are often split across several files — technical repeats of the same sample, a titration series, or long acquisitions saved in chunks.
tags: [guides, combining, repeats]
---

# Combining measurements / technical repeats

**No data at hand?** The FCS curve merger's **Load example** writes four simulated single-diffusion curves into the settings folder (`demos/fcs_merger`) and lists them; the guided tour starts from it. `chisurf.plugins.fcs.fcs_merger.demo.make_demo()` returns the folder.

:::{admonition} Theory
:class: seealso
See {ref}`concept-smfret-bursts` for the per-burst observables being pooled and
why each file must be background-corrected on its own rate first.
:::

## What it does

Single-molecule datasets are often split across several files — technical
repeats of the same sample, a titration series, or long acquisitions saved in
chunks. Pooling their bursts into one dataset improves statistics (more bursts →
tighter histograms and fit parameters) while keeping the per-file provenance for
quality control. Each file should be background-corrected on its **own** rate
(background drifts between acquisitions) before the bursts are combined.

## In ChiSurf

**Burst Selection** (and step 2 of **Burst Analysis**) takes any number of
files: drop a folder on the window or use **Add files** / **Add folder**, and
**▶ Run** searches every file with the same settings. Each file keeps a run of its own
(in the project; from the command line in its `.pto`), and each burst row its `First File`, so
per-file provenance survives pooling. Background is a separate step
([background rates](15_background_rates.md)) and is estimated per file there.

```{figure} figures/35_burst_selection_files.png
:name: fig-35-burst-selection-files
:width: 100%

Burst Selection on ten repeats of a double-labelled DNA measurement
(`m000.spc` … `m009.spc`, BH SPC-130): the file list with the bursts found in
each (71–134 per file, 1130 in total) and the
proximity-ratio histogram of all of them together — 1.79 M photons searched,
the bursts of all ten repeats in one histogram. The **Histogram** tab then fits
them together ([FRET-histogram fitting](29_fret_histogram_fitting.md)).
```

Pooling and per-file quality control from the runs the
[command-line search](13_burst_identification.md#burst-search-command-line) wrote:

```python
from pathlib import Path

import numpy as np

from chisurf.core.datastore import concat_stores, numeric_column
from chisurf.plugins.burst.burst_selection.api.features import proximity_ratio
from chisurf.plugins.core.formats.fluorescence.burst import read_burst_analysis

run = "sliding_window_All 0.1500#60"                         # the name the search gave its run
tables = [read_burst_analysis(pto / run, "PTO")[0] for pto in sorted(Path(".").glob("m*.pto"))]
combined = concat_stores(tables)
files = np.asarray(combined["First File"]).astype(str)
real = numeric_column(combined, "Number of Photons") > 0
pr = proximity_ratio(combined)

per_file = {f: np.nanmedian(pr[real & (files == f)]) for f in np.unique(files[real])}
pooled = pr[real]
```

On the ten repeats the per-file median proximity ratio is 0.34–0.39 for nine
files and 0.23 for `m006.spc` — the file to look at before it goes into the
pool. The facade's `BurstWorkflow.register_all([...])` followed by
`select_bursts(handles, setup=setup)` searches several registered files in one
call and keeps their MMFDB provenance
({src}`chisurf/plugins/burst/burst_analysis/api/workflow.py`).


## Result

A script figure: FRET-efficiency histograms of three simulated technical repeats (outlines) and their
combined histogram (filled) — the repeats agree, and pooling sharpens the two
populations.

```{figure} figures/combining_repeats.png
:name: fig-combining-repeats
:width: 90%

Three simulated technical repeats (outlines) and their pooled histogram (*grey*).
```

## See also

- {src}`chisurf/plugins/burst/burst_analysis/api/workflow.py` (`register_all`, `select_bursts`).
- Tools: **Burst Selection** (`chisurf/plugins/burst/burst_selection/`); for FCS curves of repeats, **FCS-Merger** (`chisurf/plugins/fcs/fcs_merger/`).
