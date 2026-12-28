---
type: Plugin Reference
title: Burst Analysis
description: Integrated burst workflow with burst selection, BVA, burst MLE, burst browser, and background estimation.
resource: chisurf/plugins/burst/burst_analysis/
tags: [reference, plugins, burst-analysis, spectroscopy, single-molecule]
anchor: plugin-burst_analysis
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-burst_analysis)=
# Burst Analysis

**In ChiSurf:** [Spectroscopy → Single-Molecule → Burst Analysis](chisurf:tool/burst_analysis) · [load the example](chisurf:example/burst_analysis) · [guided tour](chisurf:guide/burst_analysis)

Analyse a measurement of single diffusing molecules from the photon files to FRET efficiency and lifetime of every molecule, step by step in one window.

## What goes in

- Photon files (TTTR) of a diluted sample.
- A detector setup.
- If you have them: a reference dye or a scatterer (IRF) and a buffer (background), measured on the same day.

[Load example](chisurf:example/burst_analysis) brings a complete simulated measurement.

## Steps

1. [Setup Selection](chisurf:tool/burst_analysis#Setup%20Selection): choose the detector setup.
2. [Data Selection](chisurf:tool/burst_analysis#Data%20Selection): add the photon files and say what each of them is.
3. [Burst Selection](chisurf:tool/burst_analysis#Burst%20Selection): check the search in the count rate, then press [Next](chisurf:tool/burst_analysis#next).
4. [Burst MLE](chisurf:tool/burst_analysis#Burst%20MLE): check the fit of one decay, then press **Next**.
5. [More samples](chisurf:tool/burst_analysis#More%20samples): process other measurements in the same way.

**Run remaining** does all steps that are left. [Advanced](chisurf:tool/burst_analysis#mode) shows every step and setting.

## What a burst analysis is

A confocal single-molecule measurement is a long timestamp stream that is mostly
background with occasional bright **bursts** — one molecule crossing the focus.
Everything downstream is a number computed *per burst*, and this window is the
pipeline that produces them, in the order they have to happen.

**Next** (bottom right) runs the open step where it has a run — Burst Selection
searches — and moves on when it has finished; **Run remaining** walks the remaining steps the
same way. **Step help** and **Step guide** explain the step that is open. The line beside
Back / Next names the setup, the number of measurements and the bursts every later
step reads (`bursts:` with the container and the run); the rail marks a step that is done (✓), how many files or burst tables
it holds, and (•) which analysis steps have bursts to work on.

## One shared setup

Step 0 owns the detector setup. Burst Selection, Burst MLE, Background, IRF & Background,
H2MM, Accurate FRET and Burst FCS use it; their **Edit setup…** link returns here. An edit reaches
every open step.

A running job finishes with the setup it started with. Run again what an edit affects.

## The steps in detail

Each step uses what the one before it wrote:

0. **Setup selection** — the detector channels, hardware routing, and excitation
   (PIE / ALEX) windows that map TTTR channels to colors and polarizations.
1. **Data selection** — the raw TTTR files. Nothing later re-opens anything else.
2. **Burst selection** — the detector channels and the burst search. This is the
   step that decides *what a burst is*; every later number is one row per burst
   found here.
   - **2.1 Burst fusion** (optional, Advanced) — merges bursts the same
     molecule produced on a quick return to the focus. It is the only later
     step that changes what a burst *is*, which is why it sits before
     everything that measures one.
   - **2.2 Burst variance, 2.3 2CDE** (Advanced) — burst-level checks of whether
     the FRET efficiency (BVA), the stoichiometry (SVA, PIE / ALEX) and the
     anisotropies stay steady while a burst crosses; each burst gets a class (1
     static, 0 dynamic, −1 untested). In Simple they are not shown but run with
     their defaults as soon as the bursts are there.
3. **Burst MLE** — one lifetime per burst and detector. In Advanced, a checkbox
   also fits one per burst *and* H2MM state.
   - **3.1 Segmentation (H2MM)** (Advanced) — cuts each burst into segments and
     gives every photon a state.
4. **More samples** — further measurements of the same kind, processed exactly
   as the first one: the same setup, calibration files and G, burst search,
   Burst MLE IRF, shifts, model and fit window, and the optional steps that ran.
   Drop them on the step (drag from its workspace table, or drop files on the
   window while it is open) and press **Run**; one short row per sample (bursts,
   mean τ, mean E, status), the details in its tooltip. Each sample's runs go into
   its own container with the calibration report and the recipe. It opens once
   Burst MLE has fitted the first data. Its own **Help** has the recipe.

Steps only Advanced shows carry a sub-number of the step before them, so Simple
counts 0–4 without a gap and a step has the same number in both modes.

**Simple shows what a step needs, nothing more.** You press **Next** (or **Run remaining**)
and the pipeline runs, so Simple has no button that Next already presses:
- **Rail:** the pipeline steps only; the side tools (Browser, Accurate FRET, Burst
  FCS, Kinetics, Background, IRF & Background) are Advanced.
- **0. Setup:** the setup choice and its detectors, shown, not edited.
- **1. Data:** the files, with *Use selected* and *Remove*.
- **2. Burst Selection:** the search's main parameters, the count rate and the
  histogram of the bursts in the visible window (choose its feature).
- **3. Burst MLE:** the fit model, the detector, its fit window and the start values
  (with *Fixed*), and **Fit this decay** to bring the fit onto the decay before Next fits
  every burst. The IRF and background are prepared when the bursts arrive, and
  estimated on Next if that failed.

Advanced has everything else: the steps' own buttons, tables and side tools.

Burst-level numbers ask "what was
this molecule doing, on average, while it crossed"; the per-state MLE asks "what
was it doing in each part of the crossing". A burst that visited two states has
one blurred lifetime per burst and two sharp ones per state.

A step opens once its input is there: Burst Selection when 1. Data Selection has
files, and everything that reads bursts (MLE, burst variance, 2CDE, Fusion, H2MM and the
burst side tools) once Burst Selection has found them, and 4. More samples once
Burst MLE has fitted the first data. Until then its row is grey
and its tooltip says what is missing.

**Every search is its own analysis.** A search writes a run into the project's
analysis container of the measurement, named the way the old folder was
(`sliding_window_All 0.1500#60`). A search with other settings is a new run
(`… (2)`, `… (3)`) beside the earlier ones -- the same settings again replace
their run. The later steps take the new run as soon as it is written (MLE drops
the previous bursts and their lifetimes), and the run shows at once under its
measurement in the **Datasets** dock.

## Results

Every step writes its result as a table into the container (`.pto`) of the
measurement, beside the bursts of the search it was computed from, rather than
into a file of its own. A result has one row per burst; a burst that the analysis
skipped has a row without values.

Copy, archive and cite the container as a whole. The burst folder of older
programs, with one companion file per analysis, is written only on request, by
**Export legacy (Seidel/Margarita)** in the [PTO Inspector](chisurf:tool/pto_inspector).

## The settings that decide the result

**The burst-search threshold and window** (step 2). The default search slides a
window of *m* photons and opens a burst where they fall inside a time *T*: one
fixed rate threshold *m*/*T* for the whole measurement. Set it several times above
the background rate, and check it when the laser power drifts over a long
acquisition; the Max-tree and Bayesian searches follow the local rate instead. Search permissively
and impose the real size cut afterwards, on the background-corrected size — a
size cut applied inside the search biases the selection.

**The background** (side panel *Background*, and *IRF & Background*). Every
corrected quantity is a count minus a background, so an error here moves *E* for
the dim bursts and leaves the bright ones alone — which looks exactly like a real
sub-population. With a **Buffer** in step 1 the workflow takes the background from
that measurement; without one it is estimated from the photons outside the bursts.

**The correction factors** (side panel *Accurate FRET*). α, β, γ and δ turn an
apparent *E* into an accurate one. Until they are set, *E* is an instrument
reading and is not comparable with anyone else's.

## Problems

- *No bursts found*: the search stops there and the later steps stay empty. Lower the threshold or the minimum photons per burst in **2. Burst Selection**.
- *Setup, files or search settings changed…* and a dot at **2. Burst Selection**: the bursts are from before the change. Run the search again; all later steps follow.
- *This step reads the first of … measurements*: H2MM, the browser, Accurate FRET and the photon-by-photon kinetics work on one burst run. Open them on another run from the Datasets.

Four checks of the result:

1. **Does the burst count change sharply with the threshold?** A stable
   population survives a factor of two; an artefact does not.
2. **Is the donor-only peak where it should be?** It is the one population whose
   answer you know in advance. If it does not sit at *E* ≈ 0 after corrections,
   the corrections are wrong, not the sample.
3. **Does *S* separate the species?** Under ALEX/PIE, singly-labelled molecules
   have to leave the FRET population before anything is interpreted as a
   distance.
4. **Do the dim and bright bursts agree?** If *E* drifts with burst size, look at
   the background before the biophysics.

## Learn more

- Introduction: [Introduction to single-molecule burst analysis](/getting_started/intro_bursts.md)
- Theory: [Single-molecule FRET: burst analysis (E, S, corrections)](/concepts/smfret_bursts.md)
- Theory: [Calibrating with a buffer, an IRF and a reference dye](/concepts/reference_dye_calibration.md)
- Theory: [Accurate FRET: correction factors, FRET lines, and where they come from](/concepts/accurate_fret.md)
- Theory: [Burst fusion: putting one molecule's bursts back together](/concepts/burst_fusion.md)
- Theory: [Burst variance analysis: one engine for BVA, SVA and AVA](/concepts/burst_variance.md)
- Theory: [Photon-by-photon HMM (H2MM)](/concepts/h2mm.md)
- Guide: [A complete µs-ALEX smFRET burst-analysis workflow](/guides/27_alex_smfret_workflow.md)
- Guide: [Photon burst identification and the burst list](/guides/13_burst_identification.md)
- Guide: [More samples, processed the same way](/guides/116_more_samples.md)
- Guide: [ns-ALEX / PIE: FRET, stoichiometry and lifetime together](/guides/32_nsalex_lifetime.md)
- Guide: [Reusing results: when a step recomputes, and when it does not](/guides/53_reusing_results.md)
- Guide: [Multispot (8-spot) smFRET](/guides/36_multispot.md)
- Guide: [Working with timestamps and bursts (the data model)](/guides/33_timestamps_and_bursts.md)
- Guide: [Background rates](/guides/15_background_rates.md)
- Guide: [Selecting and comparing FRET populations](/guides/28_selecting_fret_populations.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `burst_analysis` |
| Menu path | Spectroscopy → Single-Molecule → **Burst Analysis** |
| Categories | Spectroscopy, Single-Molecule |
| Version | 1.0.0 |
| Surfaces | emtk |
| State namespace | `burst_analysis` |

## Parameters

This plugin's window is an EMTK app without declarative parameter sections: its controls are described in the plugin's guide. Any fit/model parameter it edits is defined in the [parameter glossary](../parameters.md).

## Source

- Plugin package: `chisurf/plugins/burst/burst_analysis/`
- Manifest: {src}`chisurf/plugins/burst/burst_analysis/manifest.json`
- UI spec: {src}`chisurf/plugins/burst/burst_analysis/gui/data_selection.view.json`
- UI spec: {src}`chisurf/plugins/burst/burst_analysis/gui/more_samples.view.json`
- UI spec: {src}`chisurf/plugins/burst/burst_analysis/gui/setup_selection_start.view.json`
- UI spec: {src}`chisurf/plugins/burst/burst_analysis/gui/setup_selection_strip.view.json`
