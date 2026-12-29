---
type: Plugin Reference
title: PTO Inspector
description: 'Inspect a .pto photon container: every object in it, the provenance graph that says how each came to be, the payload as a table or a curve, and the settings that are the recipe. Double-click a step to open the tool that performs it.'
resource: chisurf/plugins/core/pto_inspector/
tags: [reference, plugins, pto-inspector, file, data]
anchor: plugin-pto_inspector
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-pto_inspector)=
# PTO Inspector

**In ChiSurf:** [File → Data → PTO Inspector](chisurf:tool/pto_inspector) · [load the example](chisurf:example/pto_inspector) · [guided tour](chisurf:guide/pto_inspector)

See what a container (`.pto`) holds: the photons, every result computed from them, and with which settings. Nothing in the container is changed.

## Steps

1. [Open a container](chisurf:tool/pto_inspector#open), or press [Load example](chisurf:example/pto_inspector).
2. Select an entry in the list of [Objects](chisurf:tool/pto_inspector#Objects).
3. Look at its [numbers](chisurf:tool/pto_inspector#Data), its settings under [Details](chisurf:tool/pto_inspector#Details) and where it came from under [Provenance](chisurf:tool/pto_inspector#Provenance).
4. **Export** writes a table as CSV. [Open tool](chisurf:tool/pto_inspector#Open%20tool) opens the tool that made it.
5. Press [Verify](chisurf:tool/pto_inspector#Verify) before you delete the original files.

## What a container is

A .pto is one measurement in one file. The instrument file goes in byte for byte and is never decoded into a second copy beside itself; every result computed from it (a burst table, a decay, a correlation, a fit) is written beside it as an artifact, together with the operation and the settings that produced it. This window reads that back. It writes nothing into the container; Export legacy is the one way out to the old folder layout.

## Open a container

Select a photon stream or a burst run in the **Input** section and press **Use selected**. The section lists the Datasets workspace, where files dropped on the ChiSurf window land; a stream or run of a .pto opens that container. A vendor photon file (.ptu, .spc, .ht3, ...) picked here is offered for packing into a new container in a folder you choose; the source file is kept and an existing container is never overwritten. Reload reads the file again, picking up anything written since.

## Results

The Objects list has one row per object, in the order it was written. Kind is an artifact kind from the dictionary, Operation the operation that produced it (empty means carried, not computed), Grain says what one row is. Nothing in a container is joined by position: when two tables relate, the relation is a declared key, shown in the details.

## How it got there

The Provenance graph shows the instrument file on the left and the last result on the right; every arrow is a recorded derivation. A node with two incoming arrows has two parents. Alt-drag pans, the wheel zooms, Fit graph frames everything.

## What the numbers are

Data shows a table payload with the unit each column states. A curve (decay, correlation, anisotropy, IRF, model, residual) is drawn in Curve with the axis units and scale taken from the stored columns.

## What exactly was recorded

Details lists everything recorded about the selected object, including the settings: their hash is the identity of the run. Lineage is the path back to the primary data, Parameters the settings alone, Text a README or metadata payload.

## Open tool and Export

Open tool (or a double-click on a graph node or a row) looks the selected object's operation up in the installed tools and opens the matching window on this file. A step no installed tool claims says so. Export writes a table as CSV, or extracts any other payload as it is.

## Export legacy

Export legacy… unpacks every run into the Seidel/Margarita burst folder you choose: bi4_bur/<stem>.bur for each burst run, beside one <ending>4/<stem>.<ending> companion per analysis (bv4, 2c4, bg4/br4/by4, bh4, td4, bf4). Each companion has one row per burst of the measurement; a burst the analysis skipped is a row of zeros, never a missing row, because the folder is merged by position. A result that cannot be placed on the burst grid is refused, not guessed. From a terminal: `csc csg_pto_inspect export-legacy m000.pto out_folder`.

## Problems

- **Verify** compares every part with its checksum. If one differs, the file was damaged: use another copy.
- *No tool claims this step*: the result came from a script or from a tool that is not installed. Its numbers can still be read and exported.

## Learn more

- Theory: [The photon container: one measurement, one file](/concepts/photon_container.md)
- Guide: [Inspecting a container: what is in a `.pto`, and how it got there](/guides/63_pto_inspector.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `pto_inspector` |
| Menu path | File → Data → **PTO Inspector** |
| Categories | File, Data |
| Version | 1.0.0 |
| Surfaces | cli, emtk |
| State namespace | `pto_inspector` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Container | `filename` | data_source |  | The .pto to inspect — one measurement in one file: the instrument data verbatim, and every result computed from it beside it. Dropping a vendor photon file offers to pack it into a container first. |
| Legacy folder | `export_legacy_folder` | data_source |  | Folder that receives the Seidel/Margarita layout: bi4_bur/*.bur beside one &lt;ending>4/ companion directory per analysis. |

## Source

- Plugin package: `chisurf/plugins/core/pto_inspector/`
- Manifest: {src}`chisurf/plugins/core/pto_inspector/manifest.json`
- UI spec: {src}`chisurf/plugins/core/pto_inspector/gui/pto.view.json`
