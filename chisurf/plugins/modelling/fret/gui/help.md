# Docking & Screening

Connect measured FRET distances with structures: dock molecules so that they agree with the distances, find the structures of a library that agree best, or choose the dye positions to measure next.

## What goes in

- Structures (PDB or mmCIF) or a trajectory.
- The attachment positions and the sizes of dyes and linkers (a file `*.fps.json`).
- For docking and screening the measured distances in Å with their errors.

[Load example](chisurf:example/fret_docking) brings a small set.

## Steps

1. Select a tool in the list on the left:
   - **Docking & Screening** moves rigid bodies until the distances agree with the measured ones, refines the result, or scores the structures of a library.
   - [Pair Selection](chisurf:tool/fret_docking#nav_Pair%20Selection) finds the few dye pairs that best tell the structures of an ensemble apart.
2. Follow **Help** and **Guide** inside the [page of the tool](chisurf:tool/fret_docking#tool_area).

Each tool keeps its settings and results while you look at the other one.

## Results

Structures with their score. The score is χ²: the squared differences between computed and measured distances, each divided by its error. Divide it by the number of distances: a value near 1 means agreement within the errors.

## Problems

- **Run** stops with *this IMP.bff has no docking engine*: docking, refining, screening and scoring need an IMP.bff that was built together with IMP, and the installers of ChiSurf contain the build without it. **Pair Selection** works with both. How to look which one is installed: the guide below.
- Many different structures agree equally well: there are too few distances, or they all constrain the same movement. **Pair Selection** proposes better ones.
- No structure agrees: a distance may be wrong (dye sticks, wrong κ² or R₀), or the bodies are not rigid. Look at the distance with the largest difference.

## Learn more

- Introduction: [Introduction to structure and modelling](docs/getting_started/intro_structure.md)
- Theory: [Accessible-volume (AV) dye modeling](docs/concepts/accessible_volume.md)
- Guide: [FRET docking and pair selection](docs/guides/88_fret_docking.md)
