---
type: Manual Page
title: Data import
description: Read files with the Read data dock or by dropping them on the window; VV/VH decays, the list of datasets, and the same from the console.
tags: [manual, data, import]
---

# Data import

Read files with the **Read data** dock, or drop them on the window.

## With the Read data dock

```{figure} figures/main_read_data_dock.png
:width: 60%

The **Read data** dock with the settings for the IBH sample decays: *Skip rows* is 8 (the lines above
the column names), **Header** is ticked (the line with the column names) and *Channel width (ns)* is
0.0141.
```

1. **Experiment**: the kind of data, here TCSPC.
2. **File type**: the reader, here TXT/CSV. {doc}`/reference/file_formats/index` lists the formats.
3. **File parameters**: check them before you read. For a decay these are *CSV input* (format, rows to
   skip, columns of x, y and their errors), *Timing* (channel width, rebinning, repetition rate)
   and *Anisotropy (VV/VH)*.
4. **Add data…** chooses the files; a drop on the window does the same. They are listed in **Datasets**.
   **File** shows the curve file read last, and **Read** reads it again with the file type and the
   parameters set here, for instance after a wrong channel width. **Load example** adds a simulated
   correlation curve whose answer is known ({ref}`first-hour-example`).

The files appear in the **Datasets** dock with their number, name, kind, experiment and source:

```{figure} figures/main_datasets_loaded.png
:width: 60%

The four files of the IBH sample after reading. The line below the list is the path of the selected file.
```

**Show** and the filter field above the list narrow it: to one kind of data, or to the rows that
contain the typed text. The list shares its height with the list of fits below it: drag the grip between the two
to give one of them more room. For the figures of this page it was dragged down.

A reader of measurements (FCS, PCH, TTTR, PDA) then asks which MMFDB sample the file is of. **New…**
defines a sample on the spot (name, entity and its sequence, donor and acceptor, buffer, UniProt / PDB
references with **Fetch** and **Diff vs Reference**, mutations) and selects it. **Skip** reads the file
without one.

(import-vv-vh)=
### VV and VH decays

Two layouts are common. Two files with two columns each (time in ns, counts), one per polarisation. Or
one **VV/VH file** with a single column of counts: the VV decay first, then the VH decay, without a
separator and without a time axis. The file `02_18-577+7.5uM(577)UP_8ps.dat` of the source code (below
`test/data/tcspc`; the installers do not contain the test data) is of the second kind: rows 1–2048 are
VV, rows 2049–4096 VH, 8 ps per channel. Such a file does not tell its channel width; write it down, or
put it in the file name.

```{figure} figures/main_read_data_vvvh.png
:width: 60%

Reading a VV/VH file: tick **Stacked VV/VH** and set **Polarization** to *VV,VH*. The tick takes
**Header** off (such a file has no line with column names) and sets **Scale channel width**. *Skip rows*
is not used for a stacked file: all its rows are read.
```

*g-factor* is the ratio of the detection efficiencies VV/VH, *l1* and *l2* are the mixing factors and
*VH shift (channels)* shifts VH relative to VV. The **g-factor** button opens the tool that measures shift and
G-factor with a reference dye ({doc}`/guides/91_vv_vh_g_factor`).

## By dropping files on the window

Files dropped on the ChiSurf window enter the **Datasets workspace** by what they hold, and every tool picks
its data there (its **Input** section, *Open in…* on a row, or dragging a row onto the tool) — no tool asks
for an input file. The experiments of the workspace:

| Experiment | What it holds | How a dropped file becomes one |
|---|---|---|
| **TCSPC**, **FCS**, … (the fitted experiments) | curves read into the session | read by the file type chosen in *Read data*; with none chosen, by the one the file names: lag times spread over decades are a correlation (FCS), a linear time axis or one column of counts a decay (TCSPC), and a `# #dt` / `# #l1` footer sets the channel width and the stacked VV/VH pair |
| **Single photon counting** | photon streams (`photons`); the burst runs found in them (`bursts`) | a TTTR file or a measurement container (`.pto`) is *linked* (or embedded, by *Add as*); a container's burst runs show as **child rows** of its photon stream |
| **Imaging** | photon images (photons with a position, the image built on demand) and intensity images (frames, stacks) | a PTU/PHU with an image header is a photon image, a TIFF an intensity image; the row says which |
| **Instrument setup** | detector/channel setups, look-up tables, kinetic schemes, IRF and background patterns | `.lut`, `.npz`/`.npy`, and JSON with setup keys (`detectors`, `channels`, `scheme`, …) |

What a tool writes goes back into the workspace the same way: a burst run, a BVA table, a fitted decay, a
saved trace — each a child row of the dataset it was computed from.

## Working with the list

A right click on the list opens its menu; an entry that does not apply to the selection is dimmed.
Ctrl- or Shift-click selects several rows.

| Entry | What it does |
|---|---|
| **Open in…** | gives the selected data to a tool that takes it |
| **Read as…** | reads the selected data with another reader; its settings window opens |
| **Save**, **Load** | write the selected dataset to a file, and read such a file back into the session |
| **Remove** | removes the selected datasets |
| **Embed in project**, **Link to file** | store a linked file inside the project file at the next save, or write an embedded one back to where it was linked from |
| **Sign in to MMFDB…**, **Fetch again** | for data linked from an MMFDB database: sign in to its server, and fetch the data into the local cache again |
| **Group**, **Ungroup** | join two or more datasets into one group, and split a group again |
| **Refresh** | reads the lists of datasets and fits from the session again |

A dataset that a fit uses is not removed: the status line names the fits (*dataset '…' is used by
fit(s): …. Remove fits first.*). Remove these fits, then the dataset.

```{figure} figures/main_datasets_context_menu.png
:width: 60%

The context menu with two datasets selected.
```

A group is one entry of the list; its triangle unfolds the members. Group datasets of one kind that
belong together, such as a titration series: a fit added to the group fits every member.

```{figure} figures/main_datasets_grouped.png
:width: 60%

Two decays as one group, unfolded.
```

## From the console

`api` in the {doc}`Console </guides/59_console>` does the same. A reader object carries the file
parameters:

```python
fcs = next(r for r in cs.experiment["FCS"].readers if r.name == "Seidel Kristine")
api.load_dataset(experiment_reader=fcs, filename="curve_1.cor")
api.load_dataset(experiment_reader=fcs, filename="curve_2.cor")

[(d["index"], d["name"]) for d in api.list_datasets()]   # index 0 is the Global Dataset
curve = api.get_dataset_curve_data(1)                    # lists x, y, ex, ey
api.group_datasets([1, 2])                               # the indices of the list
```

For a decay choose `cs.experiment["TCSPC"]` and the reader `TXT/CSV`, and set `skiprows` and `dt` on the
reader before loading.
