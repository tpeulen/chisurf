---
type: File Format
title: TCSPC file readers
description: The three TCSPC readers — TXT/CSV, TTTR-file and Becker-SDT — and how each turns its input into decay curves for lifetime and FRET fits; simulated decays.
tags: [reference, file-formats, tcspc, tttr, photons, decay, lifetime, fret]
---

# TCSPC file readers

The **TCSPC** experiment has three readers, chosen as the **File type** in the
**Read data** dock. Each one's settings appear under *File parameters*; they
change the reader directly and are saved with a project.

(tcspc-txtcsv)=
## TXT/CSV

The settings form has three groups: **CSV input**, **Timing** and
**Anisotropy (VV/VH)**.

![TXT/CSV reader settings for the shipped IBH decay: 10 skipped rows, 0.0141 ns per channel](figures/tcspc_csv_native.png)

### Source

Type a filename, use **Browse**, or use **Database** to take a dataset from
MMFDB. **Read** reads the selected source; with no source it opens the file
picker first.

### Format, columns and errors

| Format | Reads |
| --- | --- |
| **Auto** | detects text, vendor and serialized-curve files (YAML or JSON) |
| **CSV** | delimited numbers; an empty **Delimiter** is inferred, an explicit one is passed to the parser |
| **YAML** | a serialized `DataCurve` |
| **FWF** | fixed-width text; **Fixed-width columns** takes widths (`5, 7`) or zero-based, stop-exclusive ranges (`(3, 8), (10, 17)`), and ranges can skip padding |

**Skip rows** drops the preamble; for fixed-width files **Header** marks the
line after it as a header. Columns are zero-based (**X column**,
**Y column**). With **X values** off the x-axis is the channel number; with it
on, the X column is read and then calibrated.

**X error** and **Y error** read standard deviations from **X error column**
and **Y error column**. X errors are calibrated with the x-axis; Y errors add
in quadrature when rebinned. With both off, X errors are zero and Y errors are
the counting noise of the decay.

### Timing and polarization

**Channel width (ns)** is the channel width, **Rebin time axis** / **Rebin counts** bin the decay
(**Scale channel width** multiplies the channel width by the factor of **Rebin counts**; set automatically for
stacked VV/VH files), and **Repetition rate (MHz)** is the repetition rate. For the shipped IBH sample
(`test/data/tcspc/ibh_sample/Decay_577D.txt`) use 10 skipped rows and
0.0141 ns per channel.

**Stacked VV/VH** reads a file holding VV and VH one after the other; **Polarization**
selects **VM** (magic angle), **VV** (parallel), **VH** (perpendicular) or **VV,VH** (both, stacked). **g-factor**, the mixing fractions
**l1**/**l2** and the integer **VH shift (channels)** are applied to the anisotropy
pair; **Link l1/l2** keeps l2 equal to l1. The **g-factor** button opens the
G-factor calibration; closing it after a finished calculation applies the G
factor, the rounded shift and any mixing estimates it found.

### Workflow

1. Choose the source.
2. Check the format, the skipped and header rows and the columns.
3. Set the timing and the polarization.
4. Press **Read** and inspect the decay before fitting.

From a script, with the same settings:

```python
from chisurf.core.experiments.tcspc import TCSPCReader

reader = TCSPCReader(filename="test/data/tcspc/ibh_sample/Decay_577D.txt",
                     skiprows=10, dt=0.0141, record_provenance=False)
curves = reader.read()
```

The lower-level `read_tcspc_csv` also takes explicit sets of matrix columns.

---

(tcspc-tttr)=
## TTTR-file

Builds a decay from a time-tagged photon stream (PicoQuant PTU/HT3, Becker &
Hickl SPC, …) with `tttrlib`, by histogramming the micro-times. Implemented by
`chisurf.core.experiments.tcspc.TCSPCTTTRReader`.

### Settings

- **Detector** — **Setup** and **Detector** pick a named detector of a saved
  detector setup, which sets the routing channels, the micro-time window and
  the setup's LUTs; or set **Routine** (the TTTR container type, e.g. `PTU`,
  `HT3`, `SPC-130`) and **Routing chs** by hand.
- **Acquisition** — **Micro-time binning**, the binning factor (neighbouring
  bins are summed), and **Micro-time shift (bins)**, an integer shift of the histogram.
- **Anisotropy (VV/VH)** — **VH channels**, **Polarization**, **g-factor** and
  **VH shift (bins)**. With **VH channels** empty the routing channels give one
  decay and the other three are not used. With **VH channels** set, the routing
  channels are the parallel (VV) detectors and **Polarization** selects the output:
  **VV** or **VH** alone, **VV,VH** as two stacked curves (the structure an
  anisotropy fit takes by position, with the G-factor attached), or **VM** =
  VV + 2 g VH with errors $\sqrt{VV + 4g^2 VH}$. **VH shift (bins)** moves the
  VH histogram before any of these.

### What a read does

1. Opens the file as `tttrlib.TTTR` with the routine.
2. Keeps the photons of the routing channels (and, when set, of the VH
   channels as a second group).
3. Histograms their micro-times with the coarsening factor and applies the
   shift; then the VH shift and the polarization above.
4. Converts the micro-time axis to ns and drops the trailing empty bins.
5. Returns a `DataCurve` per output with counts per bin, Poisson errors
   (`chisurf.core.fluorescence.tcspc.counting_noise`) and the file header in
   its metadata, named `<file>_ch(<channels>)`, e.g. `sample_ch(0,3)`; a
   polarized output appends ` VV`, ` VH` or ` VM`.

---

(tcspc-sdt)=
## Becker-SDT

Reads a Becker & Hickl `.sdt` file (see {doc}`becker_hickl_files`). Choose the
file under **File**; **File information** shows its identification, title,
version, revision, date, time, author, company and contents.

![Becker-SDT reader settings for the shipped 140507p.sdt, previewing curve 2](figures/tcspc_sdt_native.png)

**Repetition rate (MHz)** and **Channel width (ns)** are read-only and belong to
the curve chosen in **Preview curve**. The rate is the sync rate that the card
measured; only a file without one gives the repetition time of its measurement
descriptor. **Read** reads *every* curve of the file in order, each with its own
time axis — the preview does not filter. The shipped
`test/data/tcspc/BH_SDT/140507p.sdt` holds three 1024-bin curves with 0.019537 ns
channels and a sync rate of 4.051 MHz, a period of 246.8 ns. (Its descriptor says
600 ns, which is a number for the display of the card's own program.)

```python
from chisurf.core.experiments.tcspc.sdt_reader import SDTReader

reader = SDTReader(filename="test/data/tcspc/BH_SDT/140507p.sdt",
                   curve_nbr=2, record_provenance=False)
curves = reader.read()  # all three curves
```

A project stores the source without opening it, so it reopens without the
original file; reading or previewing needs the file.

---

(tcspc-simulator)=
## Simulated decays

A simulated decay is not a file. In the program the **Synthetic Decay Generator**
({doc}`../plugins/synthetic_decay`) makes it from a lifetime spectrum and puts it
into the datasets, with its fit if you want one.

For a script or a test the class below gives the same decays without a window, for
VM or for VV and VH with a rotation spectrum:

```python
from chisurf.core.experiments.tcspc.simulator import TCSPCSimulatorSetup

reader = TCSPCSimulatorSetup(lifetime_spectrum=[0.4, 1.1, 0.6, 4.1],
                             rotation_spectrum=[0.2, 1],
                             polarization="vv/vh", seed=154,
                             record_provenance=False)
curves = reader.read()  # VV and VH
```

Both spectra are interleaved: amplitude, lifetime, amplitude, lifetime and so on.
Without arguments they are empty; pass the ones you want. The other defaults are
4096 bins of 0.0141 ns, a peak of 10 000 counts, 10 MHz, noise without a seed and a
Gaussian IRF at 5 ns with σ = 0.2 ns.
