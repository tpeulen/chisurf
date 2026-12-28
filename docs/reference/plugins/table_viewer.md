---
type: Plugin Reference
title: Table Viewer
description: Inspect a dataset's numeric columns, a stored table, or an exported Burst IDs selection with its provenance.
resource: chisurf/plugins/core/table_viewer/
tags: [reference, plugins, table-viewer, file, data]
anchor: plugin-table_viewer
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-table_viewer)=
# Table Viewer

**In ChiSurf:** [File → Data → Table Viewer](chisurf:tool/table_viewer) · [load the example](chisurf:example/table_viewer) · [guided tour](chisurf:guide/table_viewer)

Look at the numbers behind a dataset: a burst table, a decay or correlation curve, a histogram, a trace or an exported selection of bursts.

## Steps

Choose the dataset in **Datasets** and open it here (right
click → *Open in… → Table Viewer*), or open the viewer first and pick a dataset. Every dataset gets
its own tab; hover the tab to see where the data come from.

## Reading a table

- **Filter** – type a word or number to see only the rows that contain it.
- Click a column title to sort; click again for the reverse order.
- Right click a column title to choose which columns are shown. A burst table can have more than a
  hundred.
- Right click a tab to close the tabs to its left or right.
- The line above the table gives the name, the source and the number of rows.

A selection of bursts exported from ndX opens as a list of *Field* and *Value*: first the cuts and
the files it was made from, then one line per burst with its first and last photon.

## Changing a value

Double click a cell, type, press Enter. This changes only the copy in the viewer: the status line
says *edited locally; not saved*. Nothing is written until you press one of these:

- **Save edited copy…** – writes a new CSV file, and beside it `….csv.provenance.json` with every
  change (row, column, old and new value). Existing files are never replaced.
- **Save in project** – for a table stored in a measurement file (`.pto`): adds the edited table as a
  new result next to the original, linked to it, and lists it in **Datasets**. The original table is
  not changed. If the file changed since the table was opened, open the table again first.

A burst selection cannot be changed.

## Problems

- The table is empty: a **Filter** is still set.
- A changed value in ChiSurf has no effect: the viewer changes a copy. Read the saved copy as a new dataset.

## Learn more

- Guide: [Exporting burst data](/guides/34_exporting_burst_data.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `table_viewer` |
| Menu path | File → Data → **Table Viewer** |
| Categories | File, Data |
| Version | 1.0.0 |
| Surfaces | emtk |

## Parameters

This plugin's window is an EMTK app without declarative parameter sections: its controls are described in the plugin's guide. Any fit/model parameter it edits is defined in the [parameter glossary](../parameters.md).

## Source

- Plugin package: `chisurf/plugins/core/table_viewer/`
- Manifest: {src}`chisurf/plugins/core/table_viewer/manifest.json`
