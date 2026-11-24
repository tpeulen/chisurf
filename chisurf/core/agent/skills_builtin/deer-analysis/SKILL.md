---
name: deer-analysis
description: >-
  Fit Double Electron-Electron Resonance (DEER / PELDOR) dipolar time-domain traces
  for nanometer-scale distance distributions between spin labels and evaluate background decay.
  Use when the user mentions DEER, PELDOR, dipolar evolution, spin labeling, or .dta/.dsc files.
triggers:
  - deer
  - dipolar
  - pulsed epr
  - spin label
  - peldor
  - tikhonov
  - distance distribution deer
  - dipolar evolution
experiments: [DEER]
tools:
  - load_data
  - create_fit
  - run_fit
  - set_parameter
  - fit_report
  - plot_fit
---

# Double Electron-Electron Resonance (DEER) Analysis

DEER (or PELDOR) measures the magnetic dipole-dipole coupling between electron spin labels
(typically nitroxide or Gd(III) probes) to determine distance distributions in the 1.5–8.0 nm range.

The raw time-domain signal $V(t)$ is a product of intramolecular dipolar oscillations $F(t)$
and an intermolecular background decay $B(t)$ resulting from homogeneous spin distributions:
$V(t) = V_0 \cdot [1 - \Delta + \Delta \cdot F(t)] \cdot B(t)$.

## The Procedure

1. **Load Dipolar Evolution Data**:
   - Call `load_data()` with `.dta` or `.dsc` files.
2. **Background Correction**:
   - Model the background decay $B(t) = \exp(-k \cdot t^{D/3})$, where $D \approx 3$ represents 3D homogeneous spin dispersion.
3. **Select the Distance Distribution Model**:
   - **Parametric Models**: Call `create_fit(model_name="DEER Gaussian(s)")` or `create_fit(model_name="DEER Rice")`
     when testing hypotheses with 1–3 discrete conformational states.
   - **Model-Free Approaches**: Call `create_fit(model_name="DEER model-free (Tikhonov)")` or
     `create_fit(model_name="DEER model-free (MaxEnt)")` when the distance distribution shape is arbitrary or unknown.
4. **Optimize and Evaluate**:
   - Call `run_fit()` to fit mean distance $\langle r \rangle$, distribution width $\sigma_r$, and modulation depth $\Delta$.
   - Call `fit_report()` to check $\chi^2_r$ and residual quality.
   - Call `plot_fit()` to inspect the dipolar trace fit and the resulting distance distribution $P(r)$.
