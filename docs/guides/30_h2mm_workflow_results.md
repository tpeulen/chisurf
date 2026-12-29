---
type: Guide
title: 'H2MM: complete workflow and results'
description: 'Building on tutorial 19, this walks the full photon-by-photon hidden-Markov workflow the way a dedicated H2MM analysis is structured: optimise models for a range of state counts, select by BIC/ICL…'
tags: [guides, photons, h2mm, workflow, results]
---

# H2MM: complete workflow and results

:::{admonition} Theory
:class: seealso
See {ref}`concept-h2mm` for the photon-by-photon hidden Markov model behind these results.
:::

Building on [tutorial 19](19_h2mm_hidden_markov.md), this walks the full
photon-by-photon hidden-Markov workflow the way a dedicated H2MM analysis is
structured: **optimise** models for a range of state counts, **select** by
BIC/ICL, then **access the results** and produce the standard plots.

## The steps

```python
from chisurf.plugins.burst.burst_h2mm.api.models import H2mmSettings, StreamSettings
from chisurf.plugins.burst.burst_h2mm.backend.services import run_analysis

settings = H2mmSettings(
    streams=[StreamSettings("G|G", [0, 8]), StreamSettings("R|G", [1, 9])],
    min_states=1, max_states=4,       # scan state counts
    criterion="bic",                  # or "icl"
    engine="em",                      # or "em-float32", "surrogate", ...
    file_type="SPC-130",
)
summary, bundle = run_analysis(settings, "burstwise_All 0.1000#15")
result = bundle.analysis              # the full H2mmAnalysis

result.best.n_states                  # selected number of states
[(f.n_states, f.bic, f.icl) for f in result.scan]   # BIC/ICL vs state count
result.fret, result.populations       # per-state apparent E and photon fraction
result.trans_rates                    # transition-rate matrix (1/s)
result.dwells                         # Viterbi dwells: state, photons, duration, E (and S)
result.transitions                    # every state change, with its burst
result.dwell_time_arrays()            # per-state dwell durations, burst-edge dwells dropped
```

`run_analysis` reads the `.bur` files of a burst folder and the photons they
index; `summary` is the JSON-serialisable result that `csc h2mm compute --output <folder>`
writes as `h2mm_result.json`. On the 2980 bursts (228 338 photons) of the double-labelled
DNA test data (`burst_selection/tests/data/bh_spc132_sm_dna/burstwise_All 0.1000#15`)
this returns four states with E = 0.03, 0.22, 0.62 and 0.88 in about a minute. BIC still falls at four, the
end of the range, while ICL has its minimum at three: see [how many
states](19_h2mm_hidden_markov.md#how-many-states). The same run from the shell is `csc h2mm compute <folder> --file-type SPC-130
--donor-channels 0,8 --acceptor-channels 1,9 --max-states 4`. In the burst workflow
of a script it is `bursts.h2mm(states=(1, 2, 3))`, which returns the same
`H2mmAnalysis` as `.analysis`.

The GUI (step 3.1 of **Spectroscopy → Single-Molecule → Burst Analysis**, *Advanced*)
runs the fit in the background and redraws the model-selection and FRET plots after each
state count.

## The results dashboard

The `burst_h2mm` window shows its results as tabs — **Dwell FRET**,
**Selection**, **Decays**, **LL scan**, **TDP**, **Dwell times** and **State
path** — and the *Rates and states* tables, beside the *H2MM settings* and
*Detector setup* tabs. The four essential ones are:

- **Dwell FRET** — the histogram of the FRET efficiencies of the Viterbi dwells, peaking at
  the recovered state efficiencies (an E–S scatter when an Aex stream is present).
- **TDP** — the transition-density plot: E *before* vs E *after* each transition, showing
  which states inter-convert.
- **Selection** — BIC/ICL vs number of states. A minimum inside the scanned range selects the
  model; a curve still falling at its end has selected nothing.
- **Dwell times** — the distribution of the residence times of each state, giving the rates.
  **Burst-edge dwells are left out.** A dwell that touches its burst's first or
  last photon did not end — the burst did — so its duration is a lower bound set
  by the photon selection rather than by the kinetics. The dwells that remain are still too short on
  average, because only short ones fit into a burst: read the rates off *Rates and states*, not off these
  plots. A state slower than a
  burst has *nothing else*: its "dwell times" would be burst lengths. When that
  happens the panel says so (*S1: no dwell ended within a burst*) instead of
  drawing a confident wrong answer — read it as "this state is slower than your
  bursts", which is a result about the sample, not a failure.

## Exploring the dwells

The per-dwell table has one row per Viterbi dwell, with its state, photon count,
duration, measured E/S, per-colour mean micro-time and the `Is Edge` flag. It is
the table `h2mm dwells` of the run. **Dwells in ndX** opens it in ndX, and
**Export dwells** writes it as CSV (`h2mm_dwells.csv`). Gate on state and duration and
plot any pair of columns against each other. `Is Edge` marks dwells cut off by the end of the
burst. Do not drop them to read off rates: the dwells that remain are too short on average
({ref}`why <concept-h2mm>`). Take the rates from the transition matrix.

```{figure} figures/30_h2mm_results.png
:name: fig-30-h2mm-results
:width: 100%

The H2MM window after a 1–4-state scan of the BH SPC-132 sample's 2980 DNA
bursts (donor `G|G` = routing channels 0/8, acceptor `R|G` = 1/9, no
acceptor-excitation stream, *Fast EM (float32)*, 2 restarts, seed 0), with the
*Selection* and *Dwell times* tabs showing. BIC falls to four states (ICL turns
up at four); *Rates and states* gives E = 0.029, 0.219, 0.612 and 0.879 with
occupancies 0.39 / 0.28 / 0.30 / 0.04. The dwell-time distributions leave out
the burst-edge dwells.
```

```{figure} figures/h2mm_dashboard.png
:name: fig-h2mm-dashboard
:width: 90%

The same dashboard panels drawn from a simulated fit (script figure).
```

A transition the data do not show is listed as a bound, not as a rate: below
one event in the time spent in the state it leaves, the fit cannot measure it.
That time is the occupancy of the state times the time inside the bursts (3.96 s
here). For S0 it is 0.39 × 3.96 s = 1.5 s and *Rates and states* shows `< 0.65` 1/s with a
waiting time `> 1.54e+03` ms; for the rare S3 it is 0.14 s and the bound is `< 7` 1/s. The
*Dwell FRET* kinetic scheme draws no arrow for such a transition. Most
such rates sit at the numerical floor of the transition matrix (1e-12 per tick,
7.4e-05 1/s on this sample's 13.5 ns clock). In the four-state fit above,
S0 → S2/S3, S1 → S0, S2 → S3 and S3 → S0/S1 are bounds. With the engine
*Exact EM (float64)* the same scan lists S1 → S0 = 2.1 1/s. That rate rests on
about two events (2.1 1/s × 0.28 × 3.96 s). Check such a rate with **Bootstrap**.

## See also

- `chisurf/plugins/burst/burst_h2mm/` (`core/analysis.py`, `gui/native.py`); theory in
  {ref}`concept-h2mm`.
- Uncertainty & simulation validation: [tutorial 31](31_h2mm_simulation_validation.md).
