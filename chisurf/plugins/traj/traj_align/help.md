# Align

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

- Introduction: [Introduction to structure and modelling](docs/getting_started/intro_structure.md)
- Theory: [Structure trajectories: superposition, RMSD, clashes and FRET along a trajectory](docs/concepts/structure_trajectories.md)
- Guide: [Trajectory tools: align, convert, filter, score and FRET a structure ensemble](docs/guides/81_trajectory_tools.md)
