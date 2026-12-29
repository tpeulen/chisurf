---
type: Guide
title: Photon-by-photon HMM (H2MM)
description: The burst_h2mm plugin fits a Hidden Markov Model directly to photon arrival times and colours within single-molecule FRET bursts, resolving sub-burst FRET-state dynamics on the microsecond scale…
tags: [guides, photons, kinetics, hmm, bursts, plugins, fret, dynamics]
---

# Photon-by-photon HMM (H2MM)

:::{admonition} Theory
:class: seealso
See {ref}`concept-h2mm` for the photon-by-photon hidden Markov model.
:::

The `burst_h2mm` plugin fits a **Hidden Markov Model directly to photon arrival
times and colours** within single-molecule FRET bursts, resolving sub-burst
FRET-state dynamics on the microsecond scale — down to time-scales far below the
burst duration that a burst-averaged FRET histogram cannot see. It implements the
H2MM algorithm of Pirchi *et al.* (J. Phys. Chem. B **120**, 13065, 2016); the
calculation is done by tttrlib (`tttrlib.HMM`) and is
cross-validated against the reference `H2MM_C` library.

## Theory

### The model

An H2MM model $\lambda = \{\pi, A, B\}$ over `n_states` hidden states and
`n_streams` photon streams (detector categories, e.g. donor/acceptor) is:

* $\pi$ — `(n_states,)` initial-state probabilities;
* $A$ — `(n_states, n_states)` **row-stochastic** transition matrix for **one
  base time unit** ($A_{ij} = P(\text{state } j \text{ at } t{+}1 \mid \text{state } i \text{ at } t)$);
* $B$ — `(n_states, n_streams)` **row-stochastic** emission matrix
  ($B_{ik} = P(\text{stream } k \mid \text{state } i)$).

Each hidden state has a characteristic **apparent FRET efficiency**
$E = B_{\text{acceptor}} / (B_{\text{donor}} + B_{\text{acceptor}})$.

### Variable inter-photon times — the key trick

Photons arrive at irregular integer macro-times $t_1 < t_2 < \dots$. Between two
consecutive photons the hidden chain performs $\Delta t$ *unobserved*
transitions, so wherever a standard HMM uses $A$, H2MM uses $A^{\Delta t}$. The
engine computes each power (and the expected transition-count tensor
$\rho(\Delta t)$) **once per unique $\Delta t$** by binary exponentiation, so cost
scales with the number of *photons*, not the number of clock ticks — this is what
makes photon-by-photon HMM tractable.

### Fitting and model selection

Parameters are estimated by **Baum-Welch** (scaled forward–backward EM). The
number of states is chosen by scanning `min_states..max_states` and minimising

* **BIC** $= -2\ln L + k\ln N_\text{photons}$, or
* **ICL** $= -2\ln L_\text{path} + k\ln N_\text{photons}$ (uses the Viterbi path),

where $k$ is the number of free parameters. The most-likely per-photon state
path is recovered by **Viterbi** decoding, giving per-state dwell-time
distributions and a transition-density plot.

## Compute engines

The same fit is available through several **engines** (trade exactness for
speed); model selection always scores fitted models by BIC/ICL — only *how* each
model is fitted changes.

| engine | description | accuracy |
| --- | --- | --- |
| `em` (default of the command line and of `analyze`) | Exact Baum-Welch with SQUAREM acceleration | exact MLE |
| `em-float32` (default of the window) | The same EM in `float32` | ≈ (small round-off) |
| `surrogate` | Amortised neural estimator — one forward pass, no iteration | approximate |
| `surrogate-refine` | Surrogate seed + a few EM polish maps | ≈ exact |

The exact engine reaches the same maximum-likelihood estimate as `H2MM_C`. The **surrogate** engine (see below) is an
*optional*, opt-in simulation-based-inference fast path: it trades a little
statistical precision for a large speed-up and is appropriate for exploration on
over-determined data (many bursts) — use `em` for final numbers and model
selection. An opt-in scan `patience` early-stops the state-count scan once the
criterion clearly turns upward (safe, ~1.6× faster).

### The neural surrogate

Because the H2MM generative model is a fast, exact simulator, a small network can
be trained once to map a dataset's summary features directly to
$(\pi, A, B)$ — replacing the iterative EM with a single forward pass. It ships
disabled with no pretrained model; train one for your `(n_states, n_streams)` and
Δt regime and pass it via `--surrogate`. See the surrogate-model notes for the
rationale (notably: seeding EM near the optimum does **not** speed it up, because
EM's cost is the finite-sample last mile to the dataset-specific MLE — so the
network must *replace* EM, not initialise it).

## Inputs and outputs

**Input.** A burst run: a run of a measurement's `.pto` container (`m000.pto/<run>`,
what Burst Selection writes) or a burst folder with `.bur` files, whose rows index
into the photon data. Each photon is mapped to a *stream* from its routing
channel (and optional micro-time window).

**Outputs** — recorded in each measurement's `.pto` container, as tables of the H2MM run
(nothing is written beside the data):

* `h2mm` — a **per-burst** table, one row per burst of that measurement's burst table
  (dominant state, transition count, mean FRET, photons, `H2MM Fitted`);
* `h2mm dwells` — one row per Viterbi dwell (state, photons, duration, E/S, `Is Edge`),
  `Burst` the row in the burst table;
* `h2mm states` — the Viterbi `State` of every analysed photon, keyed by `Photon` (its
  position in the measurement): what **Split by H2MM state** in Burst MLE (step 3)
  reads;
* `h2mm state decays` — the per-state micro-time histograms per channel.

**Export** (the H2MM tool's **Export tables**, or the CLI's `--output`) writes the same as
CSV files on request: `h2mm_result.json`, `h2mm_photons.csv`, `h2mm_bursts.csv`,
`h2mm_dwells.csv`, `h2mm_state_decays.csv`.

The photon and burst tables are plain numeric tables (time column
`Mean Macro Time (s)`) that open directly in **ndX** through its
CSV reader — colour the per-photon scatter by `State` to visualise the
recovered state trajectory.

```{figure} figures/h2mm_dashboard.png
:name: fig-h2mm-dashboard-plugin
:width: 100%

The four standard views of those outputs, drawn for illustration from synthetic
numbers (three states, not a fit). They are the state-resolved answer a
burst-averaged histogram cannot give: the FRET efficiencies of the dwells with
the per-state values (dashed), the transition density between states, the
model-order scan that chose three states, and the per-state dwell-time
distributions. The
same run is walked step by step in
{doc}`Photon-by-photon HMM (H2MM) <19_h2mm_hidden_markov>` and validated
against simulated data with a known answer in
{doc}`H2MM simulation and validation <31_h2mm_simulation_validation>`.
```

## Usage

### GUI

Open **Spectroscopy → Single-Molecule → Burst Analysis**, tick *Advanced* and choose step
**3.1 Burst segmentation (H2MM)**. It takes the bursts of Burst Selection; opened alone, pick the
burst run under **Input**. Under **H2MM settings** assign
**Donor (G|G)**, **Acceptor (R|G)** and the optional **Aex detector**
(acceptor excitation; the detectors themselves are defined under **Detector
setup**), choose the state range, criterion, engine and decoder, then press
**Run H2MM**. The window defaults to the `em-float32` engine (*Fast EM
(float32)*) with scan patience 1.

The results fill eight docks: *Rates and states* (the transition-rate and
per-state tables), *Dwell FRET* (an E–S scatter when an Aex stream is set),
*Selection* (the BIC/ICL scan), *Decays* (per-state micro-time decays),
*LL scan*, *TDP* (transition density), *Dwell times* and *State path*.
**Bootstrap** bootstraps the selected model, **LL scan** profiles the likelihood
of each state, **Dwells in ndX** opens the per-dwell table in ndX and
**Export dwells** writes it.

```{figure} figures/30_h2mm_results.png
:name: fig-h2mm-gui
:width: 100%

The H2MM window after a 1–4-state scan of 2980 bursts from the ten BH SPC-132
files (file type `SPC-130`) of a double-labelled DNA sample. BIC falls up to four states, ICL has its minimum at three. Walked through
in [H2MM results](30_h2mm_workflow_results.md).
```

### CLI

```bash
csc h2mm compute /path/to/analysis \
    --file-type SPC-130 \
    --donor-channels 0,8 --acceptor-channels 1,9 \
    --min-states 1 --max-states 4 --criterion bic \
    --engine em --patience 1
```

### Python API

```python
from chisurf.plugins.burst.burst_h2mm.core import analysis, engines, h2mm

data = h2mm.prepare_bursts(times, streams, n_streams=2)      # engine layout
ana = analysis.analyze(data, state_counts=(1, 2, 3, 4),
                       criterion="bic", engine="em", patience=1)
print(ana.best.n_states, ana.fret)
path, icl = engines.viterbi(ana.best.model, data)            # per-photon states
```

The plugin ships its own examples under
`chisurf/plugins/burst/burst_h2mm/examples/`:

* `H2MM_01_Simulated_smFRET.ipynb` — an end-to-end tutorial that simulates smFRET
  photons with `tttrlib`, fits H2MM, compares the engines, and exports the ndX
  tables;
* `generate_example_data.py` — writes a **real, loadable** example dataset (a
  Photon-HDF5 `tttrlib` file + a `.bur` burst table) so the GUI and CLI can be
  run on genuine files:

  ```bash
  python -m chisurf.plugins.burst.burst_h2mm.examples.generate_example_data --out ./h2mm_example
  csc h2mm compute ./h2mm_example --file-type auto
  ```

  The clock tick of the file is 1 µs, so the true rates are 5000 and 10 000 1/s
  ([validation](31_h2mm_simulation_validation.md)).

## See also

- Concept: {ref}`concept-h2mm`; the binned-trace counterpart: {ref}`concept-ebfret`.
- Task guides: [photon-by-photon HMM](19_h2mm_hidden_markov.md),
  [complete workflow & results](30_h2mm_workflow_results.md),
  [simulating & validating](31_h2mm_simulation_validation.md).
- The burst list H2MM consumes: [burst identification](13_burst_identification.md),
  [timestamps and bursts](33_timestamps_and_bursts.md).
- Exporting the per-photon state table: [exporting burst data](34_exporting_burst_data.md).
- Source: `chisurf/plugins/burst/burst_h2mm/`.
