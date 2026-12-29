---
type: Plugin Reference
title: Docking & Screening
description: FRET-restrained rigid-body docking, refinement, structure-library screening and error estimation using IMP + IMP.bff accessible volumes (a thin shim around IMP.pmi).
resource: chisurf/plugins/modelling/fret/
tags: [reference, plugins, fret-docking, structure, fret]
anchor: plugin-fret_docking
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-fret_docking)=
# Docking & Screening

**In ChiSurf:** [Structure → FRET → Docking & Screening](chisurf:tool/fret_docking) · [load the example](chisurf:example/fret_docking) · [guided tour](chisurf:guide/fret_docking)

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

- Introduction: [Introduction to structure and modelling](/getting_started/intro_structure.md)
- Theory: [Accessible-volume (AV) dye modeling](/concepts/accessible_volume.md)
- Guide: [FRET docking and pair selection](/guides/88_fret_docking.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `fret_docking` |
| Menu path | Structure → FRET → **Docking & Screening** |
| Categories | Structure, FRET |
| Version | 1.0.0 |
| Surfaces | cli, emtk, services |
| State namespace | `fret_docking` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Inputs

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Labelling file (fps.json) | `fps_json` | str |  | Labelling positions and experimental distances (fps.json). |
| Output folder | `output_dir` | str |  | Directory for RMF trajectory, best-scoring PDBs and the score CSV. |
| Operation | `operation` | choice | choices: dock, refine, screen, score | dock = rigid-body docking; refine = CG minimisation; screen = rank a library; score = single structure. |
| Method | `method` | choice | choices: minimize, mc | Docking engine: minimize = fast IMP conjugate-gradient energy minimisation (default); mc = replica-exchange Monte-Carlo sampling. |
| Score set | `score_set` | str |  | Named chi2 score set in the fps.json (empty = all distances). |

### Docking

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Runs | `n_repeats` | int | 1 … 1000 | Number of independent docking runs from random starts (FPS n_trials). >1 estimates the score spread; each run is plotted and listed in the results table and runs in parallel. |
| Iterations | `n_frames` | int | 1 … 100000 (step 50) | Maximum docking iterations per run (FPS max_iter) — conjugate-gradient steps for minimize, Monte-Carlo frames for mc. |
| Clash weight | `ev_weight` | float | 0.0 … 1000.0 (step 1.0) | Excluded-volume / clash penalty weight (FPS k_clash). |
| Refinement cycles | `refine_av_cycles` | int | 0 … 20 | FPS-style refinement cycles after docking: re-compute the accessible volumes on the docked structure (real AV calc, accounting for inter-body occlusion) and re-minimise. 0 = none. |
| Fixed body | `fixed_body` | int | 0 … 100 | body_id kept fixed as the reference; the others are mobile. |
| Distance width σ_DA | `sigma_da` | float | 0.0 … 30.0 (step 0.5) | Width of the mean-position transfer function (FPS distance distribution width). |
| Save P(R_DA) | `save_distributions` | bool |  | After docking, compute and export the full P(R_DA) distance distributions (real AV convolution) to distance_distributions.csv. |
| Save movie | `save_trajectory` | bool |  | Save the docking trajectory (minimize) so the 3D preview can animate the docking path with the movie slider. |
| Start from last poses | `continue_from_poses` | bool |  | Continue from the docked poses of the last run or the loaded project (skip the random shuffle) instead of starting fresh. Enabled automatically when a project with saved poses is loaded. |

### Monte-Carlo (mc method only)

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| MC steps | `mc_steps` | int | 1 … 1000 | Monte-Carlo steps per frame. |
| Keep best | `n_best` | int | 0 … 1000 | Number of best-scoring PDB models to write (and step through in the 3D preview). |
| Simulated annealing | `simulated_annealing` | bool |  | Enable the PMI simulated-annealing temperature schedule. |

### Input

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Trajectory | `trajectory` | str |  | The trajectory to select pairs from, picked in the Input section above. |
| Topology (optional) | `topology` | str |  | The PDB that names the atoms; a DCD stores coordinates only, so it needs one. |
| FPS JSON (optional) | `fps_json` | str |  | Labelling positions and distances: when given they are the candidate sites and pairs (the residue fields are then not used). |
| Stride | `stride` | int | 1 … 1000000 | Read every n-th frame of the trajectory (1 = all frames). |

### Candidate sites from residues

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Chain | `chain` | str |  | Chain of the residues: its identifier, or its index (empty = the first chain). |
| Residues (PDB resSeq) | `residues` | str |  | Residue numbers as written in the PDB file: single numbers and ranges, e.g. 35-50,85-95,115-120. |
| Attachment atom | `atom` | choice | choices: CB, CA | The atom the dye is attached at (CB falls back to CA where a residue has none, e.g. glycine). |

### Efficiency

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| R0 (Å) | `r0` | float | 1.0 … 200.0 | Forster radius of the dye pair, in Angstrom (a pair the FPS JSON gives its own R0 keeps it). |
| Use AV backend | `use_av` | bool |  | With an FPS JSON: compute the efficiency from the accessible volumes of the dyes instead of the attachment-atom distance (falls back to the distance, with a message, when the AV cannot be computed). |
| AV samples | `av_samples` | int | 100 … 1000000 | Distance samples drawn between the two accessible volumes of a pair, per frame. |
| Max AV points | `av_max_points` | int | 1000 … 500000 | Largest number of points kept of an accessible volume. |

### Selection

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Method | `method` | choice | choices: Network: weighted terms (`network`), Olga: greedy over pairs (`olga`), Sites: greedy over labelling sites (`sites`) | How the pairs are chosen (IMP.bff design_probe_network; needs an FPS JSON and the AV backend, else Olga is used). Network (default): resolution plus the terms set under Options (labelling, confidence, benefit, kinetics). Olga: the pair that most lowers the expected RMSD, one at a time (Dimura et al.). Sites: labelling sites one at a time, every pair the chosen sites imply measured (homo-oligomers). |
| Measure | `measure` | choice | choices: E, Emp, RDAMean, RDAMeanE, Rmp | What is predicted per frame: E the AV-averaged efficiency (Olga), Emp the efficiency at the mean-position distance, or a distance (RDAMean, RDAMeanE, Rmp; the error is then in Angstrom). |
| Options (JSON) | `options_json` | str |  | Further design_probe_network options, e.g. {"weights": {"resolution": 1, "confidence": 0.5}, "min_confidence": 70}. |
| Max pairs | `max_pairs` | int | 1 … 999 | How many pairs to choose. |
| Expected E error | `err` | float | 0.0001 … 1.0 (step 0.01) | The experimental uncertainty of a FRET efficiency; a pair is informative to the extent the conformations differ by more than this. |
| Unique pairs only | `unique_only` | bool |  | Choose every pair at most once. |
| RMSD atom selection | `rmsd_selection` | str |  | The atoms the conformations are compared on (an MDTraj-style selection, e.g. name CA); empty = all atoms. |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `fret.info_backends` | no | Report whether the IMP / IMP.bff backends are available. |
| `fret.dock` | no | FRET-restrained Monte-Carlo rigid-body docking. |
| `fret.refine` | no | Conjugate-gradient local refinement of a pose. |
| `fret.score` | no | Score a single structure against the FRET restraints. |
| `fret.screen` | no | Score and rank a structure library. |
| `fret.estimate_errors` | no | Estimate docking errors from repeated trials. |

## Source

- Plugin package: `chisurf/plugins/modelling/fret/`
- Manifest: {src}`chisurf/plugins/modelling/fret/manifest.json`
- UI spec: {src}`chisurf/plugins/modelling/fret/gui/fret_dock.view.json`
- UI spec: {src}`chisurf/plugins/modelling/fret/gui/pair_selection.view.json`
- UI spec: {src}`chisurf/plugins/modelling/fret/gui/resources/window.view.json`
