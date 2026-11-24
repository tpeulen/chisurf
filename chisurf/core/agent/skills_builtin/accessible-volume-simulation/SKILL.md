---
name: accessible-volume-simulation
description: Calculate Accessible Volumes (AV) and theoretical FRET distances/distributions for fluorophores covalently attached to biomolecular structures (PDB). Use when planning labeling positions, checking steric dye accessibility, or comparing FRET measurements with structural models.
triggers: [accessible volume, av simulation, av dye, fps, dye cloud, pdb dye, linker simulation, fret restraint, dye volume]
experiments: [PDB, Structure, FRET]
tools: [run_python, load_data, write_file]
---

# Accessible Volume (AV) Simulation for Structural FRET

Accessible Volume (AV) simulation computes the spatial probability distribution of a fluorescent dye attached via a flexible chemical linker to a macromolecule (protein or nucleic acid). It connects atomic coordinates from PDB files with experimentally measured FRET distances.

## 1. Physical Principles

### 1.1 The AV Geometric Model
A fluorophore is modeled as a set of dimensions:
- Linker length $L_{\text{linker}}$ (typically $\sim 15 - 25$ Å).
- Linker width $w_{\text{linker}}$ (typically $\sim 4.5$ Å).
- Dye radii $R_{1}, R_{2}, R_{3}$ (modeling the fluorophore core as an ellipsoid or sphere).

The algorithm calculates the steric volume accessible to the dye center without clashing with the van der Waals surface of the biomolecule:
$$V_{\text{acc}} = \{ \vec{r} \in \mathbb{R}^3 \mid \|\vec{r} - \vec{r}_{\text{attach}}\| \le L_{\text{linker}} \text{ and } \text{no clash with target atoms} \}$$

### 1.2 Mean Positions and FRET-Averaged Distances
From the discretized cloud of accessible positions $\vec{r}_i$ for donor ($D$) and acceptor ($A$):
1. **Mean dye position**:
   $$\langle \vec{R}_D \rangle = \frac{1}{N_D} \sum_{i=1}^{N_D} \vec{r}_{D,i}, \quad \langle \vec{R}_A \rangle = \frac{1}{N_A} \sum_{j=1}^{N_A} \vec{r}_{A,j}$$
   $$\bar{R}_{DA} = \| \langle \vec{R}_D \rangle - \langle \vec{R}_A \rangle \|$$

2. **Distance Distribution $P(R)$**:
   $$P(R) = \frac{1}{N_D N_A} \sum_{i=1}^{N_D} \sum_{j=1}^{N_A} \delta(R - \|\vec{r}_{D,i} - \vec{r}_{A,j}\|)$$

3. **FRET-Averaged Distance $\langle R_{DA} \rangle_E$**:
   Due to the non-linear $R^{-6}$ dependence of Förster resonance energy transfer:
   $$\langle R_{DA} \rangle_E = \left[ \int P(R) R^{-6} \, dR \right]^{-1/6}$$
   Note: $\langle R_{DA} \rangle_E$ is always shorter than the linear mean $\langle R_{DA} \rangle$ because closer configurations transfer with dramatically higher efficiency.

## 2. Using ChiSurf's AV Module

ChiSurf provides fast, optimized AV simulation in `chisurf.core.structure.av`:

```python
from chisurf.core.structure.av import DyeDefinition, simulate_av
# Standard dye parameters (e.g., Alexa 488, Alexa 647, Cy3, Cy5)
# Define attachment residue and atom (e.g. C-beta of Cysteine)
```

### Procedure:
1. Load or fetch PDB structure.
2. Select attachment residues (e.g., Cys mutation positions for maleimide chemistry).
3. Set dye parameters:
   - Donor (e.g., Alexa 488: $L = 20.0$ Å, $w = 4.5$ Å, $R = 3.5$ Å).
   - Acceptor (e.g., Alexa 647: $L = 22.0$ Å, $w = 4.5$ Å, $R = 4.0$ Å).
4. Run AV calculation on grid (voxel size $\sim 0.7 - 1.0$ Å).
5. Compute distance histogram $P(R)$ and $\langle R_{DA} \rangle_E$ with Förster radius $R_0$.
6. Compare with experimental FRET transfer efficiency $E = \frac{1}{1 + (R / R_0)^6}$.
