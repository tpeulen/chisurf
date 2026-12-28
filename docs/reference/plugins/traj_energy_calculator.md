---
type: Plugin Reference
title: Energy Calculator
description: Calculate potential energy components for structures and trajectories.
resource: chisurf/plugins/traj/potential_energy/
tags: [reference, plugins, traj-energy-calculator, structure, trajectory]
anchor: plugin-traj_energy_calculator
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-traj_energy_calculator)=
# Energy Calculator

**In ChiSurf:** [Structure → Trajectory → Energy Calculator](chisurf:tool/traj_energy_calculator) · [load the example](chisurf:example/traj_energy_calculator) · [guided tour](chisurf:guide/traj_energy_calculator)

Score every frame of a trajectory with one or more potentials and write one row for each frame. Use it to find
strained or unfavourable conformations along a simulation, or to compare conformations with the same scoring.

## What goes in

- **Trajectory** — the DCD to score. Drop it on the window or press **…**.
- **Topology** — the PDB that names the atoms; a DCD stores coordinates only, and every potential scores by atom
  name. A dropped `.pdb`, `.cif` or `.ent` goes here, a `.dcd` into Trajectory.

## Steps

1. Choose [Trajectory](chisurf:tool/traj_energy_calculator#trajectory) and [Topology](chisurf:tool/traj_energy_calculator#topology), or press [Load example](chisurf:example/traj_energy_calculator).
2. Choose a [potential](chisurf:tool/traj_energy_calculator#potential_type), set its **Weight** and press [Add](chisurf:tool/traj_energy_calculator#add). Repeat for others.
3. Press [Process](chisurf:tool/traj_energy_calculator#process) and choose the file to write.

## Potentials

Choose a type, set its parameters and press **Add**. The **Weight** field scales the next potential you add. Added
potentials are listed in the table; **double-click** a row (or select it and press Delete) to remove it. The
parameters of a type are kept while you look at another type; after **Add** they are back at their defaults.

- **H-Bond** — backbone hydrogen bonds (C-alpha and H···O cutoffs, which pair terms count, the potential table).
  Sequence neighbours are not paired.
- **Iso-UNRES**, **Miyazawa-Jernigan** — statistical contact potentials between side-chain centroids (cutoff,
  potential table).
- **Go-Potential** — native and non-native C-alpha contacts; the native contacts are those of the first frame scored.
- **ASA-Calpha** — accessible surface area of the C-alpha spheres.
- **Clash potential** — van-der-Waals overlaps beyond a tolerance, over all atoms.
- **Ramachandran** — phi/psi map energy summed over the residues (general, PRO and GLY maps).
- **Radius of Gyration** — compactness over all atoms, no parameters.

H-Bond, the contact potentials, Go, ASA and Ramachandran score a residue-level model of each frame: backbone N, CA, C,
O, one side-chain centroid per residue, and an amide H placed from the backbone when the topology has none. Clash and
Radius of Gyration score the full-atom frame. Accessible-volume (FRET) scoring of a trajectory is
`csc fret evaluate --top … --traj …`.

## Stride

Only every Nth frame is scored. The written frame numbers count source frames, so a strided run is labelled with the
real frame it scored.

## Results

A text file separated by tabs: the number of the frame, then one column for each potential, multiplied by its weight. The
values have no common unit. Compare frames of one trajectory with each other, not the potentials among themselves, and not
the numbers of two different molecules.

## Problems

- **Add** says why a potential is not available: the part of the program that computes them (IMP) is missing in this installation.
- One frame has an extreme clash value: remove such frames first with [Remove Clashed](chisurf:tool/traj_remove_clashes).

## The other trajectory tools

A trajectory is usually prepared in this order: [Align](chisurf:tool/traj_align) to the first frame, [Remove Clashed](chisurf:tool/traj_remove_clashes) for frames that cannot exist, then [FRET](chisurf:tool/traj_fret) for the distance, the orientation factor and the transfer rate of each frame.

## Learn more

- Introduction: [Introduction to structure and modelling](/getting_started/intro_structure.md)
- Theory: [Structure trajectories: superposition, RMSD, clashes and FRET along a trajectory](/concepts/structure_trajectories.md)
- Guide: [Trajectory tools: align, convert, filter, score and FRET a structure ensemble](/guides/81_trajectory_tools.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `traj_energy_calculator` |
| Menu path | Structure → Trajectory → **Energy Calculator** |
| Categories | Structure, Trajectory |
| Version | 1.0.0 |
| Surfaces | emtk |
| State namespace | `potential_energy` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Stride | `stride` | int |  | 1 … 9999 | Only every Nth frame is scored; also seeds the emitted frame numbers. |

## Source

- Plugin package: `chisurf/plugins/traj/potential_energy/`
- Manifest: {src}`chisurf/plugins/traj/potential_energy/manifest.json`
- UI spec: {src}`chisurf/plugins/traj/potential_energy/calculate_potential.view.json`
