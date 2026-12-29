---
type: Guide
title: PDA histograms from Burst IDs and photon streams
description: Turn a gated burst population (Burst IDs exported from ndX) or whole photon streams into S1S2 histograms of the PDA experiment with the PDA histograms tool — detector rows, segmentation, photon-number window, time windows — and fit them in Analysis.
tags: [guides, pda, bursts, photons, fitting]
---

# PDA histograms from Burst IDs and photon streams

:::{admonition} Theory
:class: seealso
What an S1S2 histogram is, why it is shot-noise broadened and how a PDA model predicts it:
{ref}`concept-pda2c`. Fitting the histograms: {doc}`11_pda2c`.
:::

**Spectroscopy → Single-Molecule → PDA histograms** (`chisurf/plugins/burst/pda_histogram/`)
builds the data two-colour PDA fits. It also opens from the **Datasets** dock: right-click a photon
stream, a burst run or a Burst IDs row, then *Open in… → PDA histograms*. For
every observation — a burst, or a burst cut into windows of fixed length — it counts the green
and red photons; the 2-D histogram of those counts (S1S2) is one dataset of the **PDA**
experiment. You choose every setting before anything is computed; the fit happens afterwards in
*Analysis*, with any PDA model.

The tool has one input: the photons already in the Datasets workspace. Their bursts come with
them; you never enter Burst IDs by hand. A `.pto` measurement keeps its processing beside its
photons. Each burst search is a burst run whose table is derived from the stream, and each ndX
export is a Burst IDs object derived from that table. The **Bursts** chooser lists the Burst IDs
and burst runs of the photons' container, newest first, and takes the newest Burst IDs, else the
newest burst run. It reads the whole stream only when nothing was processed. An entry's tooltip
shows its gates and source run. Pick *Whole photon streams* to ignore the bursts.

| Photons from | Default of **Bursts** |
|---|---|
| one measurement | its newest Burst IDs, else its newest burst run, else the whole stream |
| several measurements | *Newest bursts of N measurements*: each measurement's newest processing, read together |
| ndX, *Send selection to → PDA* | the selection sent, or several sent together as one entry |

A burst table names the raw file its bursts were searched in (`/data/m001.ptu`), often on
another machine. That file is matched to the measurement's photon stream by file name, else by
stem.

## 1. Export the bursts from ndX

Open a burst run in ndX, gate the population (for a FRET analysis typically 0.3 ≤ S ≤ 0.75 on the
accurate S, after the burst cleanup), then right-click the map → **Send selection to → PDA**.
ndX stores the selection in the measurement container and lists it in the Datasets workspace as a
*Burst IDs* dataset, in the **Burst IDs** folder under its burst run. The PDA histograms tool opens
with those bursts queued and computes nothing yet.

### What a Burst IDs dataset holds

A Burst IDs dataset is a list of bursts and a record of how they were chosen. It does not hold
the bursts' photons or their properties. The selection is stored inside the measurement
container (`<m>.pto/ndx_selection/<sha256>`). It holds the gates, the keep mask over the burst
table, each burst's first and last photon, the display filter, and a provenance edge to the
burst table it was cut from.

```{figure} figures/120_burst_ids_tooltip.png
:name: fig-120-burst-ids-tooltip
:width: 85%

The Datasets workspace after an export from ndX: the selection *Burst IDs: Stoichiometry
0.3..0.75* of the burst run `cusum_All 0.1500#60` in the simulated µs-ALEX demo container.
Hovering the row shows its tooltip.
```

**Hover** a Burst IDs row to see its tooltip. The first line gives the bursts selected out of
the burst table, with the share and the gates (*230 of 275 bursts (83.6 %) · S 0.3 .. 0.75*).
Below it come the source run (`container / run`), any display filter, the operation and the
software (ndX and its version). When the row is selected, the line under the table repeats this
summary. Hovering the **Burst IDs** folder row shows how many selections were exported from
that run.

```{figure} figures/120_burst_ids_details.png
:name: fig-120-burst-ids-details
:width: 100%

Double-click on the Burst IDs row: the Table Viewer lists the selection, where it comes from,
the stored object's identity, then one row per burst. The *Filter* box narrows the rows, for
example to `Lineage` or `Burst 1`.
```

**Double-click** the row, or right-click → *Open in… → Table Viewer*
(`chisurf/plugins/core/table_viewer/`, also **File → Data → Table Viewer**), to open the full record
as a read-only *Field / Value* table. Its rows are produced as they are shown, so a selection
of a million bursts opens in under a second, and typing in the filter box narrows it within a
few hundredths of a second after the first keystroke:

| Field | What it says |
|---|---|
| Source burst run | The burst run the gates were applied to |
| Bursts selected, Bursts in file | How many bursts were kept, of how many, per photon file |
| Gate | Each gate, for example `S 0.3 .. 0.75`, `2-D Gaussian 2σ on E × S` or a drawn region (inverted and disabled gates are marked) |
| Display filter | ndX's display filter, if one was active |
| Columns of the burst table | How many columns the gates could use, and a SHA-256 over their names |
| Operation, Software | What made the selection, and which program at which version |
| Derived from, Lineage | The parent burst table, then the chain back to the photon stream |
| Container, Object, SHA-256 | Where the selection is stored, and its content address |
| Burst *i* | `file: photons first .. last (count)`, the photon interval a downstream tool reads |

The viewer shows a burst's ID and photon range, not its properties (E, S, duration, …). To see
those, open the burst run itself in ndX or the Table Viewer.

In ndX, **File → Save → Burst IDs** exports the same identifiers without opening the tool. Burst IDs
exported earlier are found later through their photons: open the stream with **Open in… → PDA
histograms**, and **Bursts** lists every selection its measurement holds.

## 2. Set up the histograms

```{figure} figures/120_pda_histograms.png
:name: fig-120-pda-histograms
:width: 60%

The PDA histograms tool opened by ndX's *Send selection to → PDA* on 367 Burst IDs of a simulated
µs-ALEX demo run. It has no input list: **Bursts** names what was handed over and **Compute S1S2
histograms** sits right under it, above the settings.
```

- **Colours** — 2 builds S1S2 histograms; 3 builds the per-burst photon table three-colour PDA
  fits ({doc}`42_pda3c`).
- **Detector** — *Setup* takes the donor (G|G) and acceptor (R|G) detectors of a saved detector
  setup. *Channels* are each colour's routing channels, *Micro time* its photon-selection window:
  under PIE or µs-ALEX the donor-excitation gate, which keeps acceptor-excitation photons out of
  the FRET signal. Opened on a burst run or on Burst IDs, the tool fills these rows with the
  channels and gates of the setup that the burst search recorded. When the saved setup of that
  name was changed after the search, the recorded one is listed under its name with *(burst run)* added. You can
  still change the rows.
- **Segmentation** — *Burst search*: observations of variable duration, the time window is a
  lower bound. *Fixed time bins*: abutting windows of exactly the time window, which a dynamic PDA
  model needs (see {doc}`11_pda2c`, *Measuring an exchange rate*).
- **Acquisition** — *Min. photons*/*Max. photons* bound the photons per observation. *Time window (ms)* and **+** add
  a time window (an entry such as `20 ph @ 1 ms`); each one becomes a dataset of its own.
- **Bursts** — the Burst IDs or burst run (or the whole streams) the histograms are built from.
- **Advanced** — shows the reader's file list as well: tick entries, or drop TTTR files, `.bur`
  tables or analysis folders onto it. Not needed when the tool was opened on data.

The tool has no input list. Open it on data: right-click photons, a burst run or Burst IDs in the
Datasets and choose **Open in… → PDA histograms**, or use ndX's **Send selection to → PDA**.
Without data of your own, **Load example** brings a simulated burst run with two FRET levels.

Press **Compute S1S2 histograms**. The line under it says how many datasets were added.

## 3. Fit

Select the new datasets in the Datasets workspace (named after the measurement, the time window
and the Burst IDs), choose a PDA model, press **Add fit** and fit — see {doc}`11_pda2c` for the
models, the accurate-FRET corrections and global fits over several time windows.

## From a script

The tool is the PDA reader with a window. From Python, read the exported intervals and pass them
as `burst_slices`:

```python
from chisurf.core.experiments.pda2c import Pda2cReader
from chisurf.plugins.burst.burst_ids_input import selection_payload

from chisurf.plugins.burst.burst_ids_input import associated_bursts

newest = associated_bursts("m000.pto")[0]       # Burst IDs first, then burst runs, newest first
ids = selection_payload(newest["address"])      # "m000.pto/ndx_selection/<sha256>"
reader = Pda2cReader(channels=[[0, 3], [1, 2]], micro_time_ranges=[[0, 249], [0, 249]])
reader.tw_configs = [(10, 1e-3), (20, 2e-3)]
group = reader.get_data(filename="|".join(ids["burst_slices"]), burst_slices=ids["burst_slices"])
for curve in group:
    print(curve.name, curve.pda["s1s2"].sum())
```

## Guided tour

**Guide** in the tool points at each control in turn — the Bursts chooser, the detector setup,
segmentation, the photon window, a time window and *Compute* — and waits for you to press the
ones it names.

## See also

- {ref}`concept-pda2c` — the PDA forward model
- {doc}`11_pda2c` — fitting PDA datasets
- {doc}`47_ndxplorer_bridges` — sending a gated population from ndX
- {doc}`117_burst_sva` — the burst cleanup before a population analysis
