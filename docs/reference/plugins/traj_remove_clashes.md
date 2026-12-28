---
type: Plugin Reference
title: Remove Clashed
description: Remove frames containing steric clashes from trajectories.
resource: chisurf/plugins/traj/traj_remove_clashes/
tags: [reference, plugins, traj-remove-clashes, structure, trajectory]
anchor: plugin-traj_remove_clashes
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-traj_remove_clashes)=
# Remove Clashed

**In ChiSurf:** [Structure → Trajectory → Remove Clashed](chisurf:tool/traj_remove_clashes) · [load the example](chisurf:example/traj_remove_clashes) · [guided tour](chisurf:guide/traj_remove_clashes)

Keep only the frames of a trajectory in which no two selected atoms are closer than a minimum distance.

## What goes in

- **Trajectory**: a DCD file with the coordinates of all frames.
- **Topology**: the PDB file that names the atoms. A DCD holds coordinates only, and the order of the atoms must be the same in both.

[Load example](chisurf:example/traj_remove_clashes) uses 894 frames of T4 lysozyme.

## Steps

1. Choose **Trajectory** and **Topology**.
2. Set the [Atom selection](chisurf:tool/traj_remove_clashes#atom_selection), for example `name CA` or `name CA and resSeq 1 to 256`.
3. Set [Min. distance (Å)](chisurf:tool/traj_remove_clashes#min_distance). **Stride** reads every Nth frame.
4. Press **Save clash-free…** and choose the new file.

## Results

A new DCD with the frames that are left; the time of each frame in the source is written to a file beside it. The log says *Kept N of M frames*.

## Problems

- Most frames are gone: the minimum distance is too large. The test knows neither bonds nor the size of the atoms, so two bonded atoms count as a clash when their bond is shorter than the minimum. With all heavy atoms, 2 Å removes every frame.
- Use Cα atoms and a value below 3.8 Å, the distance of neighbouring Cα atoms.

## Learn more

- Introduction: [Introduction to structure and modelling](/getting_started/intro_structure.md)
- Theory: [Structure trajectories: superposition, RMSD, clashes and FRET along a trajectory](/concepts/structure_trajectories.md)
- Guide: [Trajectory tools: align, convert, filter, score and FRET a structure ensemble](/guides/81_trajectory_tools.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `traj_remove_clashes` |
| Menu path | Structure → Trajectory → **Remove Clashed** |
| Categories | Structure, Trajectory |
| Version | 1.0.0 |
| Surfaces | emtk |
| State namespace | `traj_remove_clashes` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Atom selection | `atom_selection` | text |  |  | mdtraj atom-selection expression. The listed atoms' pairwise distances are tested; a frame is dropped when any pair is closer than the minimum distance. |
| Stride | `stride` | int |  | 1 … 999999 | Read every Nth frame of the source trajectory. |
| Min. distance (Å) | `min_distance` | float |  | 0.0 … 100.0 (step 0.1) | Minimum allowed atom-atom distance in Ångström. Frames with any selected atom pair closer than this are removed. |

## Source

- Plugin package: `chisurf/plugins/traj/traj_remove_clashes/`
- Manifest: {src}`chisurf/plugins/traj/traj_remove_clashes/manifest.json`
- UI spec: {src}`chisurf/plugins/traj/traj_remove_clashes/remove_clashes.view.json`
