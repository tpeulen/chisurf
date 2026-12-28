---
name: simulate-and-fit-fcs
description: >-
  Simulate a single-molecule confocal TTTR photon stream of diffusing species,
  calculate multi-tau correlation with tttrlib, fit the FCS curve for diffusion
  coefficient and particle number, and generate the fit plot. Use when the user
  asks to simulate TTTR or FCS data, correlate photon streams, or demonstrate a fit.
triggers:
  - simulate tttr
  - simulate fcs
  - simulate and correlate
  - fcs simulation
  - simulate diffusion
  - diffusing simulation
  - simulate photon stream
experiments: [FCS]
tools:
  - simulate_tttr_and_correlate
  - create_fit
  - run_fit
  - get_fit
  - set_parameter
  - fit_report
  - plot_fit
---

# Simulating and Fitting FCS Data

Fluorescence Correlation Spectroscopy (FCS) analyzes the temporal fluctuations of
fluorescence intensity as fluorescent molecules diffuse through a confocal observation volume.
The correlation decay reflects the translational diffusion time ($\tau_D$), and the amplitude
$G(0)$ carries the inverse of the average number of particles in the focal volume ($1/N$).

## The Procedure

1. **Simulate photons and correlate**:
   Call `simulate_tttr_and_correlate(diffusion_coefficients=[50.0], lifetimes=[3.5], n_photons=50000)`.
   This uses `tttrlib.SimEngine` to generate 3D brownian diffusion of molecules through a Gaussian focus
   and `tttrlib.Correlator` to compute the multi-tau autocorrelation curve $G(\tau)$.
   Diffusion coefficients are in $\mu\text{m}^2/\text{s}$, as in the FCS models.
   The dataset is saved with its lag time in ms and registered into ChiSurf automatically.
2. **Create the FCS fit**:
   Call `create_fit(model_name="fcs")`. The model `FCS (general: diffusion + bunching/anticorr)`
   will be created on the dataset, and its fit range is initialized automatically.
3. **Calibrate observation volume parameters**:
   Call `get_fit()` to inspect the parameters.
   - `w_r` (lateral waist, in nm) is fixed to the calibrated focus size (default 250 nm).
   - `w_z` (axial dimension, in nm) and `D` (diffusion coefficient, in $\mu\text{m}^2/\text{s}$) are free.
4. **Run the fit**:
   Call `run_fit()` to optimize the parameters using Levenberg-Marquardt or simplex algorithms.
5. **Inspect fit quality**:
   Call `fit_report()`.
   - $\chi^2_r \approx 1$ indicates that the 3D diffusion model accurately accounts for the correlation curve within statistical noise.
   - Durbin-Watson statistic near 2 confirms that the residuals are uncorrelated.
6. **Show the fit to the user**:
   Call `plot_fit(path="simulated_fcs_fit.png")`. The user can see the experimental points, the fitted 3D diffusion curve, and the normalized residuals.
