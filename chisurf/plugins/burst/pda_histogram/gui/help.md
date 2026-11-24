# PDA histograms

Builds the **S1S2 histograms** two-colour PDA fits: for every observation (a burst, or a burst cut into
windows of a fixed length) the green and red photons are counted, and the 2-D histogram of the counts
becomes one dataset of the **PDA** experiment in the Datasets workspace. Fit it in *Analysis* with a PDA
model (discrete distances, Gaussian distance distributions, dynamic models). Theory:
[Two-colour PDA](docs/concepts/pda2c.md); workflow: [PDA histograms](docs/guides/120_pda_histograms.md).

Nothing is computed until you press **Compute S1S2 histograms**.

## Where the data comes from

The tool has no input list: open it on data.

- **From the Datasets** — right-click photon streams, a burst run or Burst IDs and choose *Open in… →
  PDA histograms*. A stream of a `.pto` measurement brings its processing: the burst runs searched on
  it and the Burst IDs exported from them in ndX, each recorded in the container with its provenance.
- **From ndX** — *Send selection to → PDA* hands the gated bursts over as Burst IDs.

**Bursts** names which photons are read: the Burst IDs and burst runs recorded for the photons, newest
first, or *Whole photon streams*. The newest Burst IDs are chosen, else the newest burst run; a stream
nobody processed is read whole. With streams of several measurements, *Newest bursts of N measurements*
reads each one's newest processing together. Hover it for the selection's gates and source run.

**Compute S1S2 histograms** builds the histograms with the settings below; the line under it says what
was added.

**Advanced** shows the reader's file list as well: tick entries, or drop TTTR files, `.bur` burst tables
or burst-analysis folders onto it.

## Settings

- **Colours** — 2: S1S2 histograms. 3: the per-burst photon table three-colour PDA fits.
- **Detector** — *Setup* takes the donor (G|G) and acceptor (R|G) detectors of a saved detector setup;
  *Channels* are the routing channels of each colour and *Micro time* its photon-selection window
  (under PIE or µs-ALEX: the donor-excitation gate, so acceptor-excitation photons stay out).
- **Segmentation** — *Burst search*: observations of variable duration, the time window is a lower bound.
  *Fixed time bins*: abutting windows of exactly the time window, the segmentation a dynamic PDA model
  needs (an exchange rate is measured per observation time).
- **Acquisition** — *nPh min* / *nPh max*: the photon-number window of an observation. *TW [ms]* and
  **+** add a time window `nPh min @ TW`; every time window becomes a dataset of its own (fit several
  together for an absolute exchange rate). Double-click or press Delete to remove one.

## Headless

```python
from chisurf.core.experiments.pda2c import Pda2cReader
from chisurf.plugins.burst.burst_ids_input import associated_bursts, selection_payload

print(associated_bursts("m000.pto"))  # the Burst IDs and burst runs the container records

reader = Pda2cReader(channels=[[0, 3], [1, 2]], micro_time_ranges=[[0, 249], [0, 249]])
reader.tw_configs = [(10, 1e-3), (20, 2e-3)]
group = reader.get_data(filename="m000.pto", burst_slices={"m000.pto": [(120, 341), (900, 1033)]})
```
