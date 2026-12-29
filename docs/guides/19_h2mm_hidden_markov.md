---
type: Guide
title: Photon-by-photon hidden Markov models (H2MM)
description: H2MM fits a hidden Markov model directly to the photon stream — not to binned intensities — so it resolves sub-burst FRET-state dynamics down to the microsecond scale, well below the bin sizes an intensity-trace HMM needs.
tags: [guides, photons, bursts, fret, dynamics, kinetics, hmm]
---

# Photon-by-photon hidden Markov models (H2MM)

:::{admonition} Theory
:class: seealso
The hidden-Markov model for photon streams — emission/transition matrices, the
$A^{\Delta t}$ propagator, Baum-Welch optimization, and state-number selection by
BIC/ICL — is explained in the concept page {ref}`concept-h2mm`.
:::

## What it does

**H2MM** ({cite}`pirchi2016,harris2022`) fits a hidden Markov model
directly to the **photon stream** — not to binned intensities — so it resolves
sub-burst FRET-state dynamics down to the microsecond scale, well below the bin
sizes an intensity-trace HMM needs. It maximises the photon-by-photon likelihood
over the emission probabilities of the states and the transition probabilities per clock tick
(shown as rates in 1/s), selecting the
number of states by BIC/ICL, and recovers the most-likely state path (Viterbi),
per-state dwell times and the transition-density map.

:::{admonition} At a glance
:class: tip
**Aim.** The number of FRET states of molecules that change state while they
cross the focus, the efficiency of every state and the rates between them.

**Data.** The bursts of a measurement with their photons: a burst run of
**Burst Analysis**. Without a measurement of your own: a simulation with known
states and rates, see [Check your result](#check-your-result).

**Time.** About 20 minutes; a scan over the number of states with restarts runs
for minutes.

**Result.** For the simulation the numbers are given in
[Check your result](#check-your-result).
:::

## In ChiSurf

The `burst_h2mm` plugin runs the compiled engine of tttrlib (`tttrlib.HMM`) and is part of the
burst workflow:

```python
from chisurf.plugins.burst.burst_h2mm.core.analysis import analyze

# data: BurstPhotons (photon streams of every burst, e.g. from
# core.photons.bursts_from_dataframe); state_counts are scanned, BIC selects
result = analyze(data, state_counts=(1, 2, 3), criterion="bic")
result.fret          # apparent E per state
result.dwells        # per-dwell measured E (and S with an acceptor-excitation stream)
result.transitions   # Viterbi transitions
```

From the command line on a burst-analysis folder (donor 0,8 and acceptor 1,9 are the
defaults):

```bash
csc h2mm compute "burstwise_All 0.1000#15" --no-photons
```

On the BH SPC-132 sample folder
(`chisurf/plugins/burst/burst_selection/tests/data/bh_spc132_sm_dna/`) this
reads 2980 bursts / 228 338 photons and selects 3 states by BIC
(BIC 273 709 → 220 224 → 214 494 for 1 → 3 states; it still falls at the end of the range, see the
[note](#how-many-states)), E = 0.029, 0.422, 0.866,
Viterbi populations 0.391 / 0.572 / 0.038 against posterior occupancy
0.391 / 0.566 / 0.042; it records the run in the measurement's `.pto` container
(per-burst states, dwells, per-photon states, per-state decays) and writes no loose files.

From the guided workflow: `bursts.h2mm(states=(1, 2, 3))`. Optional ALEX/PIE
stoichiometry, nanotime divisors (lifetime-resolved states) and bootstrap
uncertainties are supported.

### The H2MM tool

Step *3.1 Burst segmentation (H2MM)* (tick *Advanced*) of **Spectroscopy →
Single-Molecule → Burst Analysis** (no menu entry of its own;
`python -m chisurf.emtk --plugin burst_h2mm` opens it alone). The left dock has two
tabs. **H2MM settings** begins with **Help** and **Guide** and the *Input* (the burst
run, picked from the workspace; inside Burst Analysis it is the result of Burst
Selection). Below are the action buttons (**Run H2MM**, **Restart**, **Stop**,
**Bootstrap**, **LL scan**, **Save plot**, **Dwells in ndX**, **Export dwells**,
**Export tables**, **Save settings**) and the settings: *Data* (**Donor (G|G)**,
**Acceptor (R|G)** and the optional **Aex detector**), *Model selection* (**Min states**,
**Max states**, **Criterion** bic/icl, **Scan patience**), *Optimisation* (**Engine**,
**Restarts**, **Seed**, **Max iterations**, **Min photons / burst**, **Macro-time
scale**, **Fold ALEX alternation**, **Nanotime divisors**) and *Output* (**Decoder** and
**Decoder seed**, **Write state photons**, **State photons as PTU**, **State photons
sidecar**). **Save settings** writes the analysis options and the detector setup to one
file; that file comes back as a *setup* row of the
workspace. **Detector setup** is the shared detector editor (reading routine, PIE
windows, detectors with their routing channels and micro-time gates): the detectors
defined there are what the three detector choices offer. On the right, *Rates and
states* lists the fitted rates and the per-state E and occupancy, and the plots are
tabs: **Dwell FRET**, **Selection** (BIC/ICL), **Decays**, **LL scan**, **TDP**, **Dwell
times** and **State path** (the **Burst** field and **Dynamic bursts only** pick the
burst). **Run H2MM** keeps a fit whose inputs and settings did not change; **Restart** refits
it.

```{figure} figures/19_h2mm_tool.png
:name: fig-19-h2mm-tool
:width: 100%

The H2MM tool after a 2–3 state scan of the BH SPC-132 sample folder (donor
`G|G` = routing channels 0/8, acceptor `R|G` = 1/9, the *Fast EM (float32)*
engine, 1 restart, seed 0), followed by **Bootstrap** and **LL scan**: three
states at E = 0.029, 0.422 and 0.866, as in the command-line run above. The rate and
state tables are those of the fitted analysis; the *Dwell FRET* tab draws the
per-dwell E of each state, its model E, the bootstrap interval (shaded) and the
kinetic scheme as horizontal arrows above the histogram, line width scaled by
the rate.
```

A state scan with restarts runs for minutes. The window stays usable meanwhile and
**Stop** ends the scan; a stopped scan is discarded, not reported as the answer. Opening
the step again does not refit; see [53 — Reusing results](53_reusing_results.md).

## How many states

A criterion selects a model only if it has a **minimum inside** the scanned range. If BIC still falls at
the largest number of states, it has selected nothing, only reached the end. On real photon streams
BIC often keeps falling: here it does up to four states ({doc}`30_h2mm_workflow_results`).

Then use **Criterion** *icl*, which counts how well the states are separated and which {cite}`harris2022` use as the
first criterion. Here it has its minimum at three states. Widen the range until the criterion turns up, and
ask of every extra state whether it can be real: an acceptor that blinks, or a species without acceptor, is also a
state.

## Reproducing a scan

The restarts are **seeded**, so the same bursts and the same options give the
same answer every time. The seed is an ordinary fit option (*Seed*, default 0),
it is recorded in the result alongside the settings it was fitted with, and the
status line reports it: `Selected 3 states (BIC) from 2980 bursts / 228338
photons (seed 0)`.

This matters more than it looks. Model selection over state counts is not always
decisive — with few bursts, or states that overlap in E, two independent sets of
restarts can prefer different state counts. Reporting a state count without the
seed that produced it is therefore not reproducible. To find out whether your
result is robust rather than lucky, change the seed and refit: an answer that
survives several seeds is one you can report. Pressing **Restart** does *not*
do this — it reproduces the same fit, by design.

## Choosing a decoder

Fitting decides *what the states are*; decoding decides *which state each photon
belongs to*. They are separate options, and the second one changes what a
per-state decay, a per-state FCS curve or a reported occupancy is made of.

The default, **Viterbi**, returns the single most likely state sequence. That is
not the same as the distribution of photons over states, and the difference is
one-directional: photons whose posterior is (0.7, 0.3) all land in state 0, so
well-separated states are inflated and ambiguous or short-lived ones are erased.
On simulated two-state data with overlapping E (0.40 and 0.60, occupancy
0.75 / 0.25, 400 bursts of 200 photons) Viterbi counts 0.87 / 0.13, where the
posterior occupancy is 0.76 / 0.24.

| *Decoder* | what it does | use it for |
|---|---|---|
| Viterbi | the most likely sequence | one trajectory to look at; dwell and transition statistics |
| Jitter | draws each photon from its own posterior | occupancies, per-state decays and spectra, a state-labelled photon stream |
| FFBS | draws a whole trajectory from the joint posterior | the same, **plus** dwell times and transition counts; error bars over several draws |

Two things are handled for you:

- **The unbiased occupancy is always reported**, whichever decoder ran, as
  `posterior_populations` in the result and in the status line
  (`… - occupancy 0.763, 0.237`). Compare it against the counted `populations`
  to see how much the argmax is costing you.
- **Jitter never drives dwell statistics.** Its draws are independent per
  photon, so they shatter a solid dwell into single photons. Selecting it still
  gives you dwells and transitions — derived from a Viterbi path, with
  `dwell_decoder` recording that. If you want sampled *dwells*, use FFBS.

**Decoder seed** makes a draw reproducible; the same seed gives the
same assignment, independent of how many threads ran it. Change it to draw an
independent assignment and see how much of your result is decoding noise.

```python
result = analyze(data, state_counts=(1, 2, 3), decoder="jitter", decoder_seed=0)
result.populations            # counted from the draw
result.posterior_populations  # the unbiased occupancy
result.dwell_decoder          # "viterbi" — see above
```

## Writing the states back into the photons

Tick **Write state photons** and the run writes its assignment beside each
source measurement, so every other tool can select a state without knowing
anything about H2MM:

- `<file>_h2mm_states.ptu` — the complete measurement with each photon's routing
  channel replaced by the id of its `(stream, state)` pair. A per-state decay or
  per-state FCS is then an ordinary channel selection.
- `<file>_h2mm_states.msgpack` — the per-photon state array plus the model, the
  decoder, its seed and the channel map. The source file is untouched, and there
  is no channel-id budget.

Both come from the same assignment and select exactly the same photons.

```bash
csc h2mm compute ./analysis --decoder jitter --state-tttr
```

Three things worth knowing before you use the PTU:

- **Channel ids are compacted, and none of the originals survive.** The source
  channels are renumbered to `0…k-1` and the `(stream, state)` pairs allocated
  densely after them, so the whole file fits the smallest possible id range —
  detectors at 1, 12 and 30 with two states end up in `0…6` rather than needing
  ids up to 30. Read the channel map (printed in the result, stored in the
  sidecar) rather than assuming a number.
- **Photons no decoder saw keep their own ids.** Anything outside a burst, or
  matching no stream, lands on the compressed form of its original channel. So
  after a split those ids hold *only* background — summing what used to be the
  `G|G` routing channel gives you background, not the `G|G` total.
- **PTU is the target.** Its records carry six channel bits (0–63); narrower
  containers silently truncate an out-of-range id, which would merge two states
  without a word of warning.

This pairs naturally with the jitter decoder: a per-state decay built from a
Viterbi split is made of the photons that state won outright, which is a biased
sample of it. Drawing from the posterior gives each state a photon set whose
size *and* composition match what the model actually says.

## Per-state decays

Once every photon carries a state, each state has a fluorescence decay — but
**only within one detection colour**. Donor and acceptor photons have different
instrument responses and different meaning, and the ratio in which they arrive
*is* the FRET efficiency. Histogramming all of a state's photons together
therefore produces a curve whose shape is set by the efficiency rather than by
any lifetime: two states with identical lifetimes but different E would show
different "decays". It is not a decay of anything.

The tab **Decays** splits photons by stream and merges only within a
colour: one curve per (colour, state), drawn in the colour of the light that
produced it, with the line style giving the state (solid S0, dashed S1, …).

Colours × states is more curves than a small plot can carry, so the tab has a
row of checkboxes: one per detector (`G|G`, `R|G`, …) and one per state. It opens
showing the **donor alone, all states** — the per-state donor lifetime is the
FRET readout, and everything at once is unreadable — with the other colours one
tick away. The legend appears only when more than one colour is shown; with a
single colour it would just sit on top of the curve it names.

Splitting by *stream* rather than by detector matters under PIE/ALEX, where the
acceptor-excitation stream shares its detectors with the acceptor stream and is
separated only by a micro-time window. Under PIE the acceptor-excitation
stream would appear as a third, yellow curve that starts where the sensitised
red one ends; the panel below is a two-colour donor/acceptor sample, so it shows
green and red only.

```{figure} figures/h2mm_state_decays.png
:name: fig-h2mm-state-decays
:width: 90%

Per-state decays of a two-state fit of the sm-DNA bursts (SPC-132) with **every
colour ticked**. Green is the donor, red the sensitised acceptor. The lines are
the states: S0 is low FRET (E ≈ 0.03, little red), S1 is high FRET (E ≈ 0.46),
drawn dashed in the plot. The yellow directly-excited-acceptor curve of a PIE
sample is not part of this data set.
```

The histograms are the table `h2mm state decays` of the run. **Export tables**
(or `--output <folder>` on the command line) writes them as
`h2mm_state_decays.csv`, at the finest key that is physically meaningful:

| Column | Meaning |
|---|---|
| `State` | Viterbi state |
| `Stream` | stream index (what separates red from yellow on one detector) |
| `Channel` | TCSPC routing channel — the physical detector |
| `Micro Time`, `Micro Time (ns)` | bin centre |
| `Counts` | photons in that bin |

Per detector, not per colour, so the merge stays yours to make and to check.
Summing several detectors of one colour assumes their responses are aligned; two
detectors of the same colour can still differ by an IRF shift, and this table is
what you look at to find out. (ChiSurf can correct such a shift when the data is
read — see the per-channel micro-time shifts in the channel-definition editor.)

## Result

A simulated two-state Viterbi path and the per-dwell FRET-efficiency histogram.
The dashed lines are the true state efficiencies; per-dwell E scatters widely
around them because a short dwell holds few photons.

```{figure} figures/h2mm.png
:name: fig-h2mm
:width: 90%

H2MM state path and dwell E histogram.
```

## Check your result

Run the first script of {doc}`31_h2mm_simulation_validation`. It simulates
molecules with two states, E = 0.3 and 0.7, that exchange 200 times per second
in each direction, selects the bursts and scans one to three states.

| | Simulated | Returned |
|---|---|---|
| Number of states | 2 | 2 (lowest BIC) |
| E of the states | 0.30, 0.70 | 0.30, 0.70 |
| Rates (s⁻¹) | 200, 200 | 207, 204 |

The second script of that page has unequal rates of 5000 and 10 000 s⁻¹ at
E = 0.15 and 0.80. It returns two states at E = 0.151 and 0.799 with rates of
4931 and 10 265 s⁻¹; the 95 % bootstrap intervals of E are [0.146, 0.156] and
[0.794, 0.804]. In both, BIC has its minimum at two states. On a measurement it
often has none inside the scanned range; then it has selected nothing
([How many states](#how-many-states)).

## See also

- `chisurf/plugins/burst/burst_h2mm/`; the binned-trace complement below.
- HMM of binned traces: [ebFRET](20_ebfret_binned_hmm.md).
