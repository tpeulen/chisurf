# FRET pair selection

Which label pairs tell the conformations of a molecule apart? The tool takes a trajectory (or a set of
structures) and a list of possible labelling sites. It predicts the FRET observable of every candidate
pair in every frame and adds one pair after the other: each time the one after which the conformations
that the chosen pairs cannot distinguish are, on average, most similar (lowest expected mean RMSD).

Window: **Structure → FRET → Docking & Screening**, page **Pair Selection**. The step-by-step guide is
[FRET docking and pair selection](/guides/88_fret_docking.md).

## Input

- **Trajectory**, with a topology (PDB) for formats that need one, such as DCD and XTC.
- **Candidate sites**, in one of two ways:
  - an `fps.json` with labelling positions, built in ChiMOL (*ChiMOL → Tools → Labelling → Positions…*).
    The candidates are the pairs listed in the file; without such a list, all pairs of its positions;
  - without an `fps.json`: residue ranges (PDB numbering, e.g. `35-50,85-95`), a chain and the attachment
    atom (`CB`; `CA` where a residue has none).

## Settings

| Setting | Meaning |
|---|---|
| R0 | Förster radius of the dye pair, used for pairs without a radius of their own in the `fps.json` |
| Use AV backend | Predict from the accessible volumes of the dyes. Off, or if a volume cannot be computed: from the distance of the attachment atoms, $E = 1/(1+(R/R_0)^6)$ |
| Method | **Network** (default) weighs resolution against labelling, confidence, benefit and kinetics terms given under *Options*; **Olga** adds pairs by resolution only; **Sites** adds labelling sites (homo-oligomers). Network and Sites need an `fps.json` and the AV backend, otherwise Olga is used |
| Measure | What is predicted per frame: the efficiency (`E`, `Emp`) or a distance (`RDAMean`, `RDAMeanE`, `Rmp`) |
| Expected E error | The experimental uncertainty of the measure (Å for a distance). Conformations that differ by less cannot be told apart |
| Max pairs | How many pairs to choose |
| Stride | Use every n-th frame. The RMSD matrix grows with the square of the number of frames: thin out or cluster a long trajectory first |
| RMSD atom selection | The atoms the conformations are compared on (default `name CA`) |

## Output

The table lists the pairs in the order they were added with the expected mean RMSD after each; the plot
shows its decay. **Export** writes both as a tab-separated file (`Pair_added`, `Pair`, `<<RMSD>>/A`).

## Without a window

```bash
csc fret select-pairs --fps labeling.fps.json --pdb-dir structures/ --output pairs.tsv --max-pairs 5
```

`--method`, `--measure`, `--err` and `--options` are the settings above; `--plan` writes the chosen network
as an `fps.json`.

## References

- Dimura, M. *et al.* Quantitative FRET studies and integrative modeling unravel the structure and dynamics
  of biomolecular systems. *Curr. Opin. Struct. Biol.* 2016, 40, 163–185. <https://doi.org/10.1016/j.sbi.2016.11.012>
- Dimura, M. *et al.* Automated and optimally FRET-assisted structural modeling. *Nat. Commun.* 2020, 11, 5394.
  <https://doi.org/10.1038/s41467-020-19023-1>
