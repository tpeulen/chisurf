---
type: File Format
title: PDA TTTR files
description: How the PDA experiment builds photon-distribution histograms from TTTR files, burst tables and burst-analysis folders.
tags: [reference, file-formats, pda, tttr, photons, bursts]
---

(pda-tttr)=
# PDA TTTR files

How the **PDA** experiment turns photon streams into the histograms photon
distribution analysis fits. Theory: {doc}`/concepts/pda2c` and
{doc}`/concepts/pda3c`; workflows: {doc}`/guides/11_pda2c` and
{doc}`/guides/42_pda3c`.

## Inputs

The reader of the **PDA histograms** tool (`chisurf.core.experiments.pda2c.Pda2cReader`) takes:

- TTTR files `tttrlib` reads — PicoQuant PTU/HT3, Becker & Hickl SPC, …;
- `.bur` burst tables, which name per burst the measurement file and its first
  and last photon, so exactly those photons are used;
- burst-analysis folders; a TTTR file with a `bi4_bur` (or `bur`) folder beside
  it is read burst-wise from the tables in that folder.

Two file types of the **PDA** experiment in the **Read data** dock read
three-colour data without a TTTR file: `Burst table (CSV/NPZ)` and
`Simulator (3-colour)`.

## Reader setup

Photon streams are read in the **PDA histograms** tool (**Spectroscopy →
Single-Molecule → PDA histograms**), not in the **Read data** dock. Three things
decide which photons become a histogram:

- **the detector rows** — one routing-channel group per colour (defaults `0,3`
  green and `1,2` red), with a micro-time window per detector for two colours
  or per excitation period of the PIE cycle for three (**Colours**);
- **the time windows** (**Time window (ms)**) — each window is read as a dataset of its
  own;
- **the inputs** above.

With two colours a burst or time window becomes a row of the S1S2 histogram
(**Min. photons** / **Max. photons** bound its photon number); with three it becomes a
row of a five-column photon table. The resulting `DataCurve` carries the PDA
data; a model that cannot fit it hides itself from the model list.

## Typical workflow

1. Open the tool on the data: in **Datasets**, right-click the photon stream, a burst run or its
   Burst IDs and choose **Open in… → PDA histograms** ({doc}`/guides/120_pda_histograms`).
2. Set the detector rows, the micro-time windows and the time windows.
3. Press **Compute S1S2 histograms** and inspect the S1S2 histogram and its projections.
4. Choose a PDA model, e.g. *simple* or *Gaussian distance*.
5. Fit and inspect the residuals and parameters.

User-defined PDA models: {doc}`/reference/user_models`.
