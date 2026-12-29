---
type: Guide
title: Two-colour PDA (PDA2c)
description: 'The FRET-efficiency histogram of freely-diffusing single molecules is broadened by shot noise: even a single, perfectly static distance produces a spread of apparent efficiencies because each burst contains only a finite number of photons.'
tags: [guides, pda, fret, bursts]
---

# Two-colour PDA (PDA2c)

:::{admonition} Theory
:class: seealso
Why the FRET histogram is shot-noise broadened, the binomial forward model of the
photon-count distribution, the corrections, and dynamic PDA are explained in the
concept page {ref}`concept-pda2c`.
:::

## What it does

The FRET-efficiency histogram of freely-diffusing single molecules is broadened
by **shot noise**: even a single, perfectly static distance produces a spread of
apparent efficiencies because each burst contains only a finite number of
photons. **PDA** ({cite}`antonik2006,kalinin2007`) models this exactly.

Given the experimental burst-size distribution $P(F)$ and a donor–acceptor
distance (or distance distribution), PDA predicts the full two-dimensional
$P(S_1, S_2)$ photon-count distribution — and hence the shot-noise-limited
proximity-ratio histogram — analytically. Fitting a measured histogram to a PDA
model recovers the underlying distance(s) and their populations, distinguishing a
single broadened state from a genuine mixture or from dynamics.

## In ChiSurf

PDA is an **experiment** of its own with these models
(`chisurf/core/models/pda2c/`): discrete distances, Gaussian distance
distributions, dynamic two-state and N-state models, an anisotropy model, and the
[SAW-ν polymer](03_polymer_distance_distributions.md) distance model. The
histograms are computed by the `tttrlib.Pda` engine.

The S1S2 histograms are made by the **PDA histograms** tool from photon streams or
exported Burst IDs ({doc}`120_pda_histograms`); the PDA experiment in **Read data** only
reads three-colour burst tables. The number of colours is a setting of that tool (see
{doc}`42_pda3c`), and the model list follows the dataset you loaded.

```python
import numpy as np
import tttrlib
from scipy.stats import poisson

pda = tttrlib.Pda(hist2d_nmax=60, hist2d_nmin=5)
pda.setPF(poisson.pmf(np.arange(61), 25.0))     # burst-size distribution P(F)

pda.set_probability_spectrum_ch1([1.0, 0.4])    # one species, p(ch0) = 0.4  ->  E ≈ 0.6
s1s2 = np.asarray(pda.get_S1S2_matrix()).reshape(61, 61)
# collapse S1S2 -> proximity-ratio histogram (see make_figures.py)
```

## Fitting in the GUI

PDA is a fit **experiment**: make the S1S2 datasets with the PDA histograms tool and choose a PDA
model (single distance, Gaussian-distributed distance, or dynamic two-/N-state).
The model editor exposes the Förster parameters, the distance distribution, and
the correction/nuisance terms:

```{figure} figures/pda_model_editor.png
:name: fig-pda-model-editor
:width: 90%

The PDA (Gaussian-distance) model editor. **FRET parameters** hold $\tau_0$, the
Förster radius $R_0$, $\kappa^2$ and the donor-only fraction $x_{D,0}$; **Distance distribution** is an add/remove
list of Gaussian components (mean $R_{P}$, width $s_{P}$, fraction $x_{P}$);
**Detection and dyes** and **Background** carry background, leakage, direct excitation and
$\gamma$; **Diagnostics** is described below. These map onto the forward model in {ref}`concept-pda2c`.
```

On the default logarithmic distance axis a component is $G(R)/R$, not a Gaussian in $R$: at 50 Å with
a width of 6 Å its mean is 49.3 Å and its efficiency 0.580 instead of 0.560. For a Gaussian in $R$, set
**Scale** to *lin* on the **FRET distance axis** page of **File → Setup → Settings**
([details](../concepts/distance_distributions.md#the-weights-on-the-distance-axis)).


## Building the histograms

The **PDA histograms** tool (*Spectroscopy → Single-Molecule → PDA histograms*,
{doc}`120_pda_histograms`) is the PDA reader with a window. It has no input list: open
it on photon streams, a burst run or Burst IDs (**Open in… → PDA histograms** in the
Datasets, or ndX's **Send selection to → PDA**), and **Bursts** names what is read.
Below **Compute S1S2 histograms** are the panels **Colours** (2 or 3) and:

- **Detector**: *Setup* picks a saved detector setup; each colour row then takes
  the setup's detector of that colour, its routing *Channels* and, with two
  colours, its *Micro time* ranges (`start:end;start:end`). Each colour counts
  only the photons of its channels inside its micro-time range — under PIE or
  µs-ALEX that keeps the acceptor-excitation photons out of the FRET signal. The
  setup's file type becomes the *Routine*. Without a saved setup, type the channels.
- **Segmentation**: burst search or fixed time bins (below).
- **Acquisition**: *Min. photons*/*Max. photons*, and the time-window list. *Time window (ms)* and
  **+** add an entry (for example `20 ph @ 1 ms`); every entry is read as a dataset of its own.
  Double-click or press Delete to remove one.
- **Files** (only with **Advanced**): drop TTTR files, `.bur` burst tables or
  burst-analysis folders onto the list; only ticked entries are read by
  **Compute S1S2 histograms**. With *Auto load* a drop is read at once and the
  list is emptied afterwards.

What an entry stands for:

| Entry | Read as |
|---|---|
| `.bur` table | the bursts it names, in the measurement it names (by the table's stem, else its `First File` column), searched beside the table's analysis folder |
| folder | its `.bur` tables |
| TTTR file with a `bi4_bur` (or `bur`) folder up to three levels up | burst-wise, from the tables in that folder |
| any other TTTR file | whole |

With any table in the list, the TTTR files given beside it are not read: the
tables select the photons. Burst IDs select their photons the same way.

```python
from chisurf.core.experiments.pda2c import Pda2cReader

reader = Pda2cReader(channels=[[0, 8], [1, 9]], micro_time_ranges=[[0, 4095]] * 2,
                     reading_routine="SPC-130")
group = reader.read("burstwise_All 0.1000#15/bi4_bur/m000.bur")   # bursts of m000.spc
inputs = reader.resolve_inputs(["burstwise_All 0.1000#15"])        # files + photon ranges
```

## PDA of a selected burst population

Gating the population in ndX and sending its Burst IDs to the PDA histograms tool is the
interactive route ({doc}`120_pda_histograms`). The reader alone takes *every* burst of a
run. An ALEX/PIE FRET analysis needs a population — the doubly labelled molecules, picked by stoichiometry — and wants
each burst cut into windows of exactly the same length, so the background per
window (rate × T) is a constant. {src}`chisurf/core/experiments/pda2c/burstwise.py`
does that from Python on a container run, after the burst search, the background step
and Accurate FRET have written their results into the container: it selects the bursts
with 0.3 ≤ S ≤ 0.75 (the accurate *S* when the calibration is stored), cuts each into
complete 1 ms windows from its first photon, counts green and red photons in the
donor-excitation gate and fits Gaussian distance states with the corrections fixed.

The accurate-FRET factors enter the PDA model through its detection and
excitation terms (`apply_accurate_corrections`): `gR = γ`, `cRD = α/γ`,
`ExAG = δ·β`, all other efficiencies and yields 1 and `cGA = 0`. Then the model
predicts $I_{DD} \propto 1-E$ and $I_{DA} \propto \gamma E + \alpha(1-E) + \delta\beta\gamma$,
the accurate-FRET convention. (The editor's own *alpha* and *delta* read-outs
are a leakage fraction and $Ex_{AG}/Ex_{DG}$, not the Hellenkamp factors.)

From Python:

```python
from chisurf.core.experiments.pda2c import burstwise as bw

run = "m_alex.pto/cusum_All 0.1500#60"
data = bw.pda_curve(run, green=bw.Stream((1,), (578, 3781)), red=bw.Stream((0,), (578, 3781)),
                    window_length=1e-3, min_photons=10, max_photons=120, s_range=(0.3, 0.75))
best = bw.fit_states(data, n_states=2, corrections=bw.accurate_calibration(run),
                     forster_radius=49.3, background_green_khz=0.56, background_red_khz=0.35)
print(best.summary())
```

## Global PDA with model search

One PDA dataset is one labelling construct (one donor-acceptor distance per
conformational state) in one condition (one population per state). Many such
datasets of one protein -- several single-cysteine constructs, each measured
apo, with ATP, with ATP/vanadate, ... -- are fitted **together** by the BFF
family `pda_global`, so the states and their populations live in one global
representation and the model search decides how many states there are:

- `n` structural states, the search axis (moves *add a state*, *remove a state*, *stop*);
- per construct and state a distance `R.c.s`, per construct a width `sigma.c`;
- per condition and state a population `x.k.s`, **shared by every construct**
  measured in that condition (the ensemble depends on the condition, not on
  where the dyes sit);
- per dataset fixed backgrounds and accurate-FRET factors, and a free
  donor-only fraction `x_donly.c.k`.

The objective is the joint Poisson deviance of every dataset's 1D fit
histogram (the default `S1/(S0+S1)` axis, 81 bins, as a single-dataset PDA
fit); selection is BIC. The forward model is BFF's `PDAHistogram` node, which
feeds TTTRLib's `Pda` engine exactly the species `Pda2cGaussianDistanceModel`
builds (`test/core/test_global_pda.py` pins the S1S2 matrices equal).

```python
from chisurf.core.experiments.pda2c import burstwise, global_pda

green = burstwise.Stream((0, 2), (0, 2047))   # G|G: donor detection, donor-excitation gate
red = burstwise.Stream((1, 3), (0, 2047))     # R|G: acceptor detection, same gate
items = []
for construct, condition, run, cal, (bg_g, bg_r) in measured:
    curve = burstwise.pda_curve(run, green=green, red=red, window_length=1e-3,
                                min_photons=10, max_photons=120, s_range=(0.3, 0.75))
    items.append(global_pda.PdaDataset(
        curve, construct, condition,
        alpha=cal["alpha"], beta=cal["beta"], gamma=cal["gamma"], delta=cal["delta"],
        background_green_khz=bg_g, background_red_khz=bg_r))

study = global_pda.build(items, forster_radius=51.0, max_states=4,
                         # per-construct starts: states carry no label (see below)
                         distance_starts={"S234C": [45, 60, 70, 80], "L62C": [60, 40, 50, 70]})
outcome = global_pda.search(study, simulations=60)     # BFF MCTS, the winner applied
print(outcome["n_states"], study.summary()["states"])  # R per construct, x per condition
global_pda.save(study, "bmra_global_pda.cs.pto")       # reopens in ChiSurf
```

- **Give per-construct starting distances.** States carry no label. From one
  guess shared by every construct, a local fit pairs the states of a construct
  whose distance changes the other way round with the wrong partner; no
  population then fits both, and the search over-counts states (synthetic
  2x2: chi2 15681 at the wrong pairing, 330 at the truth). AV `<R_DA>_E` of
  the reference structures, or single-dataset `burstwise.fit_states`, are the
  starts to give (`distance_starts`).
- `build` numbers constructs and conditions in order of first appearance, so
  the first dataset is construct 0 in condition 0 and is the fit's own curve.
  A combination nobody measured is simply left out.
- The fixed values are locked parameters of the model (`gR = γ`, `cRD = α/γ`,
  `ExAG = δβ`, `bg_ch1/bg_ch2 = rate × T`, `forster_radius`); unlock one in the
  editor to fit it.
- `search` is the fit dock's *Model search* (`prepare_model_search` on the
  fit's live BFF problem); `study.fit.run()` refines the active topology.
- The saved session holds the fit histograms as datasets and the other
  datasets' histograms and P(N) in the model's state.

Not yet: tying a state's distances to a structure prediction (AV `<R_DA>_E`
per construct), un-sharing a population for one construct, per-state widths.
See IMP.bff `okf/pda-global.md` ("Where to pick this up").

## Fitting a kinetic scheme

The dynamic N-state model exposes the whole transition-rate matrix. Set the
number of states, then say which rates the scheme has by fixing the rest at zero:

```python
model.n_states = 4
rates = model.states.rates_by_name()          # {"k1_2": parameter, ...}

for name in ("k1_3", "k3_1", "k1_4", "k4_1", "k2_4", "k4_2"):
    rates[name].value = 0.0                   # a linear chain 1-2-3-4
for name in ("k1_2", "k2_1", "k2_3", "k3_2", "k3_4", "k4_3"):
    rates[name].fixed = False                 # fit the rest

rates["k2_1"].link = rates["k1_2"]            # or impose a symmetry
```

`k_ij` is the rate from state *i* to state *j*, in Hz. In the editor the same
matrix is an editable grid with the diagonal disabled, above the parameter table
that controls which entries are free.

## Diagnostics

Every PDA model editor has a collapsed **Diagnostics** panel with two buttons.

**🔗 Apply light path** fills leakage, direct excitation and $\gamma$ from a
simulated optical setup rather than leaving them as guesses. It reads the
light-path graph named in the field below it, or the light-path simulator's last
session when that is empty, simulates it, and maps the excitation and emission
matrices onto the correction terms. Donor, acceptor and the two detectors are
taken from the matrices — a two-dye, two-detector setup needs no further input,
and anything else is *reported* rather than guessed, because picking the wrong
pair silently rescales every corrected quantity.

**🎲 Consistency check** answers a question $\chi^2$ does not. A good $\chi^2$
says the model *can be made* to fit; this says whether the measured bursts could
plausibly have come from the fitted scheme at all. It resamples synthetic
datasets from the fitted spectrum and reports where the measurement falls among
them, as a bootstrap p-value. Run it on a converged fit — the spectrum is read as
it currently stands.

Both are ordinary model methods, so the scripted path is the same code:

```python
model.lightpath_graph = "setup.json"
model.apply_light_path()

model.consistency_resamples = 500
result = model.run_consistency_check()
print(result["p_value"], result["consistent"])
```

## Measuring an exchange rate: several time bins, one rate

A dynamic PDA histogram responds to exchange only through the relaxation rate times the
observation time, $K = (k_1 + k_2)\,T$, and the equilibrium populations. (The mean
number of transitions per window is $2 p_1 p_2 K$, at most $K/2$.) That has a
consequence worth being explicit about: **one histogram cannot test a kinetic model.**
Some $K$ will fit it whether or not two-state exchange is the right description, so a
good $\chi^2_r$ from a single time window is not evidence.

Requiring one rate to reproduce *several* bin widths is a constraint the data
can fail. In ChiSurf:

1. In the reader, set **Segmentation** to *Fixed time bins*. A burst search
   returns windows whose durations vary with the local flux, so the observation
   time is only a lower bound; fixed bins cut the stream into abutting windows of
   exactly the requested length, which is what makes $T$ a known constant.
2. Give the reader several time-window configurations. Each produces its own
   dataset, named by its bin width.
3. Add a dynamic model to each, then link the exchange rate `k_ex` across them
   (it is a rate in Hz — each model multiplies it by *its own* dataset's
   observation time) and fit the group globally.

```python
from chisurf.core.experiments.pda2c.reader import Pda2cReader

reader = Pda2cReader(
    channels=([0], [1]),
    micro_time_ranges=[(0, 2**15)],
    segmentation="time-bins",
    tw_configs=[(5, 1e-3), (5, 2e-3), (5, 4e-3)],   # (min photons, bin width s)
)
datasets = reader.read(["measurement.ptu"])
```

On synthetic data generated from a single rate at bin widths differing by 4×, the
global fit returns that rate with $\chi^2_r < 1$. On data whose windows imply
*different* rates, each window still fits on its own ($\chi^2_r$ of 0.92 and 1.01)
while the joint fit is rejected at $\chi^2_r \approx 490$ — a factor of 500. That
contrast is the whole reason for reading a measurement at more than one bin
width.

## Result

Two single-species PDA models at different mean efficiencies. Each is a *single*
distance, yet produces a broad, shot-noise-limited proximity-ratio histogram —
the width PDA models exactly and separates from real heterogeneity.

```{figure} figures/pda.png
:name: fig-pda
:width: 90%

PDA shot-noise-limited E histograms.
```

## See also

- Concept: {ref}`concept-pda2c`.
- Models: `chisurf/core/models/pda2c/`; engine `tttrlib.Pda`.
- Distance-distribution models shared with TCSPC: [Polymer distance distributions](03_polymer_distance_distributions.md).
