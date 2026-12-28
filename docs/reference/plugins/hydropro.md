---
type: Plugin Reference
title: HydroPro
description: Graphical front-end to the HYDROPRO / HYDRO++ suite for computing hydrodynamic properties (e.g. translational diffusion coefficient) from atomic or bead-model structures.
resource: chisurf/plugins/modelling/hydropro/
tags: [reference, plugins, hydropro, structure, computation]
anchor: plugin-hydropro
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-hydropro)=
# HydroPro

**In ChiSurf:** [Structure → Computation → HydroPro](chisurf:tool/hydropro) · [load the example](chisurf:example/hydropro) · [guided tour](chisurf:guide/hydropro)

Predict from a structure how fast a rigid protein diffuses and rotates.

## What goes in

Structures (PDB) and the external program HYDROPRO.

## Steps

1. Choose the [Executable](chisurf:tool/hydropro#Executable).
2. Add the [structures](chisurf:tool/hydropro#workspace_input_rows), or press [Load example](chisurf:example/hydropro) for a sphere with a known answer.
3. Set **INDMODE** and [AER](chisurf:tool/hydropro#aer) together, then [viscosity](chisurf:tool/hydropro#eta) (poise) and temperature.
4. Press [Run](chisurf:tool/hydropro#Run) and save the table.

The tool writes the input for the external **HYDROPRO** program, runs it once per
structure, and collects the translational diffusion coefficient $D_t$
(cm²/s) into the table. The program is **not** part of ChiSurf: download it
from the García de la Torre group. Its binaries are for Windows and Linux; on
macOS the tool can prepare the input but cannot run it.

## The settings that decide the answer

**INDMODE and AER go together.** Mode 1 (a sphere around every atom, shell
calculation) with AER = 2.9 Å is the reference. Mode 2 uses 4.8 Å and mode 4
uses 6.1 Å. AER already contains the hydration layer and was calibrated once
for all proteins, so keep it at these values. Changing INDMODE does not change
AER for you.

**T and ETA set every diffusion coefficient**, which scales as $T/\eta$. ETA is
in poise: water at 20 °C is 0.01 P. Enter your buffer's viscosity if it is not
water.

**RM, VBAR and RHO do not change $D_t$.** They enter only the sedimentation
coefficient and the intrinsic viscosity. The default RM of 100 000 Da is a
placeholder.

**The structure is the model.** HYDROPRO counts every non-hydrogen atom
except water oxygens, ligands and detergent included. A missing loop makes the
molecule smaller and faster.

## Results

The table shows $D_t$ only. Each structure runs in `~/.hydropp_gui/job_NNN`,
and the full report `<name>-res.txt` there holds the radius of gyration, the
rotational diffusion coefficient and the five rotational relaxation times you
compare with an anisotropy decay, plus the sedimentation coefficient and the
intrinsic viscosity. The job folders are reused, so the next run overwrites
them.

For FCS, $\tau_D = w_{xy}^2/(4D_t)$. For T4 lysozyme a Stokes–Einstein
sphere with 0.3 g/g hydration gives $D_t \approx 1.1\times10^{-6}$ cm²/s and
$\rho \approx 8$ ns at 20 °C.

## Problems

* An executable whose file name does not contain `hydropro` is treated as
  HYDRO++. Its input gets **T**, **ETA**, **RM**, **VBAR**, **RHO**, **NTRIALS**
  and **Full diffusion tensor** from the form. **INDMODE**, **AER** and the
  σ settings are not used, because HYDRO++ reads a bead model that is already
  built; the scattering curve and the distance distribution are left out.
* The calculation is for one rigid conformation. Flexible proteins are
  slower than predicted.
* The tool does not interpret the structure or build a bead model itself: it
  passes the file to the program, which expects a PDB file (HYDROPRO) or a
  bead coordinate file (HYDRO++). Supplying a suitable file and checking the
  result against the program's own report is up to you.

On the command line: `csc hydropro run`.

## Learn more

- Introduction: [Introduction to structure and modelling](/getting_started/intro_structure.md)
- Theory: [Hydrodynamics of rigid macromolecules: how fast a structure diffuses and tumbles](/concepts/hydrodynamics.md)
- Theory: [Time-resolved fluorescence anisotropy](/concepts/anisotropy.md)
- Guide: [HydroPro: diffusion coefficients from a structure](/guides/79_hydropro.md)
- Literature: {cite}`garciadelatorre2000`; {cite}`ortega2011`; {cite}`garciadelatorre2007`; {cite}`peulen2017`; [HYDROPRO download page](https://leonardo.inf.um.es/macromol/programs/hydropro/hydropro.htm)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `hydropro` |
| Menu path | Structure → Computation → **HydroPro** |
| Categories | Structure, Computation |
| Version | 1.0.0 |
| Surfaces | cli, emtk, services |
| State namespace | `hydropro` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Executable & input

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Executable | `exe_path` | str |  | Path to the HYDROPRO or HYDRO++ executable. The flavour is auto-detected from the filename. |
| Structures | `struct_files` | str |  | Comma-separated structural files (PDB or bead coordinate files). Picked in the Input table below. |

### Primary model

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| INDMODE | `indmode` | choice | choices: 1, 2, 4 | 1 = atomic/shell; 2 = residue/shell; 4 = residue/bead. |
| AER | `aer` | float | 0.0 … 50.0 (step 0.1) | Hydrodynamic radius of primary elements. Typical: 2.9 (mode 1), 4.8 (2), 6.1 (4). |
| NSIG | `nsig` | int | -1 … 50 | Number of minibead radii (>2, typically 5–8). Use -1 for automatic SIGMIN/SIGMAX. |
| SIGMIN | `sigmin` | float | 0.0 … 50.0 (step 0.1) | Minimum minibead radius (shell modes 1/2 when NSIG ≠ -1). |
| SIGMAX | `sigmax` | float | 0.0 … 50.0 (step 0.1) | Maximum minibead radius (shell modes 1/2 when NSIG ≠ -1). |

### Solvent & macromolecule

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| T | `t` | float | -20.0 … 200.0 (step 1.0) | Temperature in centigrade. |
| ETA | `eta` | float | 0.0 … 10.0 (step 0.001) | Solvent viscosity in poises (water at 20 °C ≈ 0.01 P). |
| RM | `rm` | float | 0.0 … 1000000000.0 (step 1000.0) | Molecular weight in daltons. |
| VBAR | `vbar` | float | 0.0 … 5.0 (step 0.01) | Partial specific volume (proteins ≈ 0.73–0.75 cm³/g). |
| RHO | `rho` | float | 0.0 … 5.0 (step 0.01) | Solution (≈ solvent) density in g/cm³. |

### Optional calculations

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| NQ | `nq` | int | -1 … 1000 | Scattering q values: 0 omit, -1 automatic, >0 specify QMAX. |
| QMAX | `qmax` | float | 0.0 … 1000000000.0 | Upper limit of scattering variable q (only when NQ > 0). |
| NS | `ns` | int | -1 … 1000 | Intervals for the distance distribution p(r): 0 omit, -1 automatic, >0 specify RMAX. |
| RMAX | `rmax` | float | 0.0 … 1000000000.0 | Maximum distance for p(r) (only when NS > 0). |
| NTRIALS | `ntrials` | int | 0 … 100000000 | Monte-Carlo trials for the covolume calculation (0 to omit; very time-consuming). |
| Full diffusion tensor | `idif` | bool |  | IDIF=1: output the full 6×6 diffusion tensor and diffusion centre. |

### Results

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Status | `status` | str |  | Outcome of the last run. |

### General

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Status | `status` | str |  | Outcome of the last run. |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `hydropro.run` | no | Run HYDROPRO/HYDRO++ over structures and return diffusion coefficients. |
| `hydropro.parse_res` | no | Parse a HYDRO *.res report for the translational diffusion coefficient. |

## Source

- Plugin package: `chisurf/plugins/modelling/hydropro/`
- Manifest: {src}`chisurf/plugins/modelling/hydropro/manifest.json`
- UI spec: {src}`chisurf/plugins/modelling/hydropro/gui/hydropro.view.json`
- UI spec: {src}`chisurf/plugins/modelling/hydropro/gui/hydropro_emtk.view.json`
