---
type: Plugin Reference
title: Legacy Export
description: 'The dedicated way out of the .pto world: unpack a container into the Seidel/Margarita legacy burst folder (bi4_bur/*.bur plus one companion directory per analysis), and write the five ALEX-Suite CSVs from a container run. The workflow tools read and write .pto only; legacy formats are reached from here.'
resource: chisurf/plugins/core/legacy_export/
tags: [reference, plugins, legacy-export, file, data]
anchor: plugin-legacy_export
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-legacy_export)=
# Legacy Export

**In ChiSurf:** [File → Data → Legacy Export](chisurf:tool/legacy_export) · [load the example](chisurf:example/legacy_export) · [guided tour](chisurf:guide/legacy_export)

Write the results of a container (`.pto`) in the file layouts that older programs read: the Seidel burst folder and the CSV files of ALEX-Suite.

## What goes in

A container with at least one burst search. [Load example](chisurf:example/legacy_export) opens one with 12 known bursts and a burst variance analysis.

## Steps

1. Press **Open…** or drop a container on the window.
2. Read the [table](chisurf:tool/legacy_export#plan): one row for each analysis, with the ending of the file it becomes. A dash means that the old layout has no place for it; it is left out.
3. Set the [Output folder](chisurf:tool/legacy_export#out_folder).
4. Press [Export burst folder](chisurf:tool/legacy_export#export).
5. For ALEX-Suite, choose the [Run](chisurf:tool/legacy_export#alex_run) of the burst search, enter sample and buffer, tick the parts and press [Write ALEX-Suite CSVs](chisurf:tool/legacy_export#write_alex).

On the command line: `csc legacy-export plan`, `burst-folder` or `alex-csvs`.

## Results

`bi4_bur/<name>.bur` holds the bursts; every other analysis is a second table with one row for each burst, for example `bv4/<name>.bv4` for the burst variance. The rows belong together by their position only.

## Problems

- A zero in one of these tables can mean "not computed": the layout has no sign for a missing value. The container has it.
- Text columns, the history of the analysis and older runs are not exported. Keep the container; it is the record.
- The ALEX-Suite files carry standard thresholds, no corrections and no fitted curves.

## Learn more

- Introduction: [Introduction to single-molecule burst analysis](/getting_started/intro_bursts.md)
- Theory: [Legacy export: the burst folder and the ALEX-Suite CSVs as views of a container](/concepts/legacy_export.md)
- Guide: [Exporting burst data](/guides/34_exporting_burst_data.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `legacy_export` |
| Menu path | File → Data → **Legacy Export** |
| Categories | File, Data |
| Version | 1.0.0 |
| Surfaces | cli, emtk |

## Parameters

This plugin's window is an EMTK app without declarative parameter sections: its controls are described in the plugin's guide. Any fit/model parameter it edits is defined in the [parameter glossary](../parameters.md).

## Source

- Plugin package: `chisurf/plugins/core/legacy_export/`
- Manifest: {src}`chisurf/plugins/core/legacy_export/manifest.json`
