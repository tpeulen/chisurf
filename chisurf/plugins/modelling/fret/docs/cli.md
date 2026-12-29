# FRET modelling on the command line

`csc fret <command> --help` lists the options of a command.

## `info`

Prints the positions and distances of an `fps.json`.

```bash
csc fret info --fps labeling.fps.json
```

## `convert-fps`

Turns the labelling-position table of FPS (`LPs.txt`, with the `Distances.txt` beside it) into an `fps.json`.

```bash
csc fret convert-fps --lps LPs.txt --pdb protein.pdb,dna.pdb --out labeling.fps.json
```

## `imp`: docking

| Command | What it does |
|---|---|
| `csc fret imp info` | Says whether IMP and IMP.bff are available |
| `csc fret imp score` | Scores a structure against the FRET restraints |
| `csc fret imp dock` | Docks rigid bodies, by minimization or by Monte Carlo |
| `csc fret imp dock-project` | Docks what a saved docking project describes |
| `csc fret imp refine` | Refines a pose locally |
| `csc fret imp screen` | Scores and ranks a structure library |
| `csc fret imp errors` | Repeats the docking from random starts and reports the spread |
| `csc fret imp distributions` | Writes the distance distributions of a structure |

```bash
csc fret imp dock --pdb protein.pdb,dna.pdb --fps labeling.fps.json --out dock_out/
```

## `screen`
Screens a directory of structure files.
```bash
csc fret screen \
    --fps labeling.fps.json \
    --pdb-dir structures/ \
    --output screening.csv \
    --n-threads 4
```

## `evaluate`
Evaluates one structure (`--pdb`), a folder (`--pdb-dir`) or a trajectory (`--top` and `--traj`) with Olga's evaluators.
```bash
csc fret evaluate \
    --fps labeling.fps.json \
    --pdb-dir structures/ \
    --output evaluation.csv
```

## `select-pairs`
Selects optimal informative label pairs from ensemble.
```bash
csc fret select-pairs \
    --fps labeling.fps.json \
    --pdb-dir ensemble/ \
    --output select_report.txt \
    --max-pairs 5
```

The selection is IMP.bff's `design_probe_network`. `--method network` (the
default) is `ProbeNetworkSelection`: Olga's expected RMSD plus the terms given
in `--options` (labelling scores, model confidence, pair benefit, kinetics).
`--method olga` is Olga's pair greedy (Dimura et al.), `--method sites` the
greedy over labelling sites (homo-oligomers). `--measure` is `E` (default), `Emp`, or a distance
(`RDAMean`, `RDAMeanE`, `Rmp`; EPR/DEER); `--err` is in its units (default
0.05 for E, 2 A for distances). `--plan network.fps.json` writes the chosen
network, ready to measure and screen.
