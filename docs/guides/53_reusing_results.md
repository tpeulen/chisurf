---
type: Guide
title: 'Reusing results: when a step recomputes, and when it does not'
description: Which steps of Burst Analysis keep a result whose inputs did not change, which run by themselves, what Run remaining does, and how to force a recomputation.
tags: [guides, bursts, reusing, results]
---

# Reusing results: when a step recomputes, and when it does not

The burst workflow asks each step to run more often than you press its Run
button. Pressing **Next** runs the current step; walking back to look at a plot
hands the tool its bursts again, which it reads as "something changed". Without a
check, each of those would repeat the whole computation — 2CDE over every photon
pair, a lifetime fit of every burst, an H2MM state scan with restarts — to arrive
at the numbers already on the screen.

A step recomputes only when the answer could differ.

## What counts as a change

Before running, a step fingerprints four things:

* **its input files** — the burst run *and* the raw measurements it points into. Each is identified by path,
  size and modification time, so the check costs one `stat` per file rather than
  re-reading gigabytes of photon data.
* **every setting the computation is given** — including the ones you did not
  type: the detector definitions, the micro-time ranges, the per-detector IRF
  and background.
* **the reading correction in force** — the per-channel TAC linearisation LUTs
  and micro-time shifts of the active setup. These belong to no step's settings
  and are applied inside the reader, so without this a LUT you edited would
  change every micro-time an analysis sees while every step reported its old
  result as current.
* **the code that does the computing** — each step's own version number plus the
  build of the library that holds the estimator (`tttrlib`). A
  correction to a fit is a reason to refit, and it is the one reason you cannot
  see by looking at your own files.

If all four are identical to what produced the result the step is holding, the
run is skipped and the status bar says so:

```
Unchanged — kept the previous Burst MLE result (Restart fits again)
```

```{figure} figures/53_burst_mle_unchanged.png
:name: fig-53-burst-mle-unchanged
:width: 100%

**Spectroscopy → Single-Molecule → Burst Analysis → 3. Burst MLE** on the 1130 bursts of the ten
BH SPC-130 DNA files, after **2. Fit bursts** was pressed a second time with nothing changed: the
status line says so, **Restart** is enabled, and the *Lifetime table* still shows the first
fit (`G|G`: 1126 bursts fitted, 4 excluded; hover a number for the reason).
```

Anything else recomputes: a changed τ or window length, a different donor
channel, one more measurement, a re-recorded file, a new IRF. You never have to
remember to invalidate anything.

| Step | Reuses when | Recomputes when |
|---|---|---|
| 2. Burst Selection | the same raw files and the same search settings produced the displayed search | any file or setting differs |
| 2.2 Burst variance | never: **Run variance analysis** always computes (seconds) | always |
| 2.3 Burst 2CDE | the stored 2CDE table matches the current settings | variant, kernel, τ, channels or bursts differ |
| 3. Burst MLE | **2. Fit bursts** with the same bursts, settings, IRF and background as the rows on screen | any of them differs (or **Restart**) |
| 3.1 Burst segmentation (H2MM) | the fitted model on screen matches the request | state range, criterion, engine, seed, streams or bursts differ |

…and, for every row, when the raw measurements change, when the setup's reading
correction changes, or when the code that computes it does.

Burst MLE holds its answer in the window; a stopped or failed fit holds nothing, so the next press
fits.

## Steps that run by themselves

- **2.3 Burst 2CDE** computes as soon as you open it, because everything it needs was decided
  before.
- In *Simple* mode, burst variance and 2CDE run in the background after every burst search. The
  background estimate does so in both modes.
- **3. Burst MLE** takes its IRF and background as it opens; the burst-wise fit waits for
  **2. Fit bursts** or **Next**.

The window stays usable meanwhile, and 2CDE has a **Stop** button. A stopped run is not half a
result: nothing is kept and the next run starts over. A 2CDE run you stopped does not start again
when you come back to the step; change a file or a setting, or press **Run**.

## Run remaining

**Run remaining**, between **Back** and **Next**, runs the numbered steps from the open one to the
end of the list, one after the other: each starts only when the one before has finished, and the
status line counts them (*Running step 2 of 4: 2.3 Burst 2CDE*) and at the end says which steps ran
and why one could not. It takes the steps that are shown, so
tick *Advanced* only if the optional ones should run too, and passes over a step that cannot open
yet. The side tools below the list are not part of the walk.

While it walks, the button reads **Stop**: pressing it ends the walk and asks the running step to
stop. **Back**, or choosing a step in the list, ends the walk too.

On a second pass this is cheap: a step whose inputs are unchanged says *Unchanged* and the walk
goes on.

## Everything downstream is handed the same files

The side tools do not ask you to find the analysis again — the
workflow gives each of them what it needs from the run you just did:

| Panel | Receives |
|---|---|
| Browser | the burst run, loaded as a table |
| Accurate FRET | the burst table, its channel columns mapped by the detector names |
| Burst FCS | the burst runs of all files |
| Kinetics (GS) | the burst runs of all files |
| Background, IRF & Background | the raw TTTR files and the channel setup |

A panel where you already chose files yourself is left alone — the hand-off
fills an empty panel, it does not overwrite your selection.

## The stamp files

2CDE and the stand-alone **BVA** tool write a small JSON file into the folder `Info/`: beside the
container for a burst run (`Info/m000_<run>.2cde.stamp.json`), inside the burst folder for a legacy
one (`Info/2cde.stamp.json`). The other steps keep their answer in the window and write no stamp. A
stamp records the fingerprint, the settings and the files involved:

```json
{
  "format": "chisurf-analysis-stamp",
  "tool": "2cde",
  "version": 2,
  "entries": [
    {
      "fingerprint": "3eae4503e38f2d32",
      "tool": "2cde",
      "params": {"donor_channels": [0, 8], "acceptor_channels": [1, 9], "…": "…"},
      "inputs": [],
      "outputs": [
        {"path": "…/m000.pto", "size": 53813, "mtime_ns": 1798214480924458187}
      ]
    }
  ]
}
```

It answers, on its own, "which settings is this result from?". Deleting one costs nothing
but a recomputation.

Two details are worth knowing. A stamp records each output's **size and
modification time**, not only its name, so a result that was truncated or
rewritten underneath is not reused merely because a file of that name still
exists. And a stamp holds **several entries**, one per fingerprint, so analysing
one measurement with two settings remembers both instead of making each recompute the
other.

## Forcing a recomputation

You rarely need to: change any setting and the step runs. When you do want the
same computation again, press **Restart**: 2CDE, H2MM, Burst MLE, Burst Selection and the
stand-alone BVA have one beside their Run button. It is outlined after a run was skipped.
Deleting the stamp file works too.

Note that recomputing an H2MM fit reproduces the same answer rather than drawing
a new one: the restarts are seeded, and the seed is a field in the fit options.
That is deliberate — a reported state count is only reproducible if the seed
travels with it, and the status line reports which seed produced the fit. To draw
a genuinely independent sample, change the seed.

## What this does not do

The fingerprint trusts modification times. A file restored from a backup with an
old timestamp and different content will not be noticed — the one case where you
should delete the stamp. Content hashing is available in
`chisurf.core.runtime.analysis_cache.fingerprint(..., content=True)` and is not used by
default because hashing the photon files costs more than the analysis it would
save.

It also cannot know about a change made outside chisurf to something that is
neither a file nor a setting — an environment variable that switches a numerical
backend, say. The version of the fitting library is covered; the way it was
configured at run time is not.

## Related

* [13 — Photon burst identification](13_burst_identification.md)
* [08 — Burst Variance Analysis (BVA)](08_burst_variance_analysis.md)
* [01 — FRET-2CDE / ALEX-2CDE burst dynamics](01_fret_2cde.md)
* [21 — Lifetime from photon bursts (MLE)](21_lifetime_from_bursts.md)
* [19 — Photon-by-photon HMM (H2MM)](19_h2mm_hidden_markov.md)
