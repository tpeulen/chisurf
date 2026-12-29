---
type: Getting Started
title: Introduction to structure and modelling
description: How a measured FRET distance is compared with a structural model (the volume the dyes can reach, the three distance measures, the orientation factor), what you need, the path through ChiSurf, and the usual mistakes.
tags: [getting-started, introduction, structure, modelling, fret, accessible-volume, distance]
anchor: intro-structure
---

(intro-structure)=
# Introduction to structure and modelling

(intro-structure-question)=
## The question

- Does my structural model agree with the measured FRET distances?
- Which of many candidate models (docking poses, frames of a simulation,
  conformers) agrees best?
- Where should the dyes be attached so that the measurement can distinguish
  the models?

(intro-structure-principle)=
## The principle

FRET does not measure the distance between two atoms of the biomolecule. It
measures the transfer between two **dyes**, and each dye sits at the end of a
flexible linker that is 10 to 20 Å long. During a measurement the dye visits
all positions that its linker and the surface of the molecule allow. This set
of positions is the **accessible volume** (AV).

```{figure} figures/principle_structure.png
:name: fig-principle-structure
:width: 90%

Two dyes on linkers. The measured efficiency is an average over all pairs of
donor and acceptor positions. The distance between the mean dye positions,
$R_{mp}$, differs from the distance between the attachment atoms.
```

To compare a model with a measurement, ChiSurf goes *from the structure to the
observable*, not the other way:

1. Compute the accessible volume of the donor and of the acceptor on the model.
2. Compute the distribution of distances between all pairs of positions.
3. Compute from this distribution the quantity that was measured, and compare.

Which quantity was measured depends on the experiment. Three distances are in
use, and they differ by several ångström for the same pair of volumes:

| Symbol | Meaning | Comes from |
|---|---|---|
| $\langle R_{DA}\rangle$ | mean of the distance distribution | a distance distribution fitted to a decay |
| $\langle R_{DA}\rangle_E$ | the distance that corresponds to the mean efficiency, $R_0\,(1/\langle E\rangle - 1)^{1/6}$ | an efficiency from intensities |
| $R_{mp}$ | distance between the mean positions of the two dyes | a geometric quantity; used as a restraint in modelling |

The efficiency also depends on the relative orientation of the dyes through
the factor $\kappa^2$, which enters the Förster radius $R_0$. The usual value
$\kappa^2 = 2/3$ holds when both dyes rotate freely and fast. The measured
anisotropy tells how far this is true.

Theory: {ref}`concept-accessible-volume`, {ref}`concept-fret`,
{ref}`concept-kappa2-orientation`, {ref}`concept-distance-distributions`,
{ref}`concept-structure-trajectories`, {ref}`concept-protein-monte-carlo`,
{ref}`concept-dye-quenching`, {ref}`concept-hydrodynamics`.

(intro-structure-measure)=
## What you need

| Input | Why | Without it |
|---|---|---|
| Distances with their uncertainties, and the information which of the three distances each one is | the comparison is made on the measured quantity | errors of several ångström from the wrong conversion |
| The Förster radius $R_0$ for your dyes on your sample: donor quantum yield, spectra, refractive index | $R_0$ scales every distance | a systematic error in all distances |
| The anisotropy of donor and acceptor on the sample | it limits $\kappa^2$ | an unknown orientation error |
| The structural models (PDB, mmCIF, trajectory) with the labelled residues | the accessible volumes are computed on them | nothing to compare with |
| The linker length, linker width and dye radius of each dye | they define the accessible volume | wrong mean dye positions |

(intro-structure-path)=
## The path through the program

1. **Förster radius.** *Tools → Calculators → Spectra Downloader* and
   *Tools → Calculators → FRET Calculator* compute $R_0$ from spectra and
   convert between efficiency and distance ({doc}`/guides/83_spectra_and_r0`,
   {doc}`/guides/107_fret_calculator`).
2. **Dyes on the structure.** *Structure → Modelling → ChiMOL* loads the
   structure and a labelling plan, computes the accessible volume of each dye
   and draws the distances between the mean dye positions
   ({doc}`/guides/44_molecular_viewer`). {doc}`/guides/23_accessible_volume`
   shows how the three distances are computed.
3. **Orientation.** *Tools → Calculators → Kappa2 Distribution* gives the
   distribution of $\kappa^2$ that is compatible with the measured anisotropies
   ({doc}`/guides/61_kappa2_distribution`).
4. **Many models.** *Structure → FRET → Docking & Screening* ranks models by
   their agreement with a set of distances ({doc}`/guides/88_fret_docking`).
   Its window needs an IMP.bff that was built with IMP; the installers contain
   the build without it. There the commands `csc fret evaluate` and
   `csc fret screen` compute the distances of each model from its accessible
   volumes and its χ² against the measured ones (same guide).
   *Structure → Trajectory → FRET* computes FRET observables along a
   trajectory ({doc}`/guides/81_trajectory_tools`).
5. **Fit a structure to decays directly.** The TCSPC model
   `FRET: Structure fit` uses the accessible volumes inside the decay model
   ({doc}`/manual/fit_models`).
6. **Related predictions from the structure.** Quenching of a dye by nearby
   amino acids (*Structure → Computation → QuEst*,
   {doc}`/guides/80_quenching_estimator`) and diffusion and rotation of the
   whole molecule (*Structure → Computation → HydroPro*,
   {doc}`/guides/79_hydropro`).

(intro-structure-mistakes)=
## The usual mistakes

- **Comparing a FRET distance with the Cα–Cα or Cβ–Cβ distance.** The linkers
  add up to tens of ångström. Compare with the distance computed from the
  accessible volumes.
- **Mixing the three distances.** An efficiency from intensities gives
  $\langle R_{DA}\rangle_E$, not $R_{mp}$ and not $\langle R_{DA}\rangle$.
- **A Förster radius from a table.** A tabulated $R_0$ is valid for the
  quantum yield, the solvent and the $\kappa^2$ it was computed for.
- **Assuming $\kappa^2 = 2/3$ for a dye that sticks.** A high residual
  anisotropy means the dye is not free. Use the $\kappa^2$ distribution to
  enlarge the uncertainty of the distance.
- **More model parameters than distances.** A handful of distances cannot
  determine a flexible structure. Count the degrees of freedom and report the
  set of models that agree, not one best model.
- **Dyes that change the molecule.** Check the activity of the labelled sample
  and prefer labelling positions on the surface.

## Continue

- Theory: {ref}`concept-accessible-volume`.
- Step by step: {doc}`/guides/23_accessible_volume`,
  {doc}`/guides/88_fret_docking`.
- Symbols and units: {ref}`symbols-and-units`.
