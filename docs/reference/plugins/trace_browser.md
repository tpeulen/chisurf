---
type: Plugin Reference
title: Trace Browser
description: Browse PTU/TTTR intensity traces from a folder, rate and annotate files, preview traces, and export selected traces.
resource: chisurf/plugins/tttr/trace_browser/
tags: [reference, plugins, trace-browser, spectroscopy, single-molecule]
anchor: plugin-trace_browser
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-trace_browser)=
# Trace Browser

**In ChiSurf:** [Spectroscopy → Single-Molecule → Trace Browser](chisurf:tool/trace_browser) · [load the example](chisurf:example/trace_browser) · [guided tour](chisurf:guide/trace_browser)

Look through a folder of single-molecule measurements: see the count rate of each photon file over time, rate and annotate it, and pass the good ones on.

## What goes in

Photon files (TTTR) that are not images, and a detector setup. [Load example](chisurf:example/trace_browser) brings some.

## Steps

1. Setup page: pick or define the detector setup (which routing channels and micro-time windows make which trace, and the file type, which also decides the listed extensions) and press Continue. When a setup was used before, the window opens straight on the browser page; Select setup goes back.
2. Pick photon streams in the **Input** table (the TTTR files of the Datasets workspace; files enter ChiSurf by dropping them on the ChiSurf window) and press **Use selected**: they are listed from their folder, which keeps the ratings and notes. Include subfolders also lists the files in nested folders. The .trash folder is never listed.
3. Click a row in the file table: its trace is drawn on the right, one line per detector plus their sum, with the histogram of the counts beside it. The first file is selected for you after every scan.
4. Rate a file from 0 to 3 (double click the Rating cell, type a whole number, press Enter), write a note in the Notes cell or in the Annotation box under the plot. Ratings and notes are saved beside the data in the folder's .trace_browser_meta.json. Filter shows only the files that pass a rating.
5. Bin window sets the width of a time bin in milliseconds; Y min and Y max set the y range of the plot (equal values fit the data).

## Selecting files

Click a row to select one file. Select all selects every listed file. Export, CSV, DOCX, Delete and the hand-offs act on the selected files.

- Export copies the selected files, unchanged, into a folder you choose.
- CSV writes the binned trace of each selected file (time, then one column per series) at the current bin window into a folder you choose.
- DOCX writes a Word report (name, folder, rating, annotation, trace picture of each file) into the opened folder. It needs the python-docx package; the button is greyed when that is not installed.
- Delete asks first, then moves the selected files and the files that share their name (a measurement's companion files) to the .trash folder of the opened folder. Nothing is deleted for good: move a file back by hand and rescan. The Delete key in the table does the same.
- **Intensity trace**, **Time windows** and **Open in ndX** open the first selected file in [Intensity trace](chisurf:tool/intensity_trace), [TTTR→Time-Window BIDs](chisurf:tool/tttr_time_windows) and ndX with the current bin window. **Open in ndX** first writes the burst table (in a folder next to the data, named after the file and the bin window) and then opens it.

## Speed

Precompute computes and caches the trace of every listed file in the background (Stop ends it); Precompute after scan does that after every scan. Clear caches deletes the cached traces of the folder.

## Results

The trace is counts per bin. Diffusing molecules give short peaks over a constant background; an immobilized molecule gives steps. A slow change of the background means drift or evaporation, single very high peaks are aggregates.

## Problems

- A detector draws a flat line: its channels or micro-time window do not match the file. Check the setup.
- A file is missing in the list: scan images are left out; use the [Image Browser](chisurf:tool/tttr_image_browser).

## Learn more

- Introduction: [Introduction to single-molecule burst analysis](/getting_started/intro_bursts.md)
- Theory: [Intensity traces: counting photons in time bins](/concepts/intensity_traces.md)
- Guide: [Binned photon traces (MCS)](/guides/22_binned_photon_traces.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `trace_browser` |
| Menu path | Spectroscopy → Single-Molecule → **Trace Browser** |
| Categories | Spectroscopy, Single-Molecule |
| Version | 2.0.0 |
| Surfaces | cli, emtk, services |
| State namespace | `trace_browser` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Precompute after scan | `precompute_after_scan` | bool |  | Run the precompute automatically after every scan of a folder. Switch it off for big folders if you only look at a few files. |
| Include subfolders | `include_subfolders` | bool |  | Also list the files in the sub-folders of the opened folder (the .trash folder is never listed). Switching it rescans the folder. |
| Folder | `folder_text` | str |  | The folder whose files are listed. It follows from the files chosen in the Input section. |
| Filter | `rating_filter` | choice | choices: `filter_label_list` | Show only the files whose rating passes: all, at least 1, 2 or 3 stars, or only unrated files. |
| Bin window (ms) | `window_ms` | float | 0.001 … 10000.0 (step 0.1) | Width of the time bins of the intensity trace in milliseconds. Changing it loads the trace of the selected file again. |
| Y min | `y_min` | float | -1000000000.0 … 1000000000000.0 (step 100.0) | Lower limit of the trace plot's y axis (counts per bin). Equal limits (0 and 0) show the range of the data. Entered the wrong way round with Y max, the two are swapped. |
| Y max | `y_max` | float | -1000000000.0 … 1000000000000.0 (step 100.0) | Upper limit of the trace plot's y axis (counts per bin). Equal limits show the range of the data. |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `trace_browser.files.list` | no | List TTTR trace files and metadata for a folder. |
| `trace_browser.metadata.get` | no | Load Trace Browser ratings and annotations. |
| `trace_browser.metadata.set` | no | Save Trace Browser ratings and annotations. |
| `trace_browser.traces.load` | no | Load binned trace data for preview. |
| `trace_browser.export.csv` | yes | Export selected traces as CSV files. |
| `trace_browser.contract.describe` | no | Return the Trace Browser RPC contract. |

## Source

- Plugin package: `chisurf/plugins/tttr/trace_browser/`
- Manifest: {src}`chisurf/plugins/tttr/trace_browser/manifest.json`
- UI spec: {src}`chisurf/plugins/tttr/trace_browser/gui/trace_browser.view.json`
