---
type: Plugin Reference
title: Burst Fusion
description: Fuse bursts the same molecule produced, using the recurrence same-molecule probability, into a new burst run of the same measurement.
resource: chisurf/plugins/burst/burst_fusion/
tags: [reference, plugins, burst-fusion, spectroscopy, single-molecule]
anchor: plugin-burst_fusion
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-burst_fusion)=
# Burst Fusion

**In ChiSurf:** [Open the tool](chisurf:tool/burst_fusion) · [load the example](chisurf:example/burst_fusion) · [guided tour](chisurf:guide/burst_fusion)

Join bursts that come from one passage of the same molecule but were cut apart by the burst search.

## What goes in

A burst run of the Datasets. [Load example](chisurf:example/burst_fusion) simulates 300 molecules, of which about 60 % are interrupted during their passage.

## Steps

1. Pick the [burst run](chisurf:tool/burst_fusion#workspace_input_rows).
2. Press [Estimate](chisurf:tool/burst_fusion#toolAction_refresh) and look at the probability that two bursts are the same molecule.
3. Set the [threshold](chisurf:tool/burst_fusion#threshold) of this probability and the [largest gap](chisurf:tool/burst_fusion#max_gap_ms) (ms).
4. Compare *Selected* with *Fused* in the [Summary](chisurf:tool/burst_fusion#Summary).
5. Press [Run](chisurf:tool/burst_fusion#toolAction_run). The next steps of the analysis use the fused bursts.

## Why bursts are cut apart

A molecule crossing the confocal spot does not always leave one burst. It
wanders out and back, or dims for a few hundred microseconds, and the burst
search — which sees only a count rate — cuts one passage into two or three
bursts. Every fragment is then counted as its own molecule: the photon-count
distribution grows a short tail, each fragment's proximity ratio is noisier than
the passage as a whole, and a dynamics analysis can read the gap as a
transition.

This step merges those fragments back together and writes the result as a **new
burst run** of the same measurement, which every later step (BVA, 2CDE, MLE, H2MM,
the browser) reads exactly like the original one. The run you started from is not
modified.

## How it decides

The question "did these two bursts come from the same molecule?" is answered by
the recurrence analysis of Hoffmann *et al.*: the autocorrelation `G(τ)` of the
burst arrival times gives

    P_same(τ) = 1 − 1/G(τ)

the probability that a burst arriving a lag `τ` after another one is the *same*
molecule recurring rather than a different molecule arriving by chance. For an
uncorrelated (Poisson) burst stream `G = 1` and `P_same = 0`.

You set the threshold. The curve is inverted into the longest lag at which
`P_same` still meets it, and every run of consecutive bursts closer together
than that lag becomes one burst. The plot shows the curve, your threshold
(dashed) and the lag actually fused up to (dotted), so the choice is visible
rather than implied.

The lag is the difference of burst **mean macro times** — the same quantity the
curve is built from, so a threshold means on a pair of bursts exactly what the
plot says it means.

## The largest gap

A burst on disk is one `(first photon, last photon)` interval. A fused burst is
therefore the *span* across its fragments and **contains the photons between
them** — which are mostly background.

At low concentration `P_same` legitimately stays above 0.5 out to tens of
milliseconds: the molecule really is the same one, because there is hardly
anyone else in the sample. Fusing on that is correct about the molecule, but
spoils the burst: at a few kHz of background a 70 ms gap adds hundreds of
background photons to a burst that had a few hundred real ones.

So the probability answers *"same molecule?"* and the **gap ceiling** answers
*"at what cost?"*. The default of 10 ms admits the case this step exists for — a
single passage the search cut in two, gaps of microseconds to a few
milliseconds — and stops there. 0 switches the limit off.

The fused run records the price per burst: `Fused Gap Photons` in its
`assembly` table is the number of photons the bridged gaps brought in.

## Results

*Estimate* is cheap and repeatable: it reads the burst tables only, so the fused
side of the histograms is the fragments' own photons, summed. *Run (Fuse)*
(which writes the fused run) reopens the photon streams and re-derives every column over the real
span; the plots then switch to the written bursts (the legend says which is on
screen). The two differ by exactly the background the gaps brought in.

## What is written

A new run of the same container (in a project: the photon dataset's analysis
container), named after the source run and the threshold:

    <source run> fused p0.50/
      bursts        the fused bursts, regenerated from the photons
      assembly      per fused burst: fragments merged, background gained
      membership    which source burst went into which fused burst

The fused bursts are stored as a burst selection — found by fusing a search, which
their algorithm (`recurrence_probability`), their settings and their parent edge to
the source search record — so every reader takes them as a run. The **source** run
gains an optional `fusion groups` table giving each original burst its fused-burst
number, so the grouping can be inspected or gated on where the original bursts
live. The command `csc burst-fusion fuse` also takes a burst folder: it stores the
bursts of the folder as a run in the container beside each photon file, and the
fused bursts as a second run.

## Where it sits

It is an optional step directly after burst selection. Walking the pipeline past
it only estimates the probability — it never redirects the analysis on its own.
Writing the fused run is what points the later steps at the fused bursts.
Results computed on the source run (BVA, 2CDE, MLE, …) are **not** copied: they
have one row per *original* burst. Recompute them on the fused run — which is why
fusion belongs before them.

## The original method

The same-molecule probability this step decides on comes from
**recurrence analysis of single particles (RASP)**:

> Hoffmann, A., Nettels, D., Clark, J., Borgia, A., Radford, S. E., Clarke, J.
> & Schuler, B. (2011). *Quantifying heterogeneity and conformational dynamics
> from single molecule FRET of diffusing molecules: recurrence analysis of
> single particles (RASP).* **Physical Chemistry Chemical Physics** 13(5),
> 1857–1871. [10.1039/c0cp01911a](https://doi.org/10.1039/c0cp01911a)

That paper introduces `G(τ)` of the burst arrival times and
`P_same(τ) = 1 − 1/G(τ)`, and uses them for what they were meant for: choosing a
*recurrence window* in which a returning burst can be correlated with the one
before it, to read out dynamics slower than a single transit. ChiSurf does that
too — see [Recurrence analysis (RASP)](/concepts/recurrence.md) and its
[guide](/guides/02_recurrence_rasp.md).

Recurrence analysis keeps the two bursts apart and compares them; fusion makes one burst of them. Use fusion for a passage that the search cut in two (gaps below a few milliseconds), and recurrence analysis when you want to see changes slower than one passage.

If you publish results from this step, cite the paper for the method, and give the threshold and the largest gap. Both are stored with the fused run.

## Problems

- The number of bursts hardly changes: the search did not cut them, and you do not need this step.
- Bursts get very long and the background rises: the largest gap is too large. `Fused Gap Photons` gives the number of photons from the gaps.
- The probability is noisy: too few bursts. Tick **Pool files**, or take wider **Lag bins**.

## Learn more

- Introduction: [Introduction to single-molecule burst analysis](/getting_started/intro_bursts.md)
- Theory: [Burst fusion: putting one molecule's bursts back together](/concepts/burst_fusion.md)
- Theory: [Recurrence analysis of single particles (RASP)](/concepts/recurrence.md)
- Theory: [Single-molecule FRET: burst analysis (E, S, corrections)](/concepts/smfret_bursts.md)
- Guide: [Fusing bursts the same molecule produced](/guides/58_burst_fusion.md)
- Guide: [Recurrence analysis of single particles (RASP)](/guides/02_recurrence_rasp.md)
- Literature: {cite}`nir2006`

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `burst_fusion` |
| Menu path | not in the menus (opened from a hub or another tool); display name Spectroscopy → Single-Molecule → **Burst Fusion** |
| Categories | Spectroscopy, Single-Molecule |
| Version | 1.0.0 |
| Surfaces | cli, emtk, services |
| State namespace | `burst_fusion` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Fusion

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Burst run | `folder` | str |  | The burst run being fused, as picked in the Input section above (a run of the photon dataset's analysis container). Nothing in it is modified; the fused bursts are written as a new run of the same container, named after the source run and the threshold. |
| P(same) ≥ | `threshold` | float | 0.0 … 1.0 (step 0.05) | Two consecutive bursts are fused while the probability that they are the same molecule is at least this. 1 fuses nothing; low values eventually merge different molecules. |
| Max gap | `max_gap_ms` | float | 0.0 … 10000.0 (step 1.0) | Ceiling on the gap fusion may bridge, whatever the probability says (0 removes it). A fused burst is one interval on disk, so bridging a gap puts its background photons inside the burst. |
| Max fragments | `max_group` | int | 0 … 1000 (step 1) | Largest number of original bursts one fused burst may contain (0 = no limit). Caps runaway chains in dense data. |

### P(same molecule) estimate

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Lag from | `tau_min_ms` | float | 0.001 … 1000.0 (step 0.05) | Shortest inter-burst lag the correlation is evaluated at. |
| Lag to | `tau_max_ms` | float | 1.0 … 100000.0 (step 100.0) | Longest lag evaluated. A threshold the curve never falls below inside this range leaves the window unresolved. |
| Lag bins | `n_bins` | int | 5 … 500 (step 5) | Logarithmic lag bins between the shortest and longest lag. |
| Min pairs/bin | `min_pairs` | int | 0 … 1000 (step 1) | Burst pairs a lag bin needs before it may end the fusion window. Stops a hole in sparse statistics reading as a confident 'different molecule'. |
| Pool files | `pool_measurements` | bool |  | Estimate one curve from all measurements (lags always stay inside a measurement). A single short file rarely has enough burst pairs on its own. |
| Record grouping | `write_source_companion` | bool |  | Store the number of its fused burst for each original burst, as a table of the original run, to color or select the original bursts by it. |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `burst_fusion.jobs.analyze` | yes | Estimate the same-molecule probability of a burst run (or burst folder) and report what a threshold would fuse. |
| `burst_fusion.jobs.fuse` | yes | Write the fused bursts as a new run of the same container (of a burst folder: the container beside each photon file). |
| `burst_fusion.workflow.prepare` | no | Resolve the burst run and detector definition from a burst workflow context. |
| `burst_fusion.contract.describe` | no | Return the burst-fusion workflow contract (methods, payloads, side effects). |

## Source

- Plugin package: `chisurf/plugins/burst/burst_fusion/`
- Manifest: {src}`chisurf/plugins/burst/burst_fusion/manifest.json`
- UI spec: {src}`chisurf/plugins/burst/burst_fusion/gui/fusion.view.json`
