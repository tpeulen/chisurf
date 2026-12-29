---
type: Guide
title: Coming from ALEX-Suite
description: The ALEX-Suite workflow, step by step, in ChiSurf — where each old window went, what is now measured instead of typed, and what comes out.
tags: [guides, alex, suite]
---

# Coming from ALEX-Suite

:::{admonition} Theory
:class: seealso
The alternation, the four ALEX streams and the titration model are in
{ref}`concept-us-alex`; the burst observables in {ref}`concept-smfret-bursts`.
:::

:::{admonition} At a glance
:class: tip
**Aim.** Go from the photon files of a µs-ALEX measurement to corrected FRET efficiencies and
stoichiometries of single molecules.

**Data.** One or more photon files recorded with alternating laser excitation. Without a file:
**Load example**.

**Time.** About 5 minutes in Simple mode; about 30 minutes for a first pass through Advanced mode.

**Result.** One `.pto` container with the bursts, their background, the correction factors and
the cleaned population. The numbers of the example are in
[Check your result](#check-your-result).
:::

## What it is

**Spectroscopy → Single-Molecule → ALEX Suite** is the workflow the old ALEX-Suite program had, in the
order it had it. Every step is one of ChiSurf's own tools underneath, so the
result is an ordinary ChiSurf burst analysis — one **`.pto` container per
measurement** holding the photons, the bursts found in them and the companion
tables written beside them. There is no ALEX-shaped result format, and an
analysis started here can be continued in **Burst Analysis** (2CDE, per-burst
lifetimes, H2MM segmentation, burst fusion) and brought back, with nothing to
convert.

## Simple mode: drop the files, read the results

The ALEX Suite is [Burst Analysis](21_lifetime_from_bursts.md)'s pipeline with µs-ALEX in
front of it, and like Burst Analysis it has a **Simple** and an **Advanced** mode (the
*Advanced* box above the rail).

**Simple** (the default) has two steps and asks for nothing:

1. **Files** — drop your µs-ALEX measurements (or pick them in the **Input** section; or
   **Load example** at the top left, a simulated stream whose answer is known). The analysis starts on arrival.
2. **Results** — every step runs by itself with the choices the µs-ALEX batch of the command line makes,
   and each choice is listed with its outcome:

| step | what Simple does |
|---|---|
| Alternation | period, channel assignment and both laser gates measured; one `<stem>_alex.pto` for all files |
| Burst search | CUSUM-SPRT, S/B 20, α = β = 0.05, ≥ 60 photons, dT_max 0.15 ms; background rate from the inter-photon tail (> 0.5 ms) |
| Background | strict-selection rate of every gated stream, stored beside the run |
| Accurate FRET | α, β, γ, δ from the donor-only, acceptor-only and FRET populations (20 bootstrap resamples), R0 52 Å unless typed; the donor lifetime is the median of the donor-only bursts, and is not used when the run has no burst lifetimes or fewer than 20 such bursts (the report says which) |
| Burst variance | BVA (slices of 5 photons) and SVA (1 ms windows of whole alternation periods), each burst against its own 95 % static bound ([burst variance](119_burst_variance.md)) |
| Cleanup | 0.3 ≤ S ≤ 0.75 on the accurate S; Tukey fences on \|T_GX − T_RR\|, ALEX-2CDE, log photons, duration; bursts of SVA class 0 removed ([cleanup](../concepts/burst_cleanup.md)) |

```{figure} figures/66_alex_simple_results.png
:name: fig-alex-suite-simple
:width: 95%

Simple mode on the demo measurement, no input but the file: the list of automatic choices
(left) and the accurate E–S map with the bursts the cleanup kept in colour (right). PDA of
that population: gate it in ndX and send it to the [PDA histograms](120_pda_histograms.md) tool.
```

One default to check on your data: a burst needs at least two SVA windows to be tested, so with 1 ms
windows only bursts longer than 2 ms are. On the example (bursts of about 1.2 ms) that is 17 of 491.
For short bursts open *Advanced*, step 4.2, set **Window length** on the SVA tab to two alternation
periods (0.2 ms at 100 µs), run it again, and then run the cleanup.

The same run from a script: `chisurf.plugins.burst.alex_suite.api.auto.run_auto(files)`.

### Check your result

Press **Load example** in Simple mode. The example is simulated with fixed random numbers: two
FRET species with $E$ = 0.25 and 0.75, donor-only and acceptor-only molecules, and a background
of 0.65 kHz in each of the three streams. The **Results** list shows on every computer:

| Step | Result |
|---|---|
| Alternation | period 8000 macro-time units (100 µs); donor on channel 0, acceptor on channel 1; donor-excitation gate 235:3685, acceptor-excitation gate 4235:7685 |
| Burst search | 491 bursts; background 3.06 kHz from the inter-photon tail |
| Background | `G\|G` 0.66 kHz, `R\|G` 0.66 kHz, `R\|R` 0.67 kHz |
| Accurate FRET | α 0.000, β 1.091, γ 0.944, δ 0.061 |
| FRET variance (BVA) | 36 of 451 tested bursts dynamic at the 95 % static bound |
| Stoichiometry variance (SVA) | 8 of 17 tested bursts dynamic at the 95 % static bound |
| Cleanup | 363 bursts with 0.3 ≤ S ≤ 0.75, of which 327 (90.1 %) are kept |

The three background rates agree with the simulated 0.65 kHz within 3 %.

## Advanced mode: every step, every control

**Advanced** is the full pipeline, walked with **Next** (each step hands its result to the
next; **Run remaining** walks the rest; **Guide** walks it with you on the demo). The steps are Burst
Analysis's own panels, so an analysis started here is an ordinary ChiSurf burst analysis.
After a Simple run, Advanced opens every step on what Simple produced.

1. **Setup** — PIE / ns-ALEX: pick your setup. µs-ALEX: leave it (step 3 writes one).
2. **Files** — the measurements.
3. **Alternation (optional)** — µs-ALEX data is detected and converted *on arrival*; PIE data
   is left alone. Next never runs an optional step.
4. **Burst search** — Next runs the search and waits for it; the background is then estimated
   by itself. Sub-steps (as in Burst Analysis): **4.1 Burst Fusion (optional)**, **4.2 Burst variance**
   (BVA, SVA, anisotropy; [guide 119](119_burst_variance.md)), **4.3 Burst 2CDE**.
5. **Accurate FRET** — Next calibrates α, β, γ, δ (once the background is in) and stores them.
6. **E–S histogram** — ndX opens the bursts with E against S.
7. **Burst cleanup** — Next removes the photophysics and multi-molecule outliers of the S selection.

```{figure} figures/66_alex_advanced_rail.png
:name: fig-alex-suite-hub
:width: 95%

Advanced: the seven steps and the sub-steps of the burst search; here 7. Burst cleanup, its
fences ready to be set on the demo's bursts.
```

The side tools below the line — burst properties, background and titration — read the same
bursts and are not part of the Next walk.

## Where each window went

| ALEX-Suite | here |
|---|---|
| the channel table inside *Burst Search Settings* | **1. Setup** — the detector setup, chosen or edited |
| *Select Directory* + file list | **2. Files** — the workspace's photon streams (Input section); `.sm` reads directly |
| *Burst Search Settings → Microscope* | **3. Alternation** — one button, all seven numbers measured |
| *Burst Search → APBS / DCBS* | **4. Burst search** |
| `bkg_DD` / `bkg_DA` / `bkg_AA` fields | **Background** — measured from the inter-photon times, by itself |
| *Accurate FRET* (`E_donly`, `S_aonly`, γ, β) | **5. Accurate FRET** — α, δ, γ, β from your own populations |
| *E vs S Histogram* **and** *Dataset Viewer* | **6. E–S histogram** (ndX) |
| *Burst Properties* | **Burst properties** |
| *Titration* | **Titration** |
| *BVA* | **4.2 Burst variance**, tab *FRET variance (BVA)* |
| — (not in ALEX-Suite) | the SVA and AVA tabs of 4.2, **4.3 Burst 2CDE**, **7. Burst cleanup** |

*Export* (the five CSVs) is gone from the pipeline on purpose: the analysis
lives in the `.pto` container, and the old files are the converter's job
afterwards — `csc alex-suite export-legacy` (see [Export](#export)).

Two things are gone rather than moved. The **channel-flip** checkbox: the
alternation step works out which detector is which from which laser window it is
brighter in. And the **`sm2burst` cache**: bursts live in the measurement's own
`.pto`, so nothing can go stale against a settings change.

## 1 — Setup

**Where the detector setup is chosen.** Which routing channels are the donor and
the acceptor, and which micro-time window is which excitation. Every later step
reads it, and it is the one thing that cannot be worked out from the data alone.

Already PIE / ns-ALEX? Pick or edit your setup here and skip step 3. µs-ALEX?
Leave it — step 3 measures it and fills this step in, and you come back and
check what it decided.

## 2 — Files

Pick the measurements in the **Input** section: the photon streams of the Datasets workspace (data enters ChiSurf by dropping it on the ChiSurf window). Any container `tttrlib` reads works,
including the `.sm` files the old program used — no conversion step, no cache
files appearing beside them. Everything later reads what you select here.

Dropping a vendor file elsewhere in ChiSurf offers to embed it in a `.pto` there
and then; **here it does not**, deliberately. A µs-ALEX measurement converted
before step 3 still has its alternation in the macro-time, so the container's
micro-time is empty and step 3 would convert that container again into a second
file. The conversion this workflow needs is step 3's.

## 3 — Alternation, measured rather than typed

This replaces the microscope dialog: alternation period, phase shift, four laser
on/off edges, channel flip. Arriving here with µs-ALEX data (an empty micro-time)
detects and converts it straight away; look at the plot. The channel assignment
is detected, and the detected setup lands in step 1. **Detect alternation and
convert** runs it again. The conversion itself is the *ALEX Creator*'s (see
[the ALEX Creator guide](100_alex_creator.md)) — one implementation, also
available on its own in *Tools → Photon data*, where it writes `.pto` containers
too; this step only drives it and publishes the detector setup.

```{figure} figures/alex_suite_alternation.png
:name: fig-alex-suite-alternation
:width: 95%

The alternation step on the shipped example (**Load example** at the top left,
then **Next**): period 8000 macro-time units = 100 µs, donor gate 235:3685,
acceptor gate 4235:7685. The folded *intensity* has no laser-off gap — as in real
µs-ALEX — but the two detectors swap: donor bright in the first shaded gate,
acceptor in the second. That swap is what the detection uses, and what you
check. The tag on the axis marks half the period.
```

**The gates are yours to adjust.** Detection fills the period and the two laser
gates into the boxes below the plot, and the shaded bands *are* those numbers:
drag a band or type an edge, and the other follows. Changing a gate republishes
the detector setup for the whole pipeline and converts nothing again — the fold
into the micro-time depends on the period alone, so a gate is free to move
afterwards. (Changing the period is not: press **Detect alternation and convert** again for that.)

**That crossover is the check.** If the two curves track each other instead, the
period is wrong or the channels are swapped. Contrast below about 50× means the
same thing, and the step refuses to convert rather than folding a meaningless
micro-time into every file.

The **channel assignment is decided, not asked**. One physical fact settles it:
under acceptor excitation `G|R` (donor emission) sees essentially nothing, whatever
the sample's efficiency or labelling. On the µs-ALEX calibration measurement this
was built against — a 300 s Cy3B/ATTO647N dsDNA file — the donor turns out to be
routing channel **1** and is 5 % as bright under acceptor excitation, i.e. the
"flipped" case the old program needed a checkbox for. The detected period (8000
macro-time units = 100.0 µs) and gates (616–3784, 4278–7762) reproduce what that
program was configured with (100 µs; 240–3760 and 4160–7680) to within the guard
band trimmed off the laser rise and fall.

Afterwards the measurement is **one `.pto`** whose micro-time *is* the
alternation phase — ordinary PIE data — and a detector setup named
**ALEX Suite (auto)** is written into step 1 and published for the rest of the
pipeline.

One container for the whole set, not one per file. A run saved as `001.sm` …
`006.sm` is one measurement the acquisition software chopped up, and the
container is ChiSurf's unit of *measurement*: separate containers would make six
analyses of one experiment, six burst searches to run and six sets of results to
pool by hand. The period and the gates are measured once, from the first file,
because they are properties of the instrument rather than of the sample — which
is also what makes the pieces comparable. Its windows are `prompt` and `delayed`,
its detectors `G|G`, `R|G` and `R|R`, so the four ALEX streams appear in the
burst table under the names every ChiSurf reader already knows:

| stream | burst-table column |
|---|---|
| $I_{DD}$ | `S prompt G\|G (photons)` |
| $I_{DA}$ | `S prompt R\|G (photons)` |
| $I_{AA}$ | `S delayed R\|R (photons)` |

Skip this step entirely if your data is already PIE / ns-ALEX.

## 4 — Burst search

The old *APBS* is a search over all photons; *DCBS* additionally demands a
coincident rate rise in **both** excitation streams, throwing out singly-labelled
molecules before they reach the histogram.

One habit worth changing: **search permissively and cut on burst size
afterwards**. A minimum-photon cut inside the search interacts with the threshold
and biases which molecules you ever see — dim ones go first, and dim usually
correlates with something you care about.

## Background and 5 — the correction factors

Both used to be numbers you read off a plot and typed in. The background comes
from the inter-photon-time distribution of the measurement itself; α, δ, γ and β
come from a mixture fitted to your own donor-only, acceptor-only and FRET
populations, iterated until the classification and the factors agree
([tutorial 41](41_accurate_fret.md)).

The check that catches most errors is the one you already use: **donor-only must
land at $S \approx 1$, $E \approx 0$**.

## 6 — E–S, and any parameter against any other

ndX is both of the old windows at once. Drawing a region selects those bursts
everywhere, so a population you gate is a population the other tools see; fitting
the map with Gaussians and giving each population its own γ are here too
([tutorial 28](28_selecting_fret_populations.md),
[tutorial 26](26_2d_peak_fitting.md)).

## 7 — Cleanup

The cleaned FRET population: [guide 117](117_burst_sva.md). Its PDA: gate it in ndX, *Send
selection to → PDA*, and set up the histograms in the [PDA histograms](120_pda_histograms.md) tool.

## Titration

One burst run per ligand concentration, picked in the titration's **Input** section (the burst runs of the Datasets workspace; *Use selected* adds one row each, then type each concentration). The whole series is fitted **together**:
the population positions and widths are shared by every concentration (fitted
once, for the whole series) and only their amounts are free per concentration.
**Fix peak positions** goes one step further — the old program's "fixed x0 and
sigma" preset — and holds the shared positions and widths at their starting
values; it is off by default. The fraction of the population that grows with
ligand, against concentration, is the binding isotherm.

```{figure} figures/alex_suite_titration.png
:name: fig-alex-suite-titration
:width: 95%

A simulated seven-point titration with $K_d = 50$ nM (low-FRET E = 0.22 unbound,
high-FRET E = 0.68 bound). Right, top: the stack plot, one efficiency histogram
per concentration with the shared-shape fit dashed over it; right, bottom: the
isotherm read from the high-FRET population. The *Result* under the controls
gives the two shared populations (E = 0.218 and 0.680) and $K_d$ = 49.8 nM
(Hill n = 1.00).
```

Fitting each histogram on its own lets a noisy condition move a peak by more than
the amplitude change you are measuring, and the isotherm then reports that wander
as affinity. And if the series has not reached saturation, treat $K_d$ with
suspicion — an unsaturated curve lets $K_d$ and the plateau trade off, and both
come back precise and wrong.

## Export

The pipeline itself has no export step: it stores the analysis in the `.pto`
container, end to end. For the five CSV files the old program wrote — `_meta`,
`_hist_E`, `_hist_S`, `_hist_2D`, `_original_bursts`, with the same section
headers, so scripts and spreadsheets built on that layout keep working — use
the converter afterwards:

```bash
csc alex-suite export-legacy bursts.bur run
```

It reads a `.bur` table or a `.pto` run (`m000.pto/sliding_window_All 0.1500#60`)
and writes the files beside *stem*; `--parts` selects a subset of
`meta,hist_E,hist_S,hist_2D,original_bursts`. In Python the same writer is
`chisurf.plugins.burst.alex_suite.api.legacy_export.write_legacy_export`.
**File → Data → Legacy Export** writes the same files from a container run in a
window ([Exporting burst data](34_exporting_burst_data.md)).

## From the command line

```bash
csc alex-suite alternation *.sm --donor 0 --acceptor 1
csc burst-selection --help                       # the ordinary burst search
csc alex-suite histogram bursts.bur
csc alex-suite export-legacy bursts.bur run      # the old ALEX-Suite CSVs
csc alex-suite titration series.csv --populations 2
csc accurate-fret "m_alex.pto/<run>"             # calibration stored in the container (--no-store to skip)
```

A recording that starts mid-cycle puts a laser window across phase 0; the
conversion then folds with a period shift (searched in eighths of the period)
that leaves both windows contiguous, and reports it as `period_shift`.

`series.csv` is `concentration,burst_file` rows, paths relative to the file.

## See also

- {src}`chisurf/plugins/burst/alex_suite/manifest.json` — the plugin; its `api/` runs without a window.
- [The µs-ALEX workflow, as a notebook](27_alex_smfret_workflow.md).
- [Finding bursts, step by step](13_burst_identification.md),
  [background rates](15_background_rates.md),
  [burst variance analysis](08_burst_variance_analysis.md).
