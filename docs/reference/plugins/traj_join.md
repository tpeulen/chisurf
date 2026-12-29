---
type: Plugin Reference
title: Join
description: Join or stack molecular dynamics trajectories.
resource: chisurf/plugins/traj/traj_join/
tags: [reference, plugins, traj-join, structure, trajectory]
anchor: plugin-traj_join
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-traj_join)=
# Join

**In ChiSurf:** [Structure → Trajectory → Join](chisurf:tool/traj_join) · [load the example](chisurf:example/traj_join) · [guided tour](chisurf:guide/traj_join)

Write two trajectories into one file, one after the other or side by side.

## What goes in

- **Trajectory 1** and **Trajectory 2**: two DCD files.
- **Topology**: the PDB file that names the atoms of both.

## Steps

1. Choose the files, or press [Load example](chisurf:example/traj_join).
2. Choose the [Join mode](chisurf:tool/traj_join#join_mode).
   - **By time (append frames)** writes all frames of trajectory 1, then all of trajectory 2. Both need the same atoms.
   - **By atoms (stack)** puts frame 1 of both together as one system, then frame 2, and so on. Both need the same number of frames.
3. **Reverse trajectory 1** and **Reverse trajectory 2** write the last frame first. A trajectory joined with itself reversed runs forward and back.
4. Press **Save joined…** and choose the new file.

## Results

The log gives the number of frames and atoms written. After **By atoms (stack)** you need a topology of the combined system to read the file.

## Problems

- Different atoms (*By time*) or different numbers of frames (*By atoms*) stop the run with a message.
- Not enough memory: both files are read whole. **Chunk size** limits only the copy made while writing.

## Learn more

- Introduction: [Introduction to structure and modelling](/getting_started/intro_structure.md)
- Theory: [Structure trajectories: superposition, RMSD, clashes and FRET along a trajectory](/concepts/structure_trajectories.md)
- Guide: [Trajectory tools: align, convert, filter, score and FRET a structure ensemble](/guides/81_trajectory_tools.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `traj_join` |
| Menu path | Structure → Trajectory → **Join** |
| Categories | Structure, Trajectory |
| Version | 1.0.0 |
| Surfaces | emtk |
| State namespace | `traj_join` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Join mode | `join_mode` | choice | choices: By time (append frames) (`time`), By atoms (stack) (`atoms`) | By time joins the trajectories along the frame axis (same topology, frames appended). By atoms stacks the trajectories along the atom axis (same number of frames, topologies merged). |
| Reverse trajectory 1 | `reverse_traj_1` | bool |  | Reverse trajectory 1 in time (last frame first) before joining. |
| Reverse trajectory 2 | `reverse_traj_2` | bool |  | Reverse trajectory 2 in time (last frame first) before joining. |
| Chunk size | `chunk_size` | int | 1 … 9999999 | Frames written per block. The inputs are read whole; the block bounds the copy the join makes. |

## Source

- Plugin package: `chisurf/plugins/traj/traj_join/`
- Manifest: {src}`chisurf/plugins/traj/traj_join/manifest.json`
- UI spec: {src}`chisurf/plugins/traj/traj_join/join_trajectories.view.json`
