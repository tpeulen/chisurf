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

Every file format of other software in one place, and the first stop of every file dropped on ChiSurf. Curve import: curves without setup metadata (ASCII columns, VV/VH halves, ChiSurf VV/VH files) become a curve set, each curve stating what it is (a decay, an IRF, an FCS correlation, ...), its sample and role and the setup channels it was recorded from, its polarisation following from the channel; the setup comes from the store or a Paris/Margarita info.txt. Burst folders: legacy burstwise analysis folders (bi4_bur, bg4/br4, BIDs, Info, .mti) become one .pto per measurement holding its TTTR files and its burst runs. Curves enter from the Datasets workspace or by dropping files on the window. Scripts: chisurf.plugins.core.formats.api; command line: chisurf-formats.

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

## Theory and workflow

- **Theory** — [File tools: operations on the container, not the measurement](/concepts/file_tools.md), [Extracting the instrument response](/concepts/irf_extraction.md), [Legacy export: the burst folder and the ALEX-Suite CSVs as views of a container](/concepts/legacy_export.md), [Micro-time shift: putting detectors on one time axis](/concepts/microtime_shift.md)
- **Workflow** — [Handling TTTR files (and Photon-HDF5)](/guides/12_handling_tttr_files.md), [Photon burst identification and the burst list](/guides/13_burst_identification.md), [Fluorescence lifetime from photon bursts](/guides/21_lifetime_from_bursts.md), [Exporting burst data](/guides/34_exporting_burst_data.md), [TAC linearization: microtime LUTs](/guides/37_tttr_microtime_lut.md)

## Source

- Plugin package: `chisurf/plugins/core/formats/`
- Manifest: {src}`chisurf/plugins/core/formats/manifest.json`
- UI spec: {src}`chisurf/plugins/core/formats/gui/curves.view.json`
- UI spec: {src}`chisurf/plugins/core/formats/staging_settings.view.json`
