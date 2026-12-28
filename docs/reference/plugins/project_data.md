---
type: Plugin Reference
title: Project data
description: 'The data files a project links instead of copying: which are found, which are missing or changed, where a moved original is now (search a folder by name, confirm by checksum, or point at the file), and Make self-contained, which stores every linked file inside the project so it needs no other file -- before sharing or depositing it.'
resource: chisurf/plugins/core/project_data/
tags: [reference, plugins, project-data, file, data]
anchor: plugin-project_data
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-project_data)=
# Project data

**In ChiSurf:** [File → Data → Project data](chisurf:tool/project_data) · [load the example](chisurf:example/project_data) · [guided tour](chisurf:guide/project_data)

See which data files a project needs, find files that were moved, and store all of them inside the project before you give it to someone else.

A project **links** its large data files (photon streams, images, burst containers) instead of copying
them: it records where each file is, its size and its SHA-256 checksum. The project stays small and never
duplicates a measurement. This window lists those links, finds files that were moved, and stores them all
inside the project when it has to travel alone.

## Steps

1. The table lists every linked dataset of the open project: **found**, **embedded** (stored inside the
   project), **missing**, **size changed** or **content changed**, and where its file is or was. Opening a
   project compares sizes only; **Check checksums** reads every file and compares its checksum too.
2. To find a moved file, select it and press **Search in folder…**: every file below the chosen folder with
   the same name is listed, those with the recorded size first. **Use candidate** checks the chosen one's
   checksum and links the dataset to it. **Replace with…** points at a file directly (a renamed original).
3. A file whose size or checksum differs is refused. **Use anyway** accepts it and records its checksum --
   only for a file you know is the right data although it changed.
4. **Make self-contained** stores every linked file inside the project at its next save; missing files must
   be located first. The project then needs no other file: share it, archive it, deposit it. A Zenodo
   deposit refuses a project that is not self-contained unless you override it explicitly.

Right-click a dataset in the Datasets panel to embed it alone, or to write an embedded file back out and
link it again. **Add as** on the Read data page decides how read or dropped files enter the project.

## Problems

A file that was replaced with **Use anyway** is not the file earlier results were computed from; recompute
them. Embedding makes the project as large as its data.

## Learn more

- Theory: [The photon container: one measurement, one file](/concepts/photon_container.md)
- Guide: [Linked data in a project — find moved files, make a project self-contained](/guides/114_project_data.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `project_data` |
| Menu path | File → Data → **Project data** |
| Categories | File, Data |
| Version | 1.0.0 |
| Surfaces | emtk |

## Parameters

This plugin's window is an EMTK app without declarative parameter sections: its controls are described in the plugin's guide. Any fit/model parameter it edits is defined in the [parameter glossary](../parameters.md).

## Source

- Plugin package: `chisurf/plugins/core/project_data/`
- Manifest: {src}`chisurf/plugins/core/project_data/manifest.json`
- UI spec: {src}`chisurf/plugins/core/project_data/gui/project_data.view.json`
