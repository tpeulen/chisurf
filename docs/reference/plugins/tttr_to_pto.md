---
type: Plugin Reference
title: ⇄ .pto
description: 'Convert between a vendor photon file (.ptu, .spc, .ht3, ...) and ChiSurf''s own .pto container, in either direction. Pick photon streams of the Datasets workspace: a vendor file is packed into a .pto beside it, a stream of a .pto unpacks the vendor file(s) it embeds back out. The source is kept and the result verified byte-for-byte before anything is ever deleted; what is written enters the workspace as children of what it came from. Packing is also offered as a one-time nag wherever a plugin loads a vendor file as the working measurement.'
resource: chisurf/plugins/core/tttr_to_pto/
tags: [reference, plugins, tttr-to-pto, file, data]
anchor: plugin-tttr_to_pto
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-tttr_to_pto)=
# ⇄ .pto

**In ChiSurf:** [File → Data → ⇄ .pto](chisurf:tool/tttr_to_pto) · [load the example](chisurf:example/tttr_to_pto) · [guided tour](chisurf:guide/tttr_to_pto)

Pack photon files of an instrument into a container (`.pto`), or get the original files out of a container.

## What goes in

Photon files, or a photon stream of a container, picked in the [Input table](chisurf:tool/tttr_to_pto#workspace_input_rows). [Load example](chisurf:example/tttr_to_pto) makes one.

## Steps

1. Pick the files and press **Use selected**. What you pick decides the direction:
   - a file of the instrument (`.ptu`, `.spc`, `.ht3`, …) is packed into a container beside it,
   - a stream of a container is unpacked into the files it was made from and the results it holds.
2. Read the [table](chisurf:tool/tttr_to_pto#conversion_table).

Files picked together become **one** container, in the order of their names, because a measurement stored in several files is one recording. Convert different measurements one after the other. The `.set` file of a Becker & Hickl measurement is taken along with its `.spc`; alone it is refused.

## Results

One row for each conversion, with its files and its state. **Verified** means that the photons in the container, or the unpacked files, were compared with the original by checksum and are identical. The source is never changed or deleted. [Clear history](chisurf:tool/tttr_to_pto#clear_history) empties the list and deletes no file.

## Problems

- *Failed* or *Rejected*: the reason is in the column **Result**.
- Not enough room: the container is about as large as the files.

## Learn more

- Theory: [File tools: operations on the container, not the measurement](/concepts/file_tools.md)
- Guide: [Handling TTTR files](/guides/12_handling_tttr_files.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `tttr_to_pto` |
| Menu path | File → Data → **⇄ .pto** |
| Categories | File, Data |
| Version | 1.0.0 |
| Surfaces | emtk |

## Parameters

This plugin's window is an EMTK app without declarative parameter sections: its controls are described in the plugin's guide. Any fit/model parameter it edits is defined in the [parameter glossary](../parameters.md).

## Source

- Plugin package: `chisurf/plugins/core/tttr_to_pto/`
- Manifest: {src}`chisurf/plugins/core/tttr_to_pto/manifest.json`
- UI spec: {src}`chisurf/plugins/core/tttr_to_pto/gui/tttr_to_pto_emtk.view.json`
