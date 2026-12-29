# QuEst

Predict how strongly a protein quenches a dye at a given position, and the fluorescence decay that follows, before you make the mutant or to explain a measured donor lifetime.

## Steps

1. Choose the structure and the [attachment site](chisurf:tool/quenching_estimator#attachment_residue), or press [Load example](chisurf:example/quenching_estimator) for T4 lysozyme (PDB 148L).
2. Set the size of the [linker](chisurf:tool/quenching_estimator#av_linker_length) and of the dye.
3. For FRET, switch it on and give the acceptor its site.
4. Press [Simulate](chisurf:tool/quenching_estimator#simulate).
5. Read the [decay](chisurf:tool/quenching_estimator#tab_Plots%20%26%20Dynamics), the quantum yield and the mean lifetime.

## The model

QuEst (Peulen, Opanasyuk and Seidel, [10.1021/acs.jpcb.7b03441](https://doi.org/10.1021/acs.jpcb.7b03441)) simulates a dye on a flexible linker diffusing over a protein. Contact with a quenching residue (Trp, Tyr, His, Met, Pro, Cys) quenches the dye by photo-induced electron transfer (PET); with an acceptor dye the transfer of energy (FRET) is simulated too. The result is the donor fluorescence decay, from which the quantum yield and the lifetime follow.

## What goes in

| Panel | Content |
|---|---|
| **Structure** | The structure file and the attachment site (chain, residue, atom) of the donor. |
| **Dye** | Linker length and width and the dye radius: they define the accessible volume. The allowed sphere lets the linker leave its attachment atom; the obstacle radius scale is the factor on the atom radii. The grid resolution is the voxel size. |
| **Simulation** | Unquenched lifetime, the dye's diffusion coefficient, the ensemble (*walk*, *equilibrium* or *pde*), simulation time and step, the number of photons and the decay bins. |
| **Quenching** | The fallback contact radius; the per-residue chemistry is in the **Quenching Chemistry** tab. |
| **FRET** | Switch on to add an acceptor dye with its own attachment site, linker and diffusion, the Förster radius and κ². |
| **Advanced** | Parallel trajectories, slowing radius, random seed and output options. |

## Results

**Simulate** runs the project in the background; **Cancel** discards the result of a run (a single trajectory cannot be interrupted). The state line shows the donor quantum yield QY (1 means no quenching), the mean lifetime and, with FRET, the transfer efficiency E. The plots are the decay, the dye's distance from its mean position over the trajectory and its position autocorrelation. **Project JSON** shows the project as the command line (`csc quest`) reads it.

## Analysis page

The **Analysis** page (the switch at the top of the window) works in the other direction. From the lifetimes measured on many labelled sites, together with the free-dye titrations, it fits each dye's quench strength and stickiness. Its **Load example** loads the MalE data set. The page has its own **Help** and **Guide**, and its theory is in [Quenching inference](docs/concepts/quenching_inference.md).

## Problems

- **Quenching is a step in distance.** A quencher inside its contact radius quenches at its full rate, one outside not at all; the rates are a reference table, not a fit to your data.
- **The accessible volume defines the answer.** The defaults are IMP.bff's (linker 20 Å, width 4.5 Å, dye radius 3.5 Å, grid 0.9 Å). At that width 41 of the 151 Cβ sites of T4 lysozyme (148L, chain E) have **no** accessible volume and the run stops with "Accessible Volume is empty"; a narrower linker width (for example 0.5 Å) labels every site.
- **A prediction, not a measurement.** Compare with a measured donor-only lifetime; a mismatch is evidence about the structure or the linker.

## Learn more

- Introduction: [Introduction to structure and modelling](docs/getting_started/intro_structure.md)
- Theory: [Dye quenching by amino acids: photoinduced electron transfer at contact](docs/concepts/dye_quenching.md)
- Theory: [Quenching inference: stickiness and quench strength from measured lifetimes](docs/concepts/quenching_inference.md)
- Guide: [QuEst: predicting dye quenching at a labelling site](docs/guides/80_quenching_estimator.md)
- Guide: [QuEst Analysis: quench scale and stickiness from measured site lifetimes](docs/guides/111_quenching_analysis.md)
