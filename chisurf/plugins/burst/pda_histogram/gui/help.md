# PDA histograms

Make the histograms of donor (G|G) and acceptor (R|G) photon counts that a photon distribution analysis (PDA) fits: for every observation (a burst, or a burst cut into
windows of a fixed length) the photons of both are counted, and the 2-D histogram of the counts
(**S1S2 histogram**) becomes one dataset of the **PDA** experiment in the Datasets workspace. Fit it in *Analysis* with a PDA
model (discrete distances, Gaussian distance distributions, dynamic models).

## Steps

1. Open the tool on your data, or press [Load example](chisurf:example/pda_histogram).
2. Choose the [Bursts](chisurf:tool/pda_histogram#bursts).
3. Choose the [setup](chisurf:tool/pda_histogram#setup) with donor and acceptor.
4. Choose the [Segmentation](chisurf:tool/pda_histogram#segmentation): the bursts themselves, or fixed time bins.
5. Set the [photon numbers](chisurf:tool/pda_histogram#minimum_number_of_photons) and add one or more [time windows](chisurf:tool/pda_histogram#add_tw).
6. Press [Compute S1S2 histograms](chisurf:tool/pda_histogram#compute_histograms). Nothing is computed before.
7. Select the new dataset and add a [PDA model](chisurf:panel/analysis).

## What goes in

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
- **Acquisition** — *Min. photons* / *Max. photons*: the photon-number window of an observation. *Time window (ms)*
  and **+** add a time window, listed as minimum number of photons @ time window; every time window becomes a dataset of its own (fit several
  together for an absolute exchange rate). Double-click or press Delete to remove one.

## Results

One dataset for each time window, with the donor counts (G|G) on one axis and the acceptor counts (R|G) on the other. A population lies on a straight line through the origin; its slope is the ratio of the signals.

## Problems

- Few windows remain: **Min. photons** is too high for the time window. At 50 kHz a window of 1 ms holds 50 photons.
- Photons of the acceptor excitation are counted as FRET: set the micro-time window of the donor excitation (PIE, ALEX).
- The background is part of the fit, not of the histogram: give its rate (kHz) in the model.

## Scripts

```python
from chisurf.core.experiments.pda2c import Pda2cReader
from chisurf.plugins.burst.burst_ids_input import associated_bursts, selection_payload

print(associated_bursts("m000.pto"))  # the Burst IDs and burst runs the container records

reader = Pda2cReader(channels=[[0, 3], [1, 2]], micro_time_ranges=[[0, 249], [0, 249]])
reader.tw_configs = [(10, 1e-3), (20, 2e-3)]
group = reader.get_data(filename="m000.pto", burst_slices={"m000.pto": [(120, 341), (900, 1033)]})
```

## Learn more

- Introduction: [Introduction to photon distribution analysis](docs/getting_started/intro_pda.md)
- Theory: [Two-colour PDA (PDA2c)](docs/concepts/pda2c.md)
- Guide: [PDA histograms from Burst IDs and photon streams](docs/guides/120_pda_histograms.md)
