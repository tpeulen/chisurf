---
name: pda-analysis
description: >-
  Photon Distribution Analysis (PDA) on single-molecule bursts: separate shot-noise
  broadening from true conformational distance distributions and determine
  conformational exchange rates. Use when the user asks for PDA, shot-noise analysis,
  or conformational dynamics from smFRET bursts.
triggers:
  - pda
  - photon distribution
  - shot noise
  - pda2c
  - conformational dynamics
  - distance distribution pda
  - dynamic fret
experiments: [PDA, TCSPC]
tools:
  - run_burst_analysis
  - inspect_bursts
  - select_species
  - create_fit
  - run_fit
  - set_parameter
  - fit_report
  - plot_fit
---

# Photon Distribution Analysis (PDA)

In single-molecule FRET, the apparent efficiency $E = N_A / (N_D + N_A)$ of bursts is broadened
by binomial photon shot noise due to limited photon counts per burst. A broad distribution could
mean multiple discrete states, conformational flexibility, or simply low photon counts.

Photon Distribution Analysis models the exact theoretical photon statistics by convolving binomial
emission probabilities with the empirical burst size distribution, rigorously disentangling
shot-noise broadening from real physical heterogeneity.

## The Procedure

1. **Burst Search and Gating**:
   - Call `run_burst_analysis()` on the single-molecule measurement.
   - Call `inspect_bursts()` to check count, duration, and $E/S$ distributions.
   - Call `select_species()` to filter for donor-acceptor labelled bursts (excluding donor-only or acceptor-only).
2. **Create the PDA Fit**:
   - Call `create_fit(model_name="PDA2c-Gaussian-distance")` (for continuous conformational distributions)
     or `create_fit(model_name="PDA2c-discrete")` (for 2 or 3 discrete conformational states).
3. **Parameter Setup**:
   - Set the Förster radius $R_0$ (e.g. 52 Å for Alexa 488 / Alexa 647).
   - Set donor-only lifetime $\tau_{D0}$.
   - If conformational interconversion happens within the burst transit time (0.1–5 ms),
     enable the dynamic exchange parameters ($k_{12}, k_{21}$).
4. **Optimize and Report**:
   - Call `run_fit()` to fit mean donor-acceptor distances, distribution widths, and population fractions.
   - Call `fit_report()` to verify $\chi^2_r$.
   - Call `plot_fit()` to display the experimental photon count histogram and theoretical PDA fit.
