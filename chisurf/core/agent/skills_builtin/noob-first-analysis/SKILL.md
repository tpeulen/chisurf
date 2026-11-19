---
name: noob-first-analysis
description: >-
  The cold-start path for a new user: from an empty session to one trustworthy
  number, with the one clarification round the spectroscopic choices need.
  Use when the user is new, says "just analyse my data", or asks for help
  getting a first result out of a folder.
triggers:
  - just analyse
  - first result
  - new user
  - don't know where to start
  - help me start
  - analyse my data
  - what can you do with
  - show me
tools:
  - list_files
  - load_data
  - list_experiments
  - ask_user
  - create_fit
  - run_fit
  - fit_report
  - detect_smfret
  - run_burst_analysis
experiments: []
---

# A first analysis, end to end

The goal of a first session is one number the user can trust and understand,
not a tour of every tool. Keep the chain short, narrate each step in one
sentence, and stop when the number is reported.

## The chain

1. `list_files` on the folder the user means (never guess names). Say in one
   sentence what was found and what kind of measurement each file is.
2. One `ask_user` round with the choices that change the result — which file
   if several, how many lifetime components (or "as many as it takes until
   chi2 stops improving"), for FRET: R0, donor-only lifetime, the species
   gate. Give concrete options and a marked default. Never guess these.
3. `load_data` (decays/correlations) or `detect_smfret` (a `.ptu`/`.ht3`
   photon stream for bursts) — the file type decides which, and `list_files`
   already told you the guessed type.
4. `list_experiments`, then `create_fit` with an exact model name, `run_fit`.
   For bursts: `run_burst_analysis` → `inspect_bursts` → `select_species` →
   `extract_subensemble_decay` → `fit_distance_distribution`.
5. `fit_report`, then answer in plain words: the number, its uncertainty, the
   reduced chi2, and `stated_assumptions` — what was assumed and why.

## What "accurate" means here

* Always attach the IRF measured the same day (`set_irf`) before judging a
  decay fit; an unattached IRF is the most common reason a fit looks bad.
* Report chi2r with every number. chi2r near 1 means the model describes the
  data within noise; state it when it is not.
* IRF-named datasets are references, not samples — never fit them.
* State the assumptions in the final answer. The spectroscopist owns the
  physics; the agent owns the mechanics.
