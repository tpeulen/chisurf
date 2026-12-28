# HydroPro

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

- Introduction: [Introduction to structure and modelling](docs/getting_started/intro_structure.md)
- Theory: [Hydrodynamics of rigid macromolecules: how fast a structure diffuses and tumbles](docs/concepts/hydrodynamics.md)
- Theory: [Time-resolved fluorescence anisotropy](docs/concepts/anisotropy.md)
- Guide: [HydroPro: diffusion coefficients from a structure](docs/guides/79_hydropro.md)
- Literature: {cite}`garciadelatorre2000`; {cite}`ortega2011`; {cite}`garciadelatorre2007`; {cite}`peulen2017`; [HYDROPRO download page](https://leonardo.inf.um.es/macromol/programs/hydropro/hydropro.htm)
