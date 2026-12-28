# Rotate/Translate

Move every frame of a trajectory by the same rotation and shift, for example into the position of a reference structure.

## What goes in

- **Trajectory**: a DCD file with the coordinates of all frames.
- **Topology**: the PDB file that names the atoms. A DCD holds coordinates only, and the order of the atoms must be the same in both.

## Steps

1. Choose **Trajectory** and **Topology**, or press [Load example](chisurf:example/traj_rotate_translate).
2. Enter the [Rotation matrix](chisurf:tool/traj_rotate_translate#rotation_matrix) R and the [Translation](chisurf:tool/traj_rotate_translate#translation) t in Å.
3. Press **Save rotated/translated…** and choose the new file.

## Results

Each atom moves from x to R·x + t: first the rotation, then the shift. Example: R = ((0, −1, 0), (1, 0, 0), (0, 0, 1)), a turn by 90° about z, with 10 Å along x moves (x, y, z) to (10 − y, x, z). The times of the frames are kept.

## Problems

- *Not a rotation* below the matrix: the numbers would stretch, shear or mirror the molecule. The file is still written; check the matrix.
- The result is in the wrong place: many programs give the rotation about the centre of the molecule. Here it is about the origin.

## Learn more

- Introduction: [Introduction to structure and modelling](docs/getting_started/intro_structure.md)
- Theory: [Structure trajectories: superposition, RMSD, clashes and FRET along a trajectory](docs/concepts/structure_trajectories.md)
- Guide: [Trajectory tools: align, convert, filter, score and FRET a structure ensemble](docs/guides/81_trajectory_tools.md)
