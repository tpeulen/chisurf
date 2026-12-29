# Rigid-body docking

Move molecules as rigid bodies until the distances between their dyes agree with those measured by FRET, or find the structures of a library that agree best. The positions of the dyes come from their accessible volumes. The lower the score, the better.

## Steps

1. Pick the structures, one for each rigid body, and the fps.json file with positions and distances, or press **Load example**.
2. Choose the **Operation** and the **Method**. Start with `dock` and `minimize`.
3. Set **Runs** to 10 or more.
4. Press **Run** and look at the scores and the best structures.
5. Refine the best one with `refine`.

**Load example** copies the shipped HIV reverse-transcriptase project (the protein, its DNA, an fps.json with
20 measured distances) into your settings folder and fills every input.

## What goes in

| Input | Meaning |
|---|---|
| **Structures** | Structures of the Datasets workspace (drop a .pdb on the ChiSurf window, then pick it): each pick is the next rigid body. |
| **PDB rigid bodies** | One structure per rigid body; the row number is the body id. The same file twice is a homodimer. |
| **Project or FPS plan** | A setup row of the workspace: an fps.json with the labelling positions and measured distances (build one in ChiMOL's labelling window: ChiMOL → Tools → Labelling → Positions…), or a saved docking project. |
| **Output folder** | Where the docked structures, the score file and the traces are written (`dock_out` next to the fps.json when left empty). |
| **Operation** | `dock` rigid-body docking; `refine` conservative minimisation; `screen` ranks a library of structures; `score` scores one structure. |
| **Method** | `minimize` is fast conjugate-gradient minimisation; `mc` is replica-exchange Monte Carlo. |
| **Runs** | Above 1, the docking is repeated from random starts: the spread of the scores says how well the distances determine the result. |

The numeric fields (iterations, clash weight, refinement cycles, fixed body, distance width) and the Monte-Carlo options are described in their tooltips.

## Results

One row per result, best score first; runs accumulate until **Clear**. The **Score** tab plots the score against the step while the run goes on. The **Structure** tab draws the CA / P trace of the selected structure; with several docked models, **Previous** and **Next** step through them.

## Projects

A docking project picked in **Project or FPS plan** is read, **Save** writes one: the structures, the fps.json, the output folder, the operation and the sampling parameters in one JSON file. A project that holds docked poses resumes from them (**Start from last poses**).

## Problems

- The runs end in different structures with similar scores: the distances do not determine the arrangement. Measure more pairs.
- The score stays high: one distance contradicts the others, or a body is not rigid.
- **Run** stops with *this IMP.bff has no docking engine*: the four operations need an IMP.bff that was built together with IMP, and the installers of ChiSurf contain the build without it. Without the engine, `csc fret evaluate` and `csc fret screen` on the command line compare structures with the measured distances (see the guide).

## Learn more

- Theory: [Accessible volumes](docs/concepts/accessible_volume.md)
- Guide: [FRET docking](docs/guides/88_fret_docking.md)
