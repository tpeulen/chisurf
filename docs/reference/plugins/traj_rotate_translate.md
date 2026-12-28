---
type: Plugin Reference
title: Rotate/Translate
description: Apply rigid-body rotation and translation to trajectories.
resource: chisurf/plugins/traj/traj_rotate_translate/
tags: [reference, plugins, traj-rotate-translate, structure, trajectory]
anchor: plugin-traj_rotate_translate
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-traj_rotate_translate)=
# Rotate/Translate

**In ChiSurf:** [Structure → Trajectory → Rotate/Translate](chisurf:tool/traj_rotate_translate) · [load the example](chisurf:example/traj_rotate_translate) · [guided tour](chisurf:guide/traj_rotate_translate)

Move every frame of a trajectory by the same rotation and shift, for example into the position of a reference structure.

## What goes in

- **Trajectory**: a DCD file with the coordinates of all frames.
- **Topology**: the PDB file that names the atoms. A DCD holds coordinates only, and the order of the atoms must be the same in both.

## Steps

1. Choose **Trajectory** and **Topology**, or press [Load example](chisurf:example/traj_rotate_translate).
2. Enter the [Rotation matrix](chisurf:tool/traj_rotate_translate#rotation_matrix) R and [Translation (Å)](chisurf:tool/traj_rotate_translate#translation) t.
3. Press **Save rotated/translated…** and choose the new file.

## Results

Each atom moves from x to R·x + t: first the rotation, then the shift. Example: R = ((0, −1, 0), (1, 0, 0), (0, 0, 1)), a turn by 90° about z, with 10 Å along x moves (x, y, z) to (10 − y, x, z). The times of the frames are kept.

## Problems

- *Not a rotation* below the matrix: the numbers would stretch, shear or mirror the molecule. The file is still written; check the matrix.
- The result is in the wrong place: many programs give the rotation about the centre of the molecule. Here it is about the origin.

## Learn more

- Introduction: [Introduction to structure and modelling](/getting_started/intro_structure.md)
- Theory: [Structure trajectories: superposition, RMSD, clashes and FRET along a trajectory](/concepts/structure_trajectories.md)
- Guide: [Trajectory tools: align, convert, filter, score and FRET a structure ensemble](/guides/81_trajectory_tools.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `traj_rotate_translate` |
| Menu path | Structure → Trajectory → **Rotate/Translate** |
| Categories | Structure, Trajectory |
| Version | 1.0.0 |
| Surfaces | emtk |
| State namespace | `traj_rotate_translate` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Stride | `stride` | int |  | 1 … 999999 | Read every Nth frame of the source trajectory. |

## Source

- Plugin package: `chisurf/plugins/traj/traj_rotate_translate/`
- Manifest: {src}`chisurf/plugins/traj/traj_rotate_translate/manifest.json`
- UI spec: {src}`chisurf/plugins/traj/traj_rotate_translate/rotate_translate.view.json`
