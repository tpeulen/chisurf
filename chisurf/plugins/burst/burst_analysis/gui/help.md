# Burst analysis — the whole pipeline in one window

A confocal single-molecule measurement is a long timestamp stream that is mostly
background with occasional bright **bursts** — one molecule crossing the focus.
Everything downstream is a number computed *per burst*, and this window is the
pipeline that produces them, in the order they have to happen.

If you have not run one before, press **Guide** beside this button. It walks the
numbered steps in the left list and says what each one decides.

**Next** (bottom right) runs the open step where it has a run — Burst Selection
searches — and moves on when it has finished; **Run remaining** walks the remaining steps the
same way. **Tool help** opens the help of the step that is open. The line beside
Back / Next names the setup, the number of files and the burst folder every later
step reads; the rail marks a step that is done (✓), how many files or burst tables
it holds, and (•) which analysis steps have bursts to work on.

## One shared setup

Step 0 owns the detector definition. Burst Selection, Burst MLE, Background, IRF & Background,
H2MM, Accurate FRET and Burst FCS use it; their **Edit setup…** link returns here. An edit reaches
every open step.

A running job finishes with the setup it started with. Run again what an edit affects.

## Why the steps are numbered

The order is not a suggestion. Each step consumes what the one before it wrote:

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
   Burst MLE has fitted the first data. See its own **?** for the recipe.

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
  (with *Fixed*), and **Refit** to bring the fit onto the decay before Next fits
  every burst. The IRF and background are prepared when the bursts arrive, and
  estimated on Next if that failed.

Advanced has everything else: the steps' own buttons, tables and side tools.

The split at 3.1 is the thing to hold on to. Burst-level numbers ask "what was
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

## Where the results go

Every step writes a **burst companion** beside the bursts rather than a file of
its own, and the folder is merged back **column-wise by position** — row *n* of
every companion is burst *n*. That is why an analysis that skips a burst still
writes a row for it, with a sentinel value. A companion with a missing row does
not fail; it silently shifts one burst's results onto another.

You do not have to think about this while using the window — the steps write the
format themselves — but it is why the burst folder is the unit that gets copied,
archived and cited, not any single file inside it.

## The three settings that decide the answer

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

## Before you believe a burst histogram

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

- Introduction: [Introduction to single-molecule burst analysis](docs/getting_started/intro_bursts.md)
- Theory: [Single-molecule FRET: burst analysis (E, S, corrections)](docs/concepts/smfret_bursts.md)
- Theory: [Calibrating with a buffer, an IRF and a reference dye](docs/concepts/reference_dye_calibration.md)
- Theory: [Accurate FRET: correction factors, FRET lines, and where they come from](docs/concepts/accurate_fret.md)
- Theory: [Burst fusion: putting one molecule's bursts back together](docs/concepts/burst_fusion.md)
- Theory: [Burst variance analysis: one engine for BVA, SVA and AVA](docs/concepts/burst_variance.md)
- Theory: [Photon-by-photon HMM (H2MM)](docs/concepts/h2mm.md)
- Guide: [A complete µs-ALEX smFRET burst-analysis workflow](docs/guides/27_alex_smfret_workflow.md)
- Guide: [Photon burst identification and the burst list](docs/guides/13_burst_identification.md)
- Guide: [More samples, processed the same way](docs/guides/116_more_samples.md)
- Guide: [ns-ALEX / PIE: FRET, stoichiometry and lifetime together](docs/guides/32_nsalex_lifetime.md)
- Guide: [Reusing results: when a step recomputes, and when it does not](docs/guides/53_reusing_results.md)
- Guide: [Multispot (8-spot) smFRET](docs/guides/36_multispot.md)
- Guide: [Working with timestamps and bursts (the data model)](docs/guides/33_timestamps_and_bursts.md)
- Guide: [Background rates](docs/guides/15_background_rates.md)
- Guide: [Selecting and comparing FRET populations](docs/guides/28_selecting_fret_populations.md)
