---
type: Plugin Reference
title: TTTR Inspector
description: 'Inspect any TTTR file tttrlib reads (PTU, HT3, SPC, Photon-HDF5): the photon table -- first events with routing channel, macro and micro time -- and the header tags as an editable table. Edited headers save into a new PTU file, the only container that keeps arbitrary tags, with the photons copied unchanged.'
resource: chisurf/plugins/tttr/tttr_header_edit/
tags: [reference, plugins, tttr-header-edit, file, data]
anchor: plugin-tttr_header_edit
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-tttr_header_edit)=
# TTTR Inspector

**In ChiSurf:** [File → Data → TTTR Inspector](chisurf:tool/tttr_header_edit) · [load the example](chisurf:example/tttr_header_edit) · [guided tour](chisurf:guide/tttr_header_edit)

Read the header of a photon file (TTTR), look at its first photons, correct wrong header entries and save a corrected copy.

## What goes in

One photon file or one photon stream of a container, from the **Input** table. [Load example](chisurf:example/tttr_header_edit) writes a small PTU file and reads it.

## Steps

1. Pick a file in the [Input table](chisurf:tool/tttr_header_edit#workspace_input_rows) and press **Use selected**.
2. **Photons** lists the first events: routing channel, macro time, micro time.
3. **Header tags** lists the entries of the header. Edit name, type, value or index in the table, remove a row, or press [Add](chisurf:tool/tttr_header_edit#add).
4. Press [Save as PTU](chisurf:tool/tttr_header_edit#save) and choose a new file name.

## Results

The copy holds all photons unchanged and the edited header. Files of other formats are saved as PTU, because they cannot hold free header entries. The original file is never overwritten.

| Type | How to enter the value |
|---|---|
| Float8 | A number. PTU stores times in **seconds**: 25 ns is 2.5e-8. |
| Float8Array | A list, for example [1.0, 2.0] |
| Bool | true or false, 1 or 0 |
| DateTime | The day number of the PTU format |

The index -1 marks an entry that is not part of a list. Entries of an unknown type are kept as they are.

## Problems

- An invalid entry stays in the table, marked, and blocks saving until it is corrected. **JSON** shows the last valid header.
- The resolution of macro and micro time are header entries too. A wrong value scales every lifetime and every diffusion time of all later analyses. Change them only if you know that the instrument wrote them wrongly.

## Learn more

- Theory: [File tools: operations on the container, not the measurement](/concepts/file_tools.md)
- Guide: [Handling TTTR files](/guides/12_handling_tttr_files.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `tttr_header_edit` |
| Menu path | File → Data → **TTTR Inspector** |
| Categories | File, Data |
| Version | 1.0.0 |
| Surfaces | emtk, script |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| json_text | `json_text` | text |  |  | Live JSON view of the full TTTR header with the edited tags. |

## Source

- Plugin package: `chisurf/plugins/tttr/tttr_header_edit/`
- Manifest: {src}`chisurf/plugins/tttr/tttr_header_edit/manifest.json`
- UI spec: {src}`chisurf/plugins/tttr/tttr_header_edit/gui/header.view.json`
