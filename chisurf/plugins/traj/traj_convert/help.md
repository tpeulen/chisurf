# Convert

Write a range of frames of a trajectory as one DCD or PDB file, or as one file for each frame.

## What goes in

- **Topology** — the PDB that names the atoms; a DCD stores coordinates only.
- **Trajectory** — the DCD to read. With **Input is a folder of PDBs** the
  row takes a folder instead, and every `*.pdb` in it is read in name order as
  consecutive frames (they must have the same atoms).
- **Target folder** — where the output goes. It must exist.
- **First frame**, **Last frame**, **Stride** — the frames first, first + stride,
  … up to and including the last frame. Last frame −1 means the end.

## Steps

1. Choose [Topology](chisurf:tool/traj_convert#topology) and [Trajectory](chisurf:tool/traj_convert#trajectory), or press [Load example](chisurf:example/traj_convert).
2. Choose the [target folder](chisurf:tool/traj_convert#target) and the [frames](chisurf:tool/traj_convert#first_frame).
3. Set **Filename** and **Format**, or tick [Split into one file per frame](chisurf:tool/traj_convert#split).
4. Press [Convert](chisurf:tool/traj_convert#convert).

## Results

- **Filename** + **Format** — one file `{filename}.dcd` or `.pdb` (a PDB holds
  one MODEL per frame).
- **Split into one file per frame** — `{filename}_{frame:08d}{format}` per
  selected frame, numbered by the frame it came from.
- **▶ Convert** — the log says how many frames (or files) were written.

## The other trajectory tools

A trajectory is usually prepared in this order: [Align](chisurf:tool/traj_align) to the first frame, [Remove Clashed](chisurf:tool/traj_remove_clashes) for frames that cannot exist, then [FRET](chisurf:tool/traj_fret) for the distance, the orientation factor and the transfer rate of each frame.

## Learn more

- Introduction: [Introduction to structure and modelling](docs/getting_started/intro_structure.md)
- Theory: [Structure trajectories: superposition, RMSD, clashes and FRET along a trajectory](docs/concepts/structure_trajectories.md)
- Guide: [Trajectory tools: align, convert, filter, score and FRET a structure ensemble](docs/guides/81_trajectory_tools.md)
