---
type: Plugin Reference
title: QuEst
description: 'Structure-based simulation of dynamic PET quenching and FRET for dyes tethered to proteins by flexible linkers: accessible volume, Brownian dynamics and photon Monte-Carlo on IMP.bff.'
resource: chisurf/plugins/quenching_estimator/
tags: [reference, plugins, quenching-estimator, structure, computation]
anchor: plugin-quenching_estimator
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-quenching_estimator)=
# QuEst

**In ChiSurf:** [Structure → Computation → QuEst](chisurf:tool/quenching_estimator) · [load the example](chisurf:example/quenching_estimator) · [guided tour](chisurf:guide/quenching_estimator)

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
| **Dye** | Linker length and width and the dye radius: they define the accessible volume. The grid resolution is the voxel size. |
| **Simulation** | Unquenched lifetime, the dye's diffusion coefficient, simulation time and step, the number of photons and the decay bins. |
| **Quenching** | The fallback contact radius; the per-residue chemistry is in the **Quenching Chemistry** tab. |
| **FRET** | Switch on to add an acceptor dye with its own attachment site, linker and diffusion, the Förster radius and κ². |
| **Advanced** | Parallel trajectories, slowing radius, random seed and output options. |

## Results

**Simulate** runs the project in the background; **Cancel** discards the result of a run (a single trajectory cannot be interrupted). The state line shows the donor quantum yield QY (1 means no quenching), the mean lifetime and, with FRET, the transfer efficiency E. The plots are the decay, the dye's distance from its mean position over the trajectory and its position autocorrelation. **Project JSON** shows the project as the command line (`quest`) reads it.

## Analysis page

The **Analysis** page (the switch at the top of the window) works in the other direction. From the lifetimes measured on many labelled sites, together with the free-dye titrations, it fits each dye's quench strength and stickiness. Its **Load example** loads the MalE data set. The page has its own **Help** and **Guide**, and its theory is in [Quenching inference](/concepts/quenching_inference.md).

## Problems

- **Quenching is a step in distance.** A quencher inside its contact radius quenches at its full rate, one outside not at all; the rates are a reference table, not a fit to your data.
- **The accessible volume defines the answer.** The defaults are IMP.bff's (linker 20 Å, width 4.5 Å, dye radius 3.5 Å, grid 0.9 Å). At that width a third of the Cβ sites of T4 lysozyme have **no** accessible volume and the run stops with "Accessible Volume is empty"; a narrower linker width (for example 0.5 Å) labels every site.
- **A prediction, not a measurement.** Compare with a measured donor-only lifetime; a mismatch is evidence about the structure or the linker.

## Learn more

- Introduction: [Introduction to structure and modelling](/getting_started/intro_structure.md)
- Theory: [Dye quenching by amino acids: photoinduced electron transfer at contact](/concepts/dye_quenching.md)
- Theory: [Quenching inference: stickiness and quench strength from measured lifetimes](/concepts/quenching_inference.md)
- Guide: [QuEst: predicting dye quenching at a labelling site](/guides/80_quenching_estimator.md)
- Guide: [QuEst Analysis: quench scale and stickiness from measured site lifetimes](/guides/111_quenching_analysis.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `quenching_estimator` |
| Menu path | Structure → Computation → **QuEst** |
| Categories | Structure, Computation |
| Version | 19.8.13 |
| Surfaces | cli, emtk, services |
| State namespace | `quenching_estimator` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Analysis

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Data | `data_folder` | str |  |  | The measurement folder being analysed. Its three CSV tables are read when the folder is chosen; the titrations, lifetimes and kQ per dye are shown at once, before any fit. |
| Preset | `preset` | choice |  | choices: quick, full | How thoroughly the inverse fit searches. Changing it discards the solved graphs. |
| Stages | `stage_selection` | choice |  | choices: `stage_options` | Which stages to run: all of them in the declared order, or one stage and whatever it needs (stage A solves the joint graph, so C after A costs nothing more). |
| Workers | `workers` | int |  | 0 … 256 | Worker processes for the searches and Jacobians; 0 uses every CPU, 1 runs in this process. The numbers do not depend on it. |
| Profile likelihood | `profile` | bool |  |  | Also compute the profile likelihood of the quench scale (the data set's sub-graph refitted at fixed scale values). It costs about one joint fit per point. |

### Results

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Dye | `data_dye` | choice |  | choices: `dye_options` | The dye whose titrations and water quenching are plotted. |
| Stage | `view_stage` | choice |  | choices: `fit_stage_options` | The stage whose result is shown (A: AF488 and Cy3B in H2O; B: Atto655 in D2O; the naive H2O transfer test; C: Atto655 in D2O and H2O). |
| Data set | `view_block` | choice |  | choices: `block_options` | The data set of the stage (one dye in its solvents). |
| State | `status` | str |  |  | Outcome of the last simulation. |

### Structure

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Structure file | `pdb` | file |  |  | Path to the structure file (PDB/CIF), or a bare four-character RCSB PDB ID used for AV calculation. |
| Attachment chain | `attachment_chain` | str |  |  | Chain identifier of the amino acid residue where the dye is tethered. |
| Attachment residue | `attachment_residue` | int |  | -100000 … 100000 | Residue sequence number of the amino acid where the dye is tethered. |
| Attachment atom | `attachment_atom` | str |  |  | Atom name (e.g., CB, CA) used as the tethering point for the dye. |
| Structure | `structure_label` | str |  |  | Outcome of the last simulation. |

### Dye

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Linker length (Å) | `av_linker_length` | float |  | 0.0 … 200.0 | Maximum distance from attachment point to the center of the dye. |
| Linker width (Å) | `av_linker_width` | float |  | 0.0 … 50.0 | Width of the linker tethering the dye. |
| Dye radius (Å) | `av_radius1` | float |  | 0.0 … 50.0 | Exclusion radius representing the dye sphere (single-sphere approximation). |
| Allowed sphere (Å) | `av_allowed_sphere_radius` | float |  | 0.0 … 20.0 | Radius around the attachment atom inside which the linker ignores obstacles, so it can leave the atom it is tied to. On by default at FPS's 2.25 Å (0.5 × the 4.5 Å linker width); the attachment atom itself is never an obstacle. |
| Obstacle radius scale | `av_radius_scale` | float |  | 0.5 … 1.5 | Factor on the atoms' van der Waals radii (IMP's united-atom set) when they are obstacles to the linker and the dye. The default, 0.84, matches FPS's smaller Bondi radii: at it the T4L CB-site volumes agree with FPS's own routine. 1.0 uses IMP's radii as they are. |
| Grid resolution (Å) | `dg` | float |  | 0.1 … 5.0 | Grid resolution used to compute the accessible volume (AV) and diffusion search space. |

### Simulation

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Unquenched lifetime (ns) | `tau0` | float |  | 0.0 … 1000.0 | Fluorescence lifetime of the donor dye in the absence of quenching. |
| Donor diffusion coefficient (Å²/ns) | `donor_D` | float |  | 0.0 … 1000.0 | Diffusion coefficient of the donor dye in solution, when not interacting with the protein surface. |
| Ensemble | `ensemble` | choice |  | choices: walk, equilibrium, pde | Where the dye sits during the excited state. 'walk': Brownian walkers, each started from the equilibrium occupancy (w = product of slow_factor^-1 over the residues in range), and a photon race along each; FRET reads the transfer rate off the dyes' trajectories, with Monte-Carlo noise. 'equilibrium': the static limit, every position decays on its own at 1/tau0 + kQ, weighted by w; exact and fast, what the inverse fit uses. 'pde': the diffusion equation on the AV grid with stickiness as a potential and quenching as a sink, solved without sampling noise; it includes motion during the excited state, and its stationary state is the equilibrium ensemble. The walk and the PDE describe the same physics and agree to the walk's time-step bias. Both simulate FRET: the PDE's is the fast-acceptor limit (the acceptor averaged over its volume) entering as a transfer-rate field in the sink, so fret.acceptor_dynamics must be 'averaged'. |
| Simulation time (ns) | `t_max` | float |  | 0.0 … 1000000000.0 | Simulated time per trajectory block (walk ensemble). The walk covers parallel_trajectories × t_max in all, cut into walkers of 20–50 × tau0 (about 1000 of them) that each start from the equilibrium occupancy. Unused by the equilibrium and PDE ensembles. |
| Time step (ns) | `t_step` | float |  | 1e-06 … 1000.0 | Time step of the Brownian walk (walk ensemble). A smaller step shrinks the walk's bias at sticky boundaries; the equilibrium and PDE ensembles do not step. |
| Simulated photons | `n_photons` | int |  | 1 … 2147483647 | Number of excitation photons simulated to reconstruct the fluorescence decay histogram. |
| Decay bins | `n_bins` | int |  | 1 … 65535 | Number of time channels/bins used to construct the output decay histogram. |
| Coarse-grained structure | `coarse_grained` | bool |  |  | Reduce the structure to backbone plus CB before simulating, with CB moved to the side-chain centre of mass. Side-chain atoms are then absent, so every residue's quenching centre falls back to that CB pseudo-atom, and the accessible volume grows because side chains no longer block it. This is a modelling choice, not a speed optimisation: QuEst's cost is dominated by the AV grid rather than the atom count. |

### Quenching

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Fallback contact radius (Å) | `critical_distance` | float |  | 0.0 … 50.0 | Contact radius used by residue types that do not define their own quench_radius. It is measured from the dye centre to the residue's quenching centre, so it must exceed the dye radius plus van der Waals contact (typically 7-9 A for a 3.5 A dye). |

### FRET

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| FRET enabled | `fret_enabled` | bool |  |  | Whether a FRET acceptor dye is simulated to compute FRET efficiency and decay curves. |
| Förster radius (Å) | `fret_R0` | float |  | 0.0 … 500.0 | Förster radius R0 of the donor–acceptor pair, in Ångström like every other length in a project. Stored as the donor→acceptor cell of fret.R0_matrix; the transfer rate scales as (R0/r)^6, so entering nanometres makes FRET vanish. Typical xanthene pairs are 45–65 Å. |
| Orientation factor κ² | `fret_kappa2` | float |  | 0.0 … 4.0 | Orientation factor κ² of the transfer, between 0 (perpendicular transition dipoles) and 4 (collinear). QuEst does not model it: the dye is a point diffusing in a volume and has no dipole to orient, so this is the averaging regime you are asserting. The default 2/3 is the isotropic dynamic average, which is what a published Förster radius already assumes — leaving it there reproduces the rate exactly. Raise it only with evidence that both dyes are orientationally restricted. |
| Acceptor chain | `acceptor_chain` | str |  |  | Chain identifier of the residue where the FRET acceptor dye is attached. |
| Acceptor residue | `acceptor_residue` | int |  | -100000 … 100000 | Residue sequence number where the FRET acceptor dye is attached. |
| Acceptor atom | `acceptor_atom` | str |  |  | Atom name where the FRET acceptor dye is attached. |
| Acceptor linker length (Å) | `acceptor_linker_length` | float |  | 0.0 … 200.0 | Maximum distance from attachment point to the center of the FRET acceptor dye. |
| Acceptor linker width (Å) | `acceptor_linker_width` | float |  | 0.0 … 50.0 | Width of the linker tethering the FRET acceptor dye. |
| Acceptor dye radius (Å) | `acceptor_radius1` | float |  | 0.0 … 50.0 | Exclusion radius representing the FRET acceptor dye sphere. |
| Acceptor diffusion coefficient (Å²/ns) | `acceptor_D` | float |  | 0.0 … 1000.0 | Diffusion coefficient of the FRET acceptor dye when not interacting with the protein surface. |
| Acceptor dynamics | `acceptor_dynamics` | choice |  | choices: trajectory, averaged | How the acceptor is treated: 'trajectory' simulates its Brownian walk with its own diffusion coefficient and stickiness and uses the instantaneous donor-acceptor distance, 'averaged' averages over its static accessible volume (the fast-acceptor limit, valid only when it explores that volume quickly compared with the donor lifetime). The two disagree because a cloud is weighted uniformly while a trajectory is weighted by where the dye dwells. The 'pde' ensemble has no donor trajectory to pair one with, so it requires 'averaged'. |
| Acceptor slowing radius (Å) | `acceptor_slow_radius` | float |  |  | Radius around each amino-acid centre within which that residue slows the acceptor. Separate from the donor's: a cyanine and a rhodamine do not adhere to a protein surface in the same way. Defaults to the donor's value. |

### Advanced

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Parallel trajectories | `parallel_trajectories` | int |  | -1 … 1024 | Number of t_max-long trajectory blocks in the walk ensemble. The walkers are vectorised, so this sets the total simulated time, not a thread count. Use -1 for the number of CPU cores, capped at 8. |
| Slowing radius (Å) | `slow_radius` | float |  | 0.0 … 50.0 | Radius around each whole-protein amino-acid center where that residue type contributes its slow_factor to the diffusion coefficient grid. |
| Save AV files | `save_avs` | bool |  |  | Whether to save the calculated accessible volume grids as XYZ files. |
| Output file prefix | `output_file` | str |  |  | Base filename prefix used when saving simulation outputs, trajectories, and decays. |
| Trajectory skip frames | `skip_frame` | int |  | 1 … 1000000 | Subsampling factor for writing trajectory frames to coordinates files. |
| Random seed | `random_seed` | int |  | 0 … 2147483647 | Seed for the Monte-Carlo simulation. When set, both the diffusion trajectory and the photon trace are seeded, so repeated runs of the same project reproduce the same decay and quantum yield exactly. Leave unset for an independent random run; the photon trace then uses a faster multi-threaded kernel. |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `quest.template` | no | Return a minimal valid project, optionally with FRET. |
| `quest.validate` | no | Check a project and report why it is malformed. |
| `quest.simulate` | yes | Run one simulation and return the decay and derived metrics. |
| `quest.scan` | yes | Simulate a set of labeling sites and return one record each. |
| `quest.parameter_catalog` | no | Return the parameter catalog (labels, units, help), optionally translated. |
| `quest.dyes.list` | no | Return the dye presets. |
| `quest.dyes.save` | no | Add or replace a dye preset. |
| `quest.quenching_defaults` | no | Return the residue-type PET chemistry defaults. |
| `quest.structure.metadata` | no | Return the chains, residues and atoms of a structure file. |
| `quest.runs.list` | no | Return run-artefact summaries, newest first. |
| `quest.runs.get` | no | Return a finished run's result. |
| `quest.locales` | no | List the languages QuEst's labels and help text are available in. |
| `quest.contract.describe` | no | Return the contract: methods, schemas, error codes and where serialization happens. |
| `quest.jobs.list` | no | Return the running and recent operations. |
| `quest.jobs.get` | no | Return one operation's status and progress. |
| `quest.jobs.cancel` | no | Ask a running operation to stop at its next checkpoint. |
| `quest.analysis.template` | no | Everything quest.analysis.run accepts, read from settings/analysis/{stages,fit_parameters}.yaml: the stages in run order with their titles and graphs, the presets as differences to the full settings, every declared fit setting, the shipped data folder and the declared result tables. |
| `quest.analysis.run` | yes | The Bayesian graph fit of measured site lifetimes against the site model (stages A, B, naive_h2o, C, summary). Always a job: listed by quest.jobs.list, with progress and a cooperative cancel (quest.jobs.cancel) that stops at the next search, joint-fit evaluation or profile point. The declared tables, summary.json and report.md are written to the output folder or the run directory. |
| `quest.analysis.result` | no | A job this server ran (by job_id) returns the full result with plot data; a stored run (by its directory name under jobs/) returns its summary.json and run record. A job still running fails with job_not_finished, a cancelled one with operation_cancelled. |
| `quest.analysis.site_table` | yes | The per-voxel features of one labelled site (neighbour counts per residue group, quencher contacts, water exposure) that the site model evaluates, from the cache or built on IMP.bff. Building one takes seconds to a minute. |

## Source

- Plugin package: `chisurf/plugins/quenching_estimator/`
- Manifest: {src}`chisurf/plugins/quenching_estimator/manifest.json`
- UI spec: {src}`chisurf/plugins/quenching_estimator/gui/analysis.view.json`
- UI spec: {src}`chisurf/plugins/quenching_estimator/gui/quest.view.json`
