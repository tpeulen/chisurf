---
type: Guide
title: FRET docking and pair selection
description: 'Tool: Structure → FRET → Docking & Screening.'
tags: [guides, fret, structure]
---

# FRET docking and pair selection

**Tool:** *Structure → FRET → Docking & Screening*. One window with two tools in the list on the left:
**Docking & Screening** places rigid bodies against measured FRET distances and ranks structure libraries; **Pair
Selection** chooses the label pairs that tell the conformations of a trajectory apart. Each keeps its state while the
other is shown and has its own **Guide** and **Help**.

The restraints are an `fps.json` plan: build it in ChiMOL's labelling window (*ChiMOL → Tools → Labelling → Positions…*,
see the [accessible-volume guide](23_accessible_volume.md)). Theory of the accessible volumes behind the restraints:
[accessible volumes](../concepts/accessible_volume.md).

## 1. Docking and screening

```{figure} figures/88_docking_results.png
:width: 100%

**Load example**, Runs 3, Iterations 60, **Run**: three docking runs of the HIV reverse transcriptase and its DNA
against 20 distances. The tool list is on the left, the inputs in the middle, the results sorted by score on the right
(44.4, 51.7 and 100.1; every run starts at random, so yours differ). The status line gives their mean and standard deviation and the precision: the mean
root-mean-square fluctuation of the mobile body over the docked models, in Å.
The example was loaded with **Load example**, so the two tables of the Datasets workspace are empty.
```

The four operations of this tool (dock, refine, screen, score) are computed by IMP.bff and need an IMP.bff that
was built together with IMP. Which one is installed:

```bash
python -c "import IMP.bff; print(IMP.bff.get_build())"
```

`imp` is the build with IMP. `core` is the build without IMP: the window opens with it, and **Run** ends with the
red status line *this IMP.bff has no docking engine (build core); it needs a build that links IMP*.

1. **Load example** copies the shipped HIV reverse-transcriptase project (`protein_1R0A.pdb`, `dna.pdb`, the
   `hiv_rt.fps.json` with 20 measured distances and `docking_project.json`) into the settings demo folder and fills
   every input; a run then writes there, never into the installed package.
2. For data of your own, drop the files on the ChiSurf window or add them with **File → Add data…**. A docking
   project or an FPS plan (`fps.json`) is then listed under *Project or FPS plan*: click its row to load it. The
   structures (PDB or mmCIF) are listed under *Structures*: select the rows and press **Use selected**. Each
   structure becomes one rigid body of the list *PDB rigid bodies (one per body)*; the column **Body** holds the
   body id. **Remove** takes the selected body out of the list, **Clear List** all of them.
3. **Labelling file (fps.json)** names the restraints. **Output folder** names the folder of the results (default
   `dock_out` next to the fps.json); **Output** opens a dialog for it. **Save** writes the inputs and parameters as a
   docking project.
4. **Operation** (dock, refine, screen, score), **Method** (minimize, mc), **Runs** above 1 repeats from random starts.
5. **Run**; the bar shows progress and the best score, **Stop** ends it. Results are rows of the sortable **Results**
   table; the **Score** tab plots the trace per trial, the **Structure** tab the selected result in the ChiMOL viewer,
   as cartoon (**Previous** / **Next** step through several models).

Command line: `csc fret imp dock-project --project docking_project.json`, or the RPC methods `fret.dock`, `fret.refine`,
`fret.score`, `fret.screen`.

## 2. Pair selection

Pick the trajectory (and a topology for a DCD), optionally an fps.json whose positions are the candidate sites, in
the table of the Datasets workspace at the top of the tool (files dropped on the ChiSurf window, or added with
**File → Add data…**, are listed there). Set the Förster radius (**R0 (Å)**) and the number of pairs (**Max pairs**); **Run selection** adds pairs one at a time, each the pair that most reduces
the mean RMSD between the conformations the chosen pairs cannot yet distinguish. The table lists the pairs in order
with the RMSD after each, the plot shows its decay, **Export** writes the table.

**Method** decides what makes a pair good: `olga` only how well the pairs separate the conformations; `network` (the
default) also how well the sites can be labelled and how much each pair adds, with the weights under **Options (JSON)**;
`sites` picks labelling sites instead of pairs, for homo-oligomers. **Measure** chooses the predicted observable (an
efficiency or a distance) and **Expected E error** its experimental uncertainty. All settings are explained in
{src}`pair_selection.md <chisurf/plugins/modelling/fret/docs/pair_selection.md>`. Command line: `csc fret select-pairs --help`.

## Related

- [QuEst](80_quenching_estimator.md) (*Structure → Computation → QuEst*), [HydroPro](79_hydropro.md)
  (*Structure → Computation → HydroPro*), [trajectory tools](81_trajectory_tools.md) (*Structure → Trajectory*: Align, Convert, FRET, ...).
