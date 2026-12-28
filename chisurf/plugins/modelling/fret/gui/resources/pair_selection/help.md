# Pair Selection

Find the few pairs of labelling sites whose FRET distances best tell the conformations of a molecule apart, before you make the mutants. The tool
takes a trajectory, computes the FRET efficiency of every candidate pair in every frame, and adds pairs one at a time:
each is the pair that most reduces the mean RMSD between the conformations the chosen pairs cannot yet distinguish
(by default IMP.bff's probe-network selection, `IMP.bff.design_probe_network`; Olga's greedy is one of its methods).

## What goes in

* **Trajectory**: the conformations, picked in the Input section from the Datasets workspace (drop the file on the
  ChiSurf window first; a picked PDB is the topology once a trajectory is set). The window reads every
  **Stride**-th frame.
* **Topology (optional)**: a PDB naming the atoms. A DCD stores coordinates only, so it needs one.
* **FPS JSON (optional)**: when given, its labelling positions are the sites and its distances the candidate pairs.
  Without it, every pair of the residues listed under *Candidate sites from residues* is a candidate: **Chain**,
  **Residues (PDB resSeq)** (numbers and ranges as written in the PDB, e.g. `35-50,85-95`) and the
  **Attachment atom** (CB, or CA where a residue has no CB).
* **R0**: the Förster radius used for every pair (a pair that the FPS JSON gives its own R0 keeps it).
* **Use AV backend**, **AV samples**, **Max AV points** (FPS JSON only): compute the efficiency from the dyes' accessible
  volumes rather than from the attachment-atom distance. When the accessible volumes cannot be computed the run
  falls back to the distance and says so.
* **Method**: *Network* (default) is IMP.bff's `ProbeNetworkSelection`, Olga's expected RMSD plus the terms given
  in **Options (JSON)** (labelling scores, model confidence, pair benefit, kinetics); *Olga* adds the pair that
  most lowers the expected RMSD; *Sites* adds labelling sites, every pair they imply measured (homo-oligomers).
  They need an FPS JSON with **Use AV backend** and a PDB, multi-model PDB, DCD or XTC trajectory; otherwise Olga
  runs on the attachment atoms and the status line says so.
* **Measure**: *E* (the AV-averaged efficiency), *Emp*, or a distance (*RDAMean*, *RDAMeanE*, *Rmp*; for EPR/DEER).
* **Max pairs**, **Expected E error**, **Unique pairs only** and **RMSD atom selection** steer the selection.

A dropped file goes to the row it fits: a PDB (`.pdb`, `.ent`, `.cif`) to *Topology*, a `.json` to *FPS JSON*, any
other file to *Trajectory*.

## Steps

1. **Load example** (a simulated motion of T4 lysozyme, nine candidate residues), or pick a trajectory and its topology.
2. Name the candidate sites: **Residues (PDB resSeq)** of one **Chain**, or an FPS JSON.
3. Set **R0** to the Förster radius of your dyes and **Expected E error** to the precision you reach in E.
4. Press **Run selection**.
5. Read from the plot how many pairs are worth measuring, and **Export** the table.

## Results

The table lists the pairs in the order they were added and the mean RMSD (in Å) after each; the plot shows
that decay. Where the curve is flat, a further pair adds nothing: in the example three pairs are enough (4.3 Å with
one, 3.7 Å with three, 3.7 Å with six). The value never reaches zero, because the **Expected E error** leaves similar
conformations indistinguishable. **Export** writes the same table to a text file.

## Problems

The run computes in the background; **Run selection** is unavailable while it works. A trajectory that does not
exist, fewer than two usable residues, or an FPS JSON that yields no pair is reported in a message and the status line.

## Learn more

- Theory: [Accessible volumes](docs/concepts/accessible_volume.md)
- Guide: [FRET docking](docs/guides/88_fret_docking.md)
