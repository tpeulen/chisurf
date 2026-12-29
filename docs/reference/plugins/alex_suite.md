---
type: Plugin Reference
title: ALEX Suite
description: 'The classic ALEX-Suite workflow, as a linear ChiSurf pipeline: files, µs-ALEX alternation, burst search, background, accurate FRET, E-S. Plus the titration/stack-plot analysis; the old ALEX-Suite CSV export is the converter command (csc alex-suite export-legacy), not a pipeline step. Writes the same .pto container and burst companions as the PIE burst workflow.'
resource: chisurf/plugins/burst/alex_suite/
tags: [reference, plugins, alex-suite, spectroscopy, single-molecule, fret]
anchor: plugin-alex_suite
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-alex_suite)=
# ALEX Suite

**In ChiSurf:** [Spectroscopy → Single-Molecule → ALEX Suite](chisurf:tool/alex_suite) · [load the example](chisurf:example/alex_suite) · [guided tour](chisurf:guide/alex_suite)

Analyse single-molecule measurements with alternating lasers (µs-ALEX, PIE) from the photon files to accurate FRET efficiencies, step by step in one window. The order and the names of the steps follow the program ALEX-Suite.

## What goes in

Photon files (TTTR, also `.sm`) of a diluted sample measured with alternating donor and acceptor excitation. [Load example](chisurf:example/alex_suite) brings a simulated one.

## Steps

1. Press [Load example](chisurf:tool/alex_suite#load_example), or drop your files on the step **Files**.
2. Press [Next](chisurf:tool/alex_suite#next) until the last step, or **Run remaining** once.
3. Read the results: the *E*–*S* map must show the donor-only molecules at *S* ≈ 1 and *E* ≈ 0.

## Simple mode: drop the files, read the results

In **Simple** (the default; untick *Advanced*) there are two steps. Drop your µs-ALEX
files on **1. Files** (or **Load example**) and the whole analysis runs by itself — the
alternation measured and folded, a CUSUM-SPRT burst search (S/B 20, ≥ 60 photons, the
background from the inter-photon tail), the background of every stream, accurate FRET
(α, β, γ, δ), the burst variance (BVA and [SVA](/concepts/sva.md)), the [burst cleanup](/concepts/burst_cleanup.md)
of 0.3 ≤ S ≤ 0.75. **2. Results** lists every choice
and its outcome, and shows the E–S map. The batch on the command line makes the same choices. To fit PDA, send the cleaned population from ndX to the **PDA histograms** tool.

## Advanced: the workflow step by step

1. **Setup** — PIE / ns-ALEX: pick your detector setup. µs-ALEX: leave it.
2. **Files** — pick your measurements in the **Input** section (the photon streams of the
   Datasets workspace), or press **Load example** for a
   simulated µs-ALEX measurement whose answer is known.
3. **Alternation (optional)** — µs-ALEX data is converted *on arrival*: the
   period, the laser gates and the channel assignment are measured, the file is
   folded into one `.pto` container and the setup **ALEX Suite (auto)** is
   written and handed on. PIE data is left alone.
4. **Burst search** — **Next** runs the search and waits for it; the background is then
   estimated by itself (side tool **Background**). A measurement that is too short for an
   estimate is analysed without subtracting a background. Sub-steps, as in Burst Analysis:
   **4.1 Burst Fusion (optional)**, **4.2 Burst variance** (BVA, SVA: bursts whose E or S changes inside the burst;
   anisotropy), **4.3 Burst 2CDE**.
5. **Accurate FRET** — **Next** calibrates α, β, γ, δ from your bursts and
   stores them in the measurement.
6. **E–S histogram** — ndX opens your bursts with E against S.
7. **Burst cleanup** — **Next** removes photophysics and multi-molecule outliers of the S
   selection (Tukey fences) and the bursts with SVA Class 0 (S changed inside the burst).

Each step hands its result to the next one, so from files to a cleaned population
is Next presses only (**Run remaining** walks all steps that are left). The status line at the
bottom says what the open step needs. Steps marked *(optional)* are never run by
Next. **Guide** starts by pointing at **Load example** in Files and waits for your
click. Generated photons and their parameter sidecar live in
`demos/alex_suite` under the ChiSurf settings folder.

## Where everything went

| ALEX-Suite | ChiSurf |
|---|---|
| the channel table inside *Burst Search Settings* | **1. Setup** — the detector setup, chosen or edited |
| *Select Directory* + file list | **2. Files** — the workspace's photon streams (Input section); **Load example** |
| *Burst Search Settings → Microscope* (period, shift, 4 laser edges, flip) | **3. Alternation (optional)** — measured from the data on arrival |
| *Burst Search → APBS / DCBS* | **4. Burst search** |
| the `bkg_DD` / `bkg_DA` / `bkg_AA` fields | **Background** — measured by itself, not typed |
| *Accurate FRET* (`E_donly`, `S_aonly`, γ, β) | **5. Accurate FRET** — α, δ, γ, β found from your own populations |
| *E vs S Histogram* **and** *Dataset Viewer* | **6. E–S histogram** (ndX) |
| *Burst Properties* | **Burst properties** |
| *Titration* | **Titration** |
| *BVA* | **4.2 Burst variance** (BVA with SVA and anisotropy) |
| — | **7. Burst cleanup** ([guide](/guides/117_burst_sva.md)); burst variance [guide](/guides/119_burst_variance.md) |

*Export* (the five CSVs) is not a step: the analysis
lives in the `.pto` container, and the old files come from the converter
afterwards — `csc alex-suite export-legacy bursts.bur run` — whenever a script
or spreadsheet built on that layout needs them.

Two things are gone: the **channel
flip** checkbox (the alternation step works out which detector is which from
which laser window it is brighter in) and the **`sm2burst` cache** (bursts are
kept in the measurement's own `.pto`, so nothing can go stale against a settings
change).

## Where the detector setup is chosen

**Step 1.** The setup says which routing channels are the donor and the acceptor
and which micro-time window is which excitation, and every later step reads it —
the burst search, Accurate FRET and burst variance each show the same setup, already
filled in.

* **Already PIE / ns-ALEX:** pick or edit your setup here and skip step 3
  entirely. This is the only step that cannot be worked out from the data.
* **µs-ALEX:** you can leave it empty. Step 3 measures the channel assignment
  and the gates, writes a setup called **ALEX Suite (auto)**, and fills this step
  in — come back and check it.

No setting flips the channels, because the answer is in the data: under
acceptor excitation the detector `G|R` (donor emission) sees almost nothing, whatever the
sample's FRET efficiency or labelling. Example: in a calibration file with the donor
emission on routing channel **1**, this channel is 5 % as bright under acceptor
excitation, and step 3 assigns it without a setting.

## Results

The same thing the PIE burst workflow produces, because it is the same code: one
**`.pto` container per measurement**, holding the photons, the bursts found in
them, and the companion tables every later analysis writes beside them. Nothing
here has an ALEX-only format.

*Per measurement*, not per file: `001.sm` … `006.sm` of one acquisition go into
**one** container. Otherwise you would have six analyses of one experiment to
run and pool by hand.

That matters in practice: an analysis started in this window can be continued in
**Burst Analysis** — which additionally offers burst-wise lifetime fits (PIE data
only) and H2MM segmentation — and brought back, with no conversion.

## Problems

**The alternation must look right.** Step 3 plots the folded phase for each
detector (**Folded phase per detector**). The *donor* curve must be bright in the
first shaded gate and nearly dark in the second, where the *acceptor* curve is
bright. If the two curves follow each other, the period is wrong or the channels
are swapped; the contrast in the line below the button says the same (below 50
the line reads *a weak alternation*).

**Vary the burst threshold by a factor of two.** A real population survives it.
If the burst count and the histogram both move a lot, you are looking at your
threshold rather than at your sample.

**Check where donor-only lands.** After step 6, the donor-only population should
sit at S ≈ 1 and E ≈ 0. If it does not, the channel assignment is wrong, and
nothing downstream will tell you — a swapped assignment produces a complete,
plausible analysis with *E* reflected about ½.

## Titration

Determine a binding constant from a series of measurements. Give the tool one burst run
per ligand concentration -- pick them in its **Input** section (the burst runs of
the Datasets workspace; *Use selected* adds one row each), then type each row's
concentration. It histograms all of them, fits them **together** with
the population positions and widths shared, and fits a binding isotherm to the
amount of the population that changes.

Fitting each histogram on its own lets a noisy
condition move a peak by more than the amplitude change you are trying to
measure, and the isotherm then reports that noise as affinity.

If the series does not reach saturation, treat the fitted *K*<sub>d</sub> with
suspicion: an unsaturated curve lets *K*<sub>d</sub> and the plateau trade off
against each other, and both come back precise and wrong.

## Command line

```
csc alex-suite alternation *.sm --donor 0 --acceptor 1
csc burst-selection ...            # the ordinary burst search
csc alex-suite export-legacy bursts.bur run   # the five ALEX-Suite CSVs
csc alex-suite titration series.csv --populations 2
```

## Learn more

- Introduction: [Introduction to single-molecule burst analysis](/getting_started/intro_bursts.md)
- Theory: [µs-ALEX — alternating excitation, and the titration it enables](/concepts/us_alex.md)
- Theory: [Folding the µs-ALEX alternation out of the clock](/concepts/alternation_fold.md)
- Theory: [Single-molecule FRET: burst analysis (E, S, corrections)](/concepts/smfret_bursts.md)
- Guide: [Coming from ALEX-Suite](/guides/66_alex_suite.md)
- Guide: [Folding the µs-ALEX alternation](/guides/118_alternation_fold.md)
- Guide: [A complete µs-ALEX smFRET burst-analysis workflow](/guides/27_alex_smfret_workflow.md)
- Guide: [Photon burst identification and the burst list](/guides/13_burst_identification.md)
- Guide: [Accurate FRET: automatic correction factors](/guides/41_accurate_fret.md)
- Guide: [Selecting and comparing FRET populations](/guides/28_selecting_fret_populations.md)
- Guide: [Burst variance: BVA, SVA and AVA in one tool](/guides/119_burst_variance.md)
- Literature: {cite}`kapanidis2004`; {cite}`hellenkamp2018`

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `alex_suite` |
| Menu path | Spectroscopy → Single-Molecule → **ALEX Suite** |
| Categories | Spectroscopy, Single-Molecule, FRET |
| Version | 1.0.0 |
| Surfaces | cli, emtk |
| State namespace | `alex_suite` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Measurements

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Files | `files_text` | str |  | The measurement files the analysis runs on (dropped on 1. Files). |
| R0 | `forster_radius` | float | 10.0 … 150.0 (step 0.5) | Förster radius of the dye pair: only the distances of the PDA states depend on it. Not required: 52 Å unless you change it, then Run again. |

### Fit

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Populations | `n_populations` | int | 1 … 6 (step 1) | How many FRET populations the whole series is described with. Two is the usual case: free and bound. |
| Isotherm | `binding_model` | choice | choices: `binding_model_options` | Hill fits the cooperativity too; One site holds the Hill coefficient at 1. |
| Unit | `concentration_unit` | str |  | Only a label — the fit never converts. The K_d is reported in this unit. |
| Fix peak positions | `fix_peak_positions` | bool |  | Hold the shared centres and widths at their starting values instead of fitting them. Use it when a control measurement has already established where the populations are. |

### Burst filters

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Min. photons | `min_photons` | int | 0 … 100000 (step 10) | Bursts with fewer photons than this are dropped, in every condition alike. |
| E bins | `bins` | int | 11 … 501 (step 10) | Bins of the efficiency histogram. |
| S gate from | `s_low` | float | -1.0 … 2.0 (step 0.05) | Only bursts inside this stoichiometry band enter the E histogram — the gate that removes donor-only and acceptor-only species. |
| S gate to | `s_high` | float | -1.0 … 2.0 (step 0.05) | Upper edge of the stoichiometry gate. |
| γ | `gamma` | float | 0.0 … 100.0 (step 0.05) | Detection/quantum-yield ratio. Take it from the Accurate FRET step. |
| β | `beta` | float | 0.0 … 100.0 (step 0.05) | Excitation-flux ratio, which enters the stoichiometry only. |

## Source

- Plugin package: `chisurf/plugins/burst/alex_suite/`
- Manifest: {src}`chisurf/plugins/burst/alex_suite/manifest.json`
- UI spec: {src}`chisurf/plugins/burst/alex_suite/gui/results.view.json`
- UI spec: {src}`chisurf/plugins/burst/alex_suite/gui/titration.view.json`
