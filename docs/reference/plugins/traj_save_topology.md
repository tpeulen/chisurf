---
type: Plugin Reference
title: Save Topol
description: Save topology or first-frame structure files from trajectories.
resource: chisurf/plugins/traj/traj_save_topology/
tags: [reference, plugins, traj-save-topology, structure, trajectory]
anchor: plugin-traj_save_topology
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-traj_save_topology)=
# Save Topol

**In ChiSurf:** [Structure → Trajectory → Save Topol](chisurf:tool/traj_save_topology) · [load the example](chisurf:example/traj_save_topology) · [guided tour](chisurf:guide/traj_save_topology)

Write the first frame of a trajectory as a PDB file, with the atom names of the topology and the coordinates of the trajectory.

## What goes in

- **Trajectory** — the DCD to read. Drop it on the window or press **…**.
- **Topology** — the PDB that names the atoms. A DCD stores coordinates
  only, so it cannot be read without one. A dropped `.pdb`, `.cif` or
  `.ent` goes here, a `.dcd` into Trajectory.

## Steps

1. Choose [Trajectory](chisurf:tool/traj_save_topology#trajectory) and [Topology](chisurf:tool/traj_save_topology#topology), or press [Load example](chisurf:example/traj_save_topology).
2. Press [Save topology…](chisurf:tool/traj_save_topology#save) and choose the file. The log says what was read and written.

## Results

A PDB file holds three decimals, so a coordinate differs from the trajectory by at most 0.0005 Å.

Most programs expect the starting structure next to a trajectory. Since the
topology is needed to read the DCD at all, the PDB written here is in
practice the first frame of the run in that topology's atom order.

## The other trajectory tools

A trajectory is usually prepared in this order: [Align](chisurf:tool/traj_align) to the first frame, [Remove Clashed](chisurf:tool/traj_remove_clashes) for frames that cannot exist, then [FRET](chisurf:tool/traj_fret) for the distance, the orientation factor and the transfer rate of each frame.

## Learn more

- Introduction: [Introduction to structure and modelling](/getting_started/intro_structure.md)
- Theory: [Structure trajectories: superposition, RMSD, clashes and FRET along a trajectory](/concepts/structure_trajectories.md)
- Guide: [Trajectory tools: align, convert, filter, score and FRET a structure ensemble](/guides/81_trajectory_tools.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `traj_save_topology` |
| Menu path | Structure → Trajectory → **Save Topol** |
| Categories | Structure, Trajectory |
| Version | 1.0.0 |
| Surfaces | emtk |
| State namespace | `traj_save_topology` |

## Parameters

This plugin's window is an EMTK app without declarative parameter sections: its controls are described in the plugin's guide. Any fit/model parameter it edits is defined in the [parameter glossary](../parameters.md).

## Source

- Plugin package: `chisurf/plugins/traj/traj_save_topology/`
- Manifest: {src}`chisurf/plugins/traj/traj_save_topology/manifest.json`
- UI spec: {src}`chisurf/plugins/traj/traj_save_topology/save_topology.view.json`
