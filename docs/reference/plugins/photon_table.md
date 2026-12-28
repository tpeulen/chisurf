---
type: Plugin Reference
title: Photon Table
description: 'Inspect the photons of a photon stream of the Datasets workspace in a table: routing channel, micro-time and macro-time, one row per photon, with navigation and a channel filter.'
resource: chisurf/plugins/tttr/photon_table/
tags: [reference, plugins, photon-table, tools, photon-data, tttr]
anchor: plugin-photon_table
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-photon_table)=
# Photon Table

**In ChiSurf:** [Tools → Photon data → Photon Table](chisurf:tool/photon_table) · [load the example](chisurf:example/photon_table) · [guided tour](chisurf:guide/photon_table)

See every single record of a photon file (TTTR): its kind, routing channel, micro time and macro time. Use it to find out which detectors and markers a file contains.

## Steps

1. Pick a file in the [Input table](chisurf:tool/photon_table#workspace_input_rows), or press [Load example](chisurf:example/photon_table).
2. Read the summary on the left: number of photons and markers, duration, routing channels.
3. Restrict the table to one [Channel](chisurf:tool/photon_table#channel_filter) or one [Kind](chisurf:tool/photon_table#kind_filter) of record.
4. Move through the [table](chisurf:tool/photon_table#photon_table) with [First, Prev, Next and Last](chisurf:tool/photon_table#go_next).
5. [Copy visible](chisurf:tool/photon_table#request_copy) copies the shown rows.

## Open a file

Pick a photon stream in the **Input** table: the photon streams of the Datasets workspace -- TTTR files (.ptu, .ht3, .phu, .pt3, .ht2, .t3r, ...) and the streams of `.pto` containers. Files enter ChiSurf by dropping them on the ChiSurf window; right-clicking a dataset there and choosing *Open in…*, or dragging it onto this window, opens it here too. The status line under the file summary says how many records were read, or why the file could not be opened. A file that fails to open leaves the table that was shown.

## The summary

The left window shows the file name, the number of photons and of marker records, the measurement time (the last macro time times the header's resolution), the micro-time channels the header declares, the records of each kind and the routing channels in the data.

## Record kinds

Besides photons, a scanning (imaging) measurement holds the scanner's marker records. tttrlib names them from the file header and the scanner's reading routine (the same conventions it reconstructs the image with):
- **pixel**: a pixel-clock marker (Becker & Hickl pixel-marker scans),
- **line start** and **line stop**: the markers that open and close a scan line,
- **frame**: the marker that opens a frame,
- **other marker**: any marker the header does not name, and every marker of a file that is not an image scan.

Each marker kind has its own colour in the Kind column; photons are not coloured. Macro-time overflow records are not listed: tttrlib folds them into the macro times while it reads the file.

## Navigate and filter

A file holds millions of records, so the table shows one page.
- First, Prev, Next and Last move by a page.
- First record is the index of the first row, counted within the filtered selection.
- Rows is the page size (1 to 20000).
- Channel keeps only the records of one routing channel.
- Kind keeps every record, only the photons, only the markers, or one marker kind. It works together with Channel.

The Record column counts the filtered records and File idx keeps the position in the file.

## The table

Columns: Record, File idx, Kind, Channel, Micro time and Macro time in milliseconds. A header click sorts the page, a right click on a header chooses the columns.

## Copy rows

Copy visible puts the rows of the page on the clipboard as tab-separated text with a header line; the kind column holds the kind key (photon, pixel, line_start, line_stop, frame, other).

## Problems

- A detector is missing in the list of routing channels: it recorded no photon, or it has another number than you expect.
- An image cannot be built from a file without **line start** and **frame** records.
- The micro times fill only a part of the channels: normal when the laser period is shorter than the range of the electronics.

## Learn more

- Theory: [The photon container: one measurement, one file](/concepts/photon_container.md)
- Guide: [Reading the photons of a TTTR file](/guides/108_photon_table.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `photon_table` |
| Menu path | Tools → Photon data → **Photon Table** |
| Categories | Tools, Photon data, TTTR |
| Version | 1.0.0 |
| Surfaces | emtk |
| State namespace | `photon_table` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| First record | `first_index` | int |  | 0 … 1000000000000 (step 1) | Index of the first record shown, counted within the filtered selection. A value past the end is moved back so that the page stays full. |
| Rows | `rows_per_page` | int |  | 1 … 20000 (step 1) | Rows shown at once (1 to 20000). Large pages are fine; the table only draws what fits the window. |
| Channel | `channel_filter` | choice |  | choices: `channel_labels` | Show only the records of one routing channel. 'All channels' keeps the file's order. Choosing a channel goes back to its first record. |
| Kind | `kind_filter` | choice |  | choices: `kind_labels` | Show every record, only the photons, only the marker records, or one kind of marker (pixel, line start, line stop, frame, other) the file holds. Works together with the channel filter; choosing a kind goes back to its first record. |

## Source

- Plugin package: `chisurf/plugins/tttr/photon_table/`
- Manifest: {src}`chisurf/plugins/tttr/photon_table/manifest.json`
- UI spec: {src}`chisurf/plugins/tttr/photon_table/gui/photon_table_emtk.view.json`
