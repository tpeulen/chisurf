---
type: Plugin Reference
title: Align
description: Align molecular dynamics trajectories to a reference frame or structure.
resource: chisurf/plugins/traj/traj_align/
tags: [reference, plugins, traj-align, structure, trajectory]
anchor: plugin-traj_align
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-traj_align)=
# Align

**In ChiSurf:** [Structure → Trajectory → Align](chisurf:tool/traj_align) · [load the example](chisurf:example/traj_align) · [guided tour](chisurf:guide/traj_align)

Superpose every frame of a trajectory on its first frame, so that only the motion inside the molecule is left.

## What goes in

- **Trajectory**: a DCD file with the coordinates of all frames.
- **Topology**: the PDB file that names the atoms. A DCD holds coordinates only, and the order of the atoms must be the same in both.

[Load example](chisurf:example/traj_align) uses 894 frames of T4 lysozyme.

## Steps

1. Choose **Trajectory** and **Topology**, or drop the files on the window.
2. Enter in **Atom selection** the atoms that are superposed, as numbers separated by commas (the first atom is 0). An empty field takes all atoms.
3. **Stride** reads every Nth frame.
4. Press **Save aligned…** and choose the new file.

## Results

A new DCD in which every frame is rotated and shifted for the smallest distance of the chosen atoms from the first frame (least squares). The time of each frame is kept. Superpose on the domain that you regard as fixed; the motion of the others then shows relative to it.

You need this before you compare frames (RMSD, fluctuations, a film). Distances inside the molecule, and so FRET, do not change.

## Problems

- An entry that is not an atom number stops the run with a message; nothing is left out silently.
- The molecule looks torn apart: the topology belongs to another file or has another order of atoms.

## Learn more

- Introduction: [Introduction to structure and modelling](/getting_started/intro_structure.md)
- Theory: [Structure trajectories: superposition, RMSD, clashes and FRET along a trajectory](/concepts/structure_trajectories.md)
- Guide: [Trajectory tools: align, convert, filter, score and FRET a structure ensemble](/guides/81_trajectory_tools.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `traj_align` |
| Menu path | Structure → Trajectory → **Align** |
| Categories | Structure, Trajectory |
| Version | 1.0.0 |
| Surfaces | emtk |
| State namespace | `traj_align` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Atom selection | `atom_selection` | text |  |  | Comma-separated atom ids used as the reference set for the superposition. Leave empty to align on all atoms. |
| Stride | `stride` | int |  | 1 … 999999 | Read every Nth frame of the source trajectory. |

## Source

- Plugin package: `chisurf/plugins/traj/traj_align/`
- Manifest: {src}`chisurf/plugins/traj/traj_align/manifest.json`
- UI spec: {src}`chisurf/plugins/traj/traj_align/align_trajectory.view.json`
