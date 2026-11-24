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

Inspect a dataset's numeric columns, a stored table, or an exported Burst IDs selection with its provenance.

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
