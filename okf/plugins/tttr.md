---
type: Plugin Group
title: TTTR tools
description: Photon-stream tools for converting, browsing, shifting, splitting, previewing and summarizing TTTR data.
resource: chisurf/plugins/tttr/
tags: [plugins, tttr, photons, converters]
timestamp: '2026-07-05T00:00:00Z'
---

The `tttr/` group works directly on Time-Tagged Time-Resolved photon streams.
These tools are close to [data IO](/subsystems/data-io.md): most load files via
the TTTR backend, then either transform files, extract metadata/traces/images,
or compute quick diagnostics before downstream [burst](/plugins/burst.md),
[FCS](/plugins/fcs.md), [fluorescence-decay](/plugins/fluorescence-decay.md),
or [imaging](/plugins/imaging.md) analysis.

**No TTTR hub (2026-10-19).** The former `tttr_toolbox` meta plugin ("TTTR Tools")
was removed: in the emtk shell every tool is its own dock, so a window listing
five tools added nothing. ALEX Creator, Audifier, Count Rate Analysis,
Microtime Shifter and Photon Table are plain buttons of **Tools › Photon data**
(alphabetical, like every other group). The one thing the hub owned was a
shared **0. Setup** step for Count Rate Analysis and Audifier; both always
embedded their own `ChannelDefinitionWidget` when not hosted, and a setup saved
there by name lands in the setup library every tool reads, so nothing was lost.
The hub's help text (the two clocks, "keep the originals", "re-check the IRF")
lives in the concept `docs/concepts/tttr_stream_tools.md` and guide
`docs/guides/101_photon_data_tools.md`; each tool keeps its own `?` and Guide.

| Plugin dir | Display name | What it does |
| --- | --- | --- |
| `ptu_alex_creator` | Tools:Photon data:ALEX Creator | Converts macro-time ALEX modulation into micro-time / PIE-style files; supports single, batch, and merged output plus histogram inspection. |
| `tttr_microtime_shifter` | Tools:Photon data:Microtime Shifter | Applies global and per-channel micro-time shifts to TTTR files with replayable transform metadata. |
| `tttr_header_edit` | File:Data:TTTR Header editor | Views/edits header tags of any tttrlib-readable container (PTU/HT3/SPC/HDF5, auto-detected) through a declarative view; saves the edited header as PTU (the only container that persists arbitrary tags losslessly), copying the source photon events. |
| `tttr_time_windows` | File:Data:TTTR→Time-Window BIDs | Splits TTTR files into fixed-duration Burst-ID windows. Own window in File › Data; keeps its options between sessions. |
| `trace_browser` | Spectroscopy:Single-Molecule:Trace Browser | Browses folders of PTU/TTTR intensity traces, stores ratings/annotations, previews traces, and exports selections. |
| `tttr_image_browser` | Imaging:Tools:Image Browser | Browses TTTR files in a folder and previews the per-detector-window intensity mosaic. GUI is the shared `image_browser` AutoForm section over a Qt-free view-model (file list with star ratings + size, mosaic canvas with per-tile labels, editable annotations, rating filter, drag-drop) on the existing Qt-free core + RPC; exports TIFF/DOCX. |
| `tttr_count_rate_analysis` | Tools:Photon data:Count Rate Analysis | Computes per-channel count rates across many TTTR files; carries its own detector editor. |
| `tttr_lut_tools` | Tools:TTTR:LUT Tools | Builds micro-time lookup tables and channel-LUT settings. |
| `microtime_histogram` | Spectroscopy:Fluorescence decay:Histogram-Microtime | Creates and inspects TTTR micro-time histograms. |
| `audifier` | Tools:Photon data:Audifier | Converts photon streams to audio with a live micro-time/lifetime waterfall preview; carries its own detector editor. |
| `photon_table` | Tools:Photon data:Photon Table | Lists the records of a TTTR file (routing channel, micro time, macro time) with a channel filter. |

Several tools expose CLI and service entrypoints in `manifest.json`, especially
the file-transforming workflows (`alex.*`, `microtime_shift.*`,
`tttr_time_windows.*`, trace/image-browser APIs). GUI state is increasingly
data-driven through AutoForm `*.view.json` files and shared toolbox shells.

See also [compiled modules](/subsystems/compiled-modules.md), [fluorescence domain](/subsystems/fluorescence-domain.md),
and [plugin system](/architecture/plugin-system.md).

## Hub icons

Every emtk hub (Image Tools, Calculators, Wizards, Games, Setup,
Trajectory Tools) draws each
sub-tool's pictogram in front of its name with emtk's
`im.selectable(label, selected, icon=...)`, which gives the icon a square slot
one frame high so every label starts in one column. The icon comes from
`chisurf.emtk.plugin_icons.entry_icon(entry, *refs)`: the hub entry's own
`icon` if it names one, else the child plugin's manifest `icon`, else the
package's module-level `icon` (the main menu's resolver order, read from source
without importing the child). A sidebar sized from its labels adds
`im.selectable_icon_width()`.

Traps: typed into the label instead, a colour emoji draws wider than the one
cell the layout measured and runs into the text, and U+FE0F (in `⏱️`, `✂️`, `🏷️`)
draws as a missing-glyph box — `selectable` strips presentation modifiers. A
pictogram shared by two rows of one hub defeats the point; the 2026-10-05 pass
made Image Tools (Coloc 🔗, Drift 📌, Region MLE 🧩, PSF 💠), Structure Tools
(FPS JSON 📝, Docking ⚓) and Setup (Settings 🛠️, Acquisition 🎚️, AI 🤖,
Packages 📚) distinct.

### Where to pick this up

1. Open: **New hub**: pass `icon=entry_icon(entry, <child entrypoint or plugin path>)`
   to `im.selectable`; a test that pins "no emoji in the list" is now wrong —
   the calculator-hub tests show the replacement assertion (emoji
   only as row icons).
2. Open: **Re-check duplicates** when adding a child: list a hub's icons with
   `entry_icon` over its registry (one line of Python) before committing.

## Where to pick this up — cancellable native trace fitting (2026-10-07)

HMM/BIC workers now propagate a cooperative callback through GaussianHMM
EM/SQUAREM maps and the state-count scan; CancelledError is never converted
to a failed-fit NaN. The real toolbar Cancel was clicked through Driver with
the 10,001-bin demo loaded. Previous completed outputs are retained and a
cancelled fit does not export. Before/busy-after/cancelled PNGs were inspected;
EM/SQUAREM parameters/states and likelihood/BIC match the captured baseline.
47 targeted regressions plus the legacy numerical oracle pass. The two old
pointer cases require the matching rebuilt IMP.bff FitResidualFunction provider
to recover dwell-fit tau labels; this is a provider-root issue, not cancellation.
Continue PRD-154's guarded e2e acceptance after that provider is installed.


## Native microtime histogram retirement — 2026-10-07

The public CLI/manifest and remaining lifetime panel now use the existing native AutoForm histogram app; wizard.py/UI and its old Qt reference are retired. Immutable measured arrays/fullsettings replace recomputing the deleted legacy widget. Five print-only scripts retire while the independent fortune assertion remains unchanged. The saved BID setup publisher synchronizes the editor before replacing the completed model; switching polarization merges/splits the current ordered routes and retains explicit timing/G/shifts/manual channels. Scientific model and package initializer bytes/modes remain unchanged.

The plugin supplies a synthetic PTU Demo (3000VV/1500VH,32ps micro/25ns macro clocks,4-bin/.128ns FWHM) and real Guide awaits Demo then Compute. Current native defaults/scientific outputs preserve provider timing; the headerless BH3.2958984375ps is not independent instrument calibration and explicit25ps is validation only. Three polarized measured exports match the legacy bytes. Unpolarized output corrects the extra-all-source-VH bug:135967selected/4096rows rather than319624/8192. All17 final images were inspected, including legacy-host and complete detector controls; paired docs and3realfigures accompany the source.

Parent112 targeted cases pass in three isolated normal-exit groups; scoped Ruff14/mypy6 are clean. The actual policy guard identified one stale Qt GUI allowance after entrypoint retirement; removing only that line makes all285 policy cases pass/16expectedskips, with other available guard files already green. No allowance or skip added. W1 next is ordered Burst13, then Channel14 and shared Designer helper cleanup.

## ALEX Creator automatic excitation regions — 2026-10-09

Loading detects all resolved phase candidates at the configured instrument
period using every routing channel. Three-color and higher phase counts are
supported; candidates retain neutral names, editable circular bounds, detector
grouping and explicit transition/heterogeneity warnings. Review and overlays do
not filter photons or assign laser identities. Histogram and export remain usable
when detection is inconclusive. Generic unknown-period inference remains absent.

TTTRlib `c783fe00a` fixes integer `(macro - shift) % period` across uint64
macro times and signed shifts, and preserves high bits in the bulk getter.
Both test and arm64 providers rebuilt; 33 independent native regressions pass.
Single/batch/merge preserve the conversion contract and reject output phase
truncation before writing. A copied output header keeps loaded metadata intact.
[Scientific assumptions](../../docs/concepts/us_alex.md) and
[workflow](../../docs/guides/100_alex_creator.md) describe multiple phases and
record capacity.

## Photon Table lists every record, markers by kind (2026-10-13)

`photon_table` lists **every** record of a TTTR file, not only photons: each row
carries a *kind* (photon, pixel, line start, line stop, frame, other marker),
the marker kinds coloured in the Kind cell, with a Kind filter beside Channel
and a per-kind count line in the summary. The kinds are tttrlib's answer
(`CLSMImage.get_record_kinds`, tttrlib `54422de06`): a file whose header
describes an image scan (`CLSMImageInfo.from_header(...).is_valid()` or a
`BH_SPC_ReadingRoutine` tag) is classified by a pixel-less `CLSMImage`, so a
record is a line marker exactly when image reconstruction treats it as one;
any other file has unnamed markers (`classify_records_events` with empty
settings → *other*). Names, codes and colours are declared once in
`photon_table/core/record_kinds.yaml`; a colour is a category of the shell's
vocabulary (`chisurf/emtk/task_colors.yaml`, same fill in both themes, ink
picked for contrast by the emtk table's `background` column map, filled in by
`gui/app.py:kind_backgrounds`). There is no overflow kind: tttrlib folds
overflow records into the macro times. Docs: guide 108, `gui/help.md`.

### Where to pick this up

1. Open: **tttrlib rebuild is required for names.** Until the env's tttrlib is at or
   past `54422de06`, `classify_records` warns (`RuntimeWarning` naming the
   missing `CLSMImage.classify_records_events`) and lists every marker as
   *other*; the scan tests skip. Measure: `python -c "import tttrlib;
   print(hasattr(tttrlib.CLSMImage,'get_record_kinds'))"`. Trap: the arm64
   env imports tttrlib through an editable `ScikitBuildRedirectingFinder`, so
   `PYTHONPATH=<scratch build>` does **not** override it — drop that finder from
   `sys.meta_path` first (what the session's dev-build runs did).
2. Open: **Header semantics, not routine guesses.** Leica SP5 PTU
   (`test/data/clsm/Leica_SP5.ptu`): the header names frame 4, line 1/2, so the
   210 records on channel 6 (the SP5 routine's second frame channel) are
   *other marker*. Only an explicit `reading_routine='SP5'` would call them
   frames; the table deliberately has no routine picker. Add one only if a user
   needs SP5 conventions on a header that lacks them.
3. Open: **Narrow windows.** Six columns at 500 px scroll sideways (Macro time has
   `min_width` 84 so its value never elides). `Record` declares
   `collapse_order: 1`; it drops first once the installed emtk carries the
   column-collapse work (emtk 9bdd67a) — re-render at 500×500 after the arm64
   emtk sync.
4. Measure: parity baseline: BH_SPC132 (no markers) still matches the recorded Qt tool
   word for word except the deliberate renames listed in the parity test's
   docstring (`Record`, `First record`, `records 0–200`, the Kind column/filter).

## Large recordings: what stalls the window and what holds memory (2026-12-25)

**The read is not the stall.** tttrlib (0.27) releases the GIL while it reads a file, fills an
image or computes its maps (65 M photons: longest hold 5-20 ms). A window stands still for work
done *on the UI thread*, or for Python / numpy that loops over all photons holding the GIL.

Rules for a tool that takes photons:

- Read through `staging.open_tttr` (`apply_lut=False` for stored micro times): one shared reading
  per file. **Never change a shared handle**; `append` lengthened the first file of a dataset for
  every other tool with every call. Several files: `staging.open_tttr_joined`, or `cache=False`.
- Take columns with `photon_views.photon_column` (a read-only view). `tttr.macro_times` and the
  others copy the column on every access.
- The channels of a file: `tttr.get_used_routing_channels()`, never `set(int(c) for c in ...)`.
- Work on a worker: `emtk.jobs`, `SnapshotJob`, or `BackgroundBuild` (start, `collect()` per frame).
  Compute what a frame shows once per file or filter, not per frame.
- An in-process service client passes arrays, not JSON lists (54 M Python integers for 18 M photons).
- A file checksum reads the whole file: `links.digest_known` first, and a worker when it is not.
- Stored per-frame counts: `imaging.compact_counts` (1-2 bytes a pixel, not 8).

What is kept, and for how long: the readings (512 MB, the newest whatever its size) and the filled
images (`pixel_maps._CLSM_PIXELS`, 30 million pixels of all frames = 480 MB) go after `TTTR_CACHE_IDLE_S` = 5 minutes without a read. The imaging
worker process is gone: it existed because reads used to hold the GIL.

A trace of any length is cheap to draw: emtk reduces a dense left-to-right line to the first,
lowest, highest and last point of each pixel column (2 M points: 1260 -> 34 ms a frame).

Measured with an 18 M photon PTU, 12 s after handing it to the tool (longest stall on the UI thread):

| Tool | before | after | peak memory |
| --- | --- | --- | --- |
| FRET check | 10.8 s | none over 0.1 s | 1359 -> 1299 MB |
| ALEX suite | 6 s | 0.3 s | see below |
| Excitation windows | 2.7 s, 6.5 s in all | 0.1 s | 315 -> 435 MB |
| Burst analysis | 2.4 s | 0.3 s | 700 -> 496 MB |
| 2D-FLC | 1.9 s | none | 1424 -> 327 MB |
| Burst MLE, IRF file | 1.4 s | none | 722 -> 838 MB |
| Photon table | 1.0 s, 10 s in all | none | 655 -> 394 MB |
| Time windows | 0.9 s, 8.5 s in all | none | 521 -> 377 MB |

### Where to pick this up

- Open: the ALEX suite peaks at 1.2-1.7 GB in the background: `detect_alex_period` (`alex.py`).
- Open: the FRET check takes 1.3 GB: `_micro_histograms` (`detect.py`) and `_burst_sum` (`pipeline.py`) build
  several 8-byte arrays per photon.
- Open: tttrlib's `CLSMImage` takes 16 bytes per pixel and frame, and three times that once a per-frame
  mean time or phasor was asked for (it keeps a photon list per pixel): 0.4 -> 1.3 GB for 93 frames of
  512 x 512 with 3 M photons. `pixel_maps._forget_clsm` lets it go, and the frames of a long scan
  are computed in blocks; the repair belongs in tttrlib.
- Open: `TTTR.acquisition_time` in tttrlib copies all macro times twice for one difference.
- Measure: what is left of the stalls (0.3 s, once): first imports and the mmfdb
  client's start.

## Writing photon files (2026-12-28)

**A record holds a limited number of micro-time channels.** tttrlib stores a larger micro time as the
largest one the record can hold, without a message:

| Format | Channels | Markers |
| --- | --- | --- |
| PTU, HT3 | 32768 | yes |
| SPC-130, SPC-600_4096 | 4096 | SPC-130 only |
| SPC-600_256 | 256 | no |
| SM, CZ-RAW, T2 records | none | no (T2: yes) |
| Photon-HDF5 | 65536 | no (a marker comes back as a photon) <!-- nomenclature: ok (name of the file format) --> |
| PTO | 65536 | yes |

An HT3 file with 32768 channels written as SPC-130 had 27 % of its photons in channel 4095.

Rules for a tool that writes photons:

- Write through `staging.save_tttr(tttr, path, container)`. It refuses micro times that do not fit and
  raises when the write failed; `TTTR.write` answers a failure with `False`, which nobody read.
- A tool that changes the format joins channels first: `micro_time.largest_storable_micro_time(header)`
  gives the width, *Split and convert* (`_fit_photons`) is the example. It says what it joined or left out.
- Delete or replace an original only after the new file was read back (`_check_written`), and keep it
  if the new format holds less.
- An `.spc` file says nothing about the width of its micro-time channel. Without the `.set` file beside
  it a reader takes macro clock / 4096.

**`.sm` files.** The format has no markers. tttrlib from 0.24.4 to 0.26.2 never set the event types
when it read one: the column held what was in the memory, and a file converted to `.ptu`, `.ht3`,
`.spc` or `.pto` kept it. Times and channels are right. How to recognise such a file: a `.pto` with
the tag `_pto_photons.source_container_type` = 7 and an event type other than 0; for the other
formats, markers in a measurement that had none. The repair is to convert the `.sm` file again.
`photon_mask` takes every event of a stream from `.sm` as a photon and says so once in the log, so
decays and rates from an old container are right. tttrlib warns when it reads such a table and
leaves the values as they are.

**Count rates.** The time runs from the first to the last photon, so a part of a longer measurement
has its own length. File type, clock and linearisation come from the setup, in the window and on the
command line (`counting.reading_of`). A mean rate above 10 MHz is named: no detector counts that, the
file was read as another type.

### Where to pick this up

- Open: the devices record through libphacq. Its `.spc` writer ignores a failed write (`spc_writer.cpp`), its
  PTU writer a failed close (`ptu_writer.cpp`): on a full disk the last records are missing without a
  message. To be repaired there.
