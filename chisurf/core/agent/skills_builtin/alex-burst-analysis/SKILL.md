---
name: alex-burst-analysis
description: Process single-molecule ALEX (Alternating Laser Excitation / µsALEX / PIE) smFRET burst data, load existing burst tables, calibrate accurate FRET factors (gamma, alpha, delta, beta), and visualize in NDXplorer (ndX). Use when the user asks to process ALEX data, inspect bursts, calibrate accurate FRET, display FRET eff vs Stoich 2D plots, or open in ndx.
triggers: [alex, alex data, process alex, usalex, microsecond alex, pie alex, burst analysis, open in ndx, ndx, ndxplorer, open ndx, burst data, apbs, dcbs, accurate fret, fret calibration, calibrate fret, fret eff vs stoich, fret efficiency vs stoichiometry, accurate fret analysis, make accurate fret analysis]
experiments: [TCSPC, TTTR, MFD]
tools: [process_alex_data, calibrate_accurate_fret, set_ndxplorer_plot, open_in_ndxplorer, detect_smfret, run_burst_analysis, inspect_bursts, select_species, list_files]
---

# Single-Molecule ALEX & smFRET Burst Analysis

Alternating Laser Excitation (ALEX / µsALEX / PIE) alternates green (donor) and red (acceptor) laser excitation periods to monitor both FRET efficiency ($E$) and donor/acceptor stoichiometry ($S$) for freely diffusing single molecules.

## 1. Important Rules for the Agent

1. **ALWAYS use `process_alex_data` or `open_in_ndxplorer` for ALEX data**:
   - `process_alex_data(path="<folder>", open_ndx=True)` registers all `.sm` files as photon streams (`kind="photons"`), links burst tables (`_apbs_alex.csv`, `.bur`, `.pto`) under their respective parent photon streams (`result_of=parent_uid`), and launches NDXplorer (ndX).
   - **NEVER call `load_data` on ALEX burst files or burst directories**: `load_data` is exclusively for ensemble decay curves (TCSPC, FCS). Calling `load_data` on burst tables mistakenly creates TCSPC Decays.
2. **Burst Analysis Provenance**:
   - In ChiSurf, burst analysis is the reference implementation: the raw photon stream (`.sm`) is the parent dataset, and each burst analysis run / table is registered as its child via `result_of`.
3. **Accurate FRET Calibration**:
   - When asked to calibrate accurate FRET or display the FRET efficiency vs Stoichiometry 2D plot, call `calibrate_accurate_fret(path=..., x="FRET efficiency", y="Stoichiometry")`.
   - This automatically calculates:
     - $\alpha$: donor crosstalk (leakage of donor photons into `R|G`) from donor-only bursts
     - $\delta$: direct acceptor excitation from acceptor-only bursts
     - $\gamma$: detection efficiency and quantum yield ratio $(g_A \Phi_A) / (g_D \Phi_D)$
     - $\beta$: excitation efficiency ratio
     - updates NDXplorer constants, recomputes derived columns, and sets the 2D plot to `FRET efficiency` vs `Stoichiometry`.
4. **If raw photon streams (.sm, .ptu, .ht3) need fresh processing**:
   - Step 1: Detect the alternation periods and routing channels using `detect_smfret(path)`.
   - Step 2: Run burst identification and compute $E$ and $S$ using `run_burst_analysis(path)`.
   - Step 3: Open the resulting `.pto` container in NDXplorer using `open_in_ndxplorer(container)`.

## 2. Typical Workflows

### A. Processing ALEX Data Folder and Opening in NDX
When the user asks: *"process ALEX data in <folder> and open in ndx"*:
1. Call `process_alex_data(path="<folder>", open_ndx=True)`.
2. This loads all `.sm` files into the workspace as photon streams, registers all burst analysis runs with parent-child provenance, and launches NDXplorer.
3. Report the number of loaded photon streams, burst runs, and bursts visualized in NDXplorer.

### B. Accurate FRET Calibration and 2D Plot Display
When the user asks: *"process ALEX data in <folder> and open in ndx. do a accurate fret calibration and display FRET eff vs Stoich 2d plot"* (or *"make accurate fret analysis"*):
1. Call `process_alex_data(path="<folder>", open_ndx=True, calibrate=True)` (which loads, opens in ndX, and performs accurate FRET calibration in one shot).
2. Alternatively, call `process_alex_data(path="<folder>", open_ndx=True)` and then `calibrate_accurate_fret(path="<folder>", x="FRET efficiency", y="Stoichiometry")`.
3. Report the calibrated factors ($\alpha$, $\delta$, $\gamma$, $\beta$) with uncertainties, the identified populations, and confirm that the 2D plot in NDXplorer displays FRET efficiency vs Stoichiometry.

### C. Fresh Burst Search on Raw Streams
When no burst tables exist yet:
1. Call `detect_smfret(path="...")` to verify the detectors (`G|G`, `R|G`, `R|R`) and the alternation period.
2. Call `run_burst_analysis(path="...")` (with parameters such as `min_photons_burst=30`).
3. Call `open_in_ndxplorer(container)` to display the detected bursts in NDXplorer.
