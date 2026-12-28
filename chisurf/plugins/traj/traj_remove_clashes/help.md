# Remove Clashed

Keep only the frames of a trajectory in which no two selected atoms are closer than a minimum distance.

## What goes in

- **Trajectory**: a DCD file with the coordinates of all frames.
- **Topology**: the PDB file that names the atoms. A DCD holds coordinates only, and the order of the atoms must be the same in both.

[Load example](chisurf:example/traj_remove_clashes) uses 894 frames of T4 lysozyme.

## Steps

1. Choose **Trajectory** and **Topology**.
2. Set the [Atom selection](chisurf:tool/traj_remove_clashes#atom_selection), for example `name CA` or `name CA and resSeq 1 to 256`.
3. Set the [Min distance](chisurf:tool/traj_remove_clashes#min_distance) in Å. **Stride** reads every Nth frame.
4. Press **Save clash-free…** and choose the new file.

## Results

A new DCD with the frames that are left; the time of each frame in the source is written to a file beside it. The log says *Kept N of M frames*.

## Problems

- Most frames are gone: the minimum distance is too large. The test knows neither bonds nor the size of the atoms, so two bonded atoms count as a clash when their bond is shorter than the minimum. With all heavy atoms, 2 Å removes every frame.
- Use Cα atoms and a value below 3.8 Å, the distance of neighbouring Cα atoms.

## Learn more

- Introduction: [Introduction to structure and modelling](docs/getting_started/intro_structure.md)
- Theory: [Structure trajectories: superposition, RMSD, clashes and FRET along a trajectory](docs/concepts/structure_trajectories.md)
- Guide: [Trajectory tools: align, convert, filter, score and FRET a structure ensemble](docs/guides/81_trajectory_tools.md)
