---
name: time-resolved-anisotropy
description: Analyze time-resolved fluorescence anisotropy decays (TRFA) to determine rotational correlation times, fundamental anisotropy, and hindered rotational dynamics (wobbling-in-a-cone). Use when analyzing polarized decay data (parallel/perpendicular or VV/VH).
triggers: [anisotropy decay, time resolved anisotropy, trfa, rotational correlation, g factor, wobbling in a cone, hindered rotor, vv vh, polarized decay]
experiments: [TCSPC, Anisotropy]
tools: [load_data, create_fit, run_fit, get_fit, plot_fit]
---

# Time-Resolved Fluorescence Anisotropy (TRFA)

Time-resolved fluorescence anisotropy measures the rotational diffusion of a fluorophore or labeled macromolecule by monitoring polarized fluorescence intensity decays following polarized excitation.

## 1. Physical Principles

### 1.1 Polarization Components and G-Factor
With vertically polarized excitation, two orthogonal polarization components are detected:
- $I_{VV}(t)$: Intensity with vertical emission polarizer (parallel, $\parallel$)
- $I_{VH}(t)$: Intensity with horizontal emission polarizer (perpendicular, $\perp$)

The instrument sensitivity factor $G$ corrects for polarization bias in optics and detectors:
$$G = \frac{\int I_{HV}(t)\, dt}{\int I_{HH}(t)\, dt}$$
or determined via tail-matching or reference dye of known zero residual anisotropy.

The experimental anisotropy decay $r(t)$ is defined as:
$$r(t) = \frac{I_{VV}(t) - G \cdot I_{VH}(t)}{I_{VV}(t) + 2 G \cdot I_{VH}(t)}$$
With a high-NA objective the polarisation mixing factors $l_1, l_2$ enter the denominator,
$(1-3l_2) I_{VV} + (2-3l_1) G I_{VH}$ (ChiSurf's `rt_curves`; $G = S_\parallel/S_\perp$, the VV/VH tail ratio of a
fast rotor). The routing channel that is VV must be checked, not assumed (`tcspc-pol-resolved`, step 1).

### 1.2 Rotational Models

1. **Isotropic Rigid Rotor (Single Rotational Correlation Time)**:
   $$r(t) = r_0 \exp\left(-\frac{t}{\theta}\right)$$
   where:
   - $r_0$: Fundamental anisotropy at $t=0$ (typically $\sim 0.38 - 0.40$ for collinear absorption and emission transition dipole moments).
   - $\theta$: Rotational correlation time, related by the Stokes-Einstein-Debye relation:
     $$\theta = \frac{\eta V_h}{k_B T} = \frac{\eta M (\bar{\nu} + \delta)}{R T}$$
     ($V_h$ is the hydrated hydrodynamic volume, $\eta$ is solvent viscosity).

2. **Multi-Exponential / Associative Rotation (Segmental + Global)**:
   For a flexible dye attached to a large protein or nucleic acid:
   $$r(t) = r_0 \left[ \beta_{\text{local}} \exp\left(-\frac{t}{\theta_{\text{local}}}\right) + \beta_{\text{global}} \exp\left(-\frac{t}{\theta_{\text{global}}}\right) \right]$$
   with $\beta_{\text{local}} + \beta_{\text{global}} = 1$.

3. **Wobbling-in-a-Cone Model**:
   Describes restricted rotational diffusion of a dye within a cone of semi-angle $\theta_c$, followed by overall rotational tumbling of the macromolecule:
   $$r(t) = r_0 \left[ S^2 + (1 - S^2)\exp\left(-\frac{t}{\theta_{\text{int}}}\right) \right] \exp\left(-\frac{t}{\theta_{\text{global}}}\right)$$
   The spatial order parameter $S$ gives the cone angle:
   $$S = \frac{1}{2} \cos\theta_c (1 + \cos\theta_c)$$
   $$r_\infty / r_0 = S^2$$

## 2. Fitting Procedure in ChiSurf

1. **Calibrate or Set G-Factor**:
   - Ensure the $G$-factor is measured accurately from a freely rotating small dye (e.g., Rhodamine 110, fluorescein) or tail-matching where $r(t) \to 0$.
2. **Direct Simultaneous (Global) Deconvolution**:
   - Do NOT simply compute $r(t)$ directly and fit it with non-linear least squares because noise in $I_\parallel(t)$ and $I_\perp(t)$ is Poissonian, but noise in $r(t)$ is complex and highly non-Gaussian.
   - Fit $I_{VV}(t)$ and $I_{VH}(t)$ simultaneously with:
     $$I_{VV}(t) = \frac{1}{3} I(t) [1 + 2 r(t)] \otimes \text{IRF}_{VV}(t)$$
     $$I_{VH}(t) = \frac{1}{3 G} I(t) [1 - r(t)] \otimes \text{IRF}_{VH}(t)$$
3. **Verify Parameter Limits**:
   - Check $r_0 \le 0.40$ (theory limit for one-photon excitation).
   - Check that local correlation time $\theta_{\text{local}} < \theta_{\text{global}}$.
   - For globular proteins, estimate expected $\theta \approx 0.4 - 0.5 \text{ ns/kDa}$ at room temperature in water.
