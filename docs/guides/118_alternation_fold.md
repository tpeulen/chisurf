---
type: Guide
title: Folding the µs-ALEX alternation (the default clock of time-resolved burst analyses)
description: Where the "Fold ALEX alternation" setting lives (H2MM, Gopich-Szabo, BVA, SVA, burst-wise PDA, burst-wise FCS), what it changes on real µs-ALEX data, how to turn it off, and how to use the fold headless and from Python.
tags: [guides, alex, bursts, hmm, pda, fcs]
---

# Folding the µs-ALEX alternation

µs-ALEX photons carry the laser alternation in their macro time. ChiSurf folds it out by default
before any analysis of photon arrival *times*, so a hidden Markov model does not fit the lasers
as states and a time window always samples both excitations. The theory, the definition and the
list of what is and is not folded are in
[Folding the µs-ALEX alternation out of the clock](../concepts/alternation_fold.md).

Nothing has to be done for it: the fold is on, applies only to ALEX-converted data (the
[ALEX Creator](100_alex_creator.md) or the ALEX Suite wrote the alternation phase into the micro
time), and leaves PIE and TCSPC data untouched. Burst search, burst durations and count rates
always stay on the real clock.

## Where the setting is

Every tool that analyses photon times has a **Fold ALEX alternation** check box, on by default:

| tool | where | what the fold changes |
|---|---|---|
| [H2MM](19_h2mm_hidden_markov.md) | Optimisation, under *Macro-time scale* | the photons are fitted on the folded clock, inside the common window of the aligned gates and in whole periods; rates and dwell times stay in real seconds |
| Gopich–Szabo (`burst_gs`) | `load_photons(fold_alternation=…)` | as H2MM |
| [BVA](08_burst_variance_analysis.md) | BVA Settings, under *Photons per slice* | time windows (*Min window length*) cover donor-excitation time only; photon slices are unchanged |
| [SVA](117_burst_sva.md) | Windows, under *Window length* | windows are whole periods from the first complete one |
| [Burst PDA](117_burst_sva.md) | Windows, under *Window T* | every window of length *T* holds the same donor-excitation time |
| Burst-wise FCS | Settings, under *Padding* | the macro-time correlation runs on the folded clock, lags in real ms |

```{figure} figures/118_h2mm_fold_setting.png
:alt: The H2MM window with the Fold ALEX alternation check box under Macro-time scale.

H2MM: the setting sits with the other options of the photon time base.
```

```{figure} figures/118_sva_folded_bmra.png
:alt: SVA of a BmrA µs-ALEX run on the folded clock: S-SD scatter with the static region and the p-value histogram.

SVA of a µs-ALEX run (BmrA, 2026-11-05, run `cusum_All 0.1500#60`) on the folded clock: 306 of
12 852 tested bursts outside the static region, φ₀ = 1.57 (raw clock: 272 of 12 864, φ₀ = 1.53;
the difference is the partial first and last period no longer entering a window).
```

## What it changes on real data

The same BmrA run, 1500 bursts with at least 90 photons, streams DD/DA/AA, H2MM with 1–6 states:

- **folded (default)**: the slots start at phases 40 and 4040 of the 8000-tick period; the gates
  (4616–7784 and 280–3800) are aligned on a common window of 3169 ticks; tick scale 2. Six states
  with intermediate S (0.09–0.98: FRET levels, donor- and acceptor-only, photophysics) and all
  rates below 900 s⁻¹ — none near the 10 kHz alternation;
- **raw clock** (setting off): six states with S = 1 or S = 0 exactly — donor-excitation and
  acceptor-excitation phases of the period — cycling at 4.9–5.3·10⁴ s⁻¹. These are the lasers.

The choice is recorded with every result (`alternation_fold` in H2MM's result, in SVA's
`parameters`, in the PDA curve's `meta_data["burst_selection"]`, `fold_alternation` in BVA's
and FCS's stored parameters): the period, slot starts, aligned windows, common window and the
tick scale that converted folded ticks to seconds.

## Headless

Each command has the switch, on by default:

```bash
csc h2mm compute <folder> --no-fold-alternation            # raw clock
csc bva compute <folder> --fold-alternation
csc burst-sva run "m.pto/<run>" --no-fold-alternation
csc burst-pda fit "m.pto/<run>" --fold-alternation
```

## Python

```python
import tttrlib
from chisurf.core.fluorescence.excitation.alternation_fold import AlternationFold, alternation_fold_for

t = tttrlib.TTTR("m_alex.ptu")                     # ALEX-converted: micro time = phase
fold = alternation_fold_for(t, [(4616, 7784), (280, 3800)])
folded = fold.fold_tttr(t)                         # int64, event order (sort per burst)
seconds_per_folded_tick = t.header.macro_time_resolution * fold.tick_scale
inside = fold.in_common_window(t.micro_times)      # photons where both excitations are gated
```

The burst-level helpers do the bookkeeping: `extract_burst_photons(..., fold_alternation=True)`
returns sorted folded times per burst (common window, whole periods), and
`fold_tick_scale(alternation_folds(tttrs, streams))` is the factor for the time base.
