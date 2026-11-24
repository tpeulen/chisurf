---
type: Plugin
title: ndX multidimensional explorer
description: The interactive explorer for burst and image parameter tables — projection, gating, curve overlays, and playing a measurement back along one of its own columns.
resource: modules/ndxplorer/
tags: [plugins, ndxplorer, bursts, gating, playback]
timestamp: '2026-10-10T00:00:00Z'
---

ndX is ChiSurf's interactive explorer for wide numeric tables: burst data (E, S,
lifetime, brightness), imaging-derived parameters, posterior draws. You project
the cloud onto one or two axes, gate a sub-population, overlay a parameterised
curve and fit it. Theory in
[`docs/concepts/multidimensional_exploration.md`](../../docs/concepts/multidimensional_exploration.md),
usage in [`docs/guides/46_ndxplorer.md`](../../docs/guides/46_ndxplorer.md).

It lives in its **own repository**, vendored as the git submodule
`modules/ndxplorer` (branch `development`); the ChiSurf side is a thin plugin
wrapper (`chisurf/plugins/ndxplorer/`) that puts the module on `sys.path` and
builds the window. Changes to ndX commit **there**, and ChiSurf records only the
gitlink. It declares `chisurf` as a hard dependency and a test enforces it —
running without ChiSurf is a broken environment, not a supported configuration —
but every chisurf import is lazy or guarded, so nothing pulls the GUI stack at
module import time.

## One window, whichever way it is opened

ChiSurf opens ndX as the **emtk app** (`ndxplorer.app.frame.NdxApp`) hosted in
a Qt window, and through **one** construction:
`chisurf.plugins.ndxplorer.window:build_ndxplorer_window(path=None, *,
data_source=None, chisurf_rpc=None, session_autosave=True, layout_store=...)`,
which returns an `NdxWindow` (a `ChisurfDockTool` whose central widget is
`emtk.qt_host.ControlHost(app)` -- the lightpath_simulator / globalview
pattern). The menu and the ribbon (both `run_plugin_from_dir` ->
`_show_manifest_gui` -> the manifest's `entrypoints.gui`), the plugin's
`__init__.py`, `mmfdb_launcher.open_path_in_ndxplorer` (burst selection's
output, MMFDB), the trace browser, the MMFDB admin, imaging (`show_source`,
image mode on every new table), H2MM (dwell table) and the ALEX Suite's E-S
step (`open_paths`, `refresh_stored_constants`) all call it.

**ndX has no Qt GUI** (2026-10-02). The Qt window (`core/plot_main.py`,
`ui/`, `widgets/`, the pyqtgraph plotting modules, ~70 modules) was deleted
after ndxplorer `990ebe2`, the last commit that has it; `python -m ndxplorer`
opens the emtk app, and the parity baseline is rebuilt from that commit
(`modules/ndxplorer/tools/parity/README.md`, *Recapturing the Qt baseline*).
Guards: ndxplorer `ndxplorer/tests/test_no_qt.py` (every module imports with
the Qt bindings and pyqtgraph blocked; no source file imports them) and
chisurf `tests/test_no_qt_ndx_window.py` (no `chisurf/` module names
`ndxplorer.core.plot_main`, `NDXplorer`, `make_ndxplorer` or any deleted
module). History: [ndX on emtk](ndxplorer-emtk-port.md).

What the host adds (the app stays ChiSurf-free): `app.chisurf_rpc` = the
in-process client of `rpc_bridge.make_inprocess_chisurf_client` (Send
selection to, the Phasor / FRET window); `app.mmfdb_opener` = File > Import >
From MMFDB through ChiSurf's shared session client
(`picker.inprocess_client()`; no client or no session says why in the app's
message box); the Global View slot `ndxplorer` (the app registers its
constants itself; the window withdraws them on close unless a newer window
holds the slot); drops forwarded to `app.files_dropped`. The FRET menu and the
calibration restore on open are the app's own.

**Host choice: the QPainter host.** `emtk.wgpu_host.WgpuControlHost` forwards
only the left button (no right-click gate/plot menus, no Send selection to),
does not redraw while the app animates (playback, background loads), ignores
the app's window title and cannot be grabbed for a screenshot; the QPainter
host has all of that and draws the 1400x900 frame in ~20 ms (measured with
the cal1 `.pto`, 44 270 bursts).

Tests: `chisurf/plugins/ndxplorer/tests/test_window_routes.py` (both routes
host the app with the client and publish/withdraw the constants; From MMFDB
opens a picked selection with the session client, and says why without one).

## A ChiSurf project opens its stored chains

`ndxplorer.io.loading.kind_for_paths` maps `*.cs.pto` to the `cs_project` importer
(**File › Import › ChiSurf project**, a drop, `--file`). `ndxplorer.io.project_reader`
lists the PTO objects of kind `chisurf.project-entry` named `sampling/*.er4` --
`list_stores(path) -> [{name, rows, columns}]` -- and `read_store(path, store=None)`
reads one (a `ValueError` naming the stores when more than one and none chosen).
`reader_for`/`read`/`load` carry `store`. With several stores the io feature shows
`StoreChoice` (spec `features/io/store_choice.view.json`). `NdxApp.open_path` routes a
`.cs.pto` through the io feature, so a drop asks too. ChiSurf's *Chain diagnostics* page
opens the live project here through `chisurf.plugins.ndxplorer.gui.app.open_in_ndx`
(reuses a live app from `frame.live_apps()`, else `load_and_show_plugin`).

## The status bar

`frame.STATUS_H` (22 px) along the bottom, always drawn: the docks get
`h - MENU_H - STATUS_H`; the bar is `theme.WINDOW_BG` with a 1-px `style.BORDER` top rule,
`show_status` text left-aligned and end-cut with "…" (`_elide_end`, painter-measured), and
`axis_readout()` at the right (the axes, or the data point under the pointer on the map,
`plots.hover`). Loading reports through it ("Loading …", "Loaded N rows from …",
"Loading failed: …"). The old right-aligned status in the menu bar's row (`STATUS_GAP`) is
gone. Before/after PNGs: `/tmp/w3-shots/ndx_before_head.png`, `ndx_after.png` (scratch;
`render_ndx.py` there renders either tree).

## The calibration button asks what it may determine

"🎯 Optimize FRET calibration" runs
`chisurf.core.fluorescence.fret.accurate.auto_calibrate` — **the** accurate-FRET
implementation, the same code the Accurate FRET step runs, not a second one. ndX
evaluates the corrected columns from constants; determining those constants
happens here, and `calibration_bridge.py` is the join.

It used to take every default and write every factor, which is right exactly
once. After that it is usually wrong in one way: γ from a measurement's own
populations is only as good as those populations, and someone who determined γ
on a reference sample wants α and δ fitted *around* it rather than replaced by a
worse estimate. So the action now asks first (the options and their form are ndX's,
`ndxplorer/analysis/fret_calibration.py` + `fret_calibration_options.view.json`,
shown by the emtk app's FRET menu -- the Qt window's `calibration_options.py` dialog was deleted with its toolbar on 2026-09-28): which of α, δ, γ, β, R₀ may be written, which route γ comes from,
whether the light-path priors are used, the bootstrap count, τ_D(0) and the
linker width, and whether the accurate per-burst columns are added.

**The calibration still runs in full** whatever is selected — the report shows
what every factor came out as, including the ones held fixed, because holding
one is a decision and the number it was held against is what justifies it.

**The trap, if this is ever touched:** `auto_calibrate` refines the calibration
object *in place*, so a factor to be kept has to be snapshotted **before** the
call. Reading it back afterwards returns the refined value, and "held fixed"
would silently mean "applied". Pinned by
`tests/test_calibration_options.py::test_a_held_factor_keeps_the_window_value`.

R₀ is off by default: it is not a correction factor but a property of the dye
pair and its environment, and the distance columns depend on it.

**Backgrounds are a separate choice, because they are not determined here at
all.** They are an *input* — every corrected quantity is a count minus one — and
the input whose error is hardest to see: it moves the dim bursts and leaves the
bright ones, which looks exactly like a real sub-population. `measured_background`
reads the rates the background step stored in the measurement's container and
multiplies each by that burst's **duration**, so the background becomes per-burst:
a 4 ms burst carries four times the background of a 1 ms one, which a single
typed number cannot express (kHz × ms = counts, which is why no unit factor
appears in the code).

It reaches the calibration by being subtracted from the counts with the scalar
backgrounds zeroed — identical algebra, since the background only ever enters as
`counts − background`, and the only way to carry a per-burst value through a
calibration object whose backgrounds are single numbers. **Only when there is
something to subtract:** a container with no stored estimate falls back to the
window's constants rather than zeroing them and subtracting nothing, which would
be worse than the setting it replaced.

Measured on the cal1 container: using the stored background instead of the typed
zeros moves γ from 0.826 to 0.795 and α from 0.157 to 0.147.

**And they can be fitted, which is usually what is wanted** — the background is
rarely known. `fitted_background` reads it off the reference populations, each
of which has one channel measuring background and nothing else: an
acceptor-only burst has no donor, so the donor channel is background (`bg_dd`);
a donor-only burst has no acceptor, so the acceptor-excitation channel is
background (`bg_aa`); and the leakage relation `I_DA = α·I_DD + bg_da` gives the
third **as its intercept**. Fitting that line is what separates leakage from
background at all — the usual ratio-of-means shortcut folds the background into
α and then subtracts it from every burst as though it scaled with donor
brightness. Medians, not means, because these are the populations a mixture
model is least sure of.

It costs a second calibration pass, and the two passes are not the same pass
twice: the populations must exist before the background can be read off them,
and once it is subtracted the classification that found them is no longer the
one the data supports, so it is made again. The first pass skips the bootstrap —
only its split is used.

Recovered on a simulation with planted backgrounds (5 / 3 / 7 counts and
α = 0.06): `bg_dd` 5.00, `bg_aa` 7.00, `bg_da` 2.67, α 0.0613.

## Opening a measurement restores its calibration

A calibration belongs to the measurement it was determined on. The Accurate FRET
step already wrote it there — an `accurate fret calibration` artifact whose
`alpha` / `beta` / `gamma` / `delta` / `r0` columns are **constant across the
populations on purpose**, so any row carries the whole calibration. Nothing read
it back. Opening a container therefore gave a window still holding the
*previous* measurement's constants: numbers that look determined, belong to
another file, and correct every burst by the wrong amounts.

`calibration_from_container` reads it (walking up from a run path to the `.pto`,
since every burst reader addresses a run), and `restore_calibration_from_container`
applies it. Only the stored factors are replaced — the window's backgrounds and
quantum yields survive, because those are not what the artifact describes.

In the emtk app the restore is the accurate-FRET feature's
`restore_stored()`, run on every `on_data_changed` (so every route that opens a
table restores); the Qt-window hook `rpc_bridge._measurement_aware` was deleted
with the Qt route on 2026-09-28.

**Under flrCIF's names, not chisurf's.** `_flr_fret_calibration_parameters`
has carried `alpha`, `alpha_sd`, `beta`, `gamma`, `delta`, `gG_gR_ratio` and
`phi_acceptor` all along, and the Förster radius has its own category
(`_flr_fret_forster_radius.forster_radius`). The writer had invented its own
headers, which made the one artifact that most needs to be readable by something
other than chisurf readable only by chisurf.
`accurate_fret/calibration_columns.yaml` declares the schema with those terms —
covered by `test/core/test_analysis_feature_terms.py`, the guard that requires
every declared feature to resolve in the dictionaries — and the writer *and* the
reader both emit from it, which is what stops a stored artifact and the code
that loads it drifting apart. Headers earlier versions wrote (`r0`) still
restore: a file already on disk cannot be asked to follow a newer schema.

**The background comes back with it.** ndX's background constants are rates,
`Bg_<detector>` (kHz) per detector of the setup, and a burst's background is the
rate times its `Duration (ms)` (kHz × ms = photons): `Fg(PIE) = 'S prompt G|G
(photons)' − Bg_G|G × 'Duration (ms)'`. They travel on the calibration object,
because `calibration_to_ndx_constants` maps `bg_dd`/`bg_da`/`bg_aa` onto
`Bg_G|G`/`Bg_R|G`/`Bg_R|R`, so one push carries both.

**Two traps, both load-bearing.** Writing constants directly is not enough: the
values must reach the parameter *table*, since ndX's recompute throttle resets
`constants` from that table on the next parameter event — a value written the
short way is correct only until something happens. And the table is built in
`_deferred_init`, which runs on first show, while a measurement can be handed
over before that; the restore therefore waits for the table rather than applying
into a window that will overwrite it. Both readers also take the **last**
matching artifact: a container keeps every estimate it is given, so re-running
the background step leaves the older one in front.

**And it repopulates.** Restoring on *open* alone is not enough: the container
is the shared surface between the steps, so re-running the background step
writes a new estimate into the same file while the ndX window is still up.
`refresh_stored_parameters` is called whenever a step that owns an ndX window is
revisited — cheap enough for that (one container open, two small artifact reads)
because it compares against **what was last restored from that container**, not
against what the window now holds. So a revisit with nothing changed is a no-op,
a value the user tuned in between is theirs and survives, and a re-run of the
background step reaches the window.

Round trip verified on a real container: planted α 0.0731, β 1.234, γ 0.8642,
δ 0.0519, R₀ 54.3 come back identically and land as ndX's own names —
`gG/gR = (PhiA/PhiD)/γ`, its `beta` = δ, `r` = 1/β.

## "Auto" ranges past the outliers, and a region keeps its meaning

Three defects on the z-axis panel, all about a number on an axis being
meaningless without the projection it was written in.

**Auto ranged to the extremes.** On a real µs-ALEX burst table the photon count
has a 99.9th percentile of 1 108 and one burst at 450 094, so the z axis came
out 60 – 450 094 and the whole distribution drew inside the first pixel.
`axis_helpers.robust_axis_range` now uses the 0.1/99.9 percentiles, with each
end **snapped back out to the true extreme when that extreme is within 5 % of
the robust span**. That second half is what keeps the change from being a
regression of its own: an efficiency running 0 to 1 has no outliers and must
still auto-range to exactly 0 and 1, or "Auto" stops meaning "all of it" on the
data where it always worked.

**A region lost its units when the scale toggled.** `PGRangeSelection` converts
data ↔ view on every read and write, but the pyqtgraph item *stores* view
coordinates and nothing told it the axis had changed. A range written on a log
axis (view 1.78 – 5.65 for counts of 60 – 450 094) became, the moment the axis
went linear, a selection of 1.78 – 5.65 **counts**: a sliver at the left edge
gating away the whole measurement while the range boxes still read 60 and
450 094. The other direction puts the region at 10**60, off the plot. The plot
now keeps its selections and calls `reproject()` on a scale change — read back
through the projection they were written in, written again in the current one.
`_drawn_log` is the record of which that was.

**The z min/max boxes were different sizes**, and the maximum clipped
mid-number. They were in two cells of a `QGridLayout` whose column widths are
set by the *other* rows: the minimum inherited the width of the parameter combo
above it, the maximum that of a bin-count spin box. They now share one cell
through a `QHBoxLayout`, so both stretch equally.

**A trap for whoever tests this next.** A test that toggles log and back without
writing the range in between passes whatever the code does — the item still
holds the linear numbers it started with. The log→linear test has to *set* the
range while the axis is log, which is what `fit_z_selection_to_axis` does.

## A background is a rate; the calibration works in counts

**`Bg_<detector>`, prefilled from the run, rate × duration everywhere (owner,
2026-11-04: "must be Bg_G|G, Bg_R|G, Bg_A|A etc. and prefilled from burst analysis
pipeline! … it is about the count rate, must be all computed correct with count
rates!").** Supersedes the 2026-11-03 `B_<detector>` names; no alias.

* **Names.** One constant per detector of the setup, `Bg_<detector>`
  (`fret_background.background_constant`): `Bg_G|G`, `Bg_R|G`, `Bg_R|R`, or `Bg_A|A`
  for an `A|A` detector. `Bg`/`Br`/`By`, `B_<det>`, the photon numbers `n_bg*` and the
  background phasor `g_bg`/`s_bg` are gone (a flat background's phasor is 0).
* **Equations (`settings/mfd.equations.yaml`).** Every background correction takes the
  burst's photons, `Number of Photons (<det>)` (PIE: `S <window> <det> (photons)`;
  ALEX: `F_*` with `Tau` s × 10³), minus `Bg_<det>` × `Duration (ms)`; E, S and the
  proximity ratio are ratios of counts; leakage is `alpha × Fg` (the corrected donor);
  `f_bg (<det>) = Bg × Duration / N` in the phasor. The duration is the **burst's**: a
  detector's `Duration (<det>) (ms)` is the span of its photons (0 for one, −1 for none)
  and under-counts the background of a burst with few acceptor photons (Fr +5 % on the
  simulation). Same rule in `burst_durations_ms` (ndX calibration) and ChiSurf's
  `accurate_fret.core.burst_durations_ms`; tttrlib's C++ calibration receives per-burst
  counts already (rate × duration) and needs no change. Verified on simulated bursts,
  `tests/test_background_rates.py`: E 0.300, S 0.500 (truth 0.30/0.50); the old
  placeholders 0.32/0.53; old rate ratios with the true rates E 0.31.
* **Alternatives in the engine.** A name may be defined twice (`core/equation_graph.py`):
  the first whose inputs the table has is computed — `f_bg (<det>)` from the burst
  duration, else 0 (a pixel table, which has none).
* **Prefill (`analysis/fret_background.stored_background`).** Opening `m.pto/<run>`
  (the reader records `provenance["run"]`), per detector: the buffer rate of the run's
  calibration report (`<run>/burst_calibration`, `buffer.rates.<det>.B_kHz`; else the
  container's `burst_calibration`), else **`<run>/background`** (table: `Detector`,
  `Rate` kHz, `Source`, `Seconds`; written by ChiSurf's
  `chisurf.core.fio.fluorescence.run_background.write_run_background`, derived from the
  run's burst table), else the container's `background` (Background step, inter-photon
  tail of all photons). Each row's tooltip (`model.constant_notes`) says which. A
  detector with nothing stored gets 0 and says so.
* **Old settings and containers.** `settings/defaults.py`: a user equations file written
  on/before `REDEFINED` (2026-11-04) takes the shipped definition of every shipped
  name (own equations and order stay); `RETIRED` constants are dropped from a constants
  file written before their date. A saved calibration's retired names are ignored on
  restore (`restorable`) — the only read-side concession, needed for the owner's
  existing containers.

Where to pick this up:

1. **Burst MLE's background into `<run>/background`.** Today the Background step writes
   the strict-selection rates (`burst_background/view_model._strict_selection`). Burst
   MLE's own per-detector rate (`MleSession.background_info[det]["rate_khz"]`, source
   buffer/strict/model) should be written with `write_run_background(..., sources=...)`
   by the lane that owns `burst_mle_analysis/core/export.py` (it was being moved under the
   run in parallel). ndX reads whatever `Source` it says.
2. **The Background step runs once.** If it already holds a result, a later burst search
   (a new run) gets no `<run>/background` until the step is re-run
   (`BurstAnalysisHubApp._estimate_background` returns early). Measure: search twice in
   the hub, list the container's objects.
3. **Pixel tables** have no duration column, so their phasor background is 0; a pixel
   dwell-time column would give them `Bg × dwell`.

The two meet at this bridge, and they were not converted. Before 2026-11-04 ndX computed
`Fg = Sg - B_G|G` with `Sg` a count **rate** in kHz (now photons − rate × duration). `chisurf.core.fluorescence.fret.accurate` works on **per-burst counts**
and its `bg_dd`/`bg_da`/`bg_aa` are counts (`f_dd = i_dd - bg_dd`). The push
mapped one onto the other by name.

Both background routes were wrong, in opposite directions:

* **`background="fit"`** estimated the background as the *median counts* of the
  channel that has no fluorophore in each reference population, and wrote that
  straight into the rate constant. On the owner's µs-ALEX file that put
  **Bg = 8, By = 4** into a window whose real background is about **3 kHz** —
  over-correction, and the more so for short bursts. The reported symptom.
* **`background="measurement"`** did the per-burst algebra correctly (rate × the
  burst's own duration) but then pushed the *zeroed* scalars, so ndX's own
  equation columns were left with `Bg = 0` — uncorrected, while the injected
  accurate columns were fine. Nobody had noticed, because the two sets of
  columns are never compared.

`fitted_background` now returns **rates**: a median of per-burst *ratios*
`counts/T` for the two channels that measure background alone, and for `bg_da`
a two-regressor least squares of `I_DA = alpha·I_DD + bg_da·T` — the duration is
a regressor, not an intercept, because an intercept says a 4 ms burst carries no
more background than a 1 ms one. Without a duration column it returns nothing
rather than a count labelled as a rate. The rate is converted to per-burst counts
for the calibration itself (through `burst_durations_ms`, the same helper the
measured route uses) and pushed to the window as a rate.

Recovered on a simulation where the background really is a rate (mean burst
2.79 ms): 1.87 / 1.09 / 2.66 kHz against a truth of 2.0 / 1.2 / 2.8. The old
path would have written 108 and 145 — the median counts.

## Saved calibrations are a FIFO of five, ordered by their own timestamp

Saving a calibration appends to the measurement, and one working session was
enough to leave thirteen `fret_calibration` artifacts in a container — every
reader then walks them all to find one. Keeping only the newest is the other
extreme: the previous calibration is what you compare against when a new one
comes out differently, and the one before that is what you go back to when it
turns out worse. So `CALIBRATION_HISTORY` (in ndX's `ndxplorer/io/fret_calibration_io.py`, moved
there from the plugin's `calibration_io.py` so the emtk app saves the same way) bounds the history at
five and `_prune_calibrations` drops the excess after each save.

**The trap is the ordering, and it only appears after the first prune.**
Removing an object frees its slot and the next `put_blob` reuses it, so from
that point `objects()` is not even a permutation of write order — a FIFO that
trusts position starts discarding the *newest* save, and the reader starts
returning a stale calibration while the file looks perfectly healthy. Measured
directly: nine saves of a distinguishable `gG/gR`, and the value that came back
was the fifth (0.5), not the ninth (0.9). Both the prune and every reader
(`stored_calibrations`, `calibration_bridge.saved_constants_from_container`)
therefore sort on the payload's own `saved_utc`, which is written to the
**microsecond** — at one-second resolution two saves in the same second tie and
the ordering is back to being position's. Pinned by
ndX's `ndxplorer/tests/test_fret_calibration_io.py::test_history_is_bounded_and_drops_the_oldest`
and `::test_history_bound_survives_repeated_pruning`, which fail on positional
order.

## The z marginal is shown whether or not it gates

**Four** places decided whether the third axis had a plot, all keyed on the
"dynamic z-selection" checkbox: the histogram was not computed
(`histogram_helpers.histogram_axes`), and three separate `setVisible` calls in
`plot_update_helpers` hid the widget. But that box arms the *gate* — whether the
z range filters the other plots — and hiding the distribution until the gate is
armed asks for a range to be chosen before it can be seen. The marginal is now
drawn like x and y whenever a third parameter is selected; the checkbox still
decides only whether its range filters.

## Where to pick this up

0a. **PDA = the PDA reader as a plugin; burst_pda retired** (2026-11-23, owner: "PDA reader must become a
   plugin that can process BIDs and Photons to PDA S1S2 histograms for fitting", then "retire burst_pda and
   write the guide, can remove old. also rm pda reader from experiment"; scope chosen: remove PDA, keep cleanup).
   Done: `plugins/burst/pda_histogram` (reader form + Inputs Burst IDs / photons + Help + tour, computes only on
   *Compute S1S2 histograms*); ndX "Send selection to > PDA" hands it the Burst IDs addresses; `Pda2cReader`
   removed from the PDA experiment's readers in `core/registry/data_types.json` (class kept: the plugin, the
   session loader and `burstwise` use it); `burst_pda` deleted, its cleanup moved to `plugins/burst/burst_cleanup`
   (`csc burst-cleanup cleanup`); Burst Analysis step 3.3, ALEX Suite step 8, `auto.run_auto` PDA step, results
   PDA plot and `csc alex-suite pda` removed (`auto.PDA` -> `auto.SELECTION`). Docs: guide 120 (new), 11, 66,
   117, 118, concepts pda2c/burst_cleanup, plugin catalogue regenerated. Reader fix: a bare `.pto` is a stream.
   Figures `66_alex_simple_results.png` / `66_alex_advanced_rail.png` re-grabbed 2026-11-23 from the ALEX Suite
   demo (1400x860, Load example, wait for Results; then Advanced, select cleanup). Open: no demo data generator in the
   PDA histograms tool (the tour has no "Load example" step); emtk shell tests that select *PDA → PTU/HT3/SPC*
   in Read data (`test/native_emtk/test_emtk_shell_readers.py`, `..._pda_reader_scroll.py`, drop routing
   tests) must move to the plugin -- see the test run noted in okf/log.md.
0. **Burst IDs are the handoff, processors own the setup** (2026-11-23, owner: "step 1 when exporting:
   export burst ids ... in datasets in a subfolder burst ids of the burst processing ... the pids are
   passed to a pda, fcs, tcspc processor where the user has a ui and can setup the precise parameters").
   Done: kind `burst_ids`; `register_burst_selection` files each export as a `LinkedDataset` in a
   `Burst IDs` group whose `result_of` is the burst run; `open_burst_selection` no longer computes PDA/
   TCSPC/FCS/PCH with defaults (it only hands `ranges` to the tool); PDA and microtime histogram no longer
   auto-run on receipt; the three tools take a `burst_ids` hand-off (`burst/burst_ids_input.py`) from the
   Datasets Input table. Save > Burst IDs registers the dataset too. Inspection (2026-11-24): the Datasets
   tree was checked in the emtk shell, and the folder unfolds under the run. The tooltip's first line is
   `N of M bursts (x %) · gates`, which the line under the table also shows. The folder row has its own
   tooltip (how many selections), and a Burst IDs row's Source is the container, not the SHA. Double-click
   opens the Table Viewer (`_burst_ids_columns`), titled `<m>: Burst IDs: <gates>`. Guide 120's section
   "What a Burst IDs dataset holds" has the figures `120_burst_ids_tooltip.png` and
   `120_burst_ids_details.png`. To re-grab them, use the demo run from
   `burst_variance/tests/demo_run.py`, an ndX `DataSource` with E/S computed from the prompt/delayed
   photon columns and an S 0.3..0.75 gate, then `persist_burst_selection` + `register_burst_selection`.
   Traps: the demo run's `First File` is NaN, and NaN != NaN reads as a burst spanning files, so set
   the member name. A click suppresses the tooltip until the pointer leaves the row, so hover off and
   back before waiting 0.5 s. Scale (2026-11-24, 1M-burst run, 500k selected, timing script built on
   `_saved_selection` scaled to N): export 1.0 s, container +23 MB (JSON mask + slices), tooltip 0.2 s
   first time then cached by address (the object is content-addressed), details 0.4 s, viewer open
   0.9 s, a frame 1 ms. Fixed on the way: one `Path(...).name` per burst made details and the tooltip
   take 2 s. Model/view (2026-11-24): the Table Viewer shows a Burst IDs
   selection through `BurstIdsModel(TableModel)` (`table_viewer/gui/app.py`). That is a read-only
   tab with no Save buttons; the bursts are held as arrays and each row is formatted when it is drawn.
   emtk 82a72b7 added `TableModel` sources and a cached search text to `DataTable`. At 500k rows the
   viewer opens in 0.56 s; the first keystroke takes 0.46 s (the search text is built), then each
   one takes 10–40 ms (it was 0.5–0.7 s). Export path (2026-11-24, 1M bursts): ndX `selection_to_burst_slices` 0.94 -> ~0.15 s (ndX 8fa281d, one zip over the arrays for one file of one source), persist 1.0 -> 0.62 s (what is left is mostly `json.dumps` of the 1M-entry mask and the pairs), `selection_payload` 0.6 -> 0.1 s, and `read_burst_selection` keeps the last 2 documents (content-addressed), so the export, register, tooltip, details and receiving tool parse the 23 MB JSON once. Shell with a 1M selection: Datasets frame 6 ms, hover 7 ms. ndX `test_burst_bridge` had 10 stale failures (it expected straddling bursts dropped and two streams of a container merged); fixed in 8fa281d. The rest of ndX's suite has 27 unrelated failures (project burst runs, works-without-chisurf), not looked at. The JSON mask could be stored as a packed bit array if containers grow. Possible next: a second view showing the selected bursts' properties
   (E, S, duration) from the parent run. PCH and `fcs_standard` do not yet accept `burst_ids`; unrelated red tests seen on the way: burst FCS tab
   layout (`Add` not drawn), microtime layout overlap ('Curves'), `test_builtin_categories_agree_with_menu_path` (agent manifest).
0. **Micro-time histogram of a selection** (2026-11-16, owner: "compute microtime histograms
   from ndx did not work"). Re-derive on the BmrA µs-ALEX containers with the shell driver in
   `chisurf/plugins/tttr/microtime_histogram/tests/test_alex_container_bursts.py` (synthetic,
   same layout) or by hand: ndX in the emtk shell, open `<file>.pto/<run>`, gate 0.3<S<0.75,
   right-click the map → *Send selection to → TCSPC decay*: the Microtime Histogram dock opens
   on the gated bursts (005: 7041 bursts, ch0 1 718 393 / ch1 1 108 737 photons, dt 12.5 ns,
   identical to `tcspc.from_bursts`). What it was: ChiSurf set no `send_result_opener`, so the
   decay was a text box; the BID dialog's *Compute microtime histogram* said "not available in
   this standalone build" inside ChiSurf too; the tool's `read_burst_ranges` looked up
   `first photon` case-sensitively (real tables: `First Photon`) and split a container into
   its streams although burst indices count through all of them; the ALEX conversion wrote
   micro-time resolution 1 s / one channel. Open: (a) `tcspc.from_bursts` labels ch0
   *green*, ch1 *red* — on these files ch0 is the acceptor detector; the consumer defaults
   should come from the run's detector setup, not `burst_consumers.json`. (b) The tool opens
   with its own default detector (VV 0 / VH 1, polarized); handing it the run's setup would
   make the plot read green/red. (c) `micro_time.channels_per_period` still returns 1 for
   containers converted before the fix (known-issues).
1. Measure: **`.cs.pto` import and the status bar** (2026-10-10): `pytest
   modules/ndxplorer/ndxplorer/tests/test_app/test_io_loading.py
   modules/ndxplorer/ndxplorer/tests/test_app/test_emtk_app.py` (17 + 38 passed), run from the
   chisurf root. The ndX test builds its `.cs.pto` with tttrlib alone (ndX must not import
   ChiSurf); the ChiSurf side cross-checks a project it saved
   (`test/project/test_sampling_roundtrip.py::test_ndx_reads_the_saved_chain_without_chisurf`).
   Open: `list_stores` only lists sampling chains; other embedded tables (datasets, burst
   companions a project may carry later) would need their own entry-name rule.
   Open: the axis readout shows the map's pointer position only; marginals and the z plot
   report nothing. Tried and reverted: putting the readout through `show_status` -- it
   overwrote every message on each pointer move, so it is a separate right-hand field.
1. Open: **Leakage through compound derived columns in the gate-separation ranking.**
   Gating on `Tau (green)` excludes it and every column monotone in it
   (Spearman |ρ| ≥ 0.98: `E_tau`), but `(1-E)*E_tau` still carries τ and tops
   the MFD ranking (κ 0.924 with `R_FRET(PIE)`). Measure: open the MFD folder,
   gate τ 2.5–4.2, *Find informative projections* — see which top pairs are
   functions of τ. A fix needs the equation graph (`core/equation_graph.py`
   knows each derived column's inputs): exclude every column downstream of a
   gated one. Tried and rejected: a Spearman test against combinations (too
   slow, and a threshold would drop genuinely correlated parameters).
2. Open: **Population structure and point masses.** 2-means reads a pile-up at a fit
   bound or sentinel as a population: on the MFD folder the top structure pairs
   are the red-channel fit columns with `-1` in 22 % of bursts (unfitted,
   mostly donor-only) — interpretable, but an artefact of the fit's sentinel.
   The ≥ 5 % smaller-group rule removed `rho = 10⁴` (2.7 %); flags (< 20
   distinct values) are skipped. Tried and rejected: stripping edge point
   masses with a gap test — it also strips an exact `E = 0` donor-only
   population. The honest fix is sentinels declared per feature
   (`burst_features.yaml` already names them for chisurf's own writers).
3. Measure: **Ranking is 12–16 s for ~1 500 pairs** (5 000 bursts; kNN ~8 ms,
   structure ~11 ms per pair on the arm64 box). Fine streamed; a table of 100
   columns (4 950 pairs) would take a minute. Measure with
   `ProjectionRanker(...).compute_score` over `iterate_states()`; batching
   states per worker call is the obvious next step before any C++.
4. Open: **Not yet ranked:** fit models by χ²ᵣ/AIC and gate combinations by purity
   (the other two uses the data-mining-suite note lists); applying a z row enables
   the z gate checkbox but leaves the folded *z axis* panel folded.

5. Measure: **Playback on a real burst folder.** The gate, the panel and the axis
   detection are covered headlessly
   (`ndxplorer/tests/test_playback_controller.py`,
   `tests/test_ui/test_playback_panel.py`,
   `tests/test_ui/test_open_image_hdf5.py`), all on synthetic tables. What is
   *not* measured is what playing back an hour of real bursts costs: a redraw is
   ~20 ms on the sizes those tests use, and the panel offers up to 60 fps. Take
   the measurement by timing `update_plots` over a loaded `.bur` folder at
   several step counts before deciding whether the speed cap needs lowering or
   the redraw needs to skip a tick it cannot keep up with.
   - Measure: **The trap:** the mask is cached on
     `(axis, mode, position, n_steps, bounds, data_version)` and the *identity*
     of the array returned by `DataManager.get_value_mask` is load-bearing
     downstream. A benchmark that rebuilds the controller per step measures the
     uncached path and reports a cost the app never pays.
6. Open: **`integrate` mode has no normalisation.** Each step draws more points than
   the last, so a colour scale that autoranges makes the early steps look empty
   and a fixed one makes the late ones saturate. Neither is wrong; there is
   simply no decision recorded. Deciding it (autorange per step vs. fix on the
   final frame) is what makes integrate mode readable rather than merely correct.
7. Open: **Nothing exports a playback.** The obvious next thing a user asks for after
   watching a population move is a GIF/MP4 of it, and the screenshot helper
   (`utils/screenshot_helpers.py`) already grabs a single frame. Stepping it over
   the range and encoding is a small job that has not been done.
8. Open: **ndX still owes a `?` and a Guide.** It is on
   `test/plugin_help_guide_allowlist.txt`: no `add_toolbar_help`, no
   `gui/guide.json` anywhere in the module. Every *control* now carries a
   `description` (the playback panel's are in its view spec, and AutoForm turns
   them into tooltips), but a dense window of documented settings is still
   unusable without a tour that says which control to touch first. The playback
   panel is the natural opening step of one, since it is the only control that
   changes what the plot means rather than how it looks.
9. Tried and reverted: **Tried and rejected: a fixed window width in seconds.** It was the first
   design, and it makes playback duration proportional to acquisition length — a
   three-minute playback of a one-hour measurement and an instant one of a short
   file. A fixed *step count* was chosen instead, so the wall-clock length of a
   playback is the same whatever the file; the width is derived and shown in the
   readout.

## Find informative projections: the views are ranked, not hunted

**View ▸ Find informative projections…** ranks every x/y pair and **View ▸ Find
informative projections (z axis)…** the third axis; both sit directly below
*UMAP* and, like it, are disabled while no table is loaded. Clicking a row sets
the axes. They started as buttons under the y picker and in the z panel; the
user found that position bad, so they became two `QAction`s declared in
`plotting/plot_main.ui` beside `actionUMAP` (one action per panel, as UMAP is one
action) -- which also puts them under `update_ui_enabled_state`, the same
data-gating UMAP gets, with no enable logic of their own. It is the data-mining suite's VizRank
(what was taken and how it departs: `okf/references/orange3-adopted.md`); the
theory of the three scores is `docs/concepts/multidimensional_exploration.md`
(*ranking the views*), the workflow `docs/guides/46_ndxplorer.md`.

| Piece | Where | What it owns |
| --- | --- | --- |
| framework | `ndxplorer/analysis/vizrank.py` | Qt-free `Ranker` / `AttrRanker` / `AttrPairRanker`, `run_vizrank` (score, then check cancel; throttled batches), `ScoreList`, `RunState` |
| scores | `ndxplorer/analysis/projection_scores.py` | `RankingTable` (one shared subsample, displayed coordinates), `knn_separation`, `correlation`, `cluster_index`, `ProjectionRanker`, `ParameterRanker` |
| panel | `ndxplorer/analysis/vizrank.view.json` + `analysis/vizrank_model.py` | the spec (drawn by `emtk.view_form`, the table a `data_table` section) and the Qt-free `VizRankModel`. It runs on an injected *runner* and continues through an injected `defer`: `emtk.tasks` slices and the next frame in the emtk app |
| context + model | `ndxplorer/analysis/projection_rank_model.py` | `build_context` (numeric columns, axis settings as views, gates → rows, classes) and `ProjectionRankModel` |
| emtk wiring | `ndxplorer/app/features/playback_export.py` | the same panel in an `emtk.dialog_window.DialogWindow`, with its Guide tour and `?` help |

**What the classes are.** The gate (inside vs outside; all rows ranked), each
gate as its own population (bursts in exactly one gate), the clusters (noise
label dropped), and the z parameter (ids when ≤ 10 integer values, else a
quantity). Without a gate or clustering the panel opens on *population
structure*: the z parameter is always offered but is no sign the user wants
separation by it.

**Three traps, each found on the real MFD folder.**
* A 0/1 fit flag (`BIFL scatter?`, `r0 (green)`) is a perfect 2-means split:
  every top structure row was one. Structure skips columns with < 20 distinct
  values.
* A clump at a fit bound (`rho = 10⁴`, 2.7 %) is also a perfect split; the
  smaller group must hold ≥ 5 %.
* Excluding the gated parameter is not enough when a transform of it is a
  column: `E_tau` separated the τ gate trivially. Columns monotone in a gated
  one (Spearman |ρ| ≥ 0.98) go too; compound ones still leak (item 1 above).

**A data change discards the panel.** Its settings carry a key over the table
(`data_version`, columns, axis settings, gate keys); the z parameter and the
clustering only matter to a ranking separating by them. A stale panel is rebuilt
when its View-menu entry is chosen again.

## Playing a measurement back

A burst table is a time series: each row carries `Mean Macro Time (s)`, made
monotonic across every `.bur` file of a measurement by the reader
(`io/reader.py::_process_burst_analysis_dir`, which also rebases milliseconds to
seconds — the HDF5 and CSV readers do neither, so a table loaded that way still
spells it `(ms)` and restarts per file). A static 2-D histogram integrates that
time away, which is why a photobleaching sample and a stable one with broader
populations draw the same picture.

This used to be two features. An image stack got a frame selector — a spin box,
five transport buttons and a timer in the `Image` group box — and burst data got
nothing; the frame-column detector explicitly rejected any column whose name
contains "time". They are now one:

| Piece | Where | What it owns |
| --- | --- | --- |
| `PlaybackController` | `ndxplorer/core/playback.py` | Qt-free. Axis, mode, step, step count, bounds; produces the keep-mask and the scalar key it was built from. |
| `PlaybackViewModel` | `ndxplorer/plotting/playback_view_model.py` | The form binding, with no toolkit. Every field is a property forwarding to the controller. Playing is a flag plus a due time: `tick(now)` steps when a step is due, at most one per call. The emtk app ticks it from its frame loop, so it plays in a browser. |
| `playback.view.json` | `ndxplorer/plotting/` | The panel: axis combo, step count, step slider, transport row, mode radios, speed slider, live readout. Rendered by ChiSurf's [AutoForm](../subsystems/gui-autoform.md) as a foldable `panel`. |
| playback axis on load | `app/features/playback_export.py` (`frame_column`, `macro_time_column`) | Picks the axis after **every** load — frame index first, then macro time, else idle with all columns offered. |

The panel opens **folded** — it is the block a user sets up once and then wants
out of the way — and the fold state is remembered on the view model rather than
re-read from the spec, because the step slider's range is the step count and
changing it rebuilds the form. A spec that re-asserted `collapsed: true` on every
rebuild would fold the panel under the hands of the user who just opened it.

The three modes are three questions. `window` (`edges[i] <= v < edges[i+1]`) is
the population as it was then; `integrate` (`v < edges[i+1]`) is everything so
far, which converges to the static plot and shows a late-arriving population
arriving; `stack` is no gating, and is how a file opens.

Two details carry the design:

- **A frame index is the same gate.** Its bounds are pushed half a step outwards
  (`lo = -0.5`, `hi = n − 0.5`, one step per value), so a window over it reduces
  *exactly* to the `column == frame` the frame selector did. That equivalence is
  pinned by a test; without it the unification would be a second implementation
  wearing the same name.
- **The last step includes the top edge.** Half-open on every step leaves the
  largest value — the last burst, the last frame — in no step at all, so playing
  to the end shows an empty plot.

The slice reaches the data layer as `MaskState.slice_mask` plus
`MaskState.slice_key` (`core/data/mask_state.py`). The array is never in the
cache key: it is expensive to compare and, compared by identity, wrong. The key
is the scalars.

## The plot-control dock is folding, block by block

Playback arrived as an AutoForm `panel` and got a fold for free, which made the
asymmetry with the rest of the dock the obvious next thing. **Histogram** follows
(`plotting/histogram.view.json` + `histogram_view_model.py`), but by a different
route: its thirty-odd controls are the ones `plot_control.ui` declares, wired to
the axis/scale/histogram mixins by `objectName` and read from a dozen tests as
`control.comboBoxSelX`, `control.n_xhist_2d`, `control.xmin`. So the panel
**adopts** that widget instead of rebuilding it, through the `embed` section's
new `attr` option (chisurf-side: `embed` could only *construct* a fresh widget,
which is the wrong half for anything `uic` built and something else is wired to).

Wrapping it turned up a defect that had been there all along and was merely
hidden: `QGridLayout.replaceWidget` — used to swap four min/max spin boxes for
pyqtgraph's — takes the old widget out of the layout but leaves it a **child**,
and a child no layout positions draws at (0, 0). All four sat stacked in the
top-left corner as one spin box reading `0`. The group box's title bar had been
absorbing them; without it they landed on the x-axis row and ate the `x:` label.
`deleteLater()` was already being called and does not help: the deferred-delete
event is only processed when the event loop unwinds past the level the widget was
created at, which never happens for a panel built headlessly. `setParent(None)`
first, then delete. A test asserts no child of the histogram panel is outside a
layout.

`z axis`, `Draw Mask` and `Selection` followed the same way, so the dock is five
foldable panels and **no group box at all** — their order and fold defaults are
`plotting/plot_panels.view.json` rather than the `.ui`. Two of them were
*checkable* group boxes, and their check state was not decoration: it gated the
z plot and mask drawing. A collapsible box has no such state, and conflating the
two would mean a panel someone tidied away silently stopped gating, so each got
an explicit check box inside the panel — `checkBoxEnableZ` and
`checkBoxEnableDrawing`, which every call site now names.

A real AutoForm port of those controls — `value` and `choice` sections instead
of an adopted widget — is a separate change with a separate payoff (tooltips,
generated docs, state save/restore) and a large blast radius through the mixins.

## The window's docks are ChiSurf's

`plot_main.ui` declared five `QDockWidget`s and the window tabified three of them
by hand (`arrange_docks_preserving_geometry`, now deleted) and hid the other two.
They are one `DockArea` now (`utils/dock_conversion.py`), the same widget the fit
windows use: styled draggable tabs, drop-to-split in any direction, a context
menu, and an arrangement that could be persisted.

The panels themselves are untouched. A `QDockWidget` is a *container*, so the
conversion lifts its contents out — the widget `uic` built and everything else is
wired to — hands them to the dock area and disposes of the container. Three
details carry it:

- **Take the contents out before removing the dock.** `removeDockWidget` on a
  dock that still owns its widget takes the widget with it.
- **The attribute keeps its name and gains a new referent.** The window enables
  and hides these by name (`dockWidget_Parameters`, …), so each now points at the
  panel rather than at a container that no longer exists; otherwise every
  `setEnabled` becomes a silent no-op.
- **A dock tab is shown through the area, not by the widget.** The Fit action
  drove `QDockWidget.setVisible`; hiding the *widget* of a tab still in the bar
  leaves the tab there with nothing behind it. It calls `showTab`/`hideTab` now.

Panels stay on the left and the plot splits off to the right — where the Qt dock
had them, because moving a column someone reaches for without looking is a change
with no upside.

## Redraws: group and dispatch

Every control that changes what is on screen calls `request_plot_update`.
Requests inside one 40 ms window are grouped and dispatched **once**, with
`skip_clustering` OR-ed across the batch — so a control that fires continuously
(a dragged region, a spun value, a held key) costs one redraw per frame rather
than one per signal. `update_plots` is called directly only where the redraw has
to have happened before the next line runs: a load that just replaced the data,
the explicit *Update plot* action, and the parameter throttle, which times its
own redraw to size its next window.

Two things had grown around that rule rather than through it:

- **The z selector was polled, not listened to.** A 500 ms `QTimer` compared
  `selection_z.get_range()` against the last value it had seen; the region emits
  when it moves and nothing was connected. Measured on 200 000 bursts through
  the real loader, a paced 1.3 s drag got **4 updates — 3.1 per second** while
  one redraw costs ~25–40 ms. Connected to the region's live signal it is **20
  updates — 16.3 per second**, and the poll is gone. Listening to a *live* signal
  is cheaper than polling only because the dispatch is debounced; wired to an
  undebounced redraw it would be one redraw per mouse move.
- **Four handlers computed every histogram twice** — the z-axis toggle, the
  weight check box, the weight column and dynamic selection all called
  `update_histograms()` and then `update_plots()`, which fills them itself. The
  same pattern had been found and fixed once before, elsewhere, so it is worth
  grepping for the pair rather than assuming it is gone.

## Gating: one path, one answer

`plot_main._collect_mask_state()` is the only place the GUI is read to decide
which points are visible. It gathers drawn selections, the z-range, the isolated
cluster and the playback slice into a Qt-free `MaskState`;
`DataManager.get_value_mask()` applies all of them and caches on
`(data_version, state.key())`, deliberately returning the *same array object*
while nothing changed, because the histogram layer keys on that identity.
Polarity throughout: `True` means **excluded** in the value mask, `True` means
**keep** in the slice mask that feeds it.

## Related

- [AutoForm](../subsystems/gui-autoform.md) — the panel is a view spec, not widget code.
- [Burst companions](../subsystems/burst-companions.md) — where the columns ndX merges come from.
- [Burst analysis](burst.md) — the plugins that write tables ndX opens.
