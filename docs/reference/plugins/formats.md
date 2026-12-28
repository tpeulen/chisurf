---
type: Plugin Reference
title: Formats
description: 'Every file format of other software in one place, and the first stop of every file dropped on ChiSurf. Curve import: curves without setup metadata (ASCII columns, VV/VH halves, ChiSurf VV/VH files) become a curve set, each curve stating what it is (a decay, an IRF, an FCS correlation, ...), its sample and role and the setup channels it was recorded from, its polarisation following from the channel; the setup comes from the store or a Paris/Margarita info.txt. Burst folders: legacy burstwise analysis folders (bi4_bur, bg4/br4, BIDs, Info, .mti) become one .pto per measurement holding its TTTR files and its burst runs. Curves enter from the Datasets workspace or by dropping files on the window. Scripts: chisurf.plugins.core.formats.api; command line: chisurf-formats.'
resource: chisurf/plugins/core/formats/
tags: [reference, plugins, formats, file, data]
anchor: plugin-formats
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-formats)=
# Formats

**In ChiSurf:** [File → Data → Formats](chisurf:tool/formats) · [load the example](chisurf:example/formats) · [guided tour](chisurf:guide/formats)

Read files of other programs into the project: curves that say nothing about how they were measured (**Curve import**), and the results of older burst-analysis programs (**Burst folder**).

## Curve import

A text file with counts does not say what it is. The import asks once, for every curve: is it a
decay, an instrument response, a correlation curve? Which detector channel recorded it? Which sample
is it? The answers are stored with the curves in one file, a *curve set* (`.curves.pto`), so that
later tools can pair a sample with its IRF and VV with VH without asking again.

[Load example](chisurf:example/formats) adds a simulated decay of one dye with its setup: one column
of numbers that holds two curves, VV and then VH. Lifetime 4 ns, rotation time 1.5 ns.

## Steps

1. **Setup** – choose the **Detector setup** the curves were measured with. No setup yet? Define one
   in *File → Setup → Settings → Channel Definition*, or read a Paris/Margarita `info.txt` with
   **Read setup from info file**.
2. **Files** – drop the files on the ChiSurf window, or pick curves that are in the **Datasets**. If a file is cut the wrong way, choose the **Layout** and press
   **Cut again with this layout**. Enter the **Bin width** (ns for decays) if the file has no time
   axis.
3. **Table** – one row per curve. Set *What it is*, *Channel*, *Role* and *Sample*; untick *Use* for a
   curve you do not need. The *Check* column says `ok` and the polarisation, or what is missing.
4. **Write curve set** – writes the file and adds it to **Datasets**. An existing file is never
   replaced.

## Layouts

| Layout | The file holds |
|---|---|
| auto | A ChiSurf VV/VH file if its footer names the channels, otherwise `columns` |
| columns | Numbers in columns. A first column that only rises is the x axis; every other column is one curve |
| halves | One column of counts: first half VV, second half VH (Paris/Margarita) |
| chisurf_vv_vh | A ChiSurf VV/VH file; its footer names the channels |

`halves` cannot be recognised from the numbers, so it has to be chosen by hand.

## Channels and polarisation

The polarisation is not typed in: it follows from the channel. In a detector with several channels
the first, third, … are parallel (VV) and the second, fourth, … perpendicular (VH); a detector with
one channel has no polarisation (VM). If a file states a polarisation that contradicts the
channel, the row is refused. A decay needs one channel, an anisotropy curve two, a correlation one or
two, a spectrum none.

## Burst folder

This tool turns a folder of an older burst-analysis program (`bi4_bur`, `bg4`, `br4`, `BIDs`, `Info`, `.mti`)
into one measurement file per TTTR file. Drop the folder on the ChiSurf window; the **Guide** and
**Help** buttons of that tab explain the steps.

## Results

A file with all curves and what they are. In the **Datasets** each curve has its kind, channel and sample, and the fit of a sample finds its instrument response.

## Problems

- One long curve instead of VV and VH: choose the layout `halves` and press **Cut again with this layout**.
- Lifetimes come out wrong by a factor: the **Bin width** is wrong. It is the width of one channel in ns.
- A row is refused: the polarization in the file contradicts the channel. Choose the right detector setup.

## Scripts

```bash
csc chisurf-formats list
csc chisurf-formats slices decay.dat --layout halves
csc chisurf-formats burst-folders scan path/to/burstwise_folder
```

## Learn more

- Theory: [File tools: operations on the container, not the measurement](/concepts/file_tools.md)
- Guide: [Handling TTTR files](/guides/12_handling_tttr_files.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `formats` |
| Menu path | File → Data → **Formats** |
| Categories | File, Data |
| Version | 1.0.0 |
| Surfaces | cli, drop, emtk, services |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Setup

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Detector setup | `setup_name` | choice |  | choices: `setup_options` | The setup the decays were measured with: its detectors and their routing channels, parallel first (chs[0::2] VV, chs[1::2] VH). |
| Paris info file | `info_path` | file |  |  | A Paris/Margarita info.txt: its green/red/yellow ch# entries, g factors, l1/l2 and TAC calibration become a setup. |

### Files

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Layout | `layout` | choice |  | choices: `layout_options` | How a file holds its curves. auto: a ChiSurf VV/VH footer names its channels, otherwise every value column is one curve. halves: one column, the first half VV, the second VH. |
| Bin width | `dx` | float |  |  | In the unit of the curve kind's x axis (ns for a decay). Used for files that state no axis; a file that does and disagrees is refused. |

### General

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Curve set | `output_path` | file |  |  | The .pto to write (default: beside the first file, .curves.pto). An existing file is never replaced. |

### Slow-storage staging

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Enable staging | `enabled` | bool |  |  | Copy slow/network files to a local cache before reading. Turn off to always read files in place. |
| Slow below | `threshold_mbps` | float |  | 1.0 … 100000.0 (step 10.0) | Sources measured slower than this during a short head-read probe are staged locally. Local SSDs read at hundreds of MB/s; network shares are often much slower. |
| Min file size | `min_size_mb` | float |  | 0.0 … 1000000.0 (step 8.0) | Files smaller than this are always read in place — staging tiny files is not worth the overhead. |

### Plotting

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Max points per plot | `max_plot_points` | int |  | 10000 … 50000000 (step 10000) | Points one plot may draw in total. The default of 150000 is already about 100 samples per screen pixel, so raising it costs repaint time without changing what you see; lower it if a large measurement's plots still lag. |

### Advanced

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Chunk size | `chunk_mb` | float |  | 0.25 … 256.0 (step 1.0) | Block size for the probe and copy read loop. Larger chunks reduce overhead but update the progress bar less often. |
| Probe size | `probe_mb` | float |  | 0.5 … 256.0 (step 1.0) | How much of the file head is read to estimate throughput before deciding whether to stage the rest. |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `formats.burst_folders.import_folder` | yes | Convert a legacy burstwise analysis folder to PTO.MFDB containers. |
| `formats.burst_folders.describe` | no | Return the burst-folder import workflow contract. |

## Source

- Plugin package: `chisurf/plugins/core/formats/`
- Manifest: {src}`chisurf/plugins/core/formats/manifest.json`
- UI spec: {src}`chisurf/plugins/core/formats/gui/curves.view.json`
- UI spec: {src}`chisurf/plugins/core/formats/staging_settings.view.json`
