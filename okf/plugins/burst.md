---
type: Plugin Group
title: Burst analysis
description: A suite of single-molecule FRET burst-analysis plugins that select photon bursts from TTTR streams and derive per-burst FRET, variance, lifetime and correlation observables.
resource: chisurf/plugins/burst/
tags: [plugins, smfret]
timestamp: '2026-12-28T00:00:00Z'
---

## Where to pick this up

**What passes between the steps (2026-12-28).** Rules in
[Between the steps](#between-the-steps), the matrix of what is tested in
[Single-molecule FRET pipelines](../workflows/pipelines-burst.md).

* Open: H2MM, photon-by-photon kinetics, Accurate FRET and the browser read the first of several
  measurements (the window says so; pooling is the owner's decision). `BurstWorkflow.select_bursts`
  has other search defaults than the window, and FRET pairs there default to the first two detectors.
  `accurate-fret` starts from tau_D0 = 4.0 ns, the ALEX Suite from the donor-only bursts.

* Open: (owner's decision) "Max gap" bridges one photon more than it says (`core/math/signal.py
  fill_small_gaps_in_array`, `tttrlib.BurstFilter.bursts_from_mask`); a correction changes every
  burst table (RF-977).

**Burst variance: declared analyses on one engine (2026-11-22, done).** The analyses are data:
`core/fluorescence/burst/variance_analyses.yaml` declares each one (streams, statistic, slicing,
clock, dispersion, axis, columns: BVA, SVA, AVA today), and one generic runner
(`variance.analyse_run`, on `tttrlib.BurstVariance`) computes any entry. The `burst_variance`
tool generates its tabs and plots from the file; the hubs have one step, 2.2 Burst variance; the
`burst_sva` plugin and `sva.py` are gone (SVA is the `sva` entry). Bounds are background-aware. Open front (the demo's donor-only excess,
the dormant hub rewrite, ndX AVA templates) in [PRD-162](../prds/prd-162.md) "Where to pick this up".

**µs-ALEX alternation folded out by default (2026-11-16).** Owner: "folding out the alternation
should always be done, should be the default way of processing ALEX data, in tttrlib as well as
chisurf." Kernel: tttrlib `AlternationFold` (header-only `modules/core/include/AlternationFold.h`) and
`TTTR.get_folded_macro_times` / `get_alternation_period`; chisurf
`core/fluorescence/excitation/alternation_fold.py` (same fold, NumPy fallback for older tttrlib
builds, pinned equal in `test/core/test_alternation_fold.py`). Concept
`docs/concepts/alternation_fold.md`, guide `docs/guides/118_alternation_fold.md`. Folded by
default, setting `fold_alternation` + view toggle + CLI `--[no-]fold-alternation`, recorded with
the result: H2MM (`backend/services.run_analysis`, `H2mmResult.alternation_fold`, base time ×
tick scale), Gopich-Szabo (`burst_gs.core.load_photons`), workflow `.h2mm`, BVA (time windows on a
folded donor stream, `_folded_stream`), SVA (windows = whole periods from the first complete
one), burst PDA (`window_counts` from the first complete period), burst FCS (macro grid). Shared
path: `core/fluorescence/burst/photons.extract_burst_photons` (`alternation_folds`,
`fold_tick_scale`). NOT folded: burst search, durations, count rates.

**Two findings that shaped the fold, both measured on simulated static molecules (seeds
1-8, `test/core/test_alternation_fold.py::simulate`)**: (a) the partial first/last period of a
burst gives an extra S≈0/1 state at ~15 000/s -> photon-by-photon analyses drop them
(`AlternationFold.interior`); (b) gates of unequal length/offset (BmrA 578-3782 vs 278-3762
in their half periods) leave µs per period with one excitation gated -> an S=0 state at
~3e5/s; fixed by centre-aligning the gates on a common window (`in_common_window`, tttrlib
`from_windows`). Tried and rejected: stretching each gate onto the slot (integer
quantisation patterns gave 1e6/s states). The BmrA reference
(`~/projects/BmrA/pipeline/h2mm_states.py`) has neither (a) nor (b): its "three FRET levels
split by donor brightness" should be re-run through `burst_h2mm` before it is interpreted.

**Real data** (BmrA 20261105 C8 resting, run `cusum_All 0.1500#60`, 1500 bursts >= 90
photons, DD/DA/AA, 1-6 states; driver was a scratch script): raw clock -> six states with S
exactly 0 or 1 cycling at 4.9-5.3e4/s; folded -> intermediate S, all rates < 900/s. SVA on the
same run: folded 306/12852 flagged (phi0 1.57) vs raw 272/12864 (1.53).
3. Open: containers converted before 2026-11-16 have no period in the header and are NOT
   folded (a warning says so; known-issues "µs-ALEX containers converted before 2026-11-16");
   a tttrlib with `AlternationFold` must be installed into the arm64 env for the native path
   (built and tested in `tttrlib/build/alexfold`, not installed -- other lanes' work is in that
   tree); the ALEX Suite/Burst Analysis Simple mode do not surface the toggle (they run the
   steps with defaults, i.e. folded); H2MM on single-species simulations adds a sub-µs
   degenerate state in about half the seeds with or without alternation (known-issues).

**SVA, burst cleanup and burst-wise PDA (2026-11-16).** New steps of both burst pipelines:
`2.4 Burst SVA` (since 2026-11-22 the `sva` entry of `variance_analyses.yaml`, step 2.2 Burst
variance; stored `<run>/sva`), `3.2 Burst cleanup` (Advanced, optional; `burst/burst_cleanup`, core
`core/fluorescence/burst/cleanup.py`, stored `<run>/cleanup`). The burst-wise PDA step (`3.3 Burst PDA`,
`burst_pda`, `run_pda`, `csc burst-pda fit`, ALEX Suite step 8 / `csc alex-suite pda`) was retired
2026-11-23 (owner: "retire burst_pda"): PDA data is made by the `pda_histogram` tool from ndX Burst IDs
or photon streams and fitted in Analysis. Since 2026-11-24 (owner: "make pda hist calculator simpler")
the tool has no input list: it is opened on data (Datasets *Open in…* with photons, burst runs or
Burst IDs; ndX *Send selection to → PDA*), *Compute S1S2 histograms* sits under the *Bursts* line
(`gui/pda_histogram.view.json`), and the reader's file list shows only with *Advanced*. Shared shape `plugins/burst/run_step.py` (RunStepModel/RunStepApp: one
container run in, a thread, a declared form). Columns declared in `variance_analyses.yaml` /
`cleanup_columns.yaml` (terms in mmfdb 09b6d10 + follow-up), legacy companions `sv4` / `bc4`.
The SVA keep rule is the BVA-style 99 % static region (`static_bound`), not a p-value. Measured
on BmrA C436A-L62C: identical to the validated batch prototype (φ₀ 1.539, 309 outside, cleanup
keeps 13 275). Also fixed: tttrlib `BVA` sliced over every photon (known-issues); chisurf now
hands it the gated photons. Open: More samples does not replay the three steps; the ALEX Suite
resume point (`okf/plugins/alex-suite.md`) has the rest.

### Earlier resume points

**Next, by measured cost (2026-11-05, after the UI-thread hot spots; [Pipeline wall
time](#pipeline-wall-time) "UI-thread hot spots").** With the fused tttrlib really loaded (home's
`work/t4l_vm/tttr_site` has none -- use `~/perf_bench/ui/tttr_site` or `~/bp/site_lto`), the gui
bench is ~140 s and **Burst MLE ready is ~100 s of it**:
1. The reference-dye IRF (`irf_estimator/core/extraction.py`: `irf_from_reference` ->
   `richardson_lucy`, `reference_rotation`'s golden search over FFT convolutions), ~20 s of the
   job thread per preparation, made in `take_ahead` and again in `take_bursts` (Next): keep it by
   the reference's content and the setup, as the strict selection is kept by `_strict_key`.
2. The strict selection's accept loop (`StrictBackground.keep_at`, one native call per
   tightening, 3-5 s): its `accept_hist` is Python between calls.
3. Shell frames: `DataDocks._form` is drawing (its spec is loaded once); the lever left is a
   retained replay of an unchanged form in `emtk.view_form` (record the painter calls, replay
   while the model values, box, font and input are unchanged) -- not started.

**The burst pipeline as one tttrlib pass (2026-11-05, default on).** The search, the burst table,
the outside-burst and strict backgrounds and the per-burst decays and fits run as tttrlib
`BurstPipeline` / `StrictBackground` calls, with no photon arrays copied into Python
([fused burst pipeline](/architecture/fused-burst-pipeline.md)).

- DNA13bp_3 on home, median of 3 runs:

  | Stage | Python path | Fused |
  |---|---:|---:|
  | search stage | 6.4 s | 3.7 s |
  | strict background | 12.5 s | 2.4 s |
  | outside background | 2.3 s | 0.6 s |
  | `run_batch` | 12.4 s | 12.0 s |
  | these stages together | 34 s | 19 s |
  | process peak RSS | 0.82 GB | 0.65 GB |

- Output: bit-identical tables, background patterns, fits and rejection codes. The only
  difference is 3e-15 in the tail-fit tau.
- Open: the fit itself (10.7 s native), the `run_batch` preamble's ~149 MB of copies, and the
  table writer and reader's ~200 k calls. The resume point is that concept's "Where to pick
  this up".

**Burst MLE runs ahead of Next (2026-11-05).** Owner: speculative analysis through the whole
pipeline. When Burst Selection's search ahead lands (`burst_selection` app `ahead_bursts()`:
`(key, {photon file: burst table})`, cached per key), the hub's `_mle_ahead` (every frame, before
the steps render) makes the MLE step (`ensure_child`) and calls its `take_ahead`: one background
job (`MleViewModel.take_ahead`) takes the tables in memory (`MleSession.take_ahead`: identity the
photon file, `ahead_key` the search key, the `.bur` zero rows dropped, photons from the shared
reading -- nothing read twice), sets the setup, `prepare_patterns` (reference-dye IRF, one strict
background, shift calibration, reference fits) and fits every burst on `fit_workers() // 2`
threads; nothing is written (`export_results` refuses while `ahead_key`). A changed search setting
(`ahead_bursts()` None, key not the stored one) calls `drop_ahead`: queued it never starts,
running it stops at its next chunk (its own `threading.Event`, so the next one can start beside
it) and merges nothing. Next stores the bursts; `_to_mle` sees `ahead_key == selection.stored_key`
and queues `attach_ahead`: `MleSession.attach_run` renames identities, burst paths, the
`tttr_paths` keys (the same `LazyTTTRs`, cached by the .ptu, so the container is not read) and the
fitted rows to the run, re-keys the memo (decays, strict background kept), the fingerprint is
taken again (Fit bursts then says *Unchanged*) and the lifetimes are written into the run. If the
runs are not those bursts it falls back to `take_bursts`. Measured (`burst_pipeline_bench gui
--think`, home, HEAD vs HEAD + this): **Next -> Burst MLE fitted 60.4 -> 21.1 s** (store 9.0,
MLE ready 5.9, Fit bursts unchanged 6.2 s); the work ahead took ~62 s while the settings were on
screen (frames there 58-60 ms in both). Tests: `burst_mle_analysis/tests/test_mle_ahead.py`
(ahead + attach = the run read and fitted, row for row; export refused before; other runs not
attached; the app's real jobs; a dropped preparation merges nothing),
`burst_analysis/tests/test_mle_ahead_hub.py` (take once per key, drop on a change, keep for the
stored key). Open: only before the first store (Selection shows no search ahead after one, so a
re-search after Next is not prepared ahead); the job's snapshot deep-copies the fitted rows (65 k
dicts) at every job start -- the attach job pays ~1-2 s of that; BVA / 2CDE do not run ahead yet;
"low priority" is half the threads, not an OS priority.

**Pipeline wall time and the slow frames after a fit: measured, four overheads fixed, the rest
handed to their lanes (2026-11-05).** Owner: "the burst processing can be in general faster, there
are somehow overheads" and "after processing the ui is super slow". Measurement and table:
[Pipeline wall time](#pipeline-wall-time) below. Open, in order of measured cost:
1. *Done (2026-11-05): Burst MLE selects the strict background once.* The hand-over's
   `set_setup` -> `refit` ran before the references gave the IRFs, and its fit (blocked: no IRF)
   still made the background and the strict selection judged by no IRF; `auto_extract` made it
   again with the IRFs. `_fit_once` now makes no background while the fit lacks an IRF
   (`_irf_missing`), and the selection's memo key is `_strict_key()` (binning, each detector's
   channels and gate, the IRF's *content*). Same result (`tests/test_strict_background_once.py`).
   `burst_pipeline_bench gui`, back-to-back pairs on home: Burst MLE ready 61.9 / 48.5 -> 48.1 /
   38.3 s. The trace that found it: wrap `MleSession.select_background` and
   `irf_bg.strict_background_mask` (print the IRF ids + a stack) in a script that runs the bench
   -- **under the `__main__` guard**: spawned pool workers re-import `__main__` and each ran the
   whole bench again.
2. *Done (2026-11-05): Burst Selection's in-process RPC hands the tables over.* Through an
   `InProcessClient` the client passes `api.contract.IN_PROCESS` (an object, so no JSON request can
   ask for it), `analyze_request(keep_tables=True)` skips the rows, and the service result carries
   `tables` (`{file: burst table}`, `RESULT_TABLES`) that the model shows as they are and
   `store_results` writes as they are. A JSON-RPC caller, MMFDB archival and a file searched in a
   worker process still get rows. Headless `client.analyze_files` on DNA13bp_3 33.6 -> 5.6-6.3 s
   (cProfiled, home at load ~40), `show_ahead` 1.25 -> 0.20-0.25 s. Guards:
   `burst_selection/tests/test_in_process_tables.py` (both paths, the forged marker, store both ways).
3. *Burst Selection frames: the three recomputations cached (2026-11-05), the stairs renderer is
   what is left.* `model.burst_spans` is memoised per diagnostic and window (`_curves_cached`), the
   histogram's feature values (all bursts, visible window) per displayed table and window
   (`model._frame_cached`, keyed on the `display_frame` object -- every run, preview, search ahead
   or file switch assigns a new one); an idle frame derives nothing (guard:
   `tests/test_idle_frames.py`). Median frame (test painter) 335-373 -> 146-179 ms; the plots are
   pixel-identical (before/after PNGs of DNA13bp_3, only the run path and a search-ahead status
   line differ). **Not yet under 50 ms**: emtk's `implot_items._render_stairs` drew the two
   count-rate stairs (~2800 points each, `TRACE_PLOT_POINTS` 4000) as two Python `fill_rect`s per
   point -- with it stubbed out the frame is 88 ms vs 179 ms. *Done in emtk 0.1.47 (2026-11-05)*:
   stairs, shaded stairs and shaded bands emit one `fill_rects`/`fill_triangles` batch
   ([chiplot](/subsystems/chiplot.md) "Plot lines are drawn in one numpy pass"); `sel_bench.py`
   on home, emtk 0.1.46 vs 0.1.47 back to back: frame median 157-203 -> 87-125 ms, the stairs
   stub now saves 15 ms (was 60-107); the rest of the ~80 ms is the shell (ribbon, text) and GIL contention from
   the console's ZMQ poll under home's load. Re-derive: `burst_pipeline_bench gui` (its
   `selection` frame); the numbers above are the hub driven to the Selection step only (setup,
   DNA13bp_3 + references, headless `client.analyze_files`, Next), 30 frames, on home.
4. *Done (2026-11-05): the burst fit is `DecayMLE.fit_many` on threads.* `run_batch` builds each
   chunk's decays in one `bincount` (`_mp_worker.burst_counts`, `CHUNK_ROWS` 256 bursts) and fits
   them with one `fit_many` per chunk on `fit_workers()` threads (`fit_jobs`; under tttrlib's
   1024-row threshold its batch is serial, so the threads are the cap): no processes, shared
   memory or pickling; Stop and progress per chunk. Bit-identical rows on DNA13bp_3 (65 424 rows)
   for the default, P+2S off, BIFL, no floor, fit24, fit25 and the tail fit (`scratchpad`
   `equiv_real.py` + `compare.py`: run_batch of the old and new tree, every column but the run
   path) -- **except soft BIFL with P+2S off**, which depends on the fit before it in tttrlib
   (known-issues: the old pool differed from itself between 8 and 4 workers). `stages` run_batch
   22.5 -> 17.1 s; the gui fit step 28.3 / 24.1 -> 27.2 / 24.9 s (the same throughput, as
   expected: the C++ fit is the cost). The tail bisection runs over all bursts at once
   (`tail_lifetimes`; per burst on threads it held the GIL: 3.6 -> 11.8 s, now 5.5 s). Left:
   the shm adapters `process_one_file_worker` / `pool_states_worker` only serve tests now.
5. *Done (emtk 0.1.47, 2026-11-05): plot lines in one numpy pass.* Transform, cull and NaN runs
   vectorised, one `polyline` per run, batched `polyline`/`fill_triangles`/`fill_rects` in the test
   painters and `QuadPainter`, output identical ([chiplot](/subsystems/chiplot.md) "Plot lines are
   drawn in one numpy pass"). `burst_pipeline_bench gui` on home, emtk 0.1.46 vs 0.1.47 back to
   back (load ~40): `_render_line_strip` per 15 cProfiled frames 1.41 -> 0.36 s (Decay and fit),
   2.37 -> 0.72 s (Inspected burst), 1.72 -> 0.82 s (Lifetime table); `ResidualPlot.draw` 2.05 ->
   1.17 s. Frame medians 106 / 130 / 134 -> 110 / 115 / 106 ms: the Decay tab's wall did not
   follow its profile -- the rest of the frame (ribbon, view_form, text recording ~0.4 s each per
   15 frames) and the console's ZMQ poll under home's load are now most of it. Re-derive with
   `PYTHONPATH=<emtk checkout>:...` for the before half.
6. *Done (2026-11-05): the vocabulary parse is paid once per machine.*
   `chisurf.core.support.vocabulary` keys its pickle on the dictionary bytes + parser source +
   Python version and keeps it in the user cache (`CHISURF_CACHE_DIR`, `~/Library/Caches/chisurf`,
   `$XDG_CACHE_HOME/chisurf`), written by atomic rename (a concurrent writer or a crash never leaves
   a partial file; other keys pruned after 30 days unused). A fresh settings folder: 1.6-1.7 s ->
   0.08 s (laptop; the parse itself 1.3 s, 10.8 s under cProfile). Prebuild:
   `python -m chisurf.core.support.vocabulary`. Not shipped prebuilt: a pickle is tied to the Python
   version and the parser's classes. Open: the parse itself (`mmfdb.schema.pdbx_metadata._parse_file`,
   per-line `startswith` chains, 5 M calls) lives in the mmfdb repo.
7. *Done (2026-11-05): the copy-work and redundant-work audit.* Found with py-spy on home (works
   without root there: `~/perf_bench/tools/pyspy`, `record --threads -f raw`; per-thread collapsed
   stacks, no GIL taken; walls ~2x, so walls come from plain runs). Fixed, each with an equivalence
   test: (a) the detector setup's two micro-time previews (1.3 MB of its 1.4 MB) were deep-copied
   and JSON-signed at every `get_settings` and hand-off, ~20 s of the UI thread a run, 5.6 s of
   them in `restore_settings` -- `setup_channel_definition.copy_setup` / `setup_signature` share
   them and sign them by digest (a0633dd38); (b) the shell globbed three style folders per frame
   for its menus, 8-12 s a run -- `theme.available_styles` and `_theme_actions` are kept
   (067ee6397); (c) the reference dyes' G made the search ahead run again (G was in the search key,
   recorded: the two requests differed only in `g_factor`) -- `SEARCH_BLIND` (ffc5cef11); (d) the
   photon getters copy a whole column per call (54-90 ms each on 12 M photons) --
   `chisurf.core.fio.photon_views.photon_column` hands out read-only zero-copy views (07ba69884;
   tttrlib's `data()` did not keep its TTTR alive, fixed in tttrlib 80cf0193e, needs a rebuild);
   (e) `calibrate` read each reference per detector and correlated every photon with a float
   weight -- one read per calibration, `correlate_masked` walks only the dye's photons (bit-identical
   curve, 8021a6860); (f) the report hashed the files again in Python on the UI thread, and the
   container's ptolib `sha256_file` is 6x slower than `hashlib` (1.8 vs 0.3 s, same digest) --
   one remembered digest, computed by `hashlib` (143bccb10); (g) `pto._payload_bytes` decoded every
   "File Name" label per table written (7a7815258). Measured: [Pipeline wall time](#pipeline-wall-time)
   "Copy-work audit". *Done (2026-11-05): the audit's UI-thread hot spots* (measured: [Pipeline
   wall time](#pipeline-wall-time) "UI-thread hot spots"): `MleViewModel.__copy__` shares the
   fitted rows (65b2155af; `attach_run` builds renamed rows, never edits held ones); Burst
   Background's strict selection runs on tttrlib's `StrictBackground` (40295d72a; the accept rules
   differ from Burst MLE's, so it stays a second call, now native and GIL-free); the shell ribbon's
   buttons are kept by `_tabs_key` (73c110f22) and emtk 0.1.48 keeps the ribbon's measurements
   (8d45969); `tr()`'s cost was emtk re-parsing the chisurf catalogue after every window's
   `install_shared_translations` (38 generation bumps a run) -- a no-op addition no longer bumps
   and parsed files are kept (emtk 16b2403), the chisurf seam skips its registration check
   (ed81e9b5f); `DataDocks._form`'s spec was already loaded once (`fit_docks.py:814`): its cost is
   drawing, of which emtk 0.1.48's colour memo took a third (de248a0). Left: ptolib's
   `sha256_file` (tttrlib) for its other callers; a retained replay of an unchanged form
   (`emtk.view_form`) is the only lever left on `_form`.

**Burst MLE: rho free, the decay's floor, excluded fits, objectives, G after a restore (2026-11-05).**
Owner: "by default fit rho", "detector dark counts and bg are not accounted for", "BIFL scatter
and the 2I* P + 2S what is best default?", "the mean lifetimes are weird, outliers must be
removed", "still the g factor from Rh110 is not used". Measured on `ssh home` with
`scratchpad/mlebg/bench_home.py` / `sim_bench.py` (copies of the owner's data in `$DATA`; home's
tttrlib 0.27 lacks the pure-Python `polarization_channels` etc. -- a `sitecustomize` shim adds
them from the shared tree's `ext/python/ChannelSetup.py`; a real fix is rebuilding home's tttrlib).
1. *G lost*: Data Selection restored `applied_g` (G|G 1.436) with the session while the setup came
   back from the library at G 1.0; `apply_all_g` read that as a hand edit and never wrote G again
   (the owner's `~/.chisurf/emtk/burst_analysis.settings.json`). A setup at G 1.0 is never a hand
   edit now (`_edited_by_hand`). Guard: `burst_analysis/tests/test_reference_g_after_restore.py`.
2. *Floor*: `engine.decay_floor` / `with_floor` / `MleSession._floor_of_bursts`
   (`floor_from_bursts`): the background's flat part is the burst decay's mean before the prompt
   (G|G 21 / 26 per bin vs the rate's 13.5 / 23 -- the afterpulsing of the burst photons). The
   plot's **Background (fit)** is the model's own (`fitted_background`). Fit23 on Rh110 with the
   Burst MLE pattern: 212 (rho 1.22 fixed, rate floor) -> 1.21 (rho free, decay floor). The summed
   DNA13bp_3 G|G stays at chi2_r 11.6 with one lifetime: it is a FRET mix (two lifetimes 2.9, guide 21).
3. *rho free by default* (`MleSettings.fix_rho = False`): fit23 derives rho by Perrin from the
   background-corrected steady-state anisotropy, never by search, so no fit failed on simulations.
   On RVZMT150's R|R it hits 0 because the red VV/VH are swapped (setup fix, owner's step 0).
4. *Excluded fits*: `_mp_worker.reject_reason` (codes `REJECT_REASONS`), row key `Fit rejected (<det>)`
   (not exported; the values are NaN = the companion sentinel); the table's **Excluded** column with
   the reasons in the row tooltip. DNA13bp_3 (5231 bursts, this search): G|G 0-3 excluded, R|R 2136
   too few photons. The owner's 82964 bursts (another search) are not reproduced here.
5. *Objectives*: P+2S vs Poisson, BIFL on/off agree within noise on simulations (fig 21
   `21_mle_objectives_simulated.png`); BIFL changes nothing on a summed fit (unit-area pattern: its
   term is ~constant) and moved the per-burst median (2.34 -> 2.90 ns). Defaults kept (P+2S, BIFL off).
**Next:** (a) fix gamma per burst to Bg_<det> x duration / photons (+ the floor share) -- the one
change that narrowed the spread (30 % bg, 600 photons: 9.5 -> 7.4 %); the worker needs each burst's
duration. (b) BIFL scatter would only mean something with the pattern in expected counts per burst
(its B), not unit area. (e) Burst MLE prepares only from a written run: a public `MleSession` hook taking the photon file, an in-memory burst table and the setup (for Burst Selection's search-ahead) is not there yet -- `bur_files`, `current_filename` and the export all assume a run on disk, so the hook needs a run identity of its own, not a stub. (c) the Decay and fit plot draws its residual strip with the shared `ResidualPlot` (on top, linked x,
symmetric, thick zero). (d) rebuild tttrlib on home.

**Burst Selection searches ahead; the display range sits above the plots (2026-11-05).** Owner:
"do work in background ... speculative processing" and "the display range should be setup in the
plt dock". Measured on DNA13bp_3 (311 MB, RVZMT150; `scratchpad/spec/timing2.py`, taken on the
laptop before the heavy-work-on-home rule -- rerun on `ssh home` once its tttrlib has
`as_micro_time_windows`): the search alone (empty
`output_formats`) **~12 s**; search + store into a fresh container 28 s, into an existing one 15 s;
`store_from_rows` 0.8 s + `write_container` 0.07 s. So the pipeline's step (`gui/speculative.py`)
searches as soon as files + setup + settings are known (hub `_to_selection` -> `prefetch()`, then
every 0.25 s a look at `model.search_key()`; a change starts again after 0.8 s still, the old search
is dropped -- between files stopped by raising from the progress callback, inside a file it runs out
and is thrown away; at most one dropped search runs beside the current one). It writes nothing;
Next (`run`) with the same key sets `model._reuse` and the job calls the new store-only RPC
`burst_selection.jobs.store_results` (`api.selection.store_results`, the store half split out of
`_search_file` as `_store_file`; per-file ALEX phase now in `metadata["alex_phase_by_file"]`). Next
while it runs waits (`running` is true, the hub's `_advance` waits) instead of searching twice. The
pipeline step sets `busy_overlay = False`; progress is a line + bar above the search settings and in
Summary. Not split: MMFDB archival, legacy folders/.bur, zip (`search_ahead_request()` returns None,
Next searches as before); standalone Burst Selection and *More samples* (`model.run()` without
`_reuse`) are unchanged. Display: the `Display` spec group (Start, Length, Bin on the count rate, All /
Selected) is drawn above the Count rate / Inter-photon time / Micro-time decay plots in every mode, no
longer in Filter settings. Guard: `burst_selection/tests/test_search_ahead.py`. Open:
- *Burst MLE could prepare speculatively too* (per-burst decays, references, IRF/background) from the
  search ahead's in-memory table, before the run is written. Today MLE only starts from a written
  run (hub `_selection_done` -> `_to_mle`); it needs a public MLE hook taking `(photon file, burst
  table, setup)` -- an MLE-lane change, not done here.
- ~~*A CUSUM search waits for the background estimate drawn with Filter settings*~~ -- done: the
  model makes it (`sync_search_background`, from the preview's photons or the file, read once).
  The search ahead's bursts are on show at once (`show_ahead`; dropped on a settings change).
  Real data on `ssh home` (DNA13bp_3, the owner's CUSUM settings, 21808 bursts): search ahead
  7.0 s, Next 3.8 s until the next step opens (store 0.3 s + the hub hand-off; the service used to
  send the 21808 bursts back as JSON -- 6 s -- it now returns only the paths). Shots
  `scratchpad/spec/shots_real/after_*.png`. On home `test_native_app_is_qt_free` fails only
  because its subprocess drops `PYTHONPATH` (old tttrlib 0.27 without `as_micro_time_windows`).
- *Drag/zoom of the plot does not move the window*: `trace_plot.py` accepts an `"x_range"` request
  in its state; wiring a pan past the window's end to `window_start_s` is the next step.

**Burst Selection: "bursts seem split" was the trace, not the search (2026-11-05).** Owner, on
DNA13bp_3 (RVZMT150, CUSUM/SPRT, L=5, S/B 3.317, background 3317 cps, >= 30 photons, gap fill 3,
60 s window), zoomed to 33-35.6 s: the "Selected photons" trace dropped to 0 between short spikes
where "All photons" looked elevated. Measured (first 60 s, `scratchpad/split/measure.py`, rerun on
`ssh home` with `$DATA`; owner's settings replayed through `BurstSelectionModel` give **716**
bursts): raw CUSUM 1617 segments, gap to the next one median **16.8 ms**, **0.0 %** shorter than
one background inter-photon time (0.30 ms), **0.1 %** < 1 ms -- no pile-up of tiny gaps, so no
splitting; gap fill 3 changes nothing (713 either way). Final bursts: median **68 photons**, median
**4.0 ms**, 6 % of the time. 904 of the 1617 raw segments (56 %) hold < 30 photons; the filter
drops them. Sliding window (APBS L=5 M=10 T=500 us) does split raw (37 % of gaps < 1/bg, many at 0)
but gap fill 3 heals it (673 final bursts, median 56 ph). S/B 4 / 10 give 673 / 436 bursts.
Cause of the picture: `_trace_curves` thinned the whole 60 s of 1 ms bins once to
`TRACE_PLOT_POINTS` = 4000 (min and max of every 30 ms block) and the zoom showed those points
joined by lines -- each block's min of the selected trace is 0, its max a burst peak, and the
all-photon max of 30 background bins (Poisson at ~5.6 kHz incl. 10 % ungated photons) reads as
"elevated". It also drew the raw search mask, sub-30 fragments included. Fixed: the model keeps
full-resolution bins and `visible_trace_curves(lo, hi)` thins only the range on screen; "Selected"
is the photons of `start_stop` (the table's bursts, `_burst_photon_mask`); `gui/trace_plot.py`
draws stairs plus the bursts as shaded spans (`burst_spans`), and takes an `"x_range"` request in
its state (for the display-range controls). Guard: `burst_selection/tests/test_burst_split_guard.py`
(synthetic Gaussian transits: CUSUM with the owner's settings keeps one burst per transit, < 2 %
of gaps < 3/bg; the trace keeps 1 ms bins in a 2.6 s zoom and sums to the burst photons).
Reference check: tttrlib's CUSUM is already A/B-tested against a NumPy transcription of Zhang &
Yang 2005 (exact) and PAM's `CUSUM_burstsearch` (Jaccard >= 0.85) in tttrlib
`test/python/burstfilter/test_ab_burst_reference.py`; `junk/` holds no CUSUM/Lee-filter source
(the grep hits are base64 in notebooks), so nothing was annotated there. Open:
- *S/B 3.317 equals the background in kcps* (3317 cps): likely typed from the Background tool's
  number. S/B is the burst-to-background *rate ratio* (registry default 4). Owner to confirm; if a
  confusion, the field's label/tooltip should say "ratio, not a rate".
- The screenshot's histogram said 1204 bursts in the window; the replay gives 716 (1061 with the
  whole-file background 2373 cps, 1412 at >= 20 photons). Probably an older run; not reproduced.
- The dT and decay plots still draw the raw search mask as "Selected photons" (the dT plot is
  where the search's dT limits are set, so that may be right); decide whether decay should use
  the burst photons like the trace.
- Background estimates differ by window: 3333 cps over the first 60 s, 2373 cps over the whole
  2696 s file (`detector_backgrounds_cps`); the GUI prefill uses the open file.

**Burst MLE: G, references, the red pair, three shift parameters (2026-11-04).** Owner: "the g
factor is not computed. i loaded rh110", "the time shifts seem all wrong", "where are the time
shift settings? ... also in simple mode", "R|G should be calibrated on red, ie, R|R, g factor is
for the detection side", "the shift parameters must be here! there are 3 shifts". Measured with
`docs/guides/screenshots/guide_21_mle_shifts.py SETTINGS /Volumes/SD1TB/TP_20261031_DNA_KHM.sptw
OUT` (RVZMT150, 80 ps, gates G 0-250 / R|R 250-500). Done:
1. *G lost*: the hub defers a hand-over to a busy MLE step (`_resync`) and drained it only for steps
   NOT on screen; the owner was on MLE, so G 1.436 never arrived (reference fit 309). Fixed in
   `BurstAnalysisHubApp.render` (landed inside ec0bddcdd by the More-samples lane), and
   `MleViewModel.set_setup` recalibrates the shifts when G/l1/l2 change. Guard:
   `burst_analysis/tests/test_reference_after_mle.py` (demo, the owner's order). Trap: the step's
   jobs run on a snapshot whose session comes back -- read `mle.model.session` anew each time.
2. *One source of references*: Data Selection proposes the buffer/IRF/dye files beside a new
   measurement into their rows (`BurstDataSelectionModel.propose_references`, `proposed`,
   `declined`; a dye of a colour the setup lacks is skipped); the pipeline's
   `MleViewModel.prepare_patterns` reads only `context.references()` (`None` = standalone, the
   only folder search) and never lends a colour's reference dye to another colour.
3. *Red pair*: `MleSession.detection_siblings` / `_reference_source` / `window_offset`: R|G takes
   R|R's IRF (rolled by the gate offset, -250 bins), its shifts and reference fit (`calibrated_on`,
   `offset_bins`), computed once (`_shift_cache`). Guard: `burst_mle_analysis/tests/test_shift_parameters.py`.
4. *Shift parameters*: rows of Fit parameters (`engine.SHIFT_PARAMETERS`; `shift_edits`,
   `set_shift`, `reset_shifts`, `shift_starts`, `fix_shift_*`; unfixed ones refined by
   `_refine_shifts` within `SHIFT_BOUNDS`; Opt's result becomes an edit). Kept by
   `MleNativeApp.export_settings`; a tail fit has none.
5. *One container*: `take_photons` recorded the dataset uid after adding the file, so the first
   container went to `container_dir("")` (`_`); the calibration report is now `<run>/burst_calibration`.
6. *Red reference* (2026-11-04, later): the chi2_r 31 was one dye described twice -- IRF deconvolved
   at the tail's 1.15 ns, shifts fitted at the database's 1.0 ns (`reference_lifetime`: the
   database's within 5 % of the tail, else the tail's, flagged `tau_consistent` False). Alexa 647's
   initial anisotropy is ~0.15, not 0.38 (`irf_from_reference(g_factor=)` tries `R0_STEPS` when
   the fit at the pair's G is > 2; rho, r0 then ride in the records to the shift fit, the reference
   fit and the IRF tool's payload). And **RVZMT150's red VV/VH are swapped** (`chs [2, 1]`): the
   anisotropy right after the pulse is -0.10 (`reference_anisotropy`; Data Selection "VV/VH
   swapped?", MLE warning). Not changed in the owner's library -- the owner must swap it in step 0.
   Guard: `test/fluorescence/test_reference_dye_description.py`.
Numbers now (`guide_21_mle_shifts.py`, `SWAP_RED=1` puts the red order right): G|G G 1.436, tau 4.00,
rho 0.17, shifts +0.01 / +0.00, chi2_r 1.40; red pair G 1.564, tau 1.16 (database 1.0), rho 1.04,
r0 0.15, shifts -0.00 / -0.00, chi2_r 1.66 (G free 1.511: 1.15). As defined (not swapped): red G
0.629, chi2_r 13.2 + the swap warning. **Next:** (a) Data Selection's tail-ratio G is ~3 % high
for a slowly rotating dye (r ~0.035 left at the tail start; 1.564 vs the fit's 1.511) -- take G
from the rotation-aware reference fit, or start the tail at ~5 rho; (b) R|G is a tail fit by
design (sensitised emission = donor decay feeding the acceptor's: no single-decay IRF model);
its IRF (R|R's at the green pulse) waits for a donor-acceptor kinetic model in the registry;
(c) the dye database's Alexa 647 entry (Molecular Probes handbook, water) has no URL. Burst MLE
also writes its per-detector background rate as `<run>/background` (`background_rates`), which
ndX reads as `Bg_<det>`. `pixi run -e docs docs-plugins` not rerun (others' uncommitted catalogue
edits).

**4. More samples: further measurements through the tuned pipeline (2026-11-04).** Owner: "last
step in the pipeline should be to load more samples, that are processed the same way." Done: step 4
of the hub (`burst_analysis/more_samples.py`, window `gui/more_samples_app.py` + `more_samples.view.json`,
opens once `step_done("mle")`). One `Recipe` captured from what the steps export
(`BurstWorkflowContext.to_payload` minus the measurements, Burst Selection `export_settings`, Burst MLE
`settings_payload` + the IRF arrays, `irf_source`, `shift_calibration`, and `bva_settings` /
`two_cde.settings` / `h2mm.settings_dict` / fusion `settings.to_dict` of the optional steps that
ran); `process_sample` replays it through the steps' own models: `BurstSelectionModel` (`set_setup`,
`import_settings`, `prepare_run(force)`, `run`), `background_tasks.bva_task`/`two_cde_task`,
`fuse_folder`, `MleViewModel.take_bursts` (the hub's hand-off: the sample's own strict background or
the buffer) then the recipe's per-detector `MleSettings` (window, shifts, model) and frozen IRF,
`run_batch`, `export_results`; `H2mmViewModel.compute`. The calibration report and the recipe
(`burst_recipe`, `parameter_table`/`analysis_run`, ids in its parameters) go into each sample's
container; runs registered under the photon dataset (`burst_selection.gui.native.register_runs`, the
former `_register_runs`). `SampleQueue` = the thread + `progress`/`stop` the busy overlay reads; workers
= `burst_selection.api.selection._search_workers` (1 for small files). Headless:
`BurstWorkflow.offline().process_more(paths, recipe)` (spawn: scripts need the main guard). Drops while
step 4 is selected go to it (`receive_photons`). Measured on the demo (`demo.make_more_samples`): by
hand (sample 2 as step 1's measurement, steps 2-3 re-run, MLE window set as tuned) = replay, 580
bursts, mean tau 2.984289746440577 ns, IRF arrays identical (`test_more_samples.py`, 5 tests ~55 s).
**Batch scheduler (owner: "when processing multiple datasets, in batch, max out parallelization").**
One pool of `core_budget()` processes (physical cores - 1, capped by `engine.fit_workers()`;
`engine.fit_pool`, `batch_pool`) runs every sample's `search_task`, `bva_task` and `two_cde_task`;
the burst fit is not in it (since 2026-11-05 `run_batch` fits on threads, `DecayMLE.fit_many`).
`SampleQueue._work` admits samples (threads) up to the budget and while
`sample_memory` (37 B per file byte + 100 MB) of those in flight fits 60 % of free memory;
`share()` = budget - in flight + 1: 1 -> everything after the search is one pool task
(`analyse_task`, its fit on one thread), more -> stages in the thread, the fit on the budget's
threads in the window's process. Replay MLE no longer re-derives the IRF (take_bursts without prepare, the buffer set as
prepare_patterns does, recipe IRF, then `ensure_background` judges the strict selection with it) --
by-hand equality still exact. Memory measured with macOS `proc_pid_rusage` phys_footprint summed
over the process and pool (RSS lies under memory pressure: compressed pages): synthetic bursty PTU
(scratch `memtest.py`: 75 % of photons in 150-photon 1 ms bursts every 4 ms), 2 M photons +0.31 GB,
20 M +3.73 GB (~190 B/photon -- the per-photon cost itself is worth a look: TTTR in the parent and a
search worker, strict-background masks, int32 micro-time copies). Benchmark (scratch `bench.py`:
`process_more(workers=1)` vs default, same pool warmed; 4 extra demo samples from `demo._sample`
seeds 500+13i; `BIG=1` six 2 M-photon synthetic files): 6 demo samples 6.5 -> 2.5 s, 6 x 2 M 22.4 ->
13.6 s (3 in flight, memory), parallel == serial; measured under load average 20-30 from other agents,
so lower bounds -- re-measure on an idle machine. Also found: `MleSession.export_results` parsed a
container path per burst row (2.6 s of 5.5 k bursts, GIL-bound) -> once per measurement (96340cca7).
`plugins/core/batch_analysis` is NOT on this scheduler: its runner restores one template fit object
in the session, fits, records, per item through the action dispatcher -- serial by construction;
parallel needs a fit object per item (separate redesign).
**Calibration once per batch** (owner: "parallel can reduce work, as the calibration must be
reused"): `prepare_calibration` -> `Calibration` (setup, detector settings, recipe IRF, shift
calibration, buffer histograms read once, recipe payload and ids), `publish_calibration` puts it in
one shared-memory block, tasks carry the handle, `calibration_of` reads it once per worker. Audit
(scratch `audit.py`/`saved.py`: cProfile of one sample in the batch, the old module beside the new):
gone per sample -- dye lookups via `references` (15 `get_dye`), `MleViewModel.set_setup` (preview
refit + decay build + `recalibrate_shifts`, 0.14-0.31 s), the outside photons' IRF estimate
(`irf_from_prompt`), the buffer read, recipe hashing: ~0.2 s (demo) / 0.45 s (2 M) of window CPU per
sample. Wall-clock before/after is inside the noise (other agents' load; and see the next point).
Left per sample, sample-dependent: search (incl. its gate check of the file), outside photons + strict
selection, BVA/2CDE/H2MM, fits, writing the report/recipe into its container. Not shared: DecayMLE
objects (2.3 ms per detector and chunk; their background is the sample's). Guard: spy test in
`test_more_samples.py` (3 samples make no calibration call more than 1).
**Fixed 2026-11-04 (see okf/specs/data-workspace.md "The workspace view"):** every container write called `project.analysis.container_changed`
-> `sync_runs` -> `derived_datasets`, which rebuilds a `LinkedDataset` for every node of every
analysis container and hashes its container (`links.file_digest`): 27 digests per write after a few
samples, 43 later -- the cost grows with the batch (quadratic over a batch of N), 0.1-0.3 s per write
here. Now the refresh lists only the changed container and only rows not listed yet, and digests are
cached by (path, size, mtime_ns): a 6-sample batch hashes 12 files instead of 476.
Open: (a) step 4 has no per-sample plot -- the run is in the workspace, ndX opens it; (b) with
few samples in flight the window's process does the MLE preparation and export (GIL; ~1.7 s per
2 M-photon sample): a pool task that prepares and returns the batch configs would remove it, needs
`run_batch` split into prepare / submit (engine); (c) a different `fit_pool(n)` size asked by the
Burst MLE step during a batch (only where physical cores - 1 != logical - 1, i.e. SMT) would drop
the batch's pool -- share one size; (d) Stop abandons a running `analyse_task`, the worker finishes
it; (e) the recipe is captured at Run: a step changed while samples run applies to the next Run.

**Burst MLE lifetimes are written into the fitted run (2026-11-04).** Owner: "the lifetimes are
missing ... all missing after burst mle" + "they should be linked". `MleSession.run_batch` kept
the rows in memory; only **Save results** wrote them, and the pipeline has no such button -- the
owner's DNA13bp_3 container held bursts, 2CDE, background and the calibration report, no MLE.
Now `MleViewModel.run_batch` writes after every finished batch (`_write_results`), and
`core/export.write_mle_container` names the fits as members of the burst run they were fitted
from (`<run>/mle G|G`, `<run>/irf G|G`, `<run>/mle state lifetimes`; `engine.export_results`
addresses `m.pto/<run>` from `bur_files`), derived from that run's burst table, replacing an
earlier fit of the run. ndX's `_burst_frames` merges any burst-grain table whose parent is the
run's burst table, so nothing changed there. Guard:
`burst_mle_analysis/tests/test_lifetimes_in_the_run.py` (two runs, the picked one gets
`Tau (G|G)` / `Tau (R|G)` through `ndxplorer.io.pto_reader.read_run`, the other none, a refit
replaces). Column names stay `Tau (<detector>)` (the existing convention; the owner wrote
`tau_G|G`).

**Burst MLE fit quality: G, the fit window, the IRF threshold, the background, the reference fit
(2026-11-04).** Owner: "the wres look horrible! for the ref sample it must be perfect why does the
bg have a decay shape?" + "inverted burst selection is not buffer, must be stricter". Measured on
DNA13bp_3 + Rh110_thick_1 (RVZMT150, 80 ps bins; scratch harness `mlefix/dump_state.py` = the hub
with the PTU dropped, Rh110 as `reference:G`, optionally G 1.436 applied). **Rule now: background
photons = a strict selection (margins around every burst + local rate at the background level),
never the inverse of the burst selection; the fit background is the buffer, else that strict
selection when its histogram is a background's, else a flat + scatter model of it -- never a
decay** (`MleSession.background_of`; `core/fluorescence/burst/irf_bg.py`:
`strict_background_mask`, `flat_scatter_background`, shared with Burst IRF & Background).
Root causes found, each with Fit23 on Rh110 (tau 4.0 fixed) / on the summed bursts: (1) the setup's
G was 1.000, Data Selection computes 1.436 from Rh110 (`reference_g_factors`) -- not applied in the
harness (it sets `context.samples` directly; in the owner's session it is applied when Data
Selection computes it): Rh110 269 -> 6.1, bursts 27.7 -> 14.6; (2) **DecayMLE scored the bins outside
the fit window as observed zeros** (the model is normalised over every bin it gets): Rh110 6.1 ->
3.6, bursts 14.6 -> 5.9; fixed by `DecayMLESettings.fit_window` (histograms cut at the stop, data
before the start not scored, the window's background), `engine.fit_window`, `ALGORITHM_VERSION` 2;
(3) the IRF thresholds 0.02 cut the deconvolved IRF's tail at 2 % of its peak: Rh110 3.6 -> 1.49,
default now 0; (4) the decay-shaped background (gamma 0.21) had been the second lifetime: with the
flat + scatter background the bursts go 6.2 -> 14.9 -- **Fit23 on the summed FRET decay is the wrong
model**: two lifetimes (1.24 ns 49 % + 3.74 ns, rho 0.6, NNLS diagnostic) give 2.9 and want no IRF
shift. The data points were missing from realistic screenshots only (emtk HostPainter recorded
`markers` and never drew them; emtk f72f77d) and the marker size was the wrong spec field. The
**reference fit** (`extraction.reference_fit`: one amplitude, flats and shifts free, tau fixed,
rho from the dye, the setup's G/l1/l2; shifts from the G-free fit) is shown in the IRF tab status
(chi2_r, ⚠ when the dye asks for another G), the IRF tool's *Reference fit* view and the
calibration report: Rh110 1.45 (G 1.436), 309 (G 1.000; G free 1.428 -> 1.40). Strict selection
on DNA13bp_3: at its own rate (the long gaps give 3.5 kHz) 89 % kept and 75 % fluorescence; at
< 2.6 kHz local rate 3 % of the time, the floor drops to a fifth (0.15 vs 0.75 counts/s/bin: the
non-burst floor is the molecules' afterpulsing) but the prompt still decays -- no stretch is at the
background level, so the model is used (⚠ in the detector line). Simulated (1 kHz flat + scatter,
dim molecules, bursts): strict 80 % of the time, 1.04 kHz, the buffer's shape; outside the bursts
1.81 kHz and a decay. Open: (a) the residual 1.45 on Rh110: the dye's own tail says 4.02 ns, the
database 4.0 (tau free: 1.10) -- a single-molecule Rh110 measurement would also remove the 61 kHz
bulk rate question; (b) the VV rise spike that stays in the two-lifetime diagnostic is the
rotational model (one rho, no hindered rotation): a burst-wise model choice, not an IRF fault;
(c) the strict selection costs ~5-10 s on 20 M photons (memoised per file and IRF); the accept
check bins every detector per tightening step; (d) offer Fit24 (two lifetimes) for the summed
decay preview? Owner decision -- Fit23 stays the burst-wise default.

**Responsiveness after a burst search (2026-11-04).** Owner: "after burst selection the UI is very
unresponsive". Measured on DNA13bp_3.ptu (20 M photons) in the whole shell (`EmtkShellApp` +
`RealisticDriver`, real wgpu painter, cProfile per frame; script pattern: copy the settings dir, drop
the PTU, run the search, then time 60 frames and count the frames a host would draw idle from
`animating()`/`next_frame_in()`): **idle, the shell redrew 20 times a second for good** -- the
watermark's once-a-second refresh asked for a frame every 50 ms while a tool covered it (its sample
never refreshed), and the Console, given no frame callback, polled at 10 Hz. Each of those frames cost
89 ms in Burst Selection (the trace keyed its cache on `_window_indices`, which copied all 20 M macro
times out of tttrlib and ran two float `searchsorted` on them, ~50 ms) and 25 ms in Burst MLE (18 ms of
it the Tools list drawing all ~90 rows). After: idle 20 -> 0.3 frames/s (autosave only), main thread
busy ~100 % -> ~1 %; a Burst Selection frame 89 -> 36 ms, a Burst MLE frame 25 -> 21 ms. Guards:
`test/native_emtk/test_emtk_shell_idle_wake.py`, `burst_selection/tests/test_diagnostic_window.py`
(one macro-time read per window). Open: the Burst Selection trace's line strips still cost ~17 ms a
frame (emtk `_render_line_strip` in Python over ~3000 points, two plots); only paid on input now.

**Burst MLE weighted residuals (2026-11-04).** Under *Decay and fit*, a linked subplot
(`begin_subplots`, `LINK_ALL_X`) draws (data − model)/σ of each fit window, σ = √model (√data where
the model is 0), a zero line, and χ²ᵣ = Σ w.res.² / (bins − free parameters) in its title
(`fit_display.weighted_residuals`, `reduced_chi2`, `DecayCurves.residuals_full` / `chi2r`; `n_free`
from the fixed flags). DNA13bp_3 G|G with the Rh110 IRF, Fit23: χ²ᵣ 29 with a rising VV / dipping VH
residual -- one lifetime does not describe the FRET + donor-only mix (resume item 0 (a)). Test:
`test_emtk_mle_native.py` (the drawn residuals equal the curves'), `test_fit_plot_curves.py`.

**Data Selection roles and calibration (2026-11-04).** Done: *1. Data Selection* is two tables --
the workspace's photon streams on top (a group as one row), and under them one row per **role**
made from the setup (`samples.row_keys`: Measurement, Buffer, then `irf:<colour>` and
`reference:<colour>` per emission colour, `samples.colour_groups`). Workspace rows are dragged onto a
role (drop target via emtk `highlight_attr`, emtk 0.1.43), right-click › Add to / Move to; a file drop
lands on the row under the pointer; names guess the role (`guess_sample_type`, dye names through the
dye database's aliases, mmfdb 878bc29). Only Measurement goes to Burst Selection
(`BurstWorkflowContext.raw_files`); the assignment is `context.samples` and the step's settings, the
workspace dataset gets a `sample` tag (`ChiSurfAPI.tag_dataset`, `dataset.tag` RPC). Calibrations
(`samples.calibrate`, a thread, busy overlay via the step's `job`): buffer `Bg_<det>` kHz; per colour
the reference dye's G (tail ratio, `calculate_g_factor_core`, shared by detectors on the same
channels) and confocal volume (VV x VH cross-correlation in 10 parts, SEM-weighted 3-D Gauss fit,
D from `dyes.get_dye` corrected by `diffusion_at_temperature`), and the IRF's FWHM. G is written to
the setup as computed, in both modes (`apply_all_g`; a G edited by hand afterwards is kept,
`applied_g`/`hand_edited_g`); volumes go to `setup["confocal_volume"][colour]` and
`context.calibration`. The role table holds one number per column (G, V_eff, τ_D, w0, s, cpm, B,
IRF ps, a one-word status; owner rule: key value in the cell, explanations in tooltips, details in
the report). The full record is `calibration_report.build_report` (files + sha256, dye and D
source, fit with standard errors and χ²r, G, buffer, IRF, estimated): `context.calibration_report`
and, once the bursts exist, object `burst_calibration` in each measurement's container
(`write_report` / `read_report`). Burst MLE gets `context.references()` per detector (IRF before dye, a colour
without IRF reads all IRF files; buffer for every detector); its source line names the IRF
measurement and the buffer's `Bg_<det>`; the fit background is the buffer, else the strict background selection (2026-11-04, above).
`context.estimated()` records what was estimated (also in the container provenance). Measured on
the simulated session (`burst_analysis/sample_session.py`, known answer): G 1.150 (1.15), red 0.930 (0.92),
B 1.402 kHz (1.40), green w0 +5 %, z0 -6 %, V_eff +4 % with the true D; tests `test_samples.py`,
`test_data_selection_samples.py`. Open: (a) the header-tag dye inference reads PTU/HT3 header
comments only -- `.pto` provenance and a linked MMFDB sample record are not read yet; (b) the
structure parameter s is the weak part of the volume (~20 %); no triplet term, the fit starts at
2 µs -- check on real Rh110 data (RVZMT150) whether a triplet term is needed; (c) a file dropped
on the window is routed by the row under the pointer at the time the link finishes (`_hover_row`),
not at the drop itself -- a pointer moved away during a slow link lands it by its name; (d) the old
per-file `choices` selector (emtk 0.1.42) is unused here now but kept in emtk.

**Next, in order (2026-11-02, after the detector-name round):**
0. **Burst MLE IRF: what is left** (2026-11-03). Done: gamma is fitted by default; the IRF comes
   per detector from a scatter (buffer- then floor-corrected), else a reference dye
   (`core/fio/reference_dyes.yaml`; since 2026-11-04 deconvolved by the IRF Estimation tool,
   `irf_estimator/core/extraction.py`, see okf/plugins/fluorescence-decay.md -- the exact
   difference D[i] - exp(-dt/tau) D[i-1] is gone), else a skewed Gaussian on the non-burst photons, else (fewer than 500 non-burst
   photons in the gate) the blind estimate from the burst decay (`MleSession.blind_irf`, the IRF
   Estimation tool's engine, trimmed by a skewed Gaussian) (`MleSession.irf_pattern`, `irf_source`).
   Forced on DNA13bp_3 G|G the blind estimate gave 2I* 80, tau 2.85 ns -- lower than Rh110's 87
   because it is taken from the decay it then fits; the owner's order keeps it last. DNA13bp_3.ptu (RVZMT150, binning 4): G|G 2I* 570 (fixed gamma) -> 133 (free) -> 87
   (Rh110 IRF, tau 2.68 ns, gamma 0.23); Rh110 tail 4.02 ns, Alexa647 1.14-1.26 ns (the list says 1.0).
   Measure with the `replay_chain.py` pattern (copy ~/.chisurf/emtk + flr DB to a temp settings dir;
   never let a test hub save into ~/.chisurf). Open: (a) the preview's single lifetime still undershoots
   the far tail (model/data 0.64): FRET + donor-only mix, a two-lifetime preview would show it;
   (b) R|R fits ~3 ns and the sample's raw red tail is 3.4-4 ns in every red channel -- check the
   acceptor dye / red background before blaming the IRF; (c) `reference_tail_lifetime` assumes a flat
   floor, so a period under ~5 tau lifts it (a 16 ns period gave 3.4 ns for 4 ns); (d) done
   2026-11-04: several buffer files are averaged (`pattern_histogram`, counts/s), no longer summed.
0a. **Burst MLE window, binning, background, threshold; hub rail; edits during a job** (2026-11-03).
   Done: the fit window the user sets is fitted as set, also past the detector's gate (`window_bins`;
   unset = `-1, -1` = the gate, and the fields show the edges it falls back to). Before, a window
   past the gate was clamped to it and the green line snapped back. The binning is the setup's
   `tttr_reading.micro_time_binning` (`MleSession.set_definition`); the MLE's Binning field and auto
   pick (`select_binning`) are gone, and a binning change resets a window set in bins. The fit's
   background was the non-burst photons until 2026-11-04 (superseded: buffer, else the strict
   selection, else a flat + scatter model, see the top item). The VV/VH
   IRF thresholds are background levels: taken off every bin, then clipped at zero (`process_irf`;
   default 0 since 2026-11-04). Opt searches them in 0-0.05 only (a
   larger level shaves the IRF into whatever the decay wants). On the synthetic demo, 2I* stays
   below 1 across ~1-4 bins of VH shift, so the Opt test checks the shift's direction, not the bin;
   BH m000 at binning 32: tau 2.0390 -> 2.0408 ns. The demo setup declares binning 2 (what the old
   auto pick chose for it).
   The per-burst lifetime histogram is removed: rebuilt from 15,693 result rows each frame, it took a
   frame from 11 ms to 120 ms (cProfile on DNA13bp_3); `lifetime_rows` is cached, and a frame after the
   fit is now ~22 ms. Hub rail (`chisurf/emtk/tool_hub.py`): its right edge drags its width
   (`rail_width`, saved), below `RAIL_FOLD` it folds to the step icons, and a double click restores it.
   The grip is a window of its own over the edge (`_rail_grip`): inside the rail window its half over
   the tool could not be hit, and the user's drag in the shell did nothing.
   `SnapshotJob` (`chisurf/emtk/jobs.py`) replays the form edits made while a job runs
   (`emtk.view_form.listen_to_edits`) after merging the job's copy back, which used to undo them, in
   every tool. Open: values entered into Burst MLE's own fields while its job runs still go to a
   throw-away copy (they are disabled then); the user saw fields revert in the running shell, but the
   replay (Simple mode, same settings) did not reproduce it beyond the window. If it recurs, record
   which field and whether a job was running.
0b. **Background: estimated with the bursts, one name** (2026-11-03). Done: when the bursts arrive
   Burst Analysis runs the Background step (`_estimate_background` in `burst_analysis/gui/native.py`,
   Simple and Advanced) and stores the per-detector rates in the measurement's analysis container
   (`background` table: Detector, Rate); the window writes into the project containers only
   (`model.in_project`), never beside the photons. Names everywhere: `Bg_G|G` / `Bg_R|G` / `Bg_R|R` (kHz) in
   ndX and Accurate FRET, `B (kHz)` as the per-detector table column. Accurate FRET takes rates and
   subtracts rate x burst duration (`core.subtract_background`, window and CLI); ndX's calibration
   holds them fixed by default. DNA13bp_3.ptu: G|G 1.79, R|G 0.69, R|R 0.43 kHz. Open: the empty
   second container a spawned worker makes (`chisurf-analysis/<worker pid>-*`, from `session_dir()`
   per process); `accurate_fret` and `fret/calibration.py` still name the per-burst count factors
   `Bg_DD`/`Bg_DA`/`Bg_AA` internally (a count, not a rate; not shown to the user).
1. **No HDF5 anywhere** (owner: "no HDF5! csv at most; better deprecate, only an exporter at most").
   Results live in the `.pto` container; loose files only through an explicit exporter, CSV at most.
   Still writing HDF5: `chisurf/core/datastore.py`, `plugins/microscopy/{img_pixel_intensity/gui/view_model,
   imaging_common/base,imaging_emtk/pixel_model,imaging_emtk/pixel_app,imaging_emtk/pixel_checks}.py`,
   ndX `export/hdf5_export.py` + `io/reader.py`. `burst_h2mm.core.export.write_hdf5` is gone (H2MM records
   into the `.pto`; Export writes CSV).
2. **VV / VH instead of par / per** across chisurf, ndX and tttrlib (C++ names too), no legacy support.
3. **Ranges as `a:b`** (not `a-b` / `a–b`): column templates (`S prompt G|G (photons) | 616-3784`),
   messages, parsed text fields. Trap: ndX `--select` is `param:min-max` -- the separator changes too.
4. **Rename leftovers held back** because the lines sit inside other lanes' uncommitted rewrites:
   `core/fio/fluorescence/burst.py`, `burst_fusion/gui/view_model.py`, `burst_bva/tests/test_window_preflight.py`,
   `burst_h2mm/core/export.py` (the `Mean Microtime` loop). Commit them with those lanes' work.
5. **Regenerate** `docs/reference/plugins/*.md` (`pixi run -e docs docs-plugins`),
   `docs/concepts/flrcif_vocabulary.md` (mmfdb `95b58db` renamed the burst columns) and
   `docs/reference/figures.md`; re-capture the channel-definition screenshot (still green/red).
6. **tttrlib rebuild** pending owner OK: `8c606c8c4` (guess_burst_columns, registry defaults G|G/R|G,
   cmd_sm) only takes effect after a build. `StreamingBurstAnalyzer.from_setup` still defaults to
   green/red in C++ (acq overrides it).

Detector names (done 2026-11-02): `G|G` donor, `R|G` FRET acceptor, `R|R` acceptor direct
(`chisurf/core/fluorescence/detector_names.py`; chisurf `22bf897e4`, ndX `3d37421`, mmfdb `95b58db`,
tttrlib `8c606c8c4`). How the commit was cut from a shared tree: compose HEAD + only the rename hunks
(zero-context hunks applied at their HEAD positions, never `git apply --unidiff-zero` of a subset --
skipped hunks shift line numbers and corrupt the file), lint the composed tree against HEAD (F821/F401),
run its tests, then stage the composed blobs with `git update-index --cacheinfo`.

**Owner worklist 2026-11-02 (burst pipeline UX round; verbatim intent, in order of the request):**
- [x] W1 Simple / Advanced mode for the whole pipeline. Simple shows only essential inputs: nothing
  an earlier step already covers (the Detector setup tabs of Burst Selection, Burst MLE, H2MM -- step
  0 covers them); Advanced shows them.
- [x] W2 Burst Selection: no scatter plot; the burst table only in Advanced.
- [x] W3 Rail: a finished step shows a check (bursts selected, ...).
- [x] W4 Burst Fusion and H2MM: Advanced only (hidden by default).
- [x] W5 (BVA / 2CDE heatmaps + pipeline input lines are in `burst_bva/gui/app.py`, `burst_2cde/gui/app.py`: uncommitted, those files carry another lane's lines; headless frames 8-10 ms on 5231 bursts -- the slowness was a polygon per burst marker in the GPU window) BVA and 2CDE: run with defaults in Simple too, but shown only in Advanced; BVA plot as a
  histogram, not circles; BVA / 2CDE UI is very slow -- profile and fix.
- [x] W6 Burst MLE fool-proof: find buffer (background) and scatter (IRF) measurements in the folder
  of the analysed files or its parent; no detector setup unless Advanced; micro-time window always
  runs to 32k although not filled -- check on `/Volumes/USBKEY/TP_20261031_DNA_KHM.sptw/DNA13bp_3.ptu`.
- [x] W7 Burst MLE tables (burst / lifetime): not in Simple, hidden by default in Advanced.
- [x] W8 Fit model selection per detector (fit23, tail fit, fit24, ...); defaults: green fit23
  polarisation-resolved, red tail fit (acceptor sensitised emission), yellow fit23.
- [x] W9 Burst segment MLE == Burst MLE: one step with a "split by H2MM state" checkbox (Advanced).
- [x] W10 Docks not shown are not computed (no cycles for hidden plots).
- [~] W11 (partly: every editable number is a spin box -- emtk default, uncommitted in emtk/view_form.py; every pipeline step drops its own Input table; a two-column n_col layout of H2MM's settings was tried and reverted: emtk sizes number fields by their maximum, so the columns came out ragged) Nicer widget arrangement (H2MM settings column looked ugly); spin boxes for numbers
  (emtk default now: every editable int/float is a spin box -- uncommitted in emtk/view_form.py).
- [x] W12 Finish button once the last mandatory step is done; Finish closes the pipeline after asking.

00. Burst Selection speed (2026-11-02, owner: "faster, chopping and parallel; keep burst photons in
    memory, cache bursts"). Measured on `DNA13bp_3.ptu` (12 M photons, 311 MB) with
    `analyze_request` timed per part (scratch `req_parts.py`: wrap `S.<fn>` with a timer). Before:
    7.5 s, of which the search itself was 0.35 s -- table->rows 1.5, rows->table 1.3, container
    write 3.1 (1.5 of it ptolib's SHA-256 of the linked raw file, only when a container is new).
    **So chopping one file's search was not done: the search is 5 % of the step.**
    Committed: one photon read per pipeline (7 -> 1; open_tttr keyed on the linked raw file, MLE
    takes the shared reading), 4x faster row<->store converters. **Held in `burst_selection/api/
    selection.py` (another lane's uncommitted windows hunks)**: parallel per-file search
    (`_search_workers`, spawn pool, merged in file order, >= 32 MB/file, `CHISURF_BURST_WORKERS`),
    the container made in a thread while the search runs (hash is outside the GIL), the search's
    own table written (`result._table`, popped before pickling); test
    `test/plugins/burst_selection/test_parallel_search.py` (untracked, commit with it). With them:
    2.1 s per file; 4 files 7.4 s sequential / 5.7 s parallel -- 4 concurrent searches take 3.5 s
    each (memory bandwidth), so the laptop is near its limit; the home box should scale further.
    **Round 2 (owner: "the standard pipeline needs to be blazing fast, incl GUI"), committed:**
    measured with scratch `std_pipe.py` (Simple, setup + file in, click `>>`, draw every 16 ms,
    record frames > 100 ms) -- profile slow frames per frame, and **note that cProfile then
    inflates the frames of background threads; re-time without it** (tttrlib releases the GIL:
    a 212 ms read leaves the UI at most 6 ms behind). Found: `>>` never fitted MLE (no
    `run_step`); MLE fitted one job per file (one core); MLE's hand-over ran on the UI thread and
    every job start copied the burst table (0.27 s); Selection's Next read the file on the UI
    thread (`blocked_reason`, in the shared `gui/model.py` -- worked around by the hub's prefetch);
    the run picker re-stat'ed every path prefix and re-read the container header every frame.
    Result: files -> fitted lifetimes 8.8 s -> 6.0 s, worst frame 0.8 s -> ~0.24 s. Open: a
    first cold run of the new `>>` test once ended "Add burst files first" (not reproduced in 6
    runs, incl. cold bytecode; the test prints `mle.job.error` -- suspect an import race of the
    hub's warm-up thread with MLE's job thread); hub start-up ~1.4 s (setup step icon atlas PNG
    decode 0.4-0.7 s + IMP.bff import); the search in the GUI is ~3.2 s vs 2.1 s headless.
    **Round 3 (owner: "go"; "bva, 2cde can work in background sep task while user sets up the
    mle; parallelize"), committed:** BVA/2CDE as tasks of a kept 2-process pool
    (`burst_analysis/gui/background_tasks.py`; the controllers -- another lane's dirty files --
    are fed through their `_future`); container made ahead (`ensure_container`); MLE prep without
    list round trips. Timings vary with the machine's load (load average 24 from other work
    during this round): with the file added and `>>` 2 s later, MLE fitted 3.5-4.6 s,
    BVA done 2.4-3.0 s, 2CDE 4.5-6.6 s after `>>`. Tried and reverted within the round: deferring
    BVA/2CDE until MLE was fitted (MLE ~3.1 s, but the owner wants them parallel). Open: MLE's
    fit pool (all cores) now shares the cores with the two task processes; the hub's warm-up
    starts the 2 task processes at hub creation (also in tests).
    **Round 4 (owner: "continue"), committed:** hub start-up -- first frames 0.7-1.6 s + 0.5 s ->
    0.3 + 0.38 + 0.04 s (scratch `startup.py`: create_app + draw, per-frame times; profile one
    frame with `startup2.py`): manifest walk pruned (`chisurf/emtk/plugins.py`, same 129 ids),
    emtk `icons.preload()` (emtk f5c3027) from the warm-up, warm-up in two stages
    (`WARM_LATER_S`). **Next, each blocked by a file another lane holds:** the search's remaining
    1.15 s in the GUI is spread over `windows_preflight` 0.19 s (`excitation/preflight.py`,
    `measure.py`: cache per reading + record), `tttr.macro_times` fetched 4x (0.1 s, a copy each
    time) and the dT arrays 0.11 s (`selection.py`), the span cumsums 0.16 s (`fio/fluorescence/
    burst.py`). **`>>` right after adding a 300 MB file** still waits for ptolib's SHA-256 of the
    link (1.5 s, scalar C++ at ~200 MB/s, `thirdparty/ptolib/src/ptolib.cpp` `sha256_file`):
    either hardware SHA2 (ARMv8/SHA-NI) there or an `add_link` that takes a caller's digest
    (`hashlib` does it in 0.15 s; `pto._sha256_of_path` already computes and caches it) -- a
    tttrlib rebuild, so it waits for the owner and a build slot on the board.
    **2026-11-02 evening, committed:** (a) CUSUM background: the estimate is the exponential tail
    of the inter-photon gaps (`estimate_background_cps`, above the 90th percentile; the binned
    median quantised to 4.00 kcps); the hint shows the total the search sees (it runs on every
    photon) and each detector's share -- typing one detector's rate is what made "every value >0
    gives no bursts" (DNA13bp_3: 3.53 kcps; green 1.58, red 2.00). Re-derive: scratch
    `cusum_gui.py` (set `algorithm_choice`, not `algorithm` -- the latter keeps the sliding-window
    parameters and the run fails "cusum_sprt does not take L, T, m", silently overwritten by the
    preview status). (b) Count-rate plots in kHz (selection trace, acquisition live + fit page).
    (c) Flicker / misplaced pixels / missing updates: three causes fixed -- emtk `load_atlas` race
    with the hub's warm-up thread (emtk a0e5c34), emtk glyph cache FIFO eviction into a cell the
    frame had placed (now grow to 64 rows, then LRU; emtk 287c7a0), Datasets dock rebuilt on the
    writer's thread (`main_app._watch_containers`). Offscreen GPU idle frames are pixel-identical
    after the first two (scratch `gpu_idle.py`). Open: whether the owner still sees flicker in the
    real window -- ask when (resize, scrolling, a running job) to aim at the host loop next.
    Trap: a scratch script that does work at top level without a `__main__` guard crashes the
    spawned MLE / task workers ("A child process terminated abruptly").
    Tried and reverted: workers returning column arrays instead of rows (no gain). Next: the GUI's
    `_finish` rebuilds a store from the rows (pass the table through, `gui/model.py` is shared);
    `_to_mle` still spends 0.45 s on the UI thread (`set_setup` + `burst_indices`); H2MM is now
    the slowest step (14 s): warm start from the previous run's model + `patience` in Simple.
0. Open (2026-11-02, second round): **uncommitted, shared with another lane -- commit when that lane lands.**
   These carry this round's work but also another lane's uncommitted hunks, so they were not
   committed (committing part of them leaves HEAD inconsistent): H2MM container-only output
   (`burst_h2mm/backend/services.py`, `gui/model.py`, `api/models.py` + `core/export.py`,
   `cli/main.py`, `gui/h2mm.view.json`, its tests incl. `tests/test_container_record.py`, docs
   `guides/h2mm.md`, `guides/19_*`, `guides/34_*`, `reference/plugins/burst_h2mm.md`); the vectorised
   burst summary (`core/fio/fluorescence/burst.py` + `test/core/test_burst_summary_vectorised.py`);
   LUT `channel_mask` in `core/fluorescence/burst/{photons,background}.py`; Record's library-setup
   chooser + PTU header (`acq/gui/record_app.py`, `acq/live/session.py`); Burst Selection caches
   (`burst_selection/gui/model.py`); BVA's Min window length in ms (`burst_bva/gui/app.py` via
   `ScaledParameters`, test typed value 50 ms in `test_emtk_bva_clicks.py`; 2026-11-02). The dT plot stays raw per-photon dT (owner, 2026-11-02: a binned
   mean line and display smoothing were tried and reverted -- "the original interphoton was still best"). All verified: H2MM+MLE suites 278 passed; summary identical
   to the old implementation on sim PIE and BH SPC data.
   **Speed now** (sim 600 s PIE, 12k bursts, scratch `time_steps.py` with `KEEP_SETTINGS`):
   search 2.8 s (28M photons 3.4-3.6 s), BVA 0.3 s, 2CDE 0.5 s, Accurate FRET 1.0 s, MLE batch
   ~3 s, MLE split by state 7.3 s, GS 11.4 s (worst frame 140 ms), H2MM 31.8 s (was 71: dwells
   vectorised, restarts on threads, dwell table vectorised -- the last in uncommitted
   `burst_h2mm/core/export.py`). Next cuts: **H2MM EM** ~27 s (tttrlib EM ~4.4 cores; restarts
   already parallel -- the remaining lever is in tttrlib's EM itself); **GS** fit ~11 s (~400
   likelihood evaluations of 25 ms: analytic gradients would cut them); the container embed of
   the raw PTU (~0.6 s/150 MB, by design).
   **Resolved:** ungated PIE acceptor (proposal now gates `G|G`/`R|G` on prompt + `R|R` on
   delayed; MLE auto IRF/background are taken inside each detector's gate -- `R|G` no longer fits
   to the 32 ns period); the PIE simulator's background is half scatter at the pulse, so the auto
   IRF is right: MLE on the simulated 600 s PIE recording with the proposed setup reads donor
   0.88 / 3.11 ns, acceptor 0.90 / 3.40 ns vs truth 0.9 / 3.3 (scratch `proposal_walk.py`). The
   long lifetime still reads 3-6% low on `G|G`/`R|R` -- probably the gate truncating the tail;
   not investigated.
   Known: H2MM over-fits states on sim data (500k dwells at 3 states); the simulated
   long-lifetime population fits ~6% low (pulse at the period end, rising edge outside the gate).
1. Open: **rate-only PIE burst tables mis-ratio E/S** — the top blocker: 923 of 2980 sm-DNA bursts drop out of the
   Burst Browser at full gates, and every consumer of `guess_burst_columns` (Accurate FRET too) ratios rates over
   different per-stream spans. Measure: `BurstBrowserViewModel().load_folder(".../burstwise_All 0.1000#15/bi4_bur")`
   → `status_text()` "2057 / 2980". Root fix in tttrlib `modules/cli/src/cmd_sm.cpp` (~1436): write
   `S <window> <det> (photons)` counts, which `gated_stream_columns` already prefers. Tried and reverted: reading the
   `-1` stream sentinel as NaN (dropped donor-only bursts; `-1` means zero photons and is read as 0).
2. Open: **ndX send** resolves bare `First File` names against the cwd and drops the returned result (guide 52);
   **native Burst MLE** has no reuse fingerprint / Restart (guide 53); **PDA**: the emtk shell's reader form does not
   scroll (Files unreachable at 1920×1080) and the models' `n_points` reads a residual cache (251000 → 81). Repros
   in known issue "smFRET guide walk", part 2.
3. Open: **not yet walked this way**: `emtk.testing_realistic` + German for guides 11, 14, 46, 52, 58; guide 11 in the
   Qt main window. Guides 01–58 smFRET set otherwise walked (two passes, 2026-10-11). The guide grabbers are all
   native (allow-list empty); a grabber must still set the detector setup explicitly (`guides_26_36.SM_DNA_SETUP`,
   green 0/8, red 1/9) — the existing hub / Burst Selection tests still use 0/1 – 8/9 and pass only because the
   counts coincide.
4b. Held with the shared `burst_selection/api/selection.py` (2026-11-02): the search names its run with
   `burst_container.new_run_name` (other settings -> `run (2)`), committed helper + test in
   `test/core/test_analysis_containers.py`. Until that file lands a re-search with other settings
   still reuses the run name. Not ours, seen in the wide run: `test_emtk_record_embed` expects
   Record's store default `embed`, another lane's uncommitted `record_app.py` makes it `link`.
4a. tttrlib follow-up (2026-11-02): `TTTR::burst_search_cusum_sprt` (modules/spectroscopy/burst/src/
   TTTRBurstSearch.cpp) estimates background_cps=0 as the median rate of 100-photon bins, biased up by
   bursts. ChiSurf now passes a time-binned median (`tttrlib_search.estimate_background_cps`); port the
   same to the C++ when the tttrlib tree is free (it had other lanes' uncommitted work), then drop the
   ChiSurf override.
4. Blocked: **where Accurate FRET reports β from** needs the uncommitted tttrlib `estimated_beta` change; only the arm64 env is
   rebuilt — rebuild pixi (`pixi run build-tttrlib`) before trusting pixi runs of `accurate_fret`.
5. Measure: H2MM *Rates* lists rates below one event in the burst time as bounds (`< 1/T`): sm-DNA T = 3.96 s →
   `< 0.25` 1/s; four-state fit S0→S2/S3, S2→S3, S3→S0/S1 are bounds, S1→S0 = 1.1 1/s the slowest measured.
   Burst Selection marks each burst from its second photon (383 vs `burst_search`'s 382: Max dT rejects the gap
   before the burst) — not a mismatch.
6. Measure: **numbers to re-derive when a burst engine changes** (all on the bundled `bh_spc132_sm_dna` files): Burst Selection
   10 files → 1130 bursts / 1 791 775 photons / 264 806 selected; BVA 1118 of 1130; 2CDE 1118 of 1130; `burst_search`
   on `m000.spc` 223; `bursts.bva(...).dynamic_fraction` 0.423 (m000–m002, min 20 photons); H2MM 1–3 states E 0.029 /
   0.422 / 0.866, 1–4 states 0.029 / 0.218 / 0.612 / 0.879 (`burstwise_All 0.1000#15`, seed 0). Guide 27 snippet
   (`m000`, min 20 photons): 114 bursts, FRET-2CDE 11.96, BVA dynamic fraction 0.368; hub MLE on m000+m001: Fit23 τ
   2.049 ns. BVA on all 10 files 2558 of 2980; background 1.647 / 0.495 kHz; fusion demo 419 bursts (0.9/0.7/0.5 →
   338/297/280); GS default simulation k 2878.9 / 1017.5 s⁻¹, scan bound 8.53 µs; Accurate FRET guide-14 table
   α 0.0800, δ 0.0589, γ 0.6579, β 1.3885.

## Pipeline wall time

Measured 2026-11-05 on `ssh home` (48-core x86_64 Linux, shared: load 35-40, so +-15 % between
runs; the laptop is arm64 macOS -- compare shares, not seconds). DNA13bp_3.ptu (311 MB, 12 M
photons, RVZMT150, Rh110 + Alexa647 references, 21 808 bursts, 3 detectors), headless hub
(`RealisticDriver`, `real_painter=False`: frame times include the Python test painter). Re-derive:
`python -m build_tools.dev_utils.burst_pipeline_bench gui|stages|figure` (docstring; slow test
`test/test_burst_pipeline_bench.py`). Traps: run it on home, never the laptop; copy the data off the
SD card first; an in-process all-thread stack sampler (py-spy needs root on macOS) inflated every
frame ~2x by taking the GIL -- per-frame numbers are from runs without it; symlinked copies of one
measurement are one sample to More samples (it resolves paths).

| Hub step (wall, s) | before | after |
|---|---:|---:|
| shell start | 5.7 | 4.9 |
| hub open (restore_settings 2.5 s, session_menus 2.4 s on the UI thread) | 9.6 | 8.3 |
| data + reference calibration (confocal volume 5.2 s, container hash 3.7 s, both threads) | 16.2 | 12.0 |
| burst search + write | 24.9 | 22.3 |
| Burst MLE ready (references, IRF, strict background) | 63.6 | 44.1 |
| Burst MLE fit (8 processes) | 24.2 | 20.5 |
| **total** | **145** | **113** |

Burst MLE, one strict selection + `fit_many` threads (2026-11-05, home at load 35-45, two
back-to-back pairs of `gui`; the trees: HEAD before / after these two commits, the rest equal):

| Hub step (wall, s) | before (run 1 / 2) | after (run 1 / 2) |
|---|---:|---:|
| search + write | 23.2 / 17.2 | 23.6 / 17.6 |
| Burst MLE ready | 61.9 / 48.5 | 48.1 / 38.3 |
| Burst MLE fit (8 processes -> 8 threads) | 28.3 / 24.1 | 27.2 / 24.9 |
| **total** | **153.0 / 120.9** | **134.6 / 111.4** |
| frames Decay / Inspected / Lifetime table (ms) | 120 to 84 / 147 to 76 / 147 to 81 | 106 to 72 / 94 to 68 / 99 |

| Frame (median, ms) | before | after |
|---|---:|---:|
| Data step | 169 (94*) | 49 (33*) |
| Burst Selection step | 337 | 303 -> 146-179 (cached spans/histograms) |
| Burst MLE, Decay and fit / Inspected burst / Lifetime table | 136 / 157 / 151 | 113 / 99 / 113 |
| More samples step | 56 | 47 |

(* the back-to-back pair under lighter load.) Stage by stage, headless, beside the raw engine call
(cProfiled, so the plugin rows are inflated): TTTR read 0.8 s; raw photon filter + `find_bursts`
1.5 s, `summarize_bursts` 1.8 s vs the plugin search 31.7 s (row serialisation, container +
vocabulary, see item 2 and 6 above; the GUI client's in-process search, rows no longer built,
33.6 -> 5.6-6.3 s cProfiled); MLE background + strict selection 14.0 -> 7.6 s; `run_batch`
17.9 s; per-burst decay histograms of all bursts 0.8 s; fit23 3.0 ms/call vs `fit_many`
0.42 ms/fit; More samples, one sample 40.3 -> 37.9 s. Pool memory (peak RSS): fit worker
0.08-0.13 GB, More samples worker 0.75 GB, GUI process 1.5 GB.

Fixed: `dyes.get_dye` copied the whole dye database per lookup (Data step frame); the merged
registry is kept (`catalog._merged_cached`); the Inspected burst histogram and file name are kept
per (burst, table, photons, windows); the strict background selection looks the intervals up in
the photons (identical mask, 4.1 -> 2.3 s a call); kept process pools (`IdlePool`: fit pool,
BVA/2CDE tasks, imaging reader) let their processes go after 60 s idle and their workers exit with
their parent (91 orphans were found on home); `FIT_WORKER_GB` 1.5 -> 0.75 (measured).

**Copy-work audit (2026-11-05)** (where-to-pick-up item 7). Home at load 15-20, three alternating
back-to-back pairs of `gui` (`CHISURF_FIT_WORKERS=4`); the trees: HEAD b3f72958f (fused pipeline
59a99aa5f and Burst MLE ahead included) as *after*, the same with the audit's seven commits
reverted as *before*. Per-step wall, median (runs):

| Hub step (wall, s) | before | after |
|---|---:|---:|
| shell start | 3.8 (5.2 / 3.6 / 3.8) | 3.5 (5.2 / 3.5 / 3.1) |
| hub open | 6.7 (6.9 / 6.7 / 6.3) | 3.1 (3.9 / 3.1 / 3.0) |
| data + reference calibration | 7.3 (7.0 / 7.3 / 7.3) | 5.1 (5.1 / 4.9 / 6.3) |
| burst search + write (Next) | 10.2 (11.0 / 9.5 / 10.2) | 3.5 (4.5 / 3.5 / 2.8) |
| Burst MLE ready | 31.9 (30.2 / 31.9 / 32.0) | 32.2 (32.2 / 32.3 / 30.2) |
| Burst MLE fit (4 threads) | 32.2 (32.8 / 32.2 / 32.1) | 32.7 (32.7 / 32.8 / 31.8) |
| **total** | **92.4** (94.0 / 92.3 / 92.4) | **80.8** (84.7 / 80.8 / 77.9) |

Frames (median, round 2, ms) unchanged within noise: Data 35 -> 31, Selection 75 -> 68, More
36 -> 25, Burst MLE tabs 55-70 either way. Headless `stages` (one run each) are equal within
noise -- search 4.6 / 4.3, calibration 1.9 / 2.0, MLE background 6.0 / 6.5, run_batch 22.1 /
21.8 s: the audit's gains are the UI thread and the search the pipeline ran twice, not the
engine calls. Isolated: `calibrate` (Rh110 + Alexa647) 1.57 -> 1.20 s and `analyze_file` (fused)
2.26 -> 2.09 s, both **identical** results (every calibration key and curve; the burst table's 43
columns, order, dtypes, values); py-spy: `restore_settings` 7.8 -> 0.9 s, UI-thread `deepcopy`
of setups ~20 s -> 0, `session_menus` 11.9 -> < 3 s a run. Scripts (home `~/perf_bench/tools`):
`ab.sh` (pairs), `calib_equiv.py`, `search_equiv.py` + `cmp_npz.py`, `final.sh` (nohup; the
connection drops), `spy_gui.sh` + `spy.py`/`callers.py`/`kids.py` (py-spy attribution).

**UI-thread hot spots (2026-11-05).** Home at load 9-16 (another lane's fit campaign beside it),
`CHISURF_FIT_WORKERS=4`, tttrlib with the fused pipeline (`~/bp/site_lto`, frozen as
`~/perf_bench/ui/tttr_site`); trees built from the working tree with only this round's hunks
reversed (`patch -R`), emtk 0.1.47 vs 0.1.48. **Trap:** the audit's 80.8 s ran on home's
`work/t4l_vm/tttr_site` tttrlib, which has no `BurstPipeline`/`StrictBackground` -- every fused
call site silently took the Python path; and the tree between 59a99aa5f and the `in_burst` fix
failed Burst MLE's preparation in fused mode (`UnboundLocalError`, the job's error is not printed
by the bench: wrap `SnapshotJob.poll`), so its "mle fit" of 0.2 s fitted nothing. Three
alternating pairs of `gui`, median (runs):

| Hub step (wall, s) | before | after |
|---|---:|---:|
| shell start | 2.7 (2.7 / 2.7 / 2.8) | 2.5 (2.2 / 2.5 / 2.6) |
| hub open | 2.3 (2.3 / 2.2 / 2.5) | 1.5 (1.5 / 1.5 / 1.6) |
| data + reference calibration | 4.4 (4.4 / 4.3 / 5.3) | 4.5 (4.0 / 4.5 / 5.4) |
| burst search + write (Next) | 2.2 (2.2 / 1.9 / 2.4) | 1.9 (1.9 / 1.7 / 2.0) |
| Burst MLE ready | 110.6 (107.3 / 110.6 / 114.2) | 102.3 (96.1 / 102.3 / 109.0) |
| Burst MLE fit (4 threads) | 25.8 (25.5 / 25.8 / 27.1) | 26.9 (25.5 / 27.4 / 26.9) |
| **total** | **148.1** (145.0 / 148.1 / 155.0) | **140.5** (131.7 / 140.5 / 148.1) |
| frame setup / data / selection / more (ms) | 25.0 / 29.9 / 52.2 / 22.3 | 20.7 / 29.8 / 49.2 / 20.0 |
| frame mle / decay / inspect / results (ms) | 48.3 / 50.9 / 44.0 / 45.2 | 46.9 / 46.0 / 37.1 / 41.8 |

Idle shell frames (Burst Analysis hub on its setup step, 300 frames, test painter,
`~/perf_bench/ui/ui_idle.py`, alternating): median 22.5-24.7 -> 18.4-20.0 ms; py-spy over the
same run: `ShellRibbon.tabs` 0.45 -> 0.03 s, `ShellRibbon.draw` 1.73 -> 0.63, `DataDocks._form`
1.43 -> 0.92, emtk `tr` 2.05 -> 0.50 (catalogue parses `_load` 1.83 -> 0.35), `colour_bytes`
1.17 -> 0.19, the whole shell draw 11.8 -> 8.3 s. One py-spy `gui` run each (a run, UI thread): `MleViewModel.__copy__` 5.0 -> 0.6 s, `ShellRibbon.tabs` 5.3 -> 0.07, `ShellRibbon.draw` 15.4 -> 7.7, `DataDocks._form` 8.3 -> 7.5, emtk `tr` 7.1 -> 4.4, `colour_bytes` 9.1 -> 2.9, Burst Background's `_strict_selection` 4.7 -> 1.1 (native, GIL released). Per call: `copy.copy(MleViewModel)` with 65 k
rows 3.7-4.1 s -> < 1 ms (`copy_bench.py`); Burst Background's strict selection on DNA13bp_3
2.37 -> 0.80-0.85 s, same kept photons and seconds, rate scale within 5e-11
(`strict_rates_equiv.py`). Scripts: home `~/perf_bench/ui/` (`uispy.sh`, `seq.sh`, `ab_ui.sh`,
`abtable.py`, `idle_ab.sh`, `hot.py`/`up.py`/`kids2.py` py-spy attribution, `trsite/` counts
`emtk.i18n` calls per process -- the GUI process ends in `os._exit`, so it dumps every 5 s).
**Burst MLE ready is now the run** (~100 s): the reference-dye IRF (`irf_from_reference`:
`richardson_lucy`, `reference_rotation`'s search over FFT convolutions (a fit since 2026-12-28), ~20 s of the job
thread a hand-over, taken in `take_ahead` and again in `take_bursts`), then the strict selection's
accept loop (`StrictBackground.keep_at`, 3-5 s).

## Overview

The `burst/` group covers the confocal single-molecule FRET (smFRET) burst workflow: bursts are selected from Time-Tagged Time-Resolved (TTTR) photon streams, background is estimated, and each burst yields FRET, variance, lifetime and correlation observables that a browser inspects. This pipeline is the subject of [PRD-04](/prds/prd-04.md) (burst pipeline).

> **Qt tools retired (2026-10-11).** `burst_selection` and `burst_mle_analysis` are emtk apps over Qt-free models and engines
> (`gui/native.py`, `gui/model.py`, `engine.py`); the Qt `BurstSelectionTool`, `MLELifetimeAnalysisWizard`, their `wizard.py`
> launchers and the hosted emtk shells are gone. Sections below that describe docks, toolbars, `QMainWindow` embedding or
> `BurstSelectionTool._setup_viewport_toolbar` describe the retired tools; the live behaviour is in each plugin's
> emtk app and its tests.

| Plugin dir | Display name | What it does |
|---|---|---|
| `burst_analysis` | Burst Analysis | Integrated burst workflow bundling selection, BVA, MLE, browser and background estimation in one navigation-shell window. Also ships a Qt-free `api/workflow.py` facade (`BurstWorkflow`) for non-programmers. |
| `alex_suite` | ALEX Suite | The old ALEX-Suite program's workflow as one native pipeline walked with **Next** (`gui/native.py`, `AlexHubApp` = Burst Analysis's hub with ALEX's steps): 1. Setup, 2. Files (with a seeded µs-ALEX **demo** measurement, `demo.py`), 3. Alternation (optional; µs-ALEX is detected and folded into the micro-time **on arrival**, `gui/alternation_model.py`, and the container plus the detected setup "ALEX Suite (auto)" go to every later step), 4. Burst search (Next runs it), 5. Background (on arrival), 6. Accurate FRET (Next calibrates), 7. E–S histogram (ndX, E against S); side tools Burst properties, Titration, BVA, ALEX-Suite CSV export (`gui/export_model.py`). Same `.pto` output as Burst Analysis. |
| `burst_selection` | Burst Selection | Selects photon bursts from TTTR data and computes per-burst FRET indicators. |
| `burst_background` | Burst Background Estimation | Estimates detector background rates from TTTR burst data. |
| `burst_fusion` | Burst Fusion | **Optional** step after selection: merges the bursts one molecule produced — a passage the count-rate search cut into fragments — into single bursts, using the recurrence same-molecule probability, and writes them as a new burst folder the later steps then read. |
| `burst_analysis` (IRF/bg step) | — | Extracts a per-detector IRF **and** background rate from the **non-burst** photons of a measurement, via `BurstWorkflow.estimate_irf_background` / `Bursts.irf_background` (core: `chisurf/core/fluorescence/burst/irf_bg.py`). |
| `accurate_fret` | Accurate FRET | Determines the Hellenkamp correction factors (α leakage, δ direct excitation, γ detection/QY, β excitation-flux) **from the measurement itself**: a Gaussian mixture over the stoichiometry finds the donor-only, acceptor-only and FRET populations, the light path supplies the priors, and the static FRET line adds a lifetime route that identifies γ from a single population (and without ALEX). Reports accurate E/S/R with propagated errors and the E–S / E–τ plots. |
| `burst_bva` | BVA | Burst Variance Analysis — tests whether FRET-efficiency spread exceeds shot-noise (dynamics detection). |
| `burst_2cde` | 2CDE | FRET-2CDE / ALEX-2CDE per-burst dynamics feature (Tomov et al. 2012) — kernel-density estimate of two photon streams flags within-burst kinetics and acceptor blinking. |
| `burst_h2mm` | H2MM | Photon-by-photon Hidden Markov Model — resolves sub-burst FRET-state dynamics on the microsecond scale via a self-contained numba engine, with BIC/ICL state selection and Viterbi dwell/transition analysis. |
| `burst_gs` | Photon-by-photon kinetics | Gopich-Szabo continuous-time maximum likelihood — fits a **rate matrix** (s^-1) and per-state FRET efficiencies directly to photon arrival times and colours, with no tick convention. Any number of colours (so genuine 3-colour FRET), a transition-state scan that bounds the transition-path time, Viterbi decoding, and an on-request cross-check against the discrete-time `burst_h2mm` engine. |
| `burst_ebfret` | ebFRET | A plain port of the original ebFRET GUI and analysis (emtk window, declared controls, backend-run empirical-Bayes Gaussian HMM for **binned** donor/acceptor FRET traces; session/raw/SF-Tracer/SMD formats, summary/trace/SMD export). The complement to the photon-by-photon `burst_h2mm`. See [burst-ebfret](burst-ebfret.md). |
| `burst_mle_analysis` | Burst MLE | Maximum-likelihood (2I*) fluorescence-lifetime analysis of single-molecule bursts, via the shared tttrlib MLE decay-model harness (`chisurf/core/fluorescence/mle/`). |
| `burst_fcs_correlator` | Burst-wise FCS | Computes correlation functions per burst from Burst-ID (`.bst`)/BUR files. |
| `burst_browser` | Burst Browser | Inspects burstwise analysis tables and plots. |
| `bid_to_analysis` | BID→Analysis | Converts Seidel-style BID (Burst ID) files into a burstwise analysis folder (BUR/Info/MTI, optional HDF5/SL5) that ChiSurf and companion tools consume. |

**Calibration speed is a seeding problem, not a fitting one.** `auto_calibrate`
spent 2.2 of its 2.7 seconds (7 358 bursts) in the k-means that *seeds* its 1-D
Gaussian mixture, because `chisurf/core/ml/cluster/_kmeans.py` was written as
element-at-a-time loops for a JIT that was never applied. Vectorised in plain
NumPy it is 0.435 s with identical factors; the old loops survive as the oracle
in `test/ml/test_kmeans_vectorisation.py`. If a calibration feels slow again,
profile before optimising the fit — the EM is 0.35 s of it.

**Where the calibration does *not* belong: `IMP.bff`.** It is burst statistics
over an E-S table (a mixture fit, the `1/S = Ω + Σ·E` regression, bootstrap
resampling) with no structure, no dye model and no IMP object in it; `bff` is
the FRET/labeling *structural* layer. Moving it there would put a routine every
burst analysis needs behind an IMP build not every user has — the missing
`IMP.bff.fret` that broke `fret_docking` at startup is the standing example.
The light-path prior is the one piece with an optics model behind it, and it
already lives in its own plugin and is passed in as `lightpath=`.

**The background estimator's fit window is explicit.** The tail fit takes
`tail_range_ms` — a window in milliseconds with both edges — rather than only a
lower fraction of the range. The fraction rule seeds it and nothing more,
because an unbounded window fits the sparse far tail: on the ALEX calibration
measurement the shipped default returned a background of exactly 0.00 kHz for
one detector ([known-issues](/references/known-issues.md)). In the GUI the window
is two log-scaled sliders and a draggable band on the inter-photon-time plot,
coupled both ways.

**The MCS trace is a count rate, and it starts where the window does.** Two
defects sat on top of each other. The y axis was labelled "Intensity" with no
unit under a plot titled "Count rate display" — and it was neither: it plotted
*counts per bin*, so halving the bin width halved every peak and no threshold
could be quoted against it. It is now a rate in Hz with `units="Hz"` on the
axis, so pyqtgraph applies the SI prefix itself and the label reads kHz. And
`get_intensity_trace` bins from macro time **zero of the file** rather than from
the first photon it is handed, so a ten-second window at 65 s came back as a
75-second trace with 260 000 empty leading bins — the flat line from 0 to 65 s,
*and* the whole decimation budget spent on zeros. `_trace_rate_hz` drops them
and shifts the time axis by exactly as many: 40 001 points instead of 300 001,
spanning the 65–75 s asked for.

**The visible-window control lives in a toolbar, not a dock.** It governs what
every dock draws — the trace, the dT plot, the filter view, the decay — so
inside one of them it read as that dock's own setting. It is now a second
toolbar row across the top of the window
(`BurstSelectionTool._setup_viewport_toolbar`, compact single-line layout); the
Display panel keeps the two photon-index boxes for typing an exact range.

**The burst-search diagnostics draw a time window — and are *computed* over
one.** Arriving at the step used to run a full burst search synchronously on the
GUI thread: 4.5 s for a 20 M-photon container, no progress bar, and then Next ran
the same search again through the threaded path. Entering a step is not asking
for a search. `_update_selected_files(..., preview=True)` now shows a cached
table if there is one and searches nothing; the search belongs to ▶ Run and to
Next, which already run it off the GUI thread behind `ChiSurfProgress` and skip
an identical repeat by fingerprint. The diagnostics that remain are filtered
over the **visible window only** (`load_diagnostics(window_s=, window_start_s=,
tttr=)`), and the already-open file is passed back so moving the slider costs a
filter pass rather than a re-read.

| entering the step, 20 M photons | before | after |
|---|---|---|
| full analysis | 4.49 s | not run |
| diagnostics | 0.95 s | 0.41 s |
| **total** | **5.44 s** | **0.41 s** |

Moving the window afterwards is ~25 ms. **The invariant that makes the slicing
safe:** the returned arrays keep their *full length* — photons outside the
window are merely unselected — because the burst start/stop pairs, the per-file
offsets and the timeline the slider is drawn on are all global photon indices,
and a shortened array moves every one of them silently. Pinned by
`tests/test_diagnostic_window.py` and `tests/test_preview_does_not_search.py`.

**A container holds several searches, and only some of them are usable.** A
burst search run before the detector definitions reach the step writes a table
with **no per-detector split at all** — nine columns of burst geometry and
nothing that can be called I_DD. Taking simply the newest run therefore handed
accurate FRET a table it could only reject, reported as "the donor channel
(I_DD) column is not mapped", which reads like a mapping bug and is really the
wrong run. `burst_sources()` now picks the newest run whose columns actually map
(`chisurf.core.fluorescence.burst.table.maps_fret_channels`, memoised on the
container's stat) and falls back to the newest only if none do; it logs which
run it passed over and why. Accurate FRET separately distinguishes "I could not
guess these names" from "these numbers are not in this table" — telling someone
to hand-map a column that does not exist sends them through a combo box that
cannot contain the answer.

`accurate_fret` is the user-facing face of the [FRET-calibration reference](/references/fret-calibration.md). Its algorithms (population finding, the self-consistent factor iteration, the optics-prior posterior, error propagation, species-specific gamma) are tttrlib's `auto_calibrate`/`accurate_fret` since 2026-09-23; its Qt-free ChiSurf layers are `chisurf/core/fluorescence/fret/accurate.py` (the `CalibrationParameters` plumbing around `tttrlib.auto_calibrate`) and `chisurf/core/fluorescence/fret/lines.py` (analytic static/dynamic FRET lines, model-free so calibration does not need a fit object). The plugin adds the AutoForm view, a burst-table reader with column auto-mapping, a live bridge to an open ndX window in both directions, `csc accurate-fret`, and the `accurate_fret.calibrate{,_file}` RPC methods. **Which route determines γ is itself a diagnostic**: the E-S population fit and the FRET line are independent, so their disagreement means either sub-burst dynamics or a wrong τ_D(0) — the tool reports both numbers rather than one.

`burst_mle_analysis` offers registered Fit23/24/25 models per burst per detector by Poisson maximum likelihood. The estimator itself is tttrlib's C++ `Fit23` (the Maus-2001 `2I*` MLE); ChiSurf wraps it through one Qt-free seam, `chisurf/core/fluorescence/mle/` (`DecayMLE`, `DecayMLESettings`, `DecayMLEResult`, `assemble_vv_vh`), rather than reconstructing the raw `tttrlib.Fit23` in every consumer. The batch worker (`_mp_worker.py`), the wizard's batch pass, and the image-MLE plugins (`microscopy/img_pixel_mle`, `microscopy/sm_image_mle`) all fit through this harness. See the [fitting subsystem](/subsystems/fitting.md) for the harness and the complementary in-core `noise_model="poisson"` (`2I*`) objective now available to the ordinary TCSPC decay fits.

The native and embedded emtk panels expose the same validated model selector and editable AutoForm parameter table. Fit25 candidate lifetimes remain fixed inputs, with a separate winning index; each model's starts/fixed flags survive save/load. Fit26/reference-pattern and array-input models are explicitly unavailable in this workflow. Completed native batch results retain their original schema after selection changes. Both readers carry the full portable definition to the canonical LUT/shift seam; explicit clock overrides are ps/ns, applied once. The generated Demo writes real PTU/BUR inputs (seed20261008,16×1000photons,2ns input) into the settings cache and waits for the user's Auto/Fit actions. Model/source acceptance preserves measured Fit23 hashes and reviewed before/after inventory.

The `MLELifetimeAnalysisWizard` is a QMainWindow, but the `burst_analysis` shell embeds it by `takeCentralWidget()`-ing the wizard and hosting only that central widget — an embedded QMainWindow swallows clicks on native macOS, so the shell embeds the plain content and keeps the wizard object as the workflow's `"mle"` logic panel (it owns all fit state and widget references; `central._mle_wizard` back-refers to it). **Lifetime invariant:** the wizard is re-parented onto that extracted central widget as a plain hidden child (`_burst_mle` does `wizard.setParent(central, Qt.Widget)` + `hide()`), so wizard and content share one branch and one lifetime. This is load-bearing: the wizard's fit buttons live under `central` and are wired to `wizard` slots, so if the wizard were left in a separate branch (e.g. parented to the workflow window) a window/child cleanup could destroy it while the buttons survived — a later click would then fire a slot on a deleted C++ object (`wrapped C/C++ object … has been deleted`). It must be reparented as `Qt.Widget`, not `Qt.Window`: a `Qt.Window` reparent stays a top-level window that macOS actually shows — an empty little traffic-light window floating over the panel, whose close deletes the wizard and re-triggers the crash. A hidden non-window child never renders (so no QMainWindow-as-child click-swallow) and is not a closeable window. Pinned by `test_mle_wizard_shares_lifetime_with_embedded_widget`.

**Action toolbar.** The eight fit-page actions (Run, ⚡ Auto-optimize, ✨ Auto IRF/BG, the IRF-model combo, 📁 IRF & Background…, 🎯 Optimize + iteration count, 💾 Save) live in one action bar across the **top of the whole Burst-MLE page** — above the controls|plots splitter (`_build_parameters_tab` stacks `[toolbar, splitter]` in a QVBoxLayout), so it spans the full panel width. It is a plain `QFrame` embedded as a widget, not `addToolBar()` (a QMainWindow toolbar would not render in the embedded workflow, which hosts only the central widget), and uses the shared `FlowLayout` so the buttons wrap to another row when the panel is narrow instead of hiding overflow behind a `»` menu. It must sit above the splitter, not inside the narrow left controls column, or the embedded dock clips the wrapped rows and covers the buttons. Pinned by `test_action_buttons_live_in_the_top_toolbar`.

**Polarisation corrections (G factor / l1 / l2).** These per-detector calibration constants live on the detector definition (`channel_definer.detectors[det]`, edited in the setup/Channels step) and feed the fit's anisotropy. The fit page shows them **read-only** for the current detector (the "Shift · scatter · G/l1/l2" section, refreshed on each detector switch), since the Detector Definition tab is hidden in the embedded workflow. They are deliberately not part of the wizard's transient per-detector UI-state cache: `_ensure_channel_state(det)` seeds them from that detector's own definition (not the *current* detector) and `_apply_ui_state` does not write them back — the definition is the single source read live via the getters. Restoring them through the setters (which poke the definition's table cells by row/column) previously mis-targeted the cells and **swapped one detector's l1/l2 onto another** on repeated switches, so the fit silently used the wrong corrections. Pinned by `test_fit_page_displays_per_detector_g_factor_l1_l2`.

`burst_h2mm` follows the client-server standard: a Qt-free numba engine (`core/h2mm.py` — cached `A^Δt` and transition-count `ρ` tensors, scaled forward-backward, Baum-Welch EM, Viterbi+ICL) under a database-free RPC service (`burst_h2mm.jobs.compute`) with a thin `H2mmClient` GUI, and it embeds as step 6 of the `burst_analysis` shell, inheriting the burst folder and channel definitions from the shared workflow context. The engine, criterion, scan `patience`, and (optional) trained surrogate are selectable from the GUI settings tab, the `h2mm compute` CLI (`--engine`/`--surrogate`/`--patience`/`--refine-iters`), and the API. The GUI runs the fit **off the UI thread** (a `QThreadPool` `Worker`) behind an `EnhancedProgressDialog` with a computed **ETA** and a Cancel button, and the model-selection + FRET plots **update live** after each state-count fit (a `progress(done, total, fits)` callback threaded through `analyze`/`scan_states`/`run_analysis`); the GUI defaults to the fastest method (`em-float32`) with early-stop (`patience=1`) on. To make the engine's `parallel=True` kernels actually use the CPU, the shipped thread settings now default `numba_num_threads: "auto"` (resolved to CPU-cores − 1 in `env_bootstrap`, with MKL/OMP kept at 1 to avoid oversubscription) — previously pinned to `"1"`, which ran the whole engine single-threaded in-app. Each run is recorded in each measurement's `.pto` container as tables of its run (`h2mm` per burst, `h2mm dwells`, `h2mm states` per photon, `h2mm state decays`; no HDF5, nothing beside the data); **Export** (or the CLI's `--output`) writes the same as CSV on request: `h2mm_result.json` (model + scan), a **per-photon** `h2mm_photons.csv` (Viterbi `State`, macro/micro time, channel, stream) and a **per-burst** `h2mm_bursts.csv` — plain numeric tables (time column `Mean Macro Time (s)`) that open directly in **ndxplorer** via its CSV/MFD-HDF5 readers (`core/export.py`, `core/photons.py::PhotonMeta`). The per-burst table carries the MFD column names ndX keys its **FRET-line** plot on — `Mean Microtime (G|G)` (its FRET-line X axis: the per-burst mean donor micro time in ns, an IRF-uncorrected lifetime proxy, computed from the run's `MeasDesc_Resolution`), `Proximity ratio` (its default Y axis) and a measured `FRET efficiency` — built from the donor/acceptor role stream groups (divisor-aware) alongside the H2MM `Dominant State` / `Number of Transitions` for colouring, so an ndX-loaded run lands on the E-vs-donor-lifetime FRET line with no remapping. A **per-dwell** `h2mm_dwells.csv` (`build_dwell_table`) is also written — one row per Viterbi dwell (`State`, `Number of Photons`, `Dwell Time (ms)`, measured E/S, `Mean Microtime (<name>)`, and an `Is Edge` flag for burst-boundary dwells) — because **dwell filtering** (min photons, drop burst-edge dwells, select by state/duration) is done downstream in ndX, which filters rows, so the dwell must be a first-class exported unit. Theory lives in [`docs/concepts/h2mm.md`](../../docs/concepts/h2mm.md) and usage in
[`docs/guides/h2mm.md`](../../docs/guides/h2mm.md); the plugin ships its examples **inside the package** at `burst_h2mm/examples/` — `H2MM_01_Simulated_smFRET.ipynb` (end-to-end: simulate smFRET with `tttrlib` → fit → compare engines → export ndX tables) and `generate_example_data.py` (writes a real, loadable Photon-HDF5 + `.bur` example dataset, runnable via `python -m …burst_h2mm.examples.generate_example_data`).

The **Results panel** is a burstH2MM-style dashboard (`gui/tool.py`, pyqtgraph). Each of its seven plots is an **independent dock** in the tool's dock area (not a single fixed `GraphicsLayoutWidget` grid), so every plot can be resized, tabbed, maximised or dragged into any split arrangement; the docks arrive in a default two-column layout (`_build_plot_docks` + `_apply_default_plot_layout` via `DockArea.set_layout_state`) that mirrors the familiar dashboard, and the user's rearrangement persists via `_save_dock_layout`/`_restore_dock_layout` (BVA-style, applied **synchronously in `__init__`** — never on `showEvent`, which fought the embedded navigation lifecycle and could leave a deleted plot widget registered, crashing a later show; `DockArea.showTab` / its context menu additionally prune any C/C++-deleted page via `_is_deleted`). The plots are: a dwell **E histogram** — or a dwell **E–S scatter** when an acceptor-excitation stream is defined — the **transition-density plot** (E before vs E after), **BIC/ICL model selection**, per-state **dwell-time distributions**, per-state **fluorescence-decay** (nanotime, micro-time by Viterbi state), a **transition-rate matrix** heatmap (`ana.trans_rates`, 1/s, per-cell value labels), and an interactive per-burst **Viterbi state-path** viewer (◀/▶ + spinbox, "dynamic bursts only" filter; photons coloured by state, marker shape by stream). The dwell FRET panel also carries **transition-rate arrows** between state nodes (burstH2MM `trans_arrow_ES`; width ∝ rate — on the E–S nodes, or a kinetic scheme above the E histogram in 2-colour mode). It is fed by `core/analysis.py`, which decodes the Viterbi path once (`H2mmAnalysis.path`) and returns a `dwells: list[Dwell]` carrying each dwell's *measured* E/S (from photon counts, not the model emission matrix). An **optional third "Acceptor (Aex)" stream** (channels-tab combo, defaulting to the PIE `R|R` detector) turns on µsALEX/PIE **stoichiometry** `S = (D+A)/(D+A+A_ex)` via `state_stoichiometry()` (per-state, and per-dwell measured); with only two streams the analysis degrades cleanly to FRET-E only (`S = NaN`, `H2mmResult.has_alex=False`). Every panel except the nanotime decay renders without per-photon metadata, so results loaded without `bundle.meta` still plot. The same figures are reproduced on tttrlib's own C++ H2MM engine in the tttrlib tutorial `examples/single_molecule/plot_h2mm_analysis.py` (`simulate_bursts` → BIC state-count scan → `viterbi_path` → dwell/transition extraction).

**Dwell times are censored at burst edges.** A dwell touching its burst's first or last photon did not end — the burst did — so its duration is a lower bound set by the photon selection. `Dwell.is_edge` records that once, where the burst bounds are; `H2mmAnalysis.dwell_time_arrays()` returns only complete dwells (the histogram's input, `include_edges=True` for the raw view), the per-dwell export reports the same flag as `Is Edge` rather than recomputing it, and a state with no complete dwell is named in the plot title instead of silently missing from the legend — a state slower than a burst has *only* censored dwells, so plotting them draws the burst-duration distribution under the name "dwell time". The dwell grain also has a consumer now: the toolbar's 🔬 opens that same table in ndX (`open_dwells_in_ndx`), instead of leaving `h2mm_dwells.csv` to be opened by hand.

**Decoding is a separate choice from fitting, and Viterbi answers a different question.** Viterbi maximises the probability of a whole state *sequence*; an occupancy, a per-state decay or a per-state FCS curve instead asks how the photons *distribute* over the states, and the argmax answers that with a bias that does not average out — every photon of an ambiguous burst resolves the same way, so γ = (0.7, 0.3) is reported as 100/0 and well-separated states inflate while ambiguous ones vanish (on simulated 75/25 data with overlapping E: Viterbi 0.789/0.211 against a truth of 0.713/0.287). `H2mmSettings.decoder` selects `viterbi` (default), `jitter` (draw each photon from its own posterior γ) or `ffbs` (forward filtering/backward sampling — draw a whole trajectory from `P(path|data)`), exposed in the GUI beside the engine, as `--decoder`/`--decoder-seed` on the CLI, and through `analyze(..., decoder=, decoder_seed=)`. The kernels are tttrlib's (`H2MM::posterior` / `sample_states` / `sample_paths`, added for this); the numba engine has EM and Viterbi only, so the sampling decoders **raise** there rather than silently substituting the biased answer they exist to avoid. Two invariants hold whichever decoder runs: `H2mmAnalysis.posterior_populations` reports the **unbiased** occupancy (the γ column means) alongside the counted `populations`, and **dwell statistics never come from a marginal draw** — `jitter`'s independent per-photon draws shatter a solid dwell into single photons, so dwells and transitions are derived from a Viterbi path and `dwell_decoder` records that (`ffbs` keeps its own, since a joint draw preserves the temporal correlation). The draws are keyed by `(seed, draw, photon index)`, so an assignment is reproducible and independent of thread count.

**The assignment can be written back into the photon stream** (`core/state_tttr.py`, `H2mmSettings.write_state_tttr`), so downstream tools need no H2MM-aware plumbing: `<stem>_h2mm_states.ptu` carries the complete measurement with each photon's routing channel replaced by the id of its `(stream, state)` pair — a per-state decay or FCS is then an ordinary `Channel` selection — and `<stem>_h2mm_states.msgpack` is tttrlib's `H2mmStateSidecar`, the per-photon state array plus the model, decoder, seed and channel map, leaving the source untouched and carrying no id budget. Both derive from the same array and select the same photons; a test asserts that. The id layout is tttrlib's (`H2mmChannelMap::allocate`) rather than re-implemented: the source channels are **compacted** to `0..k-1` and the states allocated densely after, which is what keeps a split inside a narrow record field (detectors at 1/12/30 with two states land in `0..6` instead of needing ids to 30) — so **no original channel id survives a split** and consumers must read the map. Photons no decoder saw (outside every burst, or matching no stream) keep the compressed form of their own channel, so afterwards those ids hold only background, not the total. PTU is the assumed target: its records carry six channel bits, and narrower containers truncate an out-of-range id silently. Covered by `tests/test_state_decoding.py`.

Further burstH2MM capabilities are ported. (a) **Bootstrap uncertainty** — an on-demand "± Uncertainty" toolbar action (`bootstrap_uncertainty`, background Worker) resamples bursts with replacement (`_subset_bursts` rebuilds a `BurstPhotons` from the CSR arrays), refits, label-aligns replicates by sorting states on E, and overlays per-state E/S percentile error bars on the E–S scatter. (a′) **Profile-likelihood uncertainty** — a "📈 LL scan" action (`profile_likelihood`) sweeps each state's E (and S) with the other parameters fixed and recomputes the fixed-model forward log-likelihood (`fixed_loglik` = one EM map, no update), reading the CI where the deviance `2·(logLmax−logL)` crosses χ²₁ (3.84 → 95 %); a `LikelihoodScanDialog` plots the deviance-vs-parameter curves with MLE/threshold markers and the bootstrap CI overlaid — the two disagree on *unidentifiable* (flat-profile) states, which is the useful signal. (b) **Nanotime divisors** (`H2mmSettings.divisors`, "Nanotime divisors" spinbox) — `bursts_from_dataframe(..., divisors=N)` splits each base stream into N micro-time quantile bins (contiguous per-base blocks, `stream_index // N` = role) so the HMM uses fluorescence lifetime and can separate states that share an apparent E but differ in τ. To support divisors the FRET/stoichiometry/measured-E-S helpers are **role-group aware** (a role is a set of stream indices), and `analyze(..., divisors)` derives and stores the donor/acceptor/Aex stream blocks on `H2mmAnalysis`. (c) **ndxplorer FRET-line export** — rather than an in-plugin E–τ plot (redundant with ndX's own static/dynamic FRET-line plot), the per-burst export (`core/export.py::build_tables`) carries the MFD column names ndX auto-selects — `Mean Microtime (G|G)` (mean donor micro time in ns, an IRF-uncorrected donor-lifetime proxy, the FRET-line X axis) and `FRET efficiency` / `Proximity ratio` (measured apparent E, the default Y axis) — so H2MM results open straight onto that plot, mirroring how BVA augments the MFD burst table. Headless coverage in `tests/test_services.py`, `tests/test_export.py` (FRET-line columns + `write_result_tables` round-trip) and `tests/test_gui.py` (error-bar overlays).

The numba engine is tuned to run faster than the reference `H2MM_C` while staying numerically equivalent. Four independent optimisations compound (each guarded by the A/B-vs-`H2MM_C` tests):

- **Deferred ρ contraction.** The parallel E-step never forms the ξ tensor per gap (`O(N·n⁴)`); it accumulates a per-unique-Δt weight `W[slot,k,m]` in `O(N·n²)` and contracts `ξ = Σ W·ρ` once per slot in the serial reduction, so `rho_cache` is read `n_slots` times instead of N.
- **Two-pass E-step.** Occupancy (γ) and transition (W) statistics are folded into a single backward sweep, and β is held as two `(n,)` vectors so the full `(N, n)` backward array is never materialised — halving the large-array memory traffic.
- **Cache locality (the real memory win).** The engine is memory-bandwidth-bound, so `α`/`scale` are kept in small **per-thread scratch buffers** (sized to the longest burst, reused across bursts, hot in L1/L2) rather than a shared `(N, n)` array — removing the largest DRAM stream. A controlled A/B at 2.4M photons (one EM map, isolated) shows **1.25–1.6× on the E-step** (biggest at `n=3`), flat per-photon cost across dataset size (no large-`N` cliff), and tens of MB lower peak memory.
- **Narrow integers (footprint, ~neutral speed).** The per-photon index reads (`streams`→`int8`, `gap_slot`→`int16`, from `int32`) shrink the index-array footprint ~3×. Once `α` is out of DRAM these are a small share of traffic, so the isolated speed effect is within noise (0.94–1.11×); kept for the memory-footprint reduction on very large datasets, not for throughput.
- **SQUAREM acceleration** (default) reaches the identical EM fixed point in far fewer maps via squared extrapolation with a monotonicity safeguard (≈2.5× fewer maps at 2 states, ≈6× at 3 states on well-separated data).
- **Spectral cache build.** For sparse photon streams (long inter-photon Δt, `n ≥ 3`) `A^Δt`/`ρ` are built from an eigendecomposition (divided differences) instead of binary exponentiation, with a conditioning-guarded fall-back to pair-power; dense high-count-rate data keeps pair-power.

These back-ends are unified behind a single compute-engine selector (`core/engines.py`: `em` / `em-float32` / `surrogate` / `surrogate-refine`), so `analyze`/`scan_states`, the CLI, and the GUI all choose the fitting back-end by name (model selection always scores fitted models by BIC/ICL; only *how* each is fitted changes; surrogate engines fall back to exact EM where no trained model is supplied).

At the **model-selection** level, an opt-in `patience` early-stops the state-count scan: the BIC/ICL curve is U-shaped and the over-fit high-`k` fits are the most expensive (a redundant state makes a flat likelihood ridge, so they run to `max_iter` without converging), so stopping once the criterion has clearly turned upward gives a safe ~1.6× faster scan with the same selection (`patience=None` fits every count unchanged). Skipping the per-`k` Viterbi for BIC selection was measured to be negligible (<1 % of a fit) and not adopted.

An opt-in `single_precision` mode (the `em-float32` engine) runs the hot loop and caches in `float32` to roughly halve their bandwidth (≈1.9× at 3 states); it is explicitly **approximate** (does not meet the reference tolerance) for exploratory fits on very large datasets. The engine also re-pins `NUMBA_NUM_THREADS` to numba's launched pool size before compiling, so ChiSurf's startup thread-env rewrite cannot break a late (e.g. `float32`) kernel compile.

**Viterbi** decoding is likewise parallelised over bursts (`_viterbi_all`, a `prange` mirror of the E-step), ≈3× faster than the former serial loop and called on every model-selection scan (for ICL) and final path. State-splitting warm-starts for the multi-state model-selection scan were evaluated and **rejected**: a single split cannot undo the state merging in the smaller fit, so it reached worse optima than random restarts on well-separated data — a robust version would need full split+merge SMEM.

An **optional** amortised neural estimator (`core/surrogate.py`, see [PRD-60](/prds/prd-60.md)) offers a further fast path for large datasets: a small in-tree MLP (`chisurf.core.ml.MLPRegressor`) trained once on simulator draws predicts `(prior, trans, obs)` in one forward pass (simulation-based inference), used via `fit_states(..., surrogate=…, refine_iters=…)`. It is a *replacement* for EM, not an initialiser — measurements showed seeding EM even from the exact generative parameters barely cuts its iteration count, because EM's cost is the finite-sample last mile to the dataset-specific MLE. The estimate is approximate (appropriate for over-determined data; use EM for final numbers and model selection); it ships disabled with no pretrained model and falls back to EM when no surrogate is configured. The estimator now also has a **C++ implementation in IMP.bff** (`IMP.bff.HmmSurrogate` with `IMP.bff.NeuralNet`; learned models live in bff, tttrlib stays ML-free — it moved there from tttrlib on 2026-09-23, T-20260923-nn), so a surrogate trained here can be exported via `SurrogateModel.export_msgpack()` as a `bff.hmm_surrogate` msgpack document (msgpack is bff's one network format; JSON is not read) and executed by the C++ engine — `core/surrogate_bff.py` is the adapter (it hands `BurstPhotons`' CSR arrays straight to `predict_from_layout`) and `core/engines.py` routes JSON surrogates to it, keeping pickled models on the in-tree path. The two agree numerically: the C++ feature extractor reproduces the numba kernel to 1e-12 (which required matching NumPy's histogram bin-edge handling exactly and disabling FMA contraction in the sliding-window sum). Measured, the surrogate is ~10x faster per estimate than EM and trains end-to-end in seconds; on accuracy the two split by state separation rather than one dominating — the surrogate is ~4x better where the states are barely separated and the MLE is unidentifiable, EM better on well-separated states — so an averaged comparison should not be quoted.

`burst_ebfret` covers the one class of smFRET data the burst group otherwise lacked: **binned intensity-vs-time FRET traces** from wide-field/TIRF cameras. Since 2026-09-17 it is a plain port of the ebFRET GUI and its original analysis — the same window, menus, dialogs and defaults drawn with emtk (controls declared in `gui/*.view.json`), the VBEM/empirical-Bayes loop transcribed line by line and A/B'd against ebFRET under GNU Octave (≤1e-11) and against original's saved lower bounds (≤2e-8), and ebFRET's file formats (session `.mat`, raw `.dat`, SF-Tracer `.tsv`, SMD `.mat`/`.json`/`.json.gz`, summary `.csv`, traces). The full record — parity, deliberate differences, what was not taken (the unreachable prior-mixture path), and the resume point — is [burst-ebfret](burst-ebfret.md).

`burst_analysis` additionally exposes a headless, non-programmer facade at `burst_analysis/api/workflow.py`: `BurstWorkflow` bundles MMFDB dataset registration → burst selection → BVA → H2MM behind one plain-English line per step (`.demo()`/`.connect()`, `register`/`register_all`, `select_bursts`, then `Bursts.bva()` / `Bursts.h2mm()`, each result carrying `.plot()`/`.summary()`). Generality comes from a declarable `Setup` of named `Detector`s (routing channels + optional micro-time windows), built with `Setup.from_channels(green=(0,8), red=(1,9), yellow=(2,10), …)` for any number of dyes and mirroring ChiSurf's `{name: {chs, micro_time_ranges}}` detector model. FRET is **not** stored in the setup — no donor/acceptor or "two-colour" naming is baked in; the FRET pair is chosen per analysis (`bva("G|G","R|G")`, `h2mm(donor=…, acceptor=…)`), defaulting to the first two detectors, while H2MM always models every detector as a stream (true N-colour). Optional/inferred TTTR `file_type`, multi-dataset selection, and a selectable burst-search `method` (`burst`/`count_rate`/`cusum`/`bocpd`/`kalman`) round it out, with every parameter defaulted so the simple case stays one line. Detector micro-time windows feed BVA/H2MM stream assignment (not the selection filter, which *rejects* micro-time ranges); the default `method="burst"` is the sliding-window search that honours `min_photons`. `BurstWorkflow.simulate(fret=…, exchange_rate=…)` generates a **known-ground-truth** dataset with tttrlib 0.27's confocal simulator (`SimEngine.from_dict` → `to_tttr` → real SPC), registers it in MMFDB, and returns a `Simulation(handle, setup, truth)` so recovered states can be validated against the defined FRET/exchange. The `H2mm` result exposes the model-selection `scan` and canonical H2MM plots — `plot_states`, `plot_model_selection` (BIC/ICL vs states), `plot_transitions` (rate matrix), `plot_dwell_times`, and a 2×2 `plot()` dashboard — plus selectable analysis modes (`engine` em/em-float32/surrogate, `criterion` bic/icl) and per-analysis FRET-pair choice. Worked examples: `modules/mmfdb/examples/mmfdb_00_overview.ipynb` (real data, full pipeline) and `chisurf/plugins/burst/burst_h2mm/examples/H2MM_02_MMFDB_GroundTruth.ipynb` (simulated ground truth → MMFDB → H2MM recovery + analysis modes); headless coverage: `test/plugins/burst/test_mmfdb_burst_workflow.py` and `test/plugins/burst/test_mmfdb_h2mm_simulation.py`.

**Display settings are a form, not toolbar widgets.** Which diagnostic layers are drawn (*All photons* / *Selected photons*) and over which slice of the file (*First* / *Last photon*) are settings, so they are rendered by AutoForm from `gui/burst_display.view.json` at the foot of the **Filter Settings** dock — they govern every diagnostic plot, so they appear once rather than in each plot's own controls. The form binds to `BurstDisplayViewModel`, a proxy that holds no state and reads/writes the tool's own `show_all_photons_check` / `plot_min_spin` widgets (`_ensure_display_widgets` builds them as hidden children), so every existing reader and every existing signal connection is untouched and the two cannot drift. The toolbar keeps only actions; the wide "Show: … Photon Range: … to …" run used to push them out of view.

**Photon-filter pipeline and the delta-macro-time pre-filter.** `burst_selection/api/selection.py::apply_photon_filters` turns a TTTR object into the per-photon selection mask that `find_bursts` groups into bursts; both the live GUI preview (`gui/client.py`) and the backend RPC service (`backend/services.py`) go through it. It composes three photon-stream pre-filters (channels, micro-time ranges, and the delta-macro-time interval) with the configured burst search (`count_rate`/`burst`/`cusum`/`kalman`/registry-driven `tttrlib` — the retired `bocpd` mode raises). The **delta-macro-time interval** (`DeltaMacroTimeFilterSettings`, min/max inter-photon gap in ms) is a genuine pre-filter on the photon stream the search *sees*, not a mask AND-ed onto the search result — AND-ing it afterwards was a no-op, because burst photons already have a small inter-photon gap so the interval never removed any of them. `_search_on_delta_filtered_stream` builds the reduced stream with tttrlib (`get_tttr_by_selection`, indices as `int32`), runs `_run_burst_search` on it, and maps the detected photons back to the original index space. Semantics are **exclude-from-search-only**: a photon outside the interval can no longer seed or extend a burst, but a burst that spans it still counts it (bursts are found over the original photons, so the mask stays length = n photons and the `.bur`/summary are unaffected). With no search (`filter_active=False`) the interval is the selection directly. Pinned by `test_delta_macro_time_prefilters_the_burst_search` (+ `_keeps_bursts_in_original_index_space`).

**IRF & background from non-burst photons.** A confocal single-molecule measurement is mostly empty focus, so the photons a burst search *rejects* are the built-in scatter/background: dark counts (flat in micro-time) plus scattered excitation light (a prompt peak = the IRF). `chisurf/core/fluorescence/burst/irf_bg.py::extract_irf_background` isolates those non-burst photons (inverting the sliding-window burst search) and, per detector, fits the interphoton-time tail for the background rate (kHz, reusing `background.estimate_background_from_interphoton_times`) and histograms the non-burst micro-times, subtracts a robust flat dark-count floor (a low quantile) and normalises the remainder to a scatter-derived IRF. The IRF spans the full laser period for the detector's channels (a PIE micro-time window would clip the prompt) and is deliberately per detector — each colour has its own response, so no shared IRF silently replaces distinct detector responses. This removes the need for a separate scatter/buffer acquisition to obtain an IRF. It surfaces in the guided facade as `BurstWorkflow.estimate_irf_background(dataset, setup=…)` (a one-liner: select bursts → read IRF/bg off the rejected photons) and `Bursts.irf_background()` (reuses the selection's burst-search parameters, pools non-burst photons across all loaded files); both return an `IrfBackground` with `.background_khz`, a per-detector `.table`, `.irf(name)`, and `.plot()`. Headless coverage: `test/plugins/burst/test_irf_background.py`; worked example: `examples/burst_irf_background.py`.

The **GUI** is the new-style AutoForm + JSON plugin `burst_irf_bg` (`Spectroscopy:Single-Molecule:Burst IRF & Background`, `menu_hidden`): a Qt-free `IrfBackgroundViewModel` drives the shared detector channel-definition page, a drop file list, the burst-search + dark-count-floor + micro-time-binning parameters, a per-detector IRF plot and a results table, all laid out from `gui/irf_bg.view.json` (mirrors `tttr_count_rate_analysis`). It is embedded in the `burst_analysis` navigation shell as the "IRF & Background" step (inheriting the shared channel definitions and selected raw files via the workflow context), and **feeds the burst MLE**: a `extract_mle_irf_background` core helper builds the vv_vh-stacked `[parallel, perpendicular]` (`chs[::2]` / `chs[1::2]`) micro-time patterns the MLE consumes, and the tool's "Send to MLE" action calls the shell's `apply_irf_background_to_mle`, which writes each detector's `irf_np`/`bg_np` directly (not through the file-drop loaders) and refreshes the decay/fit — so the non-burst scatter/background becomes the MLE-Lifetime fit's IRF and background with no separate acquisition. Headless coverage: `chisurf/plugins/burst/burst_irf_bg/test/test_widgets.py` (view-model compute + vv_vh patterns + widget construction, screenshot-verified) and `test/plugins/burst/test_irf_bg_workflow.py` (shell panel wiring + MLE handoff).

Each plugin is discovered through its `manifest.json` (`id`, `display_name`, `categories: [Spectroscopy, Single-Molecule]`) by the plugin infrastructure in `chisurf/core/plugin/`; `bid_to_analysis` is a code-only helper without a manifest. Plugins receive datasets, fits and project state through `PluginContext` / `ChiSurfAPI` rather than the legacy process globals, and their GUIs are rendered from AutoForm view schemes. The integrated windows (`burst_analysis`) build on the shared `NavigationPanelTool` shell. Its numbered steps name the pipeline's two grains — the burst, then the segments it is cut into — with one optional step in front of them that changes *what a burst is*: Data Selection → Burst Selection → **Burst Fusion (optional)** → Burst BVA → Burst 2CDE → Burst MLE → Burst segmentation (H2MM) → Burst segment MLE, with the unnumbered tools below a separator (Browser, Accurate FRET, Burst FCS, Kinetics (GS), Background, IRF & Background). Step 7 is step 5's own wizard with *Split by H2MM state* ticked — one fitter, one set of columns — placed after the segmentation it consumes. That run pools first: `pool_states_worker` sums every burst's photons per `(detector, state)` (binning only, no fits), the sum is fitted once per state (`_fit_pooled_state_decays`) into `Info/state_lifetimes.csv` — one row per *state*, so deliberately not a `…4` companion — and each fitted lifetime is written back into the job payloads as that state's `state_x0`, the start value of its per-burst fits; a **Next ▶ / ◀ Back stepper** in the status bar walks the non-separator steps, and **⏩** walks the numbered ones: the click builds a queue (`_pipeline_queue`, from the current row to the separator — the tools below it are not steps of the walk) and `_run_queued_step` takes one at a time, waiting for each to report done before starting the next, so exactly one step is ever in flight. The status bar counts them off; a second click, Back, or a hand-picked step stops it. There is **no standalone Channels step**: the channel/detector definition comes from the saved detector setup the Burst Selection step selects (`show_channel_selection=True`), published through the shared `detector_setups.*` RPC store and read back into the workflow context (`_sync_channel_context` → `_channel_settings_from_selection`). The workflow **carries the analysis folder** to every downstream step (`_apply_context_to_downstream` roles include `bva`/`two_cde`/`mle`/`h2mm`/`segment_mle`), so a step never re-asks for it. The shell owns **one shared status bar** — a distraction-less replacement for the per-tool modal progress popups: `begin_task(message, maximum, cancel=)` returns a `_StatusTask` handle (`chisurf/gui/widgets/navigation.py`) that renders into the bar's message + inline progress + Cancel and **duck-types the old popup dialog API**, so embedded tools obtained it via `find_status_reporter(widget)` instead of popping a dialog (BVA/`_begin_progress`, H2MM/`_make_progress`, MLE/`_mle_progress`); standalone tools keep their own dialog. Status **is reported by normal logging**: the shell installs a `_StatusLogHandler` scoped to `chisurf.plugins.burst`, so any `logger.info(...)` from a burst tool shows in the bar (worker-thread-safe via the `status_logged` signal; the handler updates only the caption and a task's close keeps the last message, so a final "Done – N bursts" survives). Action buttons across tools share one language via `chisurf/gui/widgets/tool_buttons.py`. Beyond the `styled_tool_button` / `BTN_STYLES` scheme (BVA's colours promoted to shared) it defines a **canonical action registry** `TOOL_ACTIONS` — one fixed icon (from `Glyphs`) + accent + left-to-right `order` + object name (`toolAction_<key>`) per semantic action (`add`/`folder`/`batch`/**`run`=🚀**/`clear`/`refresh`/`save`/`settings`/`help`). `action_button(key)` / `action_qaction(key)` build them, so **the same function is literally the same button — same icon, same colour, same position — in every plugin toolbar** (BVA, 2CDE, H2MM, MLE, Burst Selection all use the 🚀 `toolAction_run` for their primary process action; burst_selection's `🚀 Process` is the reference). Buttons are **space-efficient**: emoji-only captions, detail in the tooltip. Because every primary action carries the same object name, the shell's **Next ▶** button processes generically: it finds the current step's `toolAction_run` and clicks it (each tool wires that to a *process-all-loaded-files* handler — `analyze_files` / `_run_analysis` / `run` / `process_bursts` — never a single file) **then** advances (`process_current_step` + `goto_next_step`) — except for a panel declaring `"optional": True`, which the walk **passes over without running**, so an optional step cannot change the analysis just because someone pressed Next. Clicking Next also re-asserts window activation twice (`_restore_active_window` + a delayed `_reassert_active_window`) to fix the long-standing macOS bug where showing an embedded `QMainWindow` page dropped the window behind others. Step-1 Data Selection hosts the shared AutoForm `path_list` widget (drag-drop + ➕ Files / 📁 Folder / 🗄 Database / ➖ Remove / 🗑 Clear), bound via a small `_FileListModel` adapter that keeps the canonical `list[Path]`, imports newly-added local files to MMFDB, and exposes `paths()`/`mmfdb_payload()` to the workflow context.

`burst_2cde` computes the model-free **2CDE** dynamics feature (Tomov et al., BJ 2012) — a per-burst quantity, not a filter: it *computes* values and downstream code (e.g. ndX) selects bursts on them. **FRET-2CDE** = `110 − 100·[(E)_D + (1−E)_A]` is ~10 for static bursts and rises (30..100) under ms FRET dynamics; **ALEX-2CDE** = `100 − 50·[BR_Dex − BR_Aex]` flags acceptor blinking / D-only or A-only contamination in ALEX/PIE data. Both are built from per-photon kernel-density estimates (Laplace 5τ, or Gaussian 3τ) of two photon streams, computed on the *full* stream then sliced per burst (avoiding burst-edge artefacts). The heavy compute is the new tttrlib **`BurstFeature`** family: a base class (named photon streams by channels + inclusive micro-time windows, an optional bit-exact Laplace/Gaussian KDE, and a parallel per-burst reducer) with **`TwoCDE`** (FRET + ALEX variants) as the first feature and **`BVA` migrated onto the same base** (no hard-coded default channels; streams set explicitly). The C++ is a bit-exact port of the FRETBursts reference, parity-tested against a NumPy reimplementation. ChiSurf's `burst_2cde/core/computation.py` drives `tttrlib.TwoCDE` (with a pure-NumPy fallback), exposes a `2cde compute` CLI and `burst_2cde.jobs.compute` / `.workflow.prepare` RPC services, and writes per-file `2c4/<stem>.2c4` companions (the `…4` burst-companion family, alongside BVA's `bv4/<stem>.bv4`) — named after the `.bur` stem so per-stem consumers join them. The GUI's Compute writes the companion too, so the per-burst 2CDE column shows up in the **Burst Browser** and in **ndX** with no extra step. **Browser + ndX merge:** `chisurf/core/fio/fluorescence/burst.py::read_bur_with_companions(folder)` column-merges every `<analysis>/<ending>/<stem>.<ending>` sibling (bg4/br4/by4/bv4/td4/2c4, auto-discovering any `…4` folder) into the `.bur` table (they share the `2n+1` interleaved layout, aligned by row), and the browser loads through it; ndX's own `io/reader.read_burst_analysis` already merges the `…4` family and now (a) has `2c4` in its default endings — unioned with any stale user settings, not shadowed by them, (b) detects single-column companions (its scorer previously ignored <2-column files, so a lone `FRET-2CDE` column was read headerless), and (c) drops only trailing *empty* companion columns rather than the real last one (`modules/ndxplorer`, committed there). It joins the guided facade as `Bursts.two_cde(donor, acceptor, tau=…, kernel=…, variant=…)` → a `TwoCde` result (`.mean_2cde`, `.dynamic_fraction(threshold)`, `.plot()`). Headless coverage: `chisurf/plugins/burst/burst_2cde/tests/test_2cde.py` (tttrlib-vs-reference parity for both variants + kernels, result dataclass, sidecars, workflow prepare) and tttrlib's own `test/python/twocde/`.

**Recurrence Analysis of Single Particles (RASP).** `chisurf/core/fluorescence/burst/recurrence.py` adds the slow-dynamics complement to the within-burst features: RASP (Hoffmann et al., PCCP 2011) correlates a burst with the bursts that *recur* shortly after it (the same molecule diffusing back into the spot), extracting ms..s conformational kinetics and sub-population inter-conversion that a single burst cannot resolve. `same_molecule_probability` computes `P_same(τ) = 1 − 1/G(τ)` from the burst-arrival-time autocorrelation (log-spaced lags, finite-acquisition edge correction) — the timescale over which a recurring burst is still the same molecule; `recurrence_efficiencies` / `recurrence_histogram` select an initial FRET sub-population and histogram the efficiencies of bursts recurring within a chosen time window against the overall histogram. It operates purely on the per-burst table (arrival time + proximity ratio; no photon access) and surfaces in the guided facade as `Bursts.recurrence(donor, acceptor)` → a `Recurrence` result (`.same_molecule_probability()`, `.recurrence_time(threshold)`, `.histogram(e_range, dt_range_s)`, `.plot()`). Headless coverage: `test/plugins/burst/test_recurrence.py` (Poisson-flat vs clustered-recurrence P_same, recurrence histogram recovering an inter-converting state, time-window selectivity, workflow handle).

**Burst fusion** turns that same probability into a *decision*. A burst search sees only a count rate, so a molecule that dims mid-passage — to the edge of the volume and back, an acceptor blink — leaves two or three bursts where there was one molecule; downstream, each fragment is a molecule, the photon-count distribution grows a short tail, and each fragment's proximity ratio is shot-noise-broadened, so the FRET histogram is wider than the sample is. `chisurf/core/fluorescence/burst/fusion.py` inverts `P_same(τ)` into a window (`fusion_window`) and groups consecutive bursts inside it (`group_labels`, transitive, `max_group`-capped); the `burst_fusion` plugin reads a burst folder, previews the effect from the burst table alone, and writes a **new** analysis folder whose `.bur` tables are re-derived from the photons by the same `generate_burst_dataframe` burst selection uses — so BVA, 2CDE, the MLE, H2MM and the browser read the fused folder with no idea fusion happened. Three things are load-bearing:

- **The window is read from the long end of the curve.** `P_same` is not monotonic — it dips at the shortest lags, where nothing recurs yet and the bins hold coincidences between different molecules — so scanning outward from the shortest lag reads that dip as "different molecule" and fuses nothing. `_window_from_curve` takes the *last* determined bin at or above the threshold (the recurrence time as the literature states it), stepping over bins with fewer than `min_pairs` counted pairs rather than treating a hole in the statistics as evidence.
- **Pairs pool across measurements but never across a file.** `pair_statistics` (factored out of `recurrence.py`, one estimator for both) returns counts and expectations, which are *additive*: ten short files resolve a curve none of them resolves alone, while a lag is still only ever taken inside one acquisition.
- **A gap ceiling is not optional.** A `.bur` row is one `(first, last)` photon interval, so a fused burst is the **span** and contains the inter-fragment photons. At low concentration `P_same` legitimately stays above any sensible threshold out to tens of ms (the molecule really is the same one — there is nobody else in the sample), and fusing on that is right about the molecule and ruinous for the burst: at a few kHz background a 70 ms gap adds hundreds of background photons. `max_gap_ms` (default 10 ms) caps the probability window, and the emitted `fu4/<stem>.fu4` companion records `Fused Bursts` and `Fused Gap Photons` per burst so the price is visible. The source folder keeps its bursts untouched and gains only an optional `fg4` companion naming each original burst's fused-burst number (a different ending on purpose: fusing a fused folder would otherwise overwrite its own `fu4`).

In the shell it is step 3, and *optional* is enforced rather than described: the panel declares `"optional": True`, and `NavigationPanelTool.process_current_step` **never runs an optional step** — so **Next ▶** and the **⏩** walk pass over it and the later steps keep analysing the folder they already had. Its own `toolAction_run` therefore *fuses* (estimate + write + hand off) rather than merely previewing, because a step's canonical run action has to produce the step's output: a walk that ran it would silently change the bursts every downstream number is computed from, and a Run that only estimated would leave someone who pressed it analysing un-fused bursts with nothing saying so. Estimating is the cheap repeatable half on its own button (`toolAction_refresh`). Only a real run redirects the workflow (`_on_fused_folder` adopts the new folder; `_sync_selection_context` then keeps it, because burst selection re-publishes its own output on every context refresh and would otherwise drop the pipeline back onto the un-fused bursts at the next step change; a re-run of the search supersedes the fusion). Companions computed on the un-fused folder are deliberately **not** carried across — one row per un-fused burst, merged by position, would report one burst's lifetime against another's efficiency — which is why fusion sits before every step that measures. The step ships a **demo it generates itself**, because a tour that needs the user's own burst folder cannot be walked and fusion in particular cannot be judged without a number to check against: `demo.py` simulates 300 molecules crossing the focus, dims ~60 % of the crossings for a fraction of a millisecond, writes a real `.ht3`, and runs the **actual burst search** over it — so the folder's fragments are fragments because a count-rate search cut them, and it carries a real reading manifest. Two details are load-bearing and were found the wrong way round first: the gap must *dim* rather than go dark (the search joins runs within `max_gap` **photons**, and a dark 0.8 ms gap holds two or three background photons, so the search bridges it itself and there is nothing to fuse), and the demo has **one** FRET population (with two, the histogram width is their separation and the shot-noise narrowing fusion actually produces is invisible). It is tuned so the guide's three thresholds tell the whole story on one file: 0.9 under-fuses (341), 0.7 lands on the truth (303 of 300), 0.5 overshoots (283). Surfaces: `csc fusion curve|fuse` (with `--detectors`/`--setup` for folders written before the reading manifest existed), `burst_fusion.jobs.analyze|fuse` RPC, and an AutoForm GUI whose plots put the curve, the threshold, the window and the before/after proximity ratio / photon count / duration / fragment-count distributions side by side (after writing they switch from the table-level preview to the emitted bursts, which the legend states). Theory: [`docs/concepts/burst_fusion.md`](../../docs/concepts/burst_fusion.md); workflow: [`docs/guides/58_burst_fusion.md`](../../docs/guides/58_burst_fusion.md). Headless coverage: `test/fluorescence/test_burst_fusion.py` (window rule, pooling, transitive grouping, table merge on known numbers) and `chisurf/plugins/burst/burst_fusion/tests/` (folder round trip on the real `bh_spc132_sm_dna` analysis, companion contract, CLI, GUI incl. every guided-tour target resolving) and `test/plugins/burst/test_fusion_workflow.py`, which pins the two rules that make it optional: Next without running leaves the later steps on the un-fused folder, running hands them the fused one.

**`burst_background` GUI** is a new-style AutoForm + JSON plugin: a thin `AutoForm` host (`BurstBackgroundEstimator`) over a Qt-free `BackgroundViewModel` (`view_model.py`: loaded TTTR file list + an injected `channels_provider`, runs `chisurf/core/fluorescence/burst::background_diagnostics_from_bursts` per file/detector, exposes `results_rows`/`iht_series`/`rate_rows`) plus custom sections (`gui/sections.py`: `bg_channels` reusing the shared `DetectorWizardPage`, `bg_run` Estimate action + status line, `bg_iht_plot` log-log inter-photon-time points + fitted background-tail lines, `bg_rate_plot` per-detector rate bars) laid out from `gui/background.view.json` as a persistent `dock_area` (Channel Definition, Files, Inter-photon time, Background rate, Results). `view_spec()` drops the Channel Definition dock when `show_channel_definition=False` so the `burst_analysis` shell can supply channels; the shell API (`detector_wizard_page`, `tttr_files`, `_add_tttr_files`) is preserved for `_apply_context_to_background`. Headless coverage: `chisurf/plugins/burst/burst_background/test/test_widgets.py`.

Planned work for `burst_background`: replace the current exponential-tail fit with
more robust statistical estimators (e.g. M-estimators) while staying single-threaded
CPU-only and low-latency, backed by broad edge-case unit tests (targeting a ~20%
accuracy improvement on public datasets).

See also: [plugin system](/architecture/plugin-system.md), [Plugins target](/specs/plugins.md), [GUI & AutoForm](/subsystems/gui-autoform.md). The `.bst`/BUR/SL5 formats interoperate with an established multiparameter-fluorescence suite; a companion photon-data exploration tool can feed and receive burst selections.

## Rules behind the numbers

Corrected in the review of old findings, 2026-12-28; the tests hold them against simulated truth.

* Background from the inter-photon times: the tail fraction is 0.2 everywhere. At 0.8 (the old
  default of the scripting interface) the tail still holds the bursts: truth 2.0 / 1.0 / 0.5 / 0.2 kHz
  came out as 0.281 / 0.247 / 0.039 / 0.039, now 1.991 / 0.997 / 0.500 / 0.200.
* Recurrence time: the lag at which `P_same` first falls below the threshold, not the largest lag
  above it (a bin with few pairs crosses it by chance: 0.38 s instead of 0.05 s).
* Prompt of an IRF: `irf.prompt_channel` (the maximum), the start of the fit `detect_rising_edge`
  (the steepest rise). The IRF step bins with the `micro_time_binning` of the setup, as the fits do.
* Kinetics (`burst_gs`): raw files are looked up through the run; a stream without photons is
  refused; *Fix efficiencies* holds the values of the field *Efficiencies*.
* Per-burst FCS: lags longer than the burst (or mask) are left out, and a curve that does not fall
  within its lags has no diffusion time.
* H2MM dwell times: complete dwells only (`dwell_time_arrays`), in window, command line and file.

## Between the steps

`test/pipelines/` holds the way from raw photons to the last export against simulated photons. What
came out of it (2026-12-28):

* A run is read with **its own** setup, gates and background: `workspace_io.run_setup(address)`,
  `run_fret_streams(address)`, `background_from_container("m.pto/<run>")`. The FRET pair is found by
  detector name. A tool with fixed default channels is wrong for the first PIE file it meets.
* The photons of a container run are the container's. Never build a path from `First File`: the
  original file need not exist.
* When the bursts change, each step drops what it shows (`BurstAnalysisHubApp._to_<step>`). A
  background job that raises merges nothing, so a step whose *reading* fails has to clear itself.
* A search without bursts writes an empty run. It is handed on, so that old bursts leave; the
  workflow stays at Burst Selection (`_no_bursts`). Files without bursts are left out
  (`_without_bursts`).
* Writers of a container wait for each other inside the program; a write that fails is shown
  ("Not stored: ..."), never only logged.
* A background that was not determined is no number. The strict selection then stores the detectors
  and gates with rates of NaN and the reason (`run_background.write_strict_background`);
  `run_background.stored_rates` is the one reader of ChiSurf's steps and gives no rates and a
  `reason`. Only a buffer measurement takes its place: the tail over all photons is 2 to 11 times
  too high there, because molecules are nearly always in the focus. The background step, burst
  variance, Accurate FRET (window and command) and the ALEX Suite say it. Burst MLE stores the
  flat + scatter model its fits used (source `model`); it is used, and named as a model.
* A reader takes no lock. tttrlib's commit gives the old tags up before it writes the new ones, so a
  reader in between sees every object and no tags: "holds no burst table", or bursts without their
  lifetimes. `Measurement.open` reads such a container again after the writer; ndXplorer's
  `open_container`, which reads the burst tables, needs the same lines until tttrlib publishes the new
  tags first.

## The background step: three ways for it to show nothing

Arriving at *5. Background* in the ALEX pipeline gave an empty inter-photon-time
plot and a fit window of 0.001–0.001 ms. Three independent defects, each of
which alone produces that picture, and none of which raises:

1. **The panel had no primary action as far as the shell was concerned.** The
   shell drives a step through the child named `toolAction_run`
   (`NavigationPanelTool.process_current_step`), and the *Estimate background*
   button was an unnamed `QToolButton`. So *Next* and the fast-forward walked
   straight past the background step — and every later step then corrected with
   backgrounds nobody had estimated.
2. **Nothing computed on arrival.** `_apply_context_to_background` pushed the
   files and the detectors, which is not the same as reading them. Nothing on
   this step asks the user a question the data cannot answer, and the photons
   come from the staging cache, so it now estimates on arrival like the
   burst-search preview does — skipped when a result is already there, so
   returning to the step does not recompute.
3. **The seeded fit window could exclude a detector entirely.** One window is
   shared by every detector (it is one band the user drags, and a background
   *rate* is a property of the measurement), and it was seeded at
   `tail_fraction × the longest inter-photon time in any detector`. That time is
   the single largest gap in the file — an outlier, belonging to whichever
   detector happens to own it. Measured on a real µs-ALEX container (green 5.0,
   red 8.8, yellow 10.9 ms): the window opened at **8.7–10.9 ms**, where green
   had *no bins at all* and reported **0.0 kHz** without complaint, while red
   and yellow had one bin each — which is not a fit of a two-parameter
   exponential. The seed is now a pair of quantiles per detector
   (`SEED_QUANTILES`, q90–q99.9 first), widened until every detector has at
   least `MIN_TAIL_BINS` populated bins: 1.17–2.57 ms, 14 bins each, on the same
   data. A detector the window still starves is **named in the status line**,
   because zero background is not a measurement — it is a missing one, and it is
   the one value that passes through the corrections unnoticed.

**There is no correct default window, and the tool should not pretend there
is.** The fitted rate drifts smoothly with where the window starts (green
3.4 → 2.8 kHz as the start moves 0.5 → 3.0 ms) with no plateau, because the
interval distribution is a mixture: further out is less burst-contaminated and
also has fewer counts. That is why the window is a control the user drags, and
why the seed's job is only to be non-degenerate and visible.

**A fourth, unrelated to the estimate: pushed state was invisible.** The
`path_list` reads its model when it is built and never again, so a workflow that
pushes measurements in afterwards left the Files dock empty while the estimate
ran on files it did not show — which reads as "the tool has no data". The
embedded widget now re-syncs on the model's own notification.


## Burst Selection legacy fallback retirement — 2026-10-07

The unused legacy GUI/assets and runtime selector are removed. Public BurstSelectionTool/wizard retain the implemented modern Qt tool; the production Burst Analysis hub still uses the existing native factory. Native model/backend/search and output contracts are unchanged. Frozen real m000/m001 runs retain198 bursts (71/127),353909 photons/45868 selected, active71×10 table, ten numeric-column hashes, settings and72 control IDs. All10 after scenes were inspected against preserved before evidence; the loaded legacy143-row BUR diagnostic is not a legacy search rerun. Prior shared JSON/Preview controls are added by their earlier unit; existing header elision/read-clock0 are qualified rather than claimed as new corrections.

Parent26 owning runtime cases and968 available guard/import cases pass (16expectedskips), scoped Ruff4/mypy2 clean. Current packaged instructions no longer recommend the deleted selector: four dated originals are archived in history, current reference paths remain and foreign verification formatting is preserved. Existing paired theory/workflow and one real figure accompany the source; canonical catalogue regeneration is byte-identical for the owned page. Next is Channel14 and Designerhelpers; modern Qt surface retirement stays with W9.

## Native window and result-provenance checkpoint — 2026-10-09

Fusion and Background native hosts consume authored1100×720 defaults, while
saved geometry wins and responsive internal panes retain their viewport sizing.
Actual worker outputs, physical photon arrays/clocks and control inventories
match before/after; these source units are verified but uncommitted under the
current managed filesystem.

Fusion worker publication refreshes editable detector definitions only when the
model's authoritative definition changes; unchanged jobs retain unapplied edits.
Regenerated merged spans contain original fragment photons and photons between
them. Preview count sums therefore differ correctly from written counts.

Background histograms link to the exact rate-table UID returned in the same
transaction. Result identity includes frozen detector, actual reader and fit
settings; complete numeric LUT metadata survives serialization. Cached interval
refits retain their original detector context, and worker publication does not
substitute current controls into completed-result provenance. Refit gestures
update the display; Estimate publishes the result. Historical defective graphs
remain retained rather than silently rewritten.

BVA accepts sequence-valued channel and micro-time-window inputs while retaining
its immutable tuple defaults. The companion-discovery suffix sequence declares
variable length. Five inherited annotation diagnostics are resolved; runtime
computation and reader bodies are unchanged. Type acceptance
records physical checks and exact source authority.

The non-burst IRF/background host also consumes its authored1100×720 default.
Actual inclusive burst intervals are removed completely before detector histograms
are formed; exported MLE binning is applied once while source clocks and full-period
display histograms remain unchanged. A known-prompt stream verifies the rendering
and extraction; its fitted background does not exactly recover the authored rate,
and the configured measured LUT does not establish good IRF calibration.
Acceptance
records the physical/root/UI evidence and saved-geometry-only persistence.

Burst-wise FCS also reads its authored1100×720 host default. Pair windows use
BUR's half-open convention through the shared detector mask helper; the SDK's
open-endpoint API and correlation normalization remain unchanged. An actual
boundary photon correction is verified against independent event-pair counting.
The gate description is reachable on the existing heading, and native toolbar
scrolling exposes the whole status while restoring every action. See
acceptance
for exact source/real curve/export/translation/PNG evidence.

Photon-by-photon kinetics now consumes the authored1100×720 host default.
State-population lines use physical efficiency/population axes and remain visible;
row-sized parameter tables let the existing dock scroll the complete report.
Selected-photon state exports retain measurement, raw index and original burst-row
identity, split per source, with exact state-result parent UIDs. Run context records
colour definitions and the actual macro-time clock. Simulation ordinals persist
only in a separate non-instrument container. Finite-sample and persistence limits were checked with real numerical, GUI and container runs.

## Actual workflow and per-burst worker verification — 2026-10-09

The previously denied loopback/SharedMemory paths are verified in the unrestricted
runtime. The workflow IRF/background service starts and returns normalized IRFs;
MLE worker paths fit real burst rows, expose lifetime histogram/table values and
write numeric companions. Photon slices/state splitting and non-Fit23 models
execute.58 targeted cases are covered by the initial41pass plus affected fixture
file20pass and guide1pass. Stale Qt setup fields use the current filetype/model
contract; Auto guide testing addresses the real Auto step after demo/model steps
were added. All physical assertions retained. Production code and GUI unchanged.

## Source-preserving new UI literal repair — 2026-10-10

The native selection, analysis and BID conversion surfaces route 89 newly
introduced literals through the existing translation seam. Three H2MM tuple
help values now translate at their real sink. Actual conversion options and
models remain unchanged: stripping only inserted wrappers/imports reproduces
original source ASTs exactly. Real UI translation tests and source audits pass.
This does not close the burst family's older UI omissions or the missing BID
resource-backed help/tour and production demo.
