# Save Topol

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

- Introduction: [Introduction to structure and modelling](docs/getting_started/intro_structure.md)
- Theory: [Structure trajectories: superposition, RMSD, clashes and FRET along a trajectory](docs/concepts/structure_trajectories.md)
- Guide: [Trajectory tools: align, convert, filter, score and FRET a structure ensemble](docs/guides/81_trajectory_tools.md)
