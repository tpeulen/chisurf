---
name: pda-burstwise
description: >-
  Photon Distribution Analysis (PDA) on burst-wise single-molecule data: run
  the burst search, select the FRET-active species, then fit the PDA model
  (discrete states or Gaussian distance distribution, optionally with dynamic
  exchange) to disentangle shot-noise broadening from true conformational
  distance distributions. Use when the user asks for PDA, shot-noise
  analysis, conformational dynamics, or a distance distribution from smFRET
  bursts.
triggers:
  - pda
  - photon distribution
  - shot noise
  - shot-noise
  - pda2c
  - conformational dynamics
  - distance distribution pda
  - dynamic fret
  - burstwise pda
  - pda from bursts
  - pda3c
experiments: [PDA, TCSPC, TTTR]
uses:
  - burst-search
  - burst-selection
  - pda-analysis
tools:
  - detect_smfret
  - run_burst_analysis
  - inspect_bursts
  - select_species
  - create_fit
  - get_fit
  - set_parameter
  - run_fit
  - fit_report
  - plot_fit
  - ask_user
  - export_fit_results
---

# PDA from burst-wise smFRET data

PDA models the exact photon statistics of a burst: the apparent efficiency
E = N_A/(N_D+N_A) is broadened by binomial shot noise (limited photons per
burst), and PDA convolves that noise with the true distance distribution to
separate the two. A broad E histogram can mean discrete states, conformational
flexibility, or just few photons — PDA tells them apart.

## The procedure

1. **Bursts first** (`burst-search` / `alex-burst-analysis` skills):
   `detect_smfret(path=...)` on the photon stream, then
   `run_burst_analysis(path=...)`. Check `inspect_bursts()` — burst count,
   durations, and the E/S distributions.
2. **Select the population** with `select_species(...)`: the FRET-active
   (donor+acceptor) bursts — exclude donor-only and acceptor-only. On
   PIE/ALEX data gate on **both** E and S (an E-only gate keeps
   acceptor-only molecules whose leakage-only donor counts push E high).
3. **Create the PDA fit** on the burst selection:
   - `create_fit(model_name="PDA2c-discrete")` — 2–3 discrete conformational
     states (distances + populations);
   - `create_fit(model_name="PDA2c-Gaussian-distance")` — a continuous
     Gaussian distance distribution (mean R_DA, width σ);
   - `create_fit(model_name="PDA2c-dynamic-2-state")` /
     `"PDA2c-dynamic-N-state"` — when conformations interconvert within the
     burst transit time (0.1–5 ms): add the exchange rates k12/k21;
   - `create_fit(model_name="PDA2c-anisotropy")` — if the bursts carry
     polarization information and anisotropy is part of the model;
   - three-colour: `PDA3c`.
4. **Spectroscopic inputs are the user's, not yours** — ask once with
   `ask_user` and state what you assumed in the result
   (`stated_assumptions`): the Förster radius R0 (e.g. 52 Å for
   Alexa488/Alexa647), the donor-only lifetime τ_D0, and whether dynamic
   exchange should be enabled. All-or-nothing correction dicts (gamma/alpha/
   delta/beta for PIE/ALEX) get neutral defaults from the tool wrapper with a
   `factors_used` report, or `auto_calibrate` fills them from the measurement.
5. **Run** `run_fit(...)`, verify with `fit_report` (chi2r), and `plot_fit`
   to show the photon-count histogram against the theoretical PDA curve.
6. **Report**: the distance distribution (mean ± width, or the discrete
   states and their populations), the shot-noise contribution, the exchange
   rates if fitted, and the assumptions (R0, τ_D0, gates, correction factors).

## Interpreting

* A width that shrinks as the burst photon count grows is shot noise, not
  heterogeneity — the fit separates the two by construction.
* If the discrete-state model and the Gaussian model agree on the mean but
  disagree on the shape, report both; the shape is where the physics is.
* Exchange rates are only meaningful if the burst transit time covers the
  exchange; otherwise the "dynamic" fit is unidentifiable and the static
  distribution is the honest answer.

## Pitfalls

* PDA needs enough bursts and enough photons per burst — a handful of dim
  bursts cannot constrain a distribution; say so.
* The burst table comes from `run_burst_analysis` (stored as a run of the
  measurement's `.pto`); do not hand the agent a `.bur` folder as if it were
  ensemble data (`load_data` refuses it — use `open_in_ndxplorer`).
* Never fit the raw photon stream with a decay model to "get" PDA — PDA is a
  burst-statistics fit, not a lifetime fit.
