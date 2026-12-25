---
type: Reference
title: Use case — TAC linearization (micro-time LUT calibration)
description: Compute a per-routing-channel TAC-linearization LUT from a flat-light measurement in the Channel Definition editor's LUT Tools, add it to the detector setup, and have every later TTTR read linearized at the staging seam.
tags: [usecase, tttr, lut, tac, calibration, detector-setup, dnl, gui]
timestamp: '2026-07-26T00:00:00Z'
---

# Use case: TAC linearization (micro-time LUT calibration)

**Goal:** the instrument-calibration step that sits *underneath* every
micro-time-based analysis. Some TCSPC hardware (notably Becker & Hickl SPC-130)
digitises the photon arrival time on a TAC whose channels are not exactly equal
in width — **differential non-linearity (DNL)**. Left uncorrected, the distortion
propagates into every lifetime fit, every filtered-FCS filter and every PDA
micro-time gate. The user therefore measures **uniform (flat) illumination** once,
computes a **look-up table per routing channel** from it, stores the LUTs in the
detector setup, and from then on every TTTR read is linearized automatically.

## Where to pick this up

- Open: per-setting code width from the full model built into `build_reference_tables`, in place of
  the tail-only width scan.
- Open: a stage-2 table estimator in tttrlib that takes several references with fixed or free
  lifetimes and the IRF-convolved periodic model.
- Open: the IRF of the Q525C setting at the rise; DNA needs two lifetimes plus the buffer term (it
  takes 33-56 % of the DNA counts), its lifetimes are not trustworthy yet.
- Open: install the new tttrlib into `arm64`, an RPC method for the reference path, a GUI action for
  the two-stage settings (details below).
- Measure: more Rh110 for the Q525C setting (at least 10 times the sample), and flat light plus Rh110
  at two delays on one SPC-130.

### Full-decay validation, hGBP1 SPC-130 (2026-12-18), read this first

Joint VV/VH fits
(ch8 = VV, ch0 = VH, G = 0.84-0.89 from the Rh110 tail, l1 = l2 = 0) of the whole recorded range.
Scripts in `home:/data/reflut/scripts` (`common.py`, `jfit.py`, `selfcal2.py`, `dtscan.py`,
`synth2.py`); per-code histograms in `home:/data/reflut/reflut_hist`. Findings, in order of weight:
1. **The code width is ~3.87 ps, not 3.69.** 3.69 came from a tail-only scan that cannot see the
   pulse train. With the periodic model the pre-rise leftover of the previous pulse also fixes the
   time scale: free Rh110 tau = 4.00 at 3.86-3.87 ps on Q344C and Q344C.Q525C, and on Q344C.Q525C
   the tau = 4.0-fixed chi2 minimum lies there too (1.08). Q525C (same codes 744-3811 as
   Q344C.Q525C, so the same width) gives Rh110 4.15 at 3.87 ps; its Rh110 is 1.7 M photons and its
   chi2 surface is flat, so its Rh110 or IRF is suspect, not the axis.
2. **The convolution and fitter are right:** chisurf's periodic kernel matches an exact
   circular convolution to 0.1 % at the peak; noisy synthetic VV/VH (tau 4.0, rho 0.12) fit back
   to 4.006-4.008 at chi2r 1.0, also cut at 11.3 ns. A wrong tau is an input problem.
3. **TAC-end spike (10.9-11.3 ns) is additive** (2x for Rh110, 6x for H2O): photons outside the
   recorded range piling into the last codes. Exclude 0.5 ns before the end from every fit.
4. **H2O ~ buffer** (scatter peak + 0.5-2 % flat + slow tail). Model per channel:
   table x scale x (IRF (x) decay) + a x buffer curve + c, IRF = H2O scatter peak only (tail level
   removed), IRF shift bounded +-0.3 ns. `fit_polarized` (LLTF) has none of this: no table, no
   pulse train, start at 85 % of the rise, unbounded shift (gave -2 ns shifts).
5. **Stage-2 table from Rh110 (tau 4.0 fixed) + half of Rh101 (tau free)**, iterated, from 0.5 ns
   after the peak only (including the rise made the table absorb +-20-40 % IRF mismatch and slid
   Rh101 tau 0.15 ns low), quadratic trend removed (the LUT carries it). Held-out Rh101 half
   chi2r at 3.87 ps: Q344C 1.04, Q525C 1.83, Q344C.Q525C 1.60. **Waves remain in 0-3 ns on the
   Q525C settings**, same in VV and VH; not separable from an IRF-shape error with two ~4 ns dyes.
   Tried and reverted: IRF deconvolved from Rh110 (`irf_from_reference`) alternated with the table
   (no gain; inferred Rh110 rho jumps 0.2-0.9 ns).
6. Rh101/Rh110 tau ratio differs by day (0.985 Q344C, 0.95 on the Q525C settings): not a time-axis
   error (that cancels in the ratio); IRF/background or sample.
7. **(2026-12-25) Q525C's Rh110 is the outlier, not its axis** (`q525diag.py`, `crossday.py`,
   `startscan.py`). Q525C and Q344C.Q525C share codes, the H2O peak code and FWHM (186 ps), and the
   Rh101 tail (raw-code log slope 3.725/3.738, 3.665/3.672; fitted from peak+1 ns on one common
   calibration 3.883/3.883). Only Rh110 differs: tail fits 4.05-4.09 on Q525C vs 3.97-3.99 on
   Q344C.Q525C on the same calibration. So **calibrate Q525C with the Q344C.Q525C Rh110**; forcing
   its own Rh110 to 4.0 would compress the Q525C axis ~2 % and bias every sample. `Q525C/Rh110-thin`
   (36 files) is not Rh110: tail tau 6-7 ns, 30 % in the red channels; never use it.
   The remaining day difference of the full fits is in the rise: on one calibration Rh101 fits
   3.945 (Q525C) vs 3.784 (Q344C.Q525C) from the first bin but agrees from peak+1 ns; Q525C fits
   push c to its 0 bound, the IRF shift to +-0.3 ns, and rho is unstable once the rise is cut. The
   H2O scatter peak is not the right IRF at the rise; fix that before trusting full-range tau.

### The LUT from a reference dye (2026-12-11)

LUT from a **reference-dye decay** (no flat light) landed 2026-12-11: estimator
`tttrlib.ReferenceDecayLinearization` (tttrlib bc9ce8a86, test
`test/python/tttr/test_reference_decay_linearization.py`), chisurf wrapper
`tttr_lut_tools/api/reference.py` (no algorithm copy), the *LUT from* choice and
*Reference decay* panel of ① Compute LUT, `csc lut-tools reference`, theory in
`docs/concepts/tac_linearization.md`, usage in guide 37. Notes, in order:

1. **Install the new tttrlib into `arm64`.** chisurf only sees it from the build
   tree (`DYLD_LIBRARY_PATH=<every build/reflut dir holding libtttrlib_*.dylib>`,
   `PYTHONPATH=tttrlib/build/reflut/ext`); the plugin's tests skip and the GUI says
   "rebuild tttrlib" until it is installed. A scratch file called `select.py` next to
   a test script shadows the stdlib and breaks that import — the trap cost an hour.
2. **Real-data validation done 2026-12-11** on hGBP1 SPC-130 (ssh home, per-code
   histograms only; scratch scripts `validate.py`/`global_vvvh.py`, not kept). Facts: period
   13.6 ns = 73.5 MHz (owner; SPC first record = macro clock 136 × 0.1 ns), code width is
   NOT in the .spc — with Rh110 fixed at 4.0 ns the deviance picks 3.7 ps (3.32 ps was
   wrong). Fitted τ trades with the INL (order 1 3.6–3.8, order 2 2.8–3.0) → new **Known
   lifetime** (`fixed_lifetime`, `--lifetime`). Held-out half, global VV/VH (VV = routing 8,
   G 1.11–1.17, l1 0.0308 l2 0.0368): τ 3.98–4.06 (no LUT 3.0–3.2), ρ 119–175 ps (expected
   ≈120; best day 119), Rh101 3.81–3.95. Gap ±128 worse than ±16 everywhere → keep ±16.
   Poisson: dev/dof ≈ 1 + N_data/N_ref per code (measured 1.4–10); the 2010 Rh110 sets
   (0.85–1.7 M per channel) are too small for the Rh101 sets. Traps: fold the model on ONE
   period (P = 13.6/0.0037 codes), not on the 4096-code TAC; subtract the H₂O response's
   flat background (~25 % of its counts) or τ comes out ~0.5 ns low. Next: ρ is 143–175 ps
   on the two small-reference days — repeat with a reference ≥ 10× the data.
2b. **Time axis + waves (2026-12-11, later).** Owner: "4096 ch = 13.6 ns", "zero ... move
   and stretch", "time between first and last must be sync": the table is now tttrlib
   `get_time_lut` (bins = period / N, recorded range from bin 0, refused if longer than a
   period). Code width with τ 4.0 fixed: 3.685–3.699 ps on all three days, 11.3–11.45 ns of
   13.6 recorded. LUTs are per routing channel (owner); ch0/ch8 tables differ by up to
   133–377 ps. **Waves**: Q525C and Q344C.Q525C share one pattern (dips near codes 1920 / 2600 /
   3200, peak near 2300), the same in Rh110, Rh101, DNA and Rh110-thin (corr. 0.6–0.9); Q344C has
   none. New `width_window` (engine `set_window`, `--width-window`; not yet in the GUI): 2048 with
   a known lifetime lets the widths take them. It only works with a large reference. Pooled
   Rh110 of Q525C + Rh110-thin + Q344C.Q525C (4.5–4.9 M per channel): Rh101 dev/dof 9 → 2.0–2.5,
   waves 1.9–2.5 → 1.0–2.1 % rms. **Correction, same day:** that pool included Rh110-thin, which
   is NOT a 4.0 ns reference (free τ 3.15). It pulled every lifetime down (Rh101 3.70–3.80 was
   wrong). Never pool it. Owner: waves are channel-specific (impedance mismatch); fix them per
   channel, and Rh110 must come out straight. Measured on a held-out half with window 2048:
   Q344C (own 4.5 M) τ 3.99/4.02, waves 0.6 %, straight. Q525C with both days' Rh110 (no thin)
   4.04/4.03, dev/dof 1.13–1.17. Rh101 tail τ: Q344C 3.99/4.01 (dev/dof 1.2), Q525C setting
   3.83–3.90 (dev/dof 2.5–3, the noise of a 2.5 M reference). Next: more Rh110 for the Q525C
   setting (≥ 10× the sample), then see whether the 0.1 ns Rh101 gap closes; width window in
   the GUI.
   Scratch scripts (not kept): `days.py`, `winscan.py`, `pooled.py`.
2c. **Two-stage correction (owner, 2026-12-11): "LUT -> stretch, lin table perturbs the model
   like chisurf, both in the setup settings".** tttrlib `get_time_lut(ch, N, smooth)` (stage 1,
   widths Hann-smoothed ±128, the sum kept) and `get_linearization(ch, N, smooth, lin_window)`
   (stage 2: w / smoothed w on the corrected bins, smoothed ±24, mean 1). chisurf: the tables
   carry `lintable` (default `two_stage=True`), the settings carry `channel_dnl`, and
   `ChannelDefinition.assign_settings` loads both into a setup. The detector cascade passes
   `channel_dnl` to the reader, the TTTR reader attaches `meta_data["linearization"]` per
   decay (count-weighted, coarsened, shifted, VH shift, VM mix), and
   `description._bind_reader_linearization` binds it to the model's linearization slot
   (a hand-loaded table wins). Real data (tail fits): Q344C Rh101 dev/dof 1.00, τ 3.99/4.01;
   Q525C Rh101 1.27/1.51, τ 3.81 (2.2 M reference against 5 M sample). **Not done:** a GUI
   action in the setup editor to load a settings file (only the API), `lut_window`/
   `lin_window`/`width_window` in the LUT-tools GUI, IRF-convolved fits through the table
   (the H₂O response question is still open), the GUI screenshot of the setup with tables.
3. **`BH_SPC132.spc` is a decay, not flat light** (see *Caveat* below): it is the
   natural repo fixture for the reference path once its laser period is known (the
   SPC header has no sync period; 3664 × 3.2959 ps = 12.08 ns of used TAC).
4. Not done: an RPC method for the reference path (backend/services.py has only the
   flat-light compute), the de/fr/es/pt/ru strings of the new labels (queued with
   the i18n batch), regenerated plugin catalogue (`pixi run -e docs docs-plugins`).
5. **Tail start vs a slow detector tail** (asked by the peer, 2026-12-11): default moved
   0.6 → 1.5 ns and every result carries `lifetime_by_tail_delay` (+0.5, +1 ns). Measured
   on a synthetic Rh110 (τ 4.0, 80 ps Gaussian + 1 ns exponential tail at 2 % of peak at
   +1.5 ns): order 1 τ 4.30/4.26/4.16/4.13/4.04 at 0.6/1.0/1.5/2.0/3.0 ns; clean response
   flat within 0.01 (order 0). Guard: `test_a_slow_detector_tail_shows_as_a_lifetime_that_moves_with_the_tail_start`.
   Trap when re-deriving: `np.convolve` flips the kernel, so `irf[::-1]` makes a one-sided
   tail acausal and the slow tail vanishes from the decay — use a circular FFT convolution.
   The κ₁ bias seen with a range cut short (−0.29 vs −0.244) is gone since the whole TAC is
   fitted (item 6): normalising over the whole range is what made the scale right.
6. **Whole TAC fitted** (owner: "without LUT the decay curves up at the end", "ideally fit
   entire range"), tttrlib 887d546dc `set_free_edges`: range = every counted code, the last
   1.4 ns free widths (counts / extrapolated decay), out of the τ/INL fit. Synthetic +60 % over
   300 codes: tied 3.39 ns, free 4.00 ns, end widths 0.5 % rms. On real data check that 1.4 ns
   covers the upturn: a too-short zone shows as τ moving with **Free end**.
7. **Under the peak** (tttrlib e5eee1e55, `set_gap_window` ±16): code-to-code widths come
   from a local quadratic of log(counts). Owner: regular spikes in the preview after the
   peak. They were the gap left at d = 1; random ±5 % widths there went from 2.9 % to
   0.6–0.9 %. Tried and reverted: a ±48/±128 window. It also corrects a 37-code width
   ripple, but it would equally fold an **instrumental ripple** into the LUT (owner: "another
   error source, not uneven bins"). A fixed ±48 window gave 30 % errors on the rise; halving
   the window where the rise is steep fixed that. Open, for discussion: tttrlib
   `okf/design/tac-ripple-vs-code-widths.md` and known-issues "Waves after the decay peak".
   Next measurement: flat light plus Rh110 at two delays on one SPC-130.
8. Known limit, do not "fix" by tuning: a particular DNL pattern projects onto τ by
   up to ≈0.03 ns at ±5 % random DNL — the split σ does not show it. Tried and
   reverted: a box local mean (aliases with every-16th-missing codes; Hann ±128
   instead), normalising widths over covered codes only (τ 2 % low), uncovered codes
   left at zero (shrinks the time axis).

This is the "Correlation / TTTR tools" coverage entry for **LUT calibration**. The
theory and the intended flow are in
`docs/guides/37_tttr_microtime_lut.md`.

**Data:** `test/data/tttr/BH/132/BH_SPC132.spc` — the repo's Becker & Hickl
SPC-130 stream, 183 657 photons, 3664 used micro-time bins at 3.2959 ps, routing
channels 0 (56 499 photons), 1 (23 038), 8 (79 468), 9 (24 652). **Caveat: this is
a fluorescence-decay measurement, not a flat-light one** — the repo ships no
uniform-illumination file. That turned out to be the most informative part of the
run (see *Observed*): it is exactly the mistake a user makes, and the tool never
says a word about it.

**Tools:** `chisurf.plugins.core.setup_channel_definition`
(*Setup:Channel Definition*, wrapping `DetectorWizardPage`) and
`chisurf.plugins.tttr.tttr_lut_tools` (*Tools:TTTR:LUT Tools*,
`TTRLutToolsWidget`). Both are `menu_hidden: true`; the editor is the entry point
and LUT Tools is opened from inside it. Reading seam:
`chisurf/core/fio/staging.py::open_tttr`; the process-global correction context is
`chisurf/core/fio/lut_context.py`.

## Steps

1. Open the **Channel Definition** editor. Pick the setup in *Setup:* (`BS`
   ships). The *TTTR Reading routine* box shows *File Type* `SPC-130`,
   *Macrotime res.* 13.5 ns, *Microtime res.* 3.2958984375 ps; the *Detectors*
   table lists `green` = `8, 0, 3`, `red` = `9, 1, 2` (µT 0:2048), `yellow` =
   `9, 1, 2` (µT 2048:4095), with *Polarization resolved* ticked.
2. Press **Read** in the *TTTR Reading routine* row and choose the calibration
   file. This is what fills the macro/micro-time resolutions from the file header
   and remembers the file for the decay preview and the shift tool.
3. Expand the **LUT handling (TAC linearization)** box at the bottom. It shows the
   master gate *Apply TAC linearization (LUT) when reading*, one row per used
   routing channel (`Channel | LUT | Shift`, LUT reading `— none —`), and three
   buttons: **📥 Assign LUT…**, **Configure LUTs…**, **Adjust shifts…**.
4. Press **Configure LUTs…** → the modal **TTTR LUT Tools** window, two docked
   tabs: **① Compute LUT** (the tool) and **② settings.tttr.json (optional)**.
   The header carries the flow text and the bold **➡ Add all channels to setup**
   button.
5. In ① drop the uniform-illumination file(s) onto *Uniform-illumination TTTR
   file(s)* (or **+ Files**). The panel loads the photons, fills *Preview channel*
   with the routing channels found, histograms the selected one into the **Raw TAC
   histogram** and shows the **After linearization (corrected preview)** below.
6. Check the orange region (the "linear plateau") on the raw histogram — drag it,
   type into *Linear start* / *Linear stop*, or press **🎯 Auto-detect region**.
   The status line under the plots reports
   `ch N | Range [start, stop) | width=… | f=… | n_mean=…`.
7. Step through every entry of *Preview channel* and repeat step 6 — TAC DNL is
   per routing channel, so each channel gets its own region and its own LUT.
8. Press **➡ Add all channels to setup**. A LUT is computed for *every* routing
   channel in the file (each with its own auto-detected region, except the
   currently selected one, which keeps its hand-tuned region) and handed to the
   editor. Saving a `.npy` LUT or a `settings.tttr.json` in tab ② is optional.
9. Close the window. The editor's LUT box now names a LUT per channel (hover for a
   thumbnail plot of it) and **Apply TAC linearization (LUT) when reading** is
   ticked automatically.
10. Optionally press **Adjust shifts…** to align the per-channel micro-time
    histograms on the LUT-corrected axis, then **💾 Save** the setup so the LUTs
    travel with it.
11. From then on every read that goes through `staging.open_tttr` — decay
    histograms, correlation, burst analysis, PDA — is linearized. Untick the gate
    to get the raw axis back.

Headless equivalent (documented in guide 37):

```bash
chisurf lut-tools compute uniform.spc -o green.npy --routine SPC-130 --channel 0
chisurf lut-tools settings --lut 0=green.npy --shift 0=3 -o settings.tttr.json
```

## Expected

- Step 5: the raw TAC histogram of a *flat-light* measurement is flat up to shot
  noise; the auto-detected plateau covers most of the illuminated axis.
- Step 6: `f` (the corrected/raw axis scale, `ntac_required / Σ widths`) is close
  to 1 and comparable across channels; `n_mean` is the plateau's mean counts/bin.
- Step 8: one LUT per routing channel, monotonically increasing from 0 to
  `ntac_required`.
- Step 9: the gate is on, every used routing channel has a LUT, and the user is
  told about any channel that will still be read raw.
- Step 11: reading the file twice gives identical micro-times (fixed dither
  seed), and the corrected decay keeps its shape — a linearization must remove
  hardware ripple, not the fluorescence decay.

## Observed (last run: 2026-07-26)

Driven headlessly (`QT_QPA_PLATFORM=offscreen`, arm64 env) through the real
widgets: `SetupChannelDefinitionWidget` → `read_tttr_button.click()` →
`_box_lut.set_expanded(True)` → `TTRLutToolsWidget` → the AutoForm `path_list`
widget → `bridge_btn.click()` → `_pull_luts_from_panel` → `staging.open_tttr`.
Screenshots at every step were read and compared.

**The mechanics work.** No crash anywhere in the flow. LUT Tools builds in
~0.04 s, loading the 183 657-photon file into ① takes 0.04 s, the raw and
corrected plots render with axis labels and units, per-channel LUTs are monotone
0 → 3664, LUT tooltips render a base64 thumbnail plot, `➡ Add all channels to
setup` with nothing loaded politely explains itself instead of failing, the
`get_settings` → `_load_data` round trip restores the four LUT arrays bit-exactly
and re-ticks the gate, loading a LUT-free setup clears both the LUTs and the
gate, the gate really gates (`apply_lut=False` returns the raw micro-times), two
reads of the same file are identical, and the `lut-tools` CLI group
(`compute` / `apply` / `settings`) works with the names the docs use.

**What a user actually sees is another matter.** The single most important number
in this workflow — the linear plateau — is a fabrication on 3 of the 4 routing
channels of the repo's own sample file:

- `autodetect_linear_region` **raises** for channels 0, 1 and 9 (`plateau too
  short (18 < 32)`, `(5 < 32)`, `(6 < 32)`). `LutComputeViewModel._select_channel`
  catches that and substitutes `_fallback_region()` — the middle 20 % of the
  non-empty axis — and the panel then displays `ch 0 | Range [1749, 2387) |
  width=638 | f=0.526734 | n_mean=8.12` in exactly the same way it would display
  a real detection. The shown region equals the fallback output bin-for-bin on
  all three channels. The same api call through the CLI (`lut-tools compute
  --channel 0`) **exits 1** with the error, so the GUI and the CLI disagree about
  the same file (RF-291).
- Pressing **🎯 Auto-detect region** is indistinguishable from a dead button: on
  this file it always fails, and the failure is swallowed into a `logger.info`
  with no dialog, no status change and no region change (RF-292).
- The detector's per-bin criterion (`|counts / rolling_mean − 1| ≤ 0.10`) is
  shot-noise-blind. On *perfectly flat* synthetic Poisson data it needs ~100
  counts/bin: 8 counts/bin fails, 30 counts/bin fails, and even 200 counts/bin
  returns only a 42-bin run out of 3664. It therefore only ever "succeeds" in the
  brightest part of the histogram — on channel 8 it returned `(788, 828)`, a
  40-bin window sitting **on the decay peak** (`n_mean = 353` against 5–8
  elsewhere), giving `f = 16.29` against 0.53–0.84 for the other channels
  (RF-293).
- Nothing validates the result before it goes live. `➡ Add all channels to setup`
  assigned all four LUTs without a single dialog, `_enable_apply_lut` then ticked
  the master gate with `blockSignals(True)` — bypassing the *Missing LUTs*
  question that the same checkbox raises when a human ticks it — and every later
  read is corrected. Measured through `staging.open_tttr`: channel 0's decay peak
  moves from bin 775 to bin 2843 and the bins above half maximum go from 95 to
  1362. The decay is gone, and no warning was raised at any point (RF-294).
  Channels 2 and 3 (used by the `red`/`yellow` detectors but absent from the
  calibration file) stay raw, silently, in the same polarization pair (RF-295).
- The one piece of feedback the panel *does* give is a tautology: the "After
  linearization" plot is flat **by construction** — the LUT is built to flatten
  the histogram it came from — so a perfect-looking corrected preview is exactly
  what a completely wrong LUT produces. In screenshot `Q1_ch8_selected.png` the
  orange plateau is a 40-bin sliver on the peak of a decay and the preview below
  is beautifully flat.

Two more concrete dead ends and two layout problems:

- Tab ② is unreachable from the normal flow. After `➡ Add all channels to setup`
  the *Channels* list is empty, *Shift* is disabled and **Save JSON** is greyed
  out even though `channel_luts` holds `[0, 1, 8, 9]` — `receive_computed_lut`
  fills `channel_luts`/`loaded_luts` but never `channel_list`, and the save
  button is only enabled by loading TTTR files *into tab ②*. The advertised
  "optional" export therefore cannot be reached after computing (RF-296).
- Tab ②'s buttons render as fragments at 1148 × 776: `+ ...es`, `...er`, `...se`,
  `— ...ve`, `...ar` for Files/Folder/Database/Remove/Clear, and `Sho...SON` for
  Show JSON (RF-297).
- The editor's LUT table is capped at 160 px (4 whole 30 px rows in a 134 px
  viewport), so with the default setup's 6 routing channels the rows for channels
  8 and 9 are clipped behind a scrollbar — while the *Detectors* table directly
  above keeps ~120 px of blank space (RF-298).
- The docs' headless example omits `--channel`, and without it `lut-tools
  compute` pools **all** routing channels into one LUT (region `[769, 877)`) —
  the very thing the same page says is wrong, since DNL is per channel (RF-299).

Smaller things seen while driving: pressing **Read** on a 183 657-photon file
changed nothing visible in the panel (the resolutions already matched the stored
setup) and produced no confirmation at all — while the page's own help text
promises "*Use 'Read from file…' to load a dataset: the preview below shows the
micro-time decay*", a button labelled *Read* and a preview that lives behind the
separate **📊 Plot** button. `Adjust shifts…` opens and plots all four channels on
the corrected axis, but with flattening LUTs active all four traces are flat, so
the rising edges it exists to align are not there. Tab ②'s empty plot shows
invented axes (0.2 – 0.8, "Counts (log)" 2 – 9) before any file is loaded.

Screenshots: `01_channel_definition_editor.png`, `02_after_read_calibration.png`,
`03_lut_box_expanded.png`, `05_lut_tools_loaded.png`, `Q1_ch8_selected.png`,
`Q2_tab2.png`, `Q4_editor_lut_box.png`, `R1_roundtrip.png`,
`R5_shift_dialog.png` (session scratch, not committed).

## UX / UI suggestions

- **Say when the region is a guess.** The status line should distinguish
  "detected" from "fallback (no plateau found)", and colour the region marker
  differently. Right now a fabricated region and a measured one look identical.
- **Replace the tautological preview with a validity read-out.** Useful numbers:
  plateau width as a fraction of the illuminated axis, `f` per channel with an
  outlier flag, and a flatness/χ² statistic of the *reference* histogram against
  a constant. A one-line verdict ("this file is not flat — 40 of 3664 bins used")
  would have caught everything seen in this run.
- **Rename *Preview channel* to *Routing channel*** (guide 37 already calls it
  that). It is not a preview-only control: the selected channel is the one whose
  hand-tuned region survives `Add all channels to setup`.
- **Label the marker lines.** The red vertical (Noffset) and green horizontal
  (low-count threshold) lines in the raw plot carry no legend or label.
- **Let *Noffset* reach Auto-detect.** `autodetect_linear_region` takes a
  `noffset_guess` and the `lut.autodetect_region` RPC exposes it, but all three
  GUI call sites omit it, so raising *Noffset* to skip the early axis leaves the
  detected region unchanged.
- **Give the LUT box a way to remove a LUT.** The only actions are *Assign LUT…*,
  *Configure LUTs…* and *Adjust shifts…*; once a channel has a LUT the user can
  only switch the global gate off.
- **One wording for the bridge button.** The button says "➡ Add all channels to
  setup"; the status bar, the panel tooltip and guide 37 say "➡ Add to Detector
  setup".
- **Confirm the calibration read.** *Read* should report what it loaded (photons,
  channels, bins) and show the decay inline, or the help text should stop
  promising a preview that is behind another button.
- **Show raw *and* corrected in *Adjust shifts…*** so the alignment edges remain
  visible when a flattening LUT is active.
- **Stop embedding LUTs as JSON float lists.** One setup with four 3664-entry
  LUTs serialises to 361 kB of JSON; store them rounded, compressed, or as
  referenced artifacts.

## Bugs filed

- RF-291 — a failed plateau detection is silently replaced by a geometric guess
  and presented as a detection (GUI ≠ CLI on the same file).
- RF-292 — **🎯 Auto-detect region** does nothing and says nothing on failure.
- RF-293 — the plateau criterion is shot-noise-blind, so it rejects real flat
  data and "detects" plateaus on decay peaks.
- RF-294 — `Add all channels to setup` + auto-enabled gate put an unvalidated
  correction on every subsequent read, with no plausibility check and no warning.
- RF-295 — auto-enabling the gate bypasses the *Missing LUTs* warning, so
  channels that stay raw are never mentioned.
- RF-296 — after the normal flow tab ② shows no channels and a disabled
  *Save JSON*, making the advertised settings export unreachable.
- RF-297 — tab ②'s file-list and JSON buttons render as elided fragments.
- RF-298 — the editor's LUT table clips rows while the table above it has empty
  space.
- RF-299 — the documented headless example omits `--channel` and produces a
  channel-pooled LUT.

## See also

- `docs/guides/37_tttr_microtime_lut.md` — TAC linearization: microtime LUTs.
- [TTTR micro-time histogram](/usecases/tttr-microtime-histogram.md) — the first
  consumer of a linearized axis.
- [TCSPC lifetime fit](/usecases/tcspc-lifetime-fit.md) — the fit the correction
  is ultimately for.
- [TTTR subsystem](/plugins/tttr.md)
