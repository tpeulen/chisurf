---
name: flcs-analysis
description: >-
  Fluorescence Lifetime Correlation Spectroscopy (FLCS): compute lifetime-based
  statistical species filters and evaluate species-filtered auto- and cross-correlation
  functions. Use when the user asks for FLCS, lifetime filters, or separating overlapping
  fluorescent species.
triggers:
  - flcs
  - lifetime filter
  - species filtered
  - filtered fcs
  - flc
  - lifetime fcs
experiments: [FCS, TCSPC]
tools:
  - load_data
  - list_datasets
  - create_fit
  - run_fit
  - plot_fit
  - describe_session
---

# Fluorescence Lifetime Correlation Spectroscopy (FLCS)

FLCS exploits differences in TCSPC fluorescence decay patterns to separate the fluctuation
dynamics of different fluorophores or states that share the same emission channel or spectral band.

By inverting the decay pattern matrix, FLCS generates per-photon weight filters that suppress
detector afterpulsing, eliminate background scatter, and separate individual species autocorrelation
and cross-correlation functions.

## The Procedure

1. **Obtain Reference Lifetime Patterns**:
   - Measure or simulate pure-species TCSPC decays for each component.
   - Or identify pure-state sub-ensembles from species gating.
2. **Compute Statistical Lifetime Filters**:
   - The filter matrix $F = (M^T \text{diag}(1/\langle I \rangle) M)^{-1} M^T \text{diag}(1/\langle I \rangle)$
     assigns weights $f^{(k)}_i$ to each micro-time channel $i$ for species $k$.
3. **Calculate Filtered Correlation Functions**:
   - The filtered autocorrelation $G_{kk}(\tau)$ and cross-correlation $G_{kl}(\tau)$ are computed
     by correlating the weighted photon streams.
4. **Fit the Separated Curves**:
   - Call `create_fit(model_name="fcs")` on the resulting filtered correlation curves.
   - Fit for the independent diffusion coefficient $D_k$ and particle concentration $N_k$ of each species.
   - Call `plot_fit()` to inspect the unmixed correlation curves and fit quality.
