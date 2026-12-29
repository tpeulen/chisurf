---
type: Guide
title: 'Accurate FRET: automatic correction factors'
description: The Spectroscopy → Single-Molecule → Burst Analysis → Accurate FRET tool (accurate_fret) takes a per-burst table and determines the Hellenkamp correction factors — leakage $alpha$, direct excitation $delta$, detection $gamma$ and excitation-flux ratio $beta$…
tags: [guides, fret, corrections, bursts]
---

# Accurate FRET: automatic correction factors

:::{admonition} Theory
:class: seealso
What the four correction factors mean, why the light path predicts them, how the
static and dynamic FRET lines are built, and how the uncertainties propagate into
distances are explained in the concept page {ref}`concept-accurate-fret`.
:::

## What it does

The **Accurate FRET** tool (`accurate_fret`; a side tool of *Spectroscopy →
Single-Molecule → Burst Analysis*) takes a
per-burst table and determines the Hellenkamp correction factors — leakage
$\alpha$, direct excitation $\delta$, detection $\gamma$ and excitation-flux
ratio $\beta$ — **from the measurement itself**, without hand-drawn population
gates. It then reports the accurate efficiency, stoichiometry and distance of
every population with error bars, and draws the E–S and E–lifetime plots with
the static and dynamic FRET lines.

Three things distinguish it from typing the factors in by hand:

* the **populations are found automatically** (a Gaussian mixture over the
  stoichiometry), and the whole chain iterates to self-consistency;
* the **light path supplies the priors** — $\gamma$, $\alpha$ and $\delta$
  computed from excitation and emission probabilities — so a factor the data
  cannot identify keeps its optical value *and* its optical uncertainty;
* the **donor lifetime plus the static FRET line** determine $\gamma$ even for a
  single-population sample, and without ALEX.

:::{admonition} At a glance
:class: tip
**Aim.** The correction factors $\alpha$, $\delta$, $\gamma$ and $\beta$ of a
single-molecule FRET measurement, and the corrected efficiency, stoichiometry
and distance of every population with their uncertainties.

**Data.** A table with one row per burst: the counts or count rates of the three ALEX
or PIE streams, and the donor lifetime if $\gamma$ is to come from the FRET
line. Without a table of your own: `csc accurate-fret --simulate` writes one
with known factors.

**Time.** About 15 minutes.

**Result.** For the simulated table the numbers are given in
[Trying it without data](#trying-it-without-data-and-checking-it-works).
:::

```{figure} figures/accurate_fret_tool.png
:alt: the accurate-FRET tool with a calibrated two-population dataset
:width: 100%

The window after *Calibrate* on a simulated ALEX table with
α = 0.08, δ = 0.06, γ = 0.65, β = 1.40 (two FRET populations, donor- and
acceptor-only): the channel mapping on the left, the **Report** (α 0.0800,
δ 0.0600, γ 0.658, β 1.391) top right and the E–S populations below. The
*Correction factors* tab lists the same factors with their uncertainty and origin.
```


```{figure} figures/accurate_fret_native_identification.png
:name: fig-accurate-fret-native-identification
:width: 100%

A measured table (`bi4_bur/m000.bur` of the BH SPC-132 sm-DNA test data, no
donor- or acceptor-only population): the *Correction factors* tab reports α, γ
and δ as **not identified; retained value** and β from the 1:1-labelling
assumption, rather than inventing estimates. The unassigned burst stays in the
table (grey).
```

## Workflow

### 1. Load the bursts

Drop the burst table on ChiSurf and pick it in the **Input** section (a *table* row of
the workspace, beside the burst runs of measurement containers): a generic delimited
`.csv`, `.tsv` or `.txt`, a legacy `.bur`, or an `.npz` archive of columns. The loaded
table has one logical row per burst.
Alternatively press **From ndX** (under *Data, session and catalogue actions*)
to take the columns of an open ndX window, so the calibration runs on exactly the bursts currently
selected there. Without a table at hand, press **Load example**: it loads the burst run
of a simulated ALEX measurement.

Opened as the *Accurate FRET* side tool of **Burst Analysis** (tick **Advanced** to see the
side tools), or as step 5 of the **ALEX Suite**, the tool arrives ready: it takes the bursts the burst-selection step
found *and* the detector setup that step used, so neither has to be picked again.
Anything you change afterwards stays — the workflow only re-applies a setup when the
upstream one actually changes.

A legacy `.bur` file is read as logical bursts, using the same reader as Burst
Browser. Its companion columns join by physical position before the format’s
padding rows are removed. Genuine zero-valued or nonfinite burst records remain
in their original order; they are not discarded to make calibration look
cleaner. CSV, NPZ and container inputs are read by their own readers.

Removing format padding changes which observations enter calibration, so the
factors and population thresholds are re-estimated. A corrected population
count cannot be obtained by simply subtracting padding from an earlier count.
Check the channel mapping and the calibration assumptions for the measurement.

Exported population labels preserve every burst: `-3` means unassigned or
invalid, `-2` acceptor-only, `-1` donor-only, and nonnegative values identify
FRET subpopulations. Reference labels come from the actual classifier masks;
a burst outside the assigned masks is not silently called donor-only. The
scatter legend names finite unassigned points explicitly, and the FRET
histogram uses the nonnegative FRET classes. CSV and container exports retain
the same row order and integer sentinels.

### 2. Check the channel mapping

The four **Channels** combos are filled automatically from the column names
(`G|G Count Rate (KHz)`, `R|G Count Rate (KHz)`, `S delayed R|R (kHz)`,
`Tau (G|G)`, the plain `i_dd`/`i_da`/`i_aa` spelling, and the usual `.bur`
headers are all recognised). Fix them if the guess is wrong:

| combo | channel |
|---|---|
| I_DD (donor) | donor emission under donor excitation |
| I_DA (FRET) | acceptor emission under donor excitation |
| I_AA (acceptor) | acceptor emission under acceptor excitation (ALEX/PIE) |
| Donor lifetime | $\langle\tau_{D(A)}\rangle_F$ per burst, in ns |

Only the first two are mandatory. Counts and count rates both work as long as
every channel uses the same unit.

**Without I_AA** there is no stoichiometry: donor-only and acceptor-only bursts
cannot be separated, every burst is treated as doubly labelled, and only the
lifetime route to $\gamma$ remains — so gate the singly labelled bursts out
beforehand.

### 3. Pick the dyes (and the setup)

Three of the numbers a calibration needs are properties of the **dyes**, not of
your data: both quantum yields and the Förster radius. Rather than typing them
from a catalogue, pick the donor and acceptor in the **Dyes (database)** panel.
ChiSurf then reads what the fluorophore database holds and computes what follows:

$$R_0 = f\Big(\textstyle\int F_D(\lambda)\,\varepsilon_A(\lambda)\,\lambda^4\,d\lambda,\;
\Phi_D,\;\kappa^2,\;n\Big)$$

from the donor's stored **emission spectrum**, the acceptor's **absorption
spectrum** scaled by its molar extinction coefficient, and the donor's quantum
yield — the same calculation a paper reports, run on the curated data. The donor
lifetime $\tau_{D(0)}$ is filled in too when the database has it.

Two assumptions stay yours: $\kappa^2$ (2/3 for freely rotating linkers; it
enters as its sixth root, so even a factor of two moves $R_0$ by ~12 %) and the
refractive index (1.33 water, ~1.4 inside a protein; $R_0 \propto n^{-2/3}$).

The database is curated but incomplete — some entries carry spectra and no
quantum yield. **What it cannot answer is left as you set it**, and the panel
reports which is which:

```text
ATTO 550 → ATTO 643
  R0        65.04 Å      [mmfdb:spectra]
  Phi_D     0.8          [mmfdb:property]
  Phi_A     0.62         [mmfdb:property]
  tau_D(0)  3.6 ns       [mmfdb:property]
```

The detector setup at the top (**Select / configure detector setup**) does the same job for the detection side: its
named windows (green, red, yellow, …) say which channels the measurement has,
which helps the channel columns map themselves when the table uses site-specific
names, and names the detectors when the optical model supplies the prior.

From a script, the same lookup is:

```python
from chisurf.core.fluorescence.fret.dyes import fret_pair, apply_to_calibration

pair = fret_pair("ATTO 550", "ATTO 643", kappa2=2/3, refractive_index=1.33)
print(pair.summary())                       # values with their provenance
calibration, applied = apply_to_calibration(pair)
```

### 4. Set the photophysics

**τ_D(0)** is the donor-only lifetime, measured on a donor-only sample; it
anchors the FRET lines at $E = 0$. **Linker width (Å)** (6 Å is typical) sets the
curvature of the static line. **R_0 (Å)** affects only the distance, never the
efficiency. Backgrounds go in the collapsed **Background** panel — subtract them,
they bias low-efficiency populations most.

### 5. Choose the prior

Leave **Use the optics prior** on and pick a **Light path** saved by the
light-path simulator. Its excitation matrix (which laser excites which dye) and
emission matrix (which fraction of each dye's emission reaches each detector)
become Gaussian priors for $\gamma$, $\alpha$ and $\delta$; fill in the quantum
yields and detection efficiencies next to it. With no light path selected the
calibration is a pure data estimate.

### 6. Calibrate

**Calibrate** runs the iteration in the background (**Stop calibration / read** ends it). The **Report** tab (right,
beside *Correction factors* and *Populations*) names every route that contributed:

```text
Automatic FRET calibration
==========================
  alpha  = 0.0738 ± 0.0041
  delta  = 0.0661 ± 0.0041
  gamma  = 0.6361 ± 0.0203
  beta   = 1.4094 ± 0.0260
  bursts: 118 donor-only, 67 acceptor-only, 1317 FRET in 2 population(s)
  stoichiometry cuts (mixture): 0.250 / 0.750
  gamma [E-S population fit] = 0.6361
  gamma [static FRET line] = 0.6568
  gamma [data (identified estimate)] = 0.6361
  gamma [posterior] = 0.6361
  population 0: n = 737, E = 0.299 ± 0.009, R = 59.9 Å, tau_f = 2.874 ns, off-line by -0.004
  population 1: n = 580, E = 0.757 ± 0.007, R = 43.0 Å, tau_f = 1.325 ns, off-line by +0.010
  converged after 2 iteration(s)
```

(The table of `csc accurate-fret --simulate demo_bursts.csv --simulate-photons 350000`,
declared γ = 0.65, α = 0.08, β = 1.40, δ = 0.06, E = 0.30 / 0.75; see
[Trying it without data](#trying-it-without-data-and-checking-it-works).)

The two independent $\gamma$ estimates (E–S fit 0.636, FRET line 0.657, declared
0.65) agreeing within their few-per-cent uncertainty is the consistency check worth
doing on every new sample; set **Gamma from** to `combined` in the
**Procedure** panel for the plain mean of the two routes, not weighted by precision, or to
`lifetime`/`es` to force one route.

The column **Determined by** of the *Correction factors* tab reports how each factor was identified and which prior
was used: **data estimate**, **optics prior**, their combination (**data + optics prior**), **not identified;
retained value**, or **source not reported** when a source was not declared.
A retained numeric value is not evidence that the measurement identified it.
Use this column for that decision; a finite
data estimate listed in the report alone does not establish identification.
Beta may report the **stoichiometry assumption (1:1 labelling)**.

### 7. Read the plots

```{figure} figures/accurate_fret_es.png
:alt: E-S plot with the automatically classified burst populations
:width: 90%

**E–S.** Donor-only near $S = 1$, acceptor-only near $S = 0$ (their "efficiency"
is meaningless — no donor signal), and the doubly labelled populations at
$S = 0.5$ once $\beta$ is right. The colours are the classes the mixture found,
not gates that were drawn.
```

```{figure} figures/accurate_fret_etau.png
:alt: E versus donor lifetime with the static and dynamic FRET lines
:width: 90%

**E–lifetime.** Both populations sit on the static line (white), as a static
sample must; the dynamic line (red dashed) connects them. A population bowing
towards the dynamic line exchanges within the burst; a population sitting
systematically *below* the static line points at a too-large $\gamma$ or a wrong
$\tau_{D(0)}$.
```

The **Populations** tab puts numbers on it: accurate $E$ with its combined
statistical and systematic error, the distance, and the *Off static line*
offset.

### 8. Use the calibration

The actions are in the *Data, session and catalogue actions* section at the top of
the left panel.

* **Store calibration on setup** saves the factors on the detector setup selected at the
  top of the panel. This is the one to reach for if you will analyse more data
  from the same instrument. A correction factor is a property of the *setup*,
  not of this burst file — $\gamma$ is fixed by the detection efficiencies and
  quantum yields, $\alpha$ by the filters, $\delta$ by the excitation — so once
  a setup is calibrated, every tool that asks you to pick a detector setup
  starts from the measured numbers instead of defaults. Only the calibration is
  written; the setup's channels, windows and LUTs are left exactly as they were.
  Read it back anywhere with:

  ```python
  from chisurf.core.data_io.detector_setups import get_setup_calibration
  from chisurf.core.fluorescence.fret.calibration import calibration_from_setup

  payload = get_setup_calibration("BS")          # {"values": …, "uncertainties": …}
  calibration = calibration_from_setup(setup)    # a ready CalibrationParameters group
  ```

  A setup that has never been calibrated returns an empty result and the
  defaults, so this is always safe to call.

  A tool that keeps plain scalar fields rather than a parameter group wants the
  flat reader instead. It answers to the field name a GUI actually uses — the
  Förster radius comes back both as `r0` (as stored) and as `forster_radius`:

  ```python
  from chisurf.core.fluorescence.fret.calibration import setup_calibration_values

  seed = setup_calibration_values(setup)   # {"gamma": 0.65, "alpha": 0.08, …}
  ```

  This is how the [filtered-FCS filter calculator](17_filtered_fcs.md) fills its
  **Instrument** parameters: pick the calibrated setup there and $\alpha$,
  $\beta$, $\gamma$, $\delta$ and $R_0$ arrive already measured.
* **Share calibration in session** publishes it as a linkable pseudo-fit, so any fit can
  link its correction parameters to this one calibration (global analysis). The
  factors are real `FittingParameter`s: each carries a process-wide identity, so
  a fit parameter can be *linked* to one — one number, one owner, many
  consumers — and each carries a typeset label, so a parameter table shows
  $\gamma$ and $\Phi_A$ rather than `gamma` and `PhiA`.
* **To ndX** writes the factors into an open ndX window's MFD
  constants and recomputes its derived columns.
* **Export per-burst CSV** writes the per-burst $E$, $S$, lifetime and distance with the
  calibration report in the file header, so the numbers stay traceable.

## Doing it entirely inside ndX

If the bursts are already open in ndX, the round trip through this tool is
unnecessary. ndX's **FRET** menu carries **FRET calibration…**,
which does the whole thing in one click on the loaded measurement:

1. it reads the burst columns out of the window;
2. it **starts from the constants that window already has** — backgrounds,
   quantum yields and Förster radius stay yours; only what the data can
   improve is changed. `tauD0` stays yours unless it is a default nobody changed; then the
   donor-only lifetime is used and the report says so. Factors the data do not determine
   are listed and kept;
3. it runs the same automatic calibration and writes the posterior back into
   ndX's MFD constants (`gG/gR`, `alpha`, `beta`, `r`, …), recomputing its
   derived columns;
4. it adds the per-burst values as columns that can be plotted and gated like any other.
   The columns are `FRET efficiency`, `Stoichiometry`, `R_DA`, `Off static FRET line` and
   `Population`. The first two replace the columns of these names.

Before it runs, an options dialog asks three things. **Determine** chooses which
factors (α, δ, γ, β, R₀) the calibration may write; the others keep the
window's values. **Background → Take from** chooses where the rates `Bg_G|G`,
`Bg_R|G` and `Bg_R|R` (kHz, subtracted as rate × the burst's `Duration (ms)`)
come from: *Run (Bg_G|G …)*, the run's own background record (the default when
the run has one), *Buffer*, *Fixed (ndX parameters)*, *Fit (reference
populations)* or *None*; sources the measurement does not store are greyed.
**Populations → Gating dimensions** chooses what the populations are told apart
by: S, E and the lifetime and anisotropy dimensions, labelled after the
detector column they read — *τ (G|G)*, *τ (R|R)*, *r (G|G)*, *r (R|R)* — and
disabled when the table has no such column. **Population finder** (*HDBSCAN*, the
default, or *Gaussian mixture*) acts only when a dimension besides S is ticked.
Otherwise a Gaussian mixture in S separates the classes.

![ndX's FRET calibration options on the cal1 ALEX measurement: Run is the default, Buffer greyed (no buffer measurement stored), the three Bg_<detector> rates it will use under the list; the lifetime and anisotropy dimensions greyed, as cal1 has no Tau or r columns](figures/41_fret_calibration_options.png)

While it runs, a progress bar shows the calibration's steps: the calibration is
six refinement passes plus the bootstrap resamples, twice over when the
backgrounds are fitted, and the bar counts those steps. Cancelling stops it and
returns what it has, saying so in the report.

The report opens in a window you can resize and read — the factor table, the
uncertainties, the populations, and what was held fixed with the value this
measurement would have given instead. Two buttons sit beside it: **Save
calibration…** and **Save report…**.

### Keeping a calibration

**Save calibration…** and **Load calibration…** sit in the same **FRET** menu
under the calibrate entry, and the calibration is stored **in the `.pto`
measurement by default**.
That container already holds the photon stream, the burst table and the
background estimate; factors determined from that measurement belong beside
them rather than in a file next to it that the next copy leaves behind. Each
save is its own object, so an earlier calibration survives a later one, and
loading takes the most recent unless you pick another.

A separate `.fretcal.json` file is written instead when the window has no
container, when the container cannot be written to, or when you ask for one. It
is plain JSON, so it can be read, diffed and mailed without this program.

Loading never changes anything silently: it shows which constants would change,
and from what to what, before applying them.

Calibrations stored with 'Global likelihood' (21 Nov to 25 Dec 2026) are recognised on
loading: their uncertainties and model selection were not computed. Calibrate again.

### What the window shows after a calibration

The window computes E and S from the photons over the burst duration with the same
constants, including direct excitation and each population's gamma, so they equal the
calibrated values. Only a burst with fewer photons in a detector than its background
differs: the calibration takes that signal as 0, the window does not. Nothing is cut at
0 or 1, so a population without FRET scatters around 0. E is missing where no corrected
signal is left, as in acceptor-only bursts; where next to nothing is left it can lie far
outside 0 to 1, so gate on S first. Direct excitation is corrected when the table has an
acceptor-excitation signal.

A dialog reports what changed — every constant with its old and new value, the
factors with their uncertainties, and the populations that were found.

From a script, the same call is:

```python
from chisurf.plugins.ndxplorer.calibration_bridge import optimize_calibration_from_ndx

result = optimize_calibration_from_ndx(ndx)     # ndx = the open window
print(result["report"])
print(result["constants"])                      # what was written
```

### Naming differences to watch

ndX's constants do not use Hellenkamp's letters:

| ndX | meaning | Hellenkamp |
|---|---|---|
| `alpha` | donor leakage | $\alpha$ |
| `beta` | direct excitation | $\delta$ |
| `r` | scales $F_{AA}$ in the stoichiometry | $1/\beta$ |
| `gG/gR`, `PhiA`, `PhiD` | detection · quantum yield | $\gamma = (\Phi_A/\Phi_D)/(g_G/g_R)$ |

The bridge translates in both directions, so the numbers in the tool and in
ndX always mean the same thing.

## Trying it without data (and checking it works)

ChiSurf can simulate the whole experiment with tttrlib — diffusing molecules,
two alternating lasers, per-photon micro-times — from *declared* parameters, so
the tool can be tried, and its recovery checked, without a measurement:

```bash
csc accurate-fret --simulate demo_bursts.csv --simulate-photons 350000
```

That writes a burst table (with the declared factors in its header) and
calibrates it immediately. From Python the same simulation is:

```python
from chisurf.core.fluorescence.burst.simulate import SmfretParameters, simulate_smfret

parameters = SmfretParameters(
    efficiencies=(0.30, 0.75),          # the populations to recover
    gamma=0.65, alpha=0.08, beta=1.40, delta=0.06,
    tau_d0=4.0, linker_sigma=6.0, r0=52.0,
    donor_only=0.05, acceptor_only=0.05,   # the reference populations
)
simulation = simulate_smfret(parameters)
bursts = simulation.burst_table(min_photons=50)
```

The photons are a real `tttrlib.TTTR` object whose routing channel is the ALEX
stream (`0` = I_DD, `1` = I_DA, `2` = `G|R`, donor emission under acceptor excitation,
`3` = I_AA), and every burst carries the ground-truth species it came from. The
donor decay of a FRET population is the multi-exponential decay of the same
Gaussian-broadened distance the static line integrates, so the simulated
populations lie *on* the line and the lifetime route can be judged.

On such a simulation (≈1500 bursts, 70 photons in the median; `--simulate-seed` 1, 2
and 3, the last is the default) the automatic
calibration returns

| factor | declared | recovered |
|---|---|---|
| α | 0.080 | 0.074 – 0.083 |
| δ | 0.060 | 0.064 – 0.066 |
| γ (E–S fit) | 0.650 | 0.636 – 0.690 |
| γ (FRET line) | 0.650 | 0.654 – 0.658 |
| β | 1.400 | 1.391 – 1.409 |
| E | 0.30 / 0.75 | 0.283–0.299 / 0.739–0.757 |

which is the accuracy to expect at that photon count: up to 6 % on γ from the E–S
fit, 1 % on γ from the FRET line and on β, 0.006 on α and δ, and up to 0.02 on the
efficiency. No background is given to this calibration (the command says so), so nothing
is subtracted. Brighter bursts tighten all of it.

## From the command line

```bash
# what can be mapped, and which light paths can serve as the prior
csc accurate-fret bursts.csv --list-columns
csc accurate-fret bursts.csv --list-lightpaths

# calibrate, with the lifetime route available and a light-path prior
csc accurate-fret bursts.csv \
    --tau-d0 4.0 --r0 52 --linker-sigma 6 \
    --lightpath lightpath_20260725_ab12cd34 \
    --bootstrap 100 -o bursts.accurate.csv
```

Add `--as-json` for a machine-readable reply (the same content the
`accurate_fret.calibrate` RPC method returns).

A container run is a burst table too:

```bash
csc accurate-fret "m_alex.pto/cusum_All 0.1500#60" --r0 49.3
```

reads the run and the background rates stored beside it and, like the window,
**stores** the corrected per-burst values (`accurate fret`) and the factors
(`accurate fret calibration`) in the container, linked to the run — ndX shows
`E`, `S`, `Population` and `R_DA` beside the burst columns and reloads the
calibration. `--no-store` leaves the container untouched. The background belongs to the
run: each run is corrected with the rates stored beside it. `--estimate-background` estimates
them from the photons around the bursts of the run, stores them beside the run and subtracts
them; `--background Bg_G|G Bg_R|G Bg_R|R` (kHz) gives them by hand instead. With `--as-json`
the command prints the JSON and nothing else.

## From Python

```python
import numpy as np
import tttrlib
from chisurf.core.fluorescence.fret.accurate import auto_calibrate
from chisurf.core.fluorescence.fret.lines import static_fret_line

line = static_fret_line(4.0, r0=52.0, sigma=6.0)      # tau_D(0), R0, linker width

result = auto_calibrate(
    i_dd, i_da, i_aa,                                  # per-burst channels
    tau_f=tau,                                         # per-burst donor lifetime (ns)
    line=line,
    lightpath={"matrices": crosstalk, "donor": "AF488", "acceptor": "AF647",
               "green_detector": "G|G", "red_detector": "R|G",
               "qy_d": 0.92, "qy_a": 0.33},            # the optics prior
    n_bootstrap=100,
)
print(result.report())
print(result.factors["gamma"], "±", result.uncertainties["gamma"])

acc = tttrlib.accurate_fret(i_dd, i_da, i_aa, factors=result.factors,
                            tau_f=tau, line=line, uncertainties=result.uncertainties)
```

`tttrlib.gamma_from_lifetime` is available on its own when only the FRET-line route is
wanted, and `dynamic_fret_line` builds the two-state line for the overlay. The
older reference-sample API (`calibrate_from_samples`, explicit donor-only and
acceptor-only measurements) is described in
[FRET calibration](fret_calibration.md) and remains the right choice when the
reference samples were measured separately.

## In the Global View

Both sides of the calibration are published as ordinary **fitting parameters**,
so they appear in the Global View next to every fit parameter — with their
bounds, their link column and an editable value:

* **ndX constants** — every scalar the open window holds (`gG/gR`,
  `alpha`, `beta`, `r`, the backgrounds, `PhiA`/`PhiD`, `forster_radius`,
  `tauD0`, …), read from the window rather than hard-coded, so a setup with extra
  constants exposes those too.
* **Optical path** — the light-path simulator's excitation and emission
  probabilities, the per-dye quantum yields and the per-detector efficiencies,
  plus the `gamma`/`alpha`/`delta` they imply. Re-running the simulation
  refreshes the same group, so links into it survive.

That makes the two things you would otherwise keep in your head explicit:

```python
# a fit's Förster radius follows the one ndX is using
from ndxplorer.core.chisurf_binding import mirrored

constants = ndx.constants_group  # the open window's constants
fit.model.parameters_all_dict["R0"].link = mirrored(
    constants.parameters_all_dict["forster_radius"]
)
```

and the optical model can hand itself over as the calibration prior directly:

```python
from chisurf.plugins.core.lightpath_simulator.core.parameters import (
    registered_lightpath_parameters,
)

optics = registered_lightpath_parameters()
result = auto_calibrate(i_dd, i_da, i_aa, lightpath=optics.as_prior_arguments())
```

Editing an ndX constant in the Global View reaches the window: what the
Global View shows is the one ChiSurf mirror of the window's own constants, so
the window reads the edited value on its next recompute. There is no copy to
synchronise, and no "Sync constants" action.

Note that the optics `gamma`/`alpha`/`delta` are **derived** — recomputed from
the probabilities whenever the optical model changes — so read them, do not fit
them; fit the quantum yields and efficiencies they are made of.

## Pitfalls

* **A single FRET population without lifetimes cannot give $\gamma$.** The tool
  says so instead of inventing one — supply lifetimes, a second population, or a
  light-path prior.
* **$\beta$ from $S = 0.5$ is a definition**, used only when the E–S fit is
  unavailable. It assumes 1:1 labelling and never touches $E$.
* **Dynamics and mis-calibration look alike** in the E–lifetime plot. Calibrate
  on a sample known to be static, then use the off-line offset as a dynamics
  test — confirmed with [BVA](../concepts/bva.md) or
  [2CDE](01_fret_2cde.md).
* **Distances are only quotable near $R \approx R_0$**; the sixth root inflates
  the error bar at both ends of the efficiency range.

## Read the gamma report without mistaking a fallback for a measurement

After calibration, inspect **Report** alongside the factor table. A data gamma
line carries one of three statuses: **identified estimate**, **not identified;
retained value**, or **identification unknown**. The last status supports older
results that carry no explicit estimator flag. Finiteness, convergence and a
value of 1 do not establish identification. Follow the warnings and supply the
missing reference populations or an appropriate prior when the data do not
identify gamma.

An identified data candidate may differ from the adopted posterior after optics
prior fusion. Read the separate light-path prior and posterior entries instead
of treating the data candidate as the final factor. The correction values and
exported numeric columns are unchanged by these status labels.
[Identification and assumptions](../concepts/accurate_fret.md) explain the
distinction.

## See also

- Tool: **Accurate FRET** (`chisurf/plugins/burst/accurate_fret/`).
