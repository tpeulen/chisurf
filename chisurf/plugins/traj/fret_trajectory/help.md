# FRET

Compute for every frame of a trajectory the distance between two sites, the orientation factor κ² and the FRET rate
k = 3/2 · κ² · (R0/R)⁶ / τ0.

## What goes in

- **Trajectory** — the DCD (several may be picked; each gets its own table).
- **Topology** — the PDB that names the atoms; the pickers list its atoms.
  Either file may be chosen first.
- **Stride** — read every Nth frame.

## Steps

1. Choose [Trajectory](chisurf:tool/traj_fret#trajectory) and [Topology](chisurf:tool/traj_fret#topology), or press [Load example](chisurf:example/traj_fret).
2. Pick two atoms for the [Donor](chisurf:tool/traj_fret#donor) and two for the [Acceptor](chisurf:tool/traj_fret#acceptor).
3. Set R0, τ0 and the time between frames.
4. Press [Process trajectory](chisurf:tool/traj_fret#process) and choose the table to write.

## Dipole atoms

Two atoms for the **Donor** and two for the **Acceptor**, each picked by
chain, residue and atom. With **Dipole (κ2)** on, the distance is taken
between the dipole centres and κ² is computed per frame; off, only the first
atom of each dye is used and κ² = 2/3.

## Parameters

- **R0 (Å)** — the Förster radius for κ² = 2/3.
- **τ0 (ns)** — donor lifetime without acceptor.
- **Time step (ns)** — time between trajectory frames; sets the `time[ns]` column.

## Results

A text file separated by tabs, with the columns `Frame`, `time[ns]`,
`RDA[Ang]`, `kappa`, `kappa2`, `FRETrate[1/ns]`. The table holds no
efficiency and no mean, because the right mean depends on the time scales: average the rate when the molecule moves
faster than the donor decays, and the efficiency when it moves more slowly.

## Problems

Atoms are not dyes. A dye on a linker is on average 5 to 10 Å away from the atom it is attached to. For labelled
positions use an accessible volume, for example in [ChiMOL](chisurf:tool/chimol) or [Docking & Screening](chisurf:tool/fret_docking).

## The other trajectory tools

A trajectory is usually prepared in this order: [Align](chisurf:tool/traj_align) to the first frame, [Remove Clashed](chisurf:tool/traj_remove_clashes) for frames that cannot exist, then [FRET](chisurf:tool/traj_fret) for the distance, the orientation factor and the transfer rate of each frame.

## Learn more

- Introduction: [Introduction to structure and modelling](docs/getting_started/intro_structure.md)
- Theory: [Structure trajectories: superposition, RMSD, clashes and FRET along a trajectory](docs/concepts/structure_trajectories.md)
- Guide: [Trajectory tools: align, convert, filter, score and FRET a structure ensemble](docs/guides/81_trajectory_tools.md)
- Guide: [Accessible-volume (AV) calculations](docs/guides/23_accessible_volume.md)
