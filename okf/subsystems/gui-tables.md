---
type: Subsystem
title: Tables
description: Every table of a ChiSurf window is one emtk control with sorting, filtering, column hiding, bars and editing, declared as a section of a view.json.
resource: chisurf/emtk/views/
tags: [gui, emtk, autoform, table]
timestamp: '2026-12-29T00:00:00Z'
---

# What it is

A table is declared in a `view.json`, not drawn by hand. Two sections exist, and both are the same
control (`emtk/widgets/data_table.py`: `DataTable`, bound to a model by `TableBinding`):

- **`table`**: a few fixed rows (settings, a list of parameters).
- **`data_table`**: rows of data.

The section names what the model provides: `source` (the rows), `columns` or `columns_source`
(columns known only at run time), `selected_call`, `edited_call`, `delete_call`, `context_menu`. The
options and the rules for the height are in [GUI & AutoForm](/subsystems/gui-autoform.md); what a
window may ask for is in [ui_contracts](../../docs/development/ui_contracts.md).

# Rules

- **Rows are addressed by source index.** A filter and a sort change the order of the display only.
  `selected_call` gets the row, `on_select` the index in the source, never the position on the screen.
- **`row_key` names the column that identifies a row.** With it the selection stays on its row when
  the list is read again. Without it the index is used, and a new row above moves the selection.
- **Large data go through a `TableModel`**: the table asks for the cells it draws and nothing else. A
  model raises `revision` when its rows change.
- **A missing control goes into emtk**, with a test, not into a plugin.

# Related

* [GUI & AutoForm](/subsystems/gui-autoform.md)
* [Columnar store](/subsystems/columnar-store.md)
* [Parameters](/subsystems/parameters.md)
