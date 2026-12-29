# Join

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

- Introduction: [Introduction to structure and modelling](docs/getting_started/intro_structure.md)
- Theory: [Structure trajectories: superposition, RMSD, clashes and FRET along a trajectory](docs/concepts/structure_trajectories.md)
- Guide: [Trajectory tools: align, convert, filter, score and FRET a structure ensemble](docs/guides/81_trajectory_tools.md)
