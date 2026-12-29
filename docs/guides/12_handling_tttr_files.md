---
type: Guide
title: Handling TTTR files
description: Time-tagged time-resolved (TTTR) data records, for every photon, a macro-time (arrival on the experiment clock), a micro-time (delay after the laser pulse — the TCSPC channel) and a routing channel (detector).
tags: [guides, tttr, photons, tcspc]
---

# Handling TTTR files

:::{admonition} Theory
:class: seealso
The photon stream this page reads is the raw input to every method in ChiSurf:
{ref}`concept-tcspc-lifetime` explains what the micro-time axis means, and
{ref}`concept-smfret-bursts` what the macro-time axis and the routing channels
are used for.
:::

## What it does

Time-tagged time-resolved (TTTR) data records, for every photon, a **macro
time** (arrival on the experiment clock), a **micro-time** (delay after the
laser pulse — the TCSPC channel) and a **routing channel** (detector). Every
single-molecule analysis in ChiSurf starts from this stream. ChiSurf reads the
common container formats through **tttrlib** — PicoQuant PTU, HydraHarp HT3,
Becker&Hickl SPC, and Photon-HDF5 — normalising them all to the same tag list, so
downstream code is format-agnostic.

## One measurement, one file

**ChiSurf's own file type for photon data is `.pto`.** A vendor file is a
*recording*, in whatever your instrument's software writes; opening one in
ChiSurf produces `<name>.pto` beside it, and every result computed afterwards —
bursts, lifetimes, correlations, per-pixel maps — goes into that same file.

Three things follow:

- **Nothing is scattered.** Without a container a measurement grows a `bi4_bur/` folder, a
  `bg4/`, a `bv4/`, a `td4/`, an `.imaging.h5`, a handful of `Info/` files and
  several CSVs, all related to each other only by being named alike. Rename the
  folder and the relationship is gone. With the container there is one file to copy, archive or
  send.
- **Nothing is lost.** Your original file goes in **byte-for-byte** and comes
  back identical — `Measurement.disassemble` writes it out and verifies its
  SHA-256 while doing so. The `.pto` is the size of the raw data plus the
  results, not twice the raw data, because the photons are read *in place* out
  of it rather than decoded into a second copy.
- **Your original is not touched.** It stays where it is. Deleting it is your
  decision; ChiSurf never makes it.

The vendor file still works everywhere a `.pto` does — nothing stops you opening
a `.ptu` directly. And the legacy `…4` folders are still *read*. Burst Selection
always writes its bursts into a container: into the `.pto` you gave it, or into a new `.pto` for a vendor file. The old
`bi4_bur/` folder is written only when you ask for it ({doc}`34_exporting_burst_data`).

```python
from chisurf.plugins.core.formats.staging import import_measurement, open_tttr

container = import_measurement("measurement.ptu")   # -> measurement.pto
photons = open_tttr(container)                      # the same photons

# one member of a container, by its address (see {ref}`concept-container-address`)
photons = open_tttr("measurement.pto/measurement.ptu")
```

## Packing and unpacking

To pack vendor files into a `.pto` yourself — or to turn a `.pto` back into the
vendor file(s) it embeds — use **⇄ .pto** (**File → Data → ⇄ .pto**): select
the files in its **Input** table and press **Use selected**. The direction
follows from what you select. Files of one split measurement (`m000.spc`,
`m001.spc`, ...) selected together are embedded into **one** `.pto`, in the
order of their file names, not one container per file; a Becker & Hickl
`.spc`'s `.set` file is taken along and never converted on its own. The source
is never changed or deleted.

```{figure} figures/12_tttr_to_pto.png
:name: fig-tttr-to-pto
:width: 70%

**⇄ .pto** after three split SPC-132 files (`m000`–`m002.spc`,
3 600 000 bytes) were packed into one `m000.pto` of 3.62 MB and that `.pto`
was unpacked into the three files again, byte-identical to
the originals (`cmp`).
```

```python
from chisurf.plugins.core.tttr_to_pto import api

container = api.convert("measurement.ptu")            # pack, keep original
recovered = api.extract("measurement.pto")             # unpack, list of paths
```

## In ChiSurf

```python
import numpy as np
import tttrlib

d = tttrlib.TTTR("measurement.ptu", "PTU")      # or "HT3", "SPC-130", "PHOTON-HDF5"
assert len(d), "no photons: wrong path or type"  # tttrlib opens a missing file as an empty stream
macro = np.asarray(d.macro_times)               # experiment-clock ticks
micro = np.asarray(d.micro_times)               # TCSPC channel per photon
route = np.asarray(d.routing_channels)          # detector per photon

res_macro = d.header.macro_time_resolution      # seconds / tick
res_micro = d.header.micro_time_resolution       # seconds / channel

# micro-time (TCSPC) histogram of one detector
sel = d[np.where(route == 0)[0]]
n = d.header.number_of_micro_time_channels
hist = np.bincount(sel.micro_times, minlength=n)[:n]      # one bin per TCSPC channel
time_ns = np.arange(n) * res_micro * 1e9

# export to the interoperable Photon-HDF5 format -- name the container type
d.write("measurement.h5", "PHOTON-HDF5")
```

The tools of ChiSurf read through `open_tttr`, which stops at a missing file and names it:

```python
from chisurf.plugins.core.formats.staging import open_tttr

d = open_tttr("measurement.ptu")                # FileNotFoundError with the path when it is not there
```

Do not use `np.histogram(micro_times, bins=n)` for a decay: it divides the range from the first to the last
photon into *n* bins, which are then narrower than a channel, and the decay gets regular empty bins.

Name the container type when you write. Without it tttrlib goes by the extension (`.h5` and `.hdf5` give
Photon-HDF5, `.ptu` a PTU file), and an extension it does not know keeps the input's format:
`d.write("measurement.photon-hdf5")` writes SPC-130 events for an `.spc` under that name, which no HDF5 reader
opens. With the type, `BH_SPC132.spc` round-trips through Photon-HDF5 with all
183 657 photons.

`tttrlib.TTTR` opens a `.pto` as readily as a `.ptu` — the container names the
member it holds, so nothing above changes when the path does.

TTTR utility plugins (`chisurf/plugins/tttr/`) provide GUI tools for conversion,
splitting, header editing, time-window gating and micro-time linearisation;
**Tools → Photon data** holds the photon-level tools (ALEX Creator, Audifier,
Count Rate Analysis, Microtime Shifter, Photon Table; see
[the photon-data tools](101_photon_data_tools.md)), and **File → Data** the file-level ones (Split/Convert, TTTR Inspector,
⇄ .pto, TTTR→Time-Window BIDs).

For a stream you want to slice and select on, `Photons` wraps a `tttrlib.TTTR`
with the conveniences the tools use:

```python
from chisurf.plugins.core.formats.fluorescence.photons import Photons

p = Photons("measurement.ptu")        # or a list of files, read as one stream
p.mt_clk, p.dt                        # macro-time clock and TAC width, both in seconds
green = p.by_channel([0, 1])          # photons of those detectors
late = p[p.where("(ROUT == 0) & (TAC > 100)")]
green.tttr                            # the tttrlib object, for anything else
```

Correlation is `tttrlib.Correlator` — including in the **FCS** tool
(**Spectroscopy → Correlation → FCS**), whose lag axis is in **milliseconds**,
the unit ChiSurf's FCS models expect. That tool and **Histogram-Microtime**
(**Spectroscopy → Decay → Histogram-Microtime**) are walked through in
{doc}`73_tttr_decay_and_correlation`.

## Result

Micro-time (TCSPC) histograms of a donor (`G|G`) and an acceptor (`R|G`) detector read from a TTTR
file — the raw material for lifetime analysis, after the burst search, or for
filtered FCS.

```{figure} figures/tttr.png
:name: fig-tttr
:width: 90%

Micro-time histograms from a TTTR file.
```

## See also

- [The photon container](../concepts/photon_container.md) — what a `.pto`
  holds, how a result says what one of its rows is, and how to take one apart.
- `chisurf/plugins/core/formats/fluorescence/` and the `tttrlib.TTTR` reader; plugins in `chisurf/plugins/tttr/`.
- Tools: **Photon Table** (`chisurf/plugins/tttr/photon_table/`) lists the records; **Split/Convert** (`chisurf/plugins/tttr/tttr_splitter/`) converts and splits and **TTTR Inspector** (`chisurf/plugins/tttr/tttr_header_edit/`) shows and edits headers, both in **File → Data**; **TTTR ⇄ .pto** (`chisurf/plugins/core/tttr_to_pto/`) packs a vendor file into a `.pto` or unpacks one back out, with no prompt; **Microtime Shifter** (`chisurf/plugins/tttr/tttr_microtime_shifter/`) moves a detector's TAC axis; **ALEX Creator** (`chisurf/plugins/tttr/ptu_alex_creator/`) writes an alternating-excitation file; **Count Rate Analysis** (`chisurf/plugins/tttr/tttr_count_rate_analysis/`) compares detectors across many files; **Histogram-Microtime** (`chisurf/plugins/tttr/microtime_histogram/`) builds the decay; and **TTTR→Time-Window BIDs** (`chisurf/plugins/tttr/tttr_time_windows/`) turns fixed windows into burst ids.

Tool: Photon Table (`chisurf/plugins/tttr/photon_table/`).
