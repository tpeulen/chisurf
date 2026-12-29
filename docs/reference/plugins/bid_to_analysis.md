---
type: Plugin Reference
title: BID→Analysis
description: 'Turn burst-ID files (first/last photon index per burst) into burst tables of the matching TTTR measurement: a bursts table in its .pto, or a legacy .bur + .mti, SL5 mask or HDF5 table. Scriptable as convert_bid_file(path).'
resource: chisurf/plugins/burst/bid_to_analysis/
tags: [reference, plugins, bid-to-analysis, file, data]
anchor: plugin-bid_to_analysis
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-bid_to_analysis)=
# BID→Analysis

**In ChiSurf:** [File → Data → BID→Analysis](chisurf:tool/bid_to_analysis) · [load the example](chisurf:example/bid_to_analysis) · [guided tour](chisurf:guide/bid_to_analysis)

Turn a list of bursts from another program into a burst table that the burst tools of ChiSurf can use.

## What goes in

- Photon files (TTTR) from the **Input** section.
- For each one a burst list with the same name beside it: `m000.spc` takes `m000.bid`, `m000.bst` or `m000.txt`. It has two columns of whole numbers, the first and the last photon of each burst, both included.

[Load example](chisurf:example/bid_to_analysis) makes a simulated measurement with six bursts and its list.

## Steps

1. Define detectors and excitation windows in **Detector setup**. The number of photons per detector is counted with them.
2. Pick the photon files and press **Use selected**. A file without a list is named and left out.
3. Press [Process](chisurf:tool/bid_to_analysis#process). **Cancel** finishes the current file and stops the rest.

## Results

The container of the measurement in the project gets a table `bursts` with one row for each line of the list; the original list is kept beside it. The bursts appear under the photon file in the Datasets. Photon files and lists are not changed.

In the example, each of the six bursts has exactly *last − first + 1* photons. Check this for one burst of your own file: a difference of one means that the other program does not count the last photon.

## Problems

- Zero photons in one detector: the setup names another routing channel than the file.
- To write the folders and files that older programs read, use [Burst folder export](chisurf:tool/burst_folder_export).

## Learn more

- Introduction: [Introduction to single-molecule burst analysis](/getting_started/intro_bursts.md)
- Theory: [Single-molecule FRET: burst analysis (E, S, corrections)](/concepts/smfret_bursts.md)
- Guide: [Exporting burst data](/guides/34_exporting_burst_data.md)
- Guide: [Intensity traces and file tools](/guides/74_intensity_traces_and_file_tools.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `bid_to_analysis` |
| Menu path | File → Data → **BID→Analysis** |
| Categories | File, Data |
| Version | 1.0.0 |
| Surfaces | emtk |

## Parameters

This plugin's window is an EMTK app without declarative parameter sections: its controls are described in the plugin's guide. Any fit/model parameter it edits is defined in the [parameter glossary](../parameters.md).

## Source

- Plugin package: `chisurf/plugins/burst/bid_to_analysis/`
- Manifest: {src}`chisurf/plugins/burst/bid_to_analysis/manifest.json`
- UI spec: {src}`chisurf/plugins/burst/bid_to_analysis/gui/windows.view.json`
