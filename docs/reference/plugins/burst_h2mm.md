---
type: Plugin Reference
title: H2MM
description: Photon-by-photon Hidden Markov Model (H2MM) analysis of single-molecule FRET burst data, with BIC/ICL state selection and Viterbi dwell/transition analysis.
resource: chisurf/plugins/burst/burst_h2mm/
tags: [reference, plugins, burst-h2mm, spectroscopy, single-molecule]
anchor: plugin-burst_h2mm
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-burst_h2mm)=
# H2MM

**In ChiSurf:** [Open the tool](chisurf:tool/burst_h2mm) · [load the example](chisurf:example/burst_h2mm) · [guided tour](chisurf:guide/burst_h2mm)

Find out how many FRET states molecules switch between during their bursts, the FRET efficiency of each state and the rates of switching, from the single photons.

## What goes in

A burst run of the Datasets with bursts of at least about 50 photons, and a detector setup. [Load example](chisurf:example/burst_h2mm) brings simulated bursts with known states and rates.

## Steps

1. Pick the [burst run](chisurf:tool/burst_h2mm#workspace_input_rows) and press **Use selected**.
2. Check the [detectors](chisurf:tool/burst_h2mm#donor). With PIE or ALEX, add the acceptor excitation: it separates blinking from FRET.
3. Set the smallest and largest number of [states](chisurf:tool/burst_h2mm#min_states), for example 1 to 4, and the number of [Restarts](chisurf:tool/burst_h2mm#restarts).
4. Choose the [Decoder](chisurf:tool/burst_h2mm#decoder).
5. Press [Run](chisurf:tool/burst_h2mm#toolAction_run).
6. Read the [results](chisurf:tool/burst_h2mm#results): number of states, efficiencies, rates.

## Why there is no bin

A classical HMM assumes a constant data rate: one frame every fixed interval.
Confocal photons break that assumption — they arrive sparsely and irregularly,
with gaps spanning orders of magnitude. Forcing them onto a time grid is lossy
either way: coarse bins average out fast transitions, fine bins are mostly empty
yet still enter the likelihood and inject an arbitrary timescale.

H2MM has no bin and makes the **inter-photon time itself** the timing
observable. Across a gap of Δt clock ticks the hidden chain takes Δt *unobserved*
Markov steps, so the propagator is the matrix power **A^Δt**, not a single **A**.
Every photon contributes its channel *and* its gap; nothing is discarded. (Only
the distinct gap values matter, so each A^Δt is computed once and cached — cost
scales with the photon count, not with the number of clock ticks.)

Fitting is Baum-Welch (EM), which monotonically increases the likelihood to a
**local** optimum. Random restarts are run and the best converged fit kept.

## How many states

Raw likelihood always rises with K, so the state count is decided by a penalised
criterion: **BIC** = −2·lnL + p·ln n, or **ICL**, which adds the entropy of the
state assignment and so rewards models whose states are *cleanly separable*. Plot
both against K and take the minimum; where they disagree, ICL is the safer
default.

The penalty grows fast, because the parameter count is quadratic — for K states
and P streams, k = K² + (P−1)K − 1:

| K | k (DD/DA) | k (with AA) |
|---|---|---|
| 2 | 5 | 7 |
| 3 | 11 | 14 |
| 4 | 19 | 23 |
| 5 | 29 | 34 |

At 10⁵ photons, ln N ≈ 11.5, so 3 → 4 states adds 8 parameters and ≈ 92 to the
BIC penalty: the 4-state model must improve lnL by more than ~46 just to break
even. State counts above 3–4 need genuinely large photon budgets, and **a BIC
curve that keeps falling is more often unmodelled heterogeneity — photophysics,
bleaching, aggregates — than real extra conformations.**

## Decoding: "most likely path" is not "how the photons distribute"

Viterbi maximises the probability of a *whole sequence*. That is the right answer
for a single trajectory and the wrong one for an occupancy, a per-state decay or
a per-state spectrum, which all ask how many photons belong to each state. If
every photon in a burst has posterior γ = (0.7, 0.3), Viterbi assigns all of them
to state 0 and the 30 % is erased. Well-separated states come out inflated;
ambiguous or short-lived ones can vanish.

| decoder | photon distribution | dwell structure |
|---|---|---|
| `viterbi` | biased, winner-takes-all | consistent — it *is* the ML path |
| `jitter` | faithful | fragmented — do not use for dwells |
| `ffbs` | faithful | valid |

`jitter` draws each photon independently, so it keeps none of the posterior's
temporal correlation: at γ = (0.9, 0.1) one photon in ten flips and a single
dwell becomes dozens. ChiSurf therefore derives dwells and transitions from a
Viterbi path even when `jitter` is selected, and records that it did. `ffbs`
draws a whole trajectory, so it reproduces the marginal *and* keeps the dwells.
The unbiased occupancy (`posterior_populations`) is reported whatever decoder
ran.

## Results

Per-photon, per-burst and per-dwell tables, and — optionally — the state
assignment written **back into the photon stream**: a PTU whose routing channels
encode `(stream, state)`, and a msgpack sidecar carrying the per-photon states
with the model, decoder, seed and channel map.  Every tool can then make the decay or the
FCS curve of one state by selecting its channel. The per-dwell table opens directly in ndX.

For a burst run of the project, the per-burst states and the dwells are stored **in the run**,
inside its photon dataset's container in the project (`.cs.pto`), where ndX reads them with the
run. The other files -- the summary, the per-photon and state-decay tables, the optional state
PTU -- are an explicit export: **Export tables** writes them into the folder you choose.

## Problems

**“The detector setup has no acceptor (R|G) detector”.** H2MM reads the states from donor and acceptor
photons. Add the missing detector to the setup and search the bursts again.

**The kinetic window is bounded at both ends, by photons and by bursts.** A
transition is located to within about one inter-photon gap and can only be seen
if it happens *during* a burst. At 50 kHz the mean gap is 20 µs and a 1 ms burst
carries ~50 photons, so the accessible range is roughly 10³–10⁵ s⁻¹. Faster
exchange is averaged inside the photon spacing and appears as one state at
intermediate E; slower exchange never happens inside a burst and the molecule
looks static. More power widens the top edge and costs photobleaching, which
shortens bursts and closes the bottom one.

**The efficiencies are apparent, not accurate.** The per-state E read off the
emission matrix is an uncorrected proximity ratio — no leakage, no direct
excitation, no γ. Apply the corrections to the per-state values afterwards; never
compare raw ones against corrected histogram values.

**Baum-Welch finds a local optimum, and the likelihood is multimodal.** The
answer depends on the starting model. Reproducibility across restarts and seeds
is the check that the fit worked — not something to assume. Label permutation is
expected: state 1 and state 2 may swap between runs, so match states by E, never
by index.

**Dwell times are truncated by the burst.** Any dwell longer than the remaining
burst is cut short, biasing the distribution toward short times and the exit
rates upward. The first and last dwell of every burst are censored: the burst
ended them, not the state. Dropping them does not remove the bias. The dwells
that remain are only those short enough to begin and end inside a burst: with a
true dwell time of 1 ms, bursts of 1 ms leave a mean of 0.28 ms and bursts of 3 ms
one of 0.61 ms. The *Dwell times* plot shows these complete dwells, so do not read
rates off it. Take the rates from the transition matrix, or estimate them from the
per-dwell table as (number of exits from the state) / (total time in the state,
*Is Edge* dwells included).

**`< x` in the Rates table is a transition the data do not show.** A rate below
one event in the time spent in the state it leaves (`x` = 1 / that time, the
occupancy of the state times the time inside the bursts) cannot be measured; most such rates sit at the 1e-12-per-tick floor EM keeps every transition
probability above. They are listed as bounds (`< x` 1/s, waiting time `> 1/x`) and
the kinetic scheme on *Dwell FRET* draws no arrow for them.

**A flat likelihood profile means an unidentifiable state.** The **LL scan**
button profiles the log-likelihood in each state's E and S; a flat curve or a
window-wide confidence interval says the data do not determine that state, and no
amount of restarting will change it. The bootstrap (**±**) answers the same
question a different way, and the two diverge exactly on the poorly identified
states.

## Learn more

- Introduction: [Introduction to single-molecule burst analysis](/getting_started/intro_bursts.md)
- Theory: [Photon-by-photon HMM (H2MM)](/concepts/h2mm.md)
- Theory: [Burst Variance Analysis (BVA)](/concepts/bva.md)
- Theory: [FRET-2CDE and ALEX-2CDE](/concepts/burst_2cde.md)
- Guide: [Photon-by-photon hidden Markov models (H2MM)](/guides/19_h2mm_hidden_markov.md)
- Guide: [H2MM: complete workflow and results](/guides/30_h2mm_workflow_results.md)
- Guide: [Photon-by-photon HMM (H2MM)](/guides/h2mm.md)
- Guide: [H2MM: simulating and validating](/guides/31_h2mm_simulation_validation.md)
- Guide: [Hidden Markov analysis of binned FRET traces (ebFRET)](/guides/20_ebfret_binned_hmm.md)
- Literature: {cite}`pirchi2016`; {cite}`harris2022`

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `burst_h2mm` |
| Menu path | not in the menus (opened from a hub or another tool); display name Spectroscopy → Single-Molecule → **H2MM** |
| Categories | Spectroscopy, Single-Molecule |
| Version | 1.0.0 |
| Surfaces | cli, emtk, services |
| State namespace | `burst_h2mm` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Data

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Donor (G\|G) | `donor` | choice |  | choices: `detector_names` | Detector that plays the donor (G\|G by default), its photons are stream 0: apparent FRET E = A/(A+D). Define detectors in the Detector setup window. |
| Acceptor (R\|G) | `acceptor` | choice |  | choices: `acceptor_options` | Detector that plays the FRET acceptor (R\|G by default), its photons are stream 1. Swapping donor and acceptor still converges and looks plausible: check the assignment. |
| Aex detector | `aex` | choice |  | choices: `aex_options` | Optional third stream (usALEX / PIE): acceptor photons under acceptor excitation. Gives every state a stoichiometry. |

### Model selection

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Min states | `min_states` | int |  | 1 … 8 | Smallest number of states tried. |
| Max states | `max_states` | int |  | 1 … 8 | Largest number of states tried. |
| Criterion | `criterion` | choice |  | choices: bic, icl | Information criterion that picks the state count: BIC, or ICL which also penalises overlapping states. |
| Scan patience | `patience` | int |  | -1 … 8 | Stop the state-count scan once the criterion has risen this many times (about 1.6 times faster); -1 fits every state count. |

### Optimisation

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Engine | `engine` | choice |  | choices: em-float32, em, neural | Compute engine: fast float32 EM (default), exact float64 EM, or the neural surrogate (fastest, approximate). |
| Restarts | `restarts` | int |  | 1 … 20 | Random initialisations per state count; the best log-likelihood wins. |
| Seed | `seed` | int |  | 0 … 2147483646 | Seed of the restarts: the same seed refits to the same answer. |
| Max iterations | `max_iter` | int |  | 10 … 5000 | Maximum EM iterations per fit. |
| Min photons / burst | `min_photons` | int |  | 2 … 1000 | Bursts with fewer stream photons are left out. |
| Macro-time scale | `time_scale` | int |  | 1 … 100000 | Integer down-scaling of macro times (coarser base unit); raise it when the fit is slow. |
| Fold ALEX alternation | `fold_alternation` | bool |  |  | µs-ALEX data: overlay the two laser half-periods before the fit, as if both lasers were on together. Off, the model fits the laser alternation as states cycling at the alternation rate. Rates stay in real seconds. No effect on PIE/TCSPC data. |
| Nanotime divisors | `divisors` | int |  | 1 … 8 | Split each stream into this many micro-time bins so states of equal E but different lifetime separate; 1 is off. |

### Output

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Decoder | `decoder` | choice |  | choices: viterbi, jitter, ffbs | How one state is assigned per photon: Viterbi (most likely path), jitter (draw per photon) or ffbs (draw whole paths). |
| Decoder seed | `decoder_seed` | int |  | 0 … 2147483646 | Seed of the sampling decoders. |
| Write state photons | `write_state_tttr` | bool |  |  | On Export tables: also write the photons with their decoded state, beside each source measurement. |
| State photons as PTU | `state_tttr_ptu` | bool |  |  | A PTU whose routing channels encode (stream, state). |
| State photons sidecar | `state_tttr_sidecar` | bool |  |  | A msgpack sidecar; the source file is left untouched. |

### Burst

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Burst | `nav_burst` | int |  | 0 … 10000000 | Index into the bursts listed for the state-path plot (all bursts, or only those with a decoded transition). |
| Dynamic bursts only | `dynamic_only` | bool |  |  | List only bursts with at least one decoded transition. |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `burst_h2mm.jobs.compute` | yes | Fit photon-by-photon HMM (H2MM) models over burst data. |
| `burst_h2mm.workflow.prepare` | no | Resolve H2MM settings and folders from a burst workflow context. |
| `burst_h2mm.contract.describe` | no | Return the H2MM workflow contract. |

## Source

- Plugin package: `chisurf/plugins/burst/burst_h2mm/`
- Manifest: {src}`chisurf/plugins/burst/burst_h2mm/manifest.json`
- UI spec: {src}`chisurf/plugins/burst/burst_h2mm/gui/h2mm.view.json`
