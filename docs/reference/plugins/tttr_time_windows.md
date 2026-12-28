---
type: Plugin Reference
title: TTTR→Time-Window BIDs
description: Split photon streams of the workspace into fixed-duration time windows, stored as a burst run in each measurement's container (the run appears in the workspace under its stream).
resource: chisurf/plugins/tttr/tttr_time_windows/
tags: [reference, plugins, tttr-time-windows, file, data]
anchor: plugin-tttr_time_windows
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-tttr_time_windows)=
# TTTR→Time-Window BIDs

**In ChiSurf:** [File → Data → TTTR→Time-Window BIDs](chisurf:tool/tttr_time_windows) · [load the example](chisurf:example/tttr_time_windows) · [guided tour](chisurf:guide/tttr_time_windows)

Cut a photon stream into equal pieces of time and store them like bursts, so that every burst tool can analyse the measurement piece by piece. This is useful for immobilized molecules, for solutions, and for changes over time.

## What goes in

Photon files or streams of a container from the [Input table](chisurf:tool/tttr_time_windows#workspace_input_rows). [Load example](chisurf:example/tttr_time_windows) brings one.

## Steps

1. Pick the streams and press **Use selected**. Click one in the list to see its count rate over time.
2. Set the [duration](chisurf:tool/tttr_time_windows#time_window) of a window in ms.
3. Check the [preview](chisurf:tool/tttr_time_windows#preview). Dashed lines mark the borders; more than 300 of them are not drawn.
4. Press [Process](chisurf:tool/tttr_time_windows#process).

An **output folder** is needed only for a file that has no container yet; without one the container is made beside the file.

## Results

The container of the measurement gets a run with the name of the duration, for example `time_window 10 ms`, that lists the first and the last photon of each window. It appears in the Datasets under its stream. The log gives the number of windows for each file.

## Problems

- Choose the duration by the number of photons: at 10 kHz, a window of 10 ms holds 100 photons. Below about 50, FRET efficiencies and lifetimes are dominated by noise.
- These are not bursts: most windows of a diluted sample hold background only.

## Learn more

- Theory: [File tools: operations on the container, not the measurement](/concepts/file_tools.md)
- Guide: [Handling TTTR files](/guides/12_handling_tttr_files.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `tttr_time_windows` |
| Menu path | File → Data → **TTTR→Time-Window BIDs** |
| Categories | File, Data |
| Version | 2.0.0 |
| Surfaces | cli, emtk, services |
| State namespace | `tttr_time_windows` |

## Parameters

This plugin's window is an EMTK app without declarative parameter sections: its controls are described in the plugin's guide. Any fit/model parameter it edits is defined in the [parameter glossary](../parameters.md).

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `tttr_time_windows.jobs.analyze_files` | yes | Split TTTR files into fixed-duration time-window BIDs. |
| `tttr_time_windows.contract.describe` | no | Return the Time Window Bins workflow contract. |

## Source

- Plugin package: `chisurf/plugins/tttr/tttr_time_windows/`
- Manifest: {src}`chisurf/plugins/tttr/tttr_time_windows/manifest.json`
- UI spec: {src}`chisurf/plugins/tttr/tttr_time_windows/gui/window.view.json`
