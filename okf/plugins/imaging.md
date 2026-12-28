---
type: Plugin Group
title: Imaging plugins
description: CLSM/FLIM imaging tools — per-pixel intensity, lifetime, phasor, number-and-brightness and micro-time maps from TTTR imaging data, plus PSF and calibration steps.
resource: chisurf/plugins/microscopy/
tags: [plugins, imaging]
timestamp: '2026-10-20T00:00:00Z'
---

## Where to pick this up

* Open: pixel MLE takes the laser period from the first file only (`img_pixel_mle/backend/services.py`).

0. Measure: **Image Tools is the pipeline only (done 2026-10-20)** (owner: "image tools (partly, keep
   pipeline)"). Rule, read from the code: a tool stays in the window iff it consumes the shared
   context — `apply_setup_settings` / `apply_pipeline_context` / `apply_calibration` that
   *do* something, or a coordinator hand-off (Next, `pipeline_sink`, `publish`). Stays: Setup,
   Browser, Resolution (FRC: setup windows + source), Flow (source), Colocalization (setup
   windows, source), 1-6 (HDF5 chain, calibration), CLSM Draw (setup detectors), Spot Finder (setup
   detectors), Region MLE (setup, source, calibration). Left, each its own Spectroscopy › Imaging
   button: Drift Correction and Particle Tracking (their adapters were accept-and-ignore no-ops,
   now deleted; drift exports a corrected TIFF, not a photon file the Browser would pick up),
   PSF Determination and CLSM Generator (no hooks at all). `ImagingToolsApp` no longer derives
   from the deleted `CalculatorHubApp` (plain `ImApp`; window size in `gui/app.view.json`).
   Parity: `imaging_tools/test/test_emtk_imaging_tools_parity.py` compares against the frozen
   Qt list minus `SPLIT_OUT` and checks each split-out tool's own ribbon address; FRC/Flow/Coloc
   descriptions were reworded (they placed themselves "after Drift"). Trap: CLSM Draw's and Spot
   Finder's `apply_pipeline_context` read `files`/`file`, but the coordinator sends
   `source`/`hdf5`, so they never adopt the Browser's source — a pre-existing gap, not new.

1. Measure: the end-to-end check of the imaging pipeline is the CLSM Generator's own output. 64×64 brightness map,
   two lifetime maps (2 and 3 ns), Generate, Save `.ptu`, drop it on *Image Tools → 1. Intensity*, press the step's
   *Next*: the hub precomputes N&B, micro-time and phasor with the default Setup (green = ch 0, red = ch 1). Phasor
   medians must read green g 0.177 / s 0.527, red g 0.049 / s 0.395 (analytic values rotated by the 0.32 ns IRF delay).
   Traps: a stream without `ImgHdr_*` tags reconstructs to `0x0` silently; a macro clock that is not the laser
   period makes the automatic phasor frequency degenerate (g = 1, s = 0) while every image still looks right; the hub
   only knows a step is idle when `model.busy` is mirrored back to False (Spot Finder / Region MLE poll their own jobs).
2. Open: an SPC or HT3 saved by the generator is read by CLSM Draw, Spot Finder and Region MLE (the `<stem>.json`
   scanner sidecar) but not by the pixel steps, which only auto-detect from the header (`pixel_maps.build_clsm`).
3. Open: guides not walked in the 2026-10-11 QA pass: 24, 43, 45, 48, 50, 61, 72, 77, 80, 81, 86, 99 (each tool was
   only opened and screenshotted, en/de/fr, 800×600 and 1920×1080). Method and every defect: known issue "QA walk of
   the imaging, microscopy and structure guides" (found 2026-10-11).

4. Open: **the default range of an image correlation is the whole map**, and that costs precision: simulated scans with
   D = 2 µm²/s give 1.96 ± 0.46, lags within twice the focus radius 1.98 ± 0.14, within ±4 pixels 1.98 ± 0.10. (With the
   circular correlation of before 2026-12-28 the whole map was also biased, 1.65.) The range fields of the window (*First column* to *Last row*) work
   since 2026-12-28 (before, an image correlation had none, and on PDA and MFD data one edited column left a single row
   in the fit). Next: a proposal for the start range, which changes results and is the owner's decision.
   Measure: `test/pipelines/test_image_correlation.py`, `test/server/test_grid_range.py`.
5. Open: the pixel fits, the phasor and the filter calculator do not apply the lookup table (micro-time linearisation)
   of the active detector setup; the TCSPC reader and the correlator do.

6. Open: the error bars of an image correlation take consecutive parts of the series as independent. Molecules that stay
   longer than a part (longest frame lag + 1 frames) join them: N of a slow sample is stated 0.014 for a scatter of 0.022
   (0.05 µm²/s) and 0.009 to 0.011 for 0.019 (0.5 µm²/s). D is stated right. With independent points it was 0.001.
   Next: the covariance between neighbouring parts (Newey-West) in `chisurf/core/fitting/repeats.py`; merged FCS curves
   have no order in time, so it needs a flag. Measure: simulated D = 0.05 µm²/s, 100 frames, `max_frame_lag=8`.

## Overview

The imaging group reconstructs and analyses confocal (CLSM) TTTR images pixel-by-pixel:
intensity, mean arrival time, phasor-FLIM, lifetime (MLE) and number-and-brightness
maps, with calibration and PSF-determination steps. The plugins live under
`chisurf/plugins/microscopy/`; `imaging_common` holds shared base classes and
`imaging_tools` is the pipeline window (the steps that share one context); the tools that
read their own input are ribbon buttons of their own.

| Plugin dir | Display name | What it does |
| --- | --- | --- |
| `microscopy/clsm` | Imaging:CLSM-Draw | Build CLSM-TTTR image representations, pick pixels interactively, export decay histograms. Resolution estimation is **not** here: its FRC panel, RPC method and CLI command moved to `img_frc`, and the plugin's private forks of `counting_noise`/`gaussian_kernel` were dropped for the core ones. |
| `microscopy/img_pixel_intensity` | Imaging:Intensity | Per-pixel intensity map; writes the standard imaging HDF5 (with source back-reference) that later steps enrich. |
| `microscopy/img_pixel_micro_time` | Imaging:Mean Micro-Time | Per-pixel mean micro-time (arrival-time) maps. |
| `microscopy/img_pixel_phasor` | Imaging:Phasor-FLIM | Per-pixel phasor (g, s) maps and phasor plot. |
| `microscopy/img_pixel_mle` | Imaging:Lifetime:Pixel-wise MLE | Pixel-wise maximum-likelihood (2I*) lifetime fitting. Compute lives in the Qt-free `core/pixel_mle.py` (shared by GUI + RPC backend + CLI, headlessly testable) on the shared the MLE decay models harness. GUI is an AutoForm `gui/pixel_mle.view.json` + Qt-free `gui/view_model.py` (`PixelMleViewModel`) + thin `gui/tool.py` (`ImgPixelMleTool`, a plain `QWidget` hosting `AutoForm`; runs `view_model.run()` on a `QThreadPool` worker) — the ~1900-line `imgmle.py`/`imgmle.ui` monolith wizard is retired. The view-model holds the transport-agnostic `api.models.PixelMleSettings` (same dataclass the RPC/CLI use), reuses `backend.services._build_irf_vv_vh` for IRF prep, and displays the fitted τ map through the shared `image` AutoForm section (`ImageMapWidget`: inferno colormap, per-file in-plot channel selector, frame z-slider). Exposes the `engine` (auto/fast/loop) + `n_workers` thread controls (also added to `api.models.PixelMleSettings` and threaded through the backend). Keeps the Imaging-Tools aggregator hooks `apply_setup_settings`/`apply_pipeline_context`/`apply_calibration`. Fast path: vectorised `CLSMImage.get_fluorescence_decay` extraction + threaded batch fits (tttrlib `DecayFit23::fit_matrix` fits a chunk of pixels in one GIL-released C++ call; threads over row-chunks via `fluorescence/mle/parallel.py`, no multiprocessing). Plus two tttrlib fit speedups: a Brent 1-D minimiser for the tau-only case (~4.9× faster fit, same minimum to 6 sig-figs) and hoisting the data-only signal integrals out of the objective (~10%). Cumulative ≈20× on the fit vs the original per-fit BFGS path; A/B-benchmarked with identical results. |
| `microscopy/sm_image_mle` | Imaging:Lifetime:Molecule-wise MLE | Molecule-wise MLE lifetime analysis from PTU imaging data: segments single molecules from the CLSM intensity image (watershed) and fits each by single-lifetime Poisson MLE (Fit23). Compute lives in the Qt-free `core/molecule_mle.py` (shared by an AutoForm GUI + RPC backend + CLI, headlessly testable against tttrlib-simulated CLSM images) on the shared the MLE decay models harness (batch `fit_many` when curves aren't needed); the GUI browses molecules with the shared `image_browser` AutoForm section (per-molecule decay+fit plot), previews the segmentation before fitting, reopens a saved analysis from disk, integrates IRF/BG calibration + pipeline handoff, and exports the molecule table. Synthetic CLSM test images come from `core/fluorescence/imaging/simulate.py`. |
| `microscopy/img_pixel_nb` | Imaging:Number & Brightness | Per-pixel apparent B/N, molecular brightness ε and number n (γ selectable), photon-counting or analog (gain/offset/read variance + static-gradient calibration action), dead-time correction, stack corrections and segmented detrending, moment smoothing / median; parameter plane with gate regions back-mapped to pixels; cross N&B between two windows; simulated monomer/dimer PTU demo + guided tour. Estimators Qt-free in `core/fluorescence/imaging/number_brightness.py`, A/B-pinned to PAM `Do_NB.m` ([fcs-pam-port](/references/fcs-pam-port.md)). Docs: concept `number_and_brightness`, guide 67. |
| `microscopy/img_coloc` | Imaging:Colocalization | Two-channel colocalization on **camera images and photon streams alike**: Pearson PCC, Manders MOC + split M1/M2, Costes automatic thresholds and block-scramble randomization significance, Li ICQ, Spearman, and van Steensel's shift profile. Coefficients live Qt-free in `core/fluorescence/imaging/colocalization.py`; image loading goes through the shared `core/fluorescence/imaging/image_source.py` seam (`load_image_stack` → `(frame, channel, y, x)` `ImageStack`, TIFF axis order read from the file, photon streams filled per routing channel / detector window). GUI is an AutoForm `gui/coloc.view.json` over a Qt-free `ColocViewModel` (settings dock beside tabbed coefficient table / channel maps / colocalized-pixel mask / intensity scatter / CCF plot), with the scatter gate driven by a draggable rectangle on the shared `image` section (`rect_roi_call`/`rect_roi_source`, `invert_y`). Workflow order matches the rest of the imaging stack — pick a detector setup (its named windows become the pickable channels before any file is read, via the new declarative `setup_selector` AutoForm section), load the image, pick the pair, set background/thresholds. Every control carries a tooltip and the `?` button opens the shipped `gui/help.md`. Two regimes: pixel-wise coefficients for continuous distributions, and **object-based** colocalization for punctate signal (segmentation + nearest-neighbour distances, coincident fraction within a resolution tolerance, centre-in-object fraction, per-object overlap) — the regime where correlation coefficients are dominated by the empty background between spots. Headless `img-coloc` CLI. Documented in theory ({doc}`concepts/colocalization`), application (guide 38) and as runnable examples (`examples/scripts/colocalization.py`, `examples/notebooks/Colocalization.ipynb`). Design: [PRD-67](/prds/prd-67.md). |
| `microscopy/img_drift` | Spectroscopy:Imaging:Drift Correction (own button since 2026-10-20) | Measure and remove inter-frame sample drift, in TIFF stacks and photon streams alike. FFT cross-correlation against a reference frame (first/previous/mean), the correlation smoothed before the peak search so a noise-driven tie between neighbouring pixels cannot flip the answer by a pixel; optional sub-pixel refinement and estimation restricted to a ROI. **Photon streams are corrected photon by photon** via `CLSMImage.transform`, so lifetimes, decays and correlations stay valid afterwards — shifting a rendered intensity image would discard them; a round-trip through an injected drift restores the image bit-for-bit with every photon conserved. Compute is Qt-free in `core/fluorescence/imaging/drift.py` over the shared image-source seam (shared with the image-correlation reader's own `drift_correction` setting); AutoForm GUI with the drift trace, before/after projections and the shift table; headless `img-drift` CLI. Documented in theory ({doc}`concepts/drift_correction`) and application (guide 43). Ported in spirit from the reference suite's MIA drift step. |
| `microscopy/img_frc` | Imaging:FRC Resolution | **What the photons actually resolved**, measured from the image itself — no bead, no calibration slide, no PSF model. Splits one acquisition into two statistically independent halves (even/odd frames, first/second half, two detector channels or two files), correlates them ring by ring in Fourier space and inverts the frequency at which the correlation falls through a threshold. The split *is* the measurement: correlating an image with itself gives 1 everywhere and a naive implementation would then claim single-pixel resolution, so every split here produces genuinely independent halves and "no crossing" is reported as an answer rather than as the last frequency of the axis. Three threshold conventions (fixed 1/7, ½-bit, 2σ), and **neither count-dependent one is uniformly stricter** — 2σ sits above 1/7 until a ring holds ~392 Fourier pixels and below it after, so the criterion is quoted with the number everywhere it appears. Compute is Qt-free in `core/fluorescence/imaging/frc.py` (rings binned on the *normalised* radius, so a non-square image is binned by physical frequency rather than by array index; rings past Nyquist dropped; count-based thresholds clipped at 1 and the saturated inner rings skipped). Full plugin stack: AutoForm GUI (`gui/frc.view.json` + `FrcViewModel`), `img_frc.*` RPC services with an in-process client the GUI and CLI share, and a headless `img-frc` CLI that exits non-zero when nothing crosses. Reads **TIFF stacks and photon streams alike** through the shared image-source seam; a `TIFF axis order` control covers the case that seam cannot guess (a short frame series labelled `SYX`, which would otherwise arrive as a one-frame multi-channel image). A step of the Image Tools pipeline (Browser's source, Setup's windows) — drift blurs the image, so correct it first (Drift Correction), or an uncorrected stack measures the stage. Documented in theory ({doc}`concepts/frc_resolution`) and application (guide 51). |
| `microscopy/img_tracking` | Spectroscopy:Imaging:Particle Tracking (own button since 2026-10-20) | Single-particle tracking: **detect → link → analyse**, kept separate because each stage fails in its own way. Detection is the à-trous multiscale product (or a quantile threshold); linking is an **exact global assignment** (`scipy.optimize.linear_sum_assignment`) under a maximum step, plus gap closing with a √gap radius — linking had *no* prior art in this tree before this. Analysis fits `MSD = 4·D·τ^α + 4·σ²` over the short lags. Four things measurement forced: the **multiscale product** is required (one wavelet plane spreads a single-pixel spike, so min-area admits hot pixels, and false positives scaled with field area — 9.8/33.9/131.2 per frame at 3σ on 128²/256²/512² against 8 planted, versus 8.0/8.4/9.6 with the product); the noise scale must come from the **unclipped** planes (clipping zeroes the MAD and collapses the threshold to 1757 detections in a frame holding 8); error bars must be **bootstrapped over whole tracks** (the fit covariance assumes independent residuals, which MSD lags violate — it covered the truth in 4 runs of 20, resampling gives 20/20); and `D`/`α` are nearly degenerate, so `fix_alpha=1` is the default and `MsdFit.warnings()` speaks up when α is unresolved. Compute is Qt-free in `core/fluorescence/imaging/tracking.py` (with a **memory budget** on the movie simulator, since `n_frames·ny·nx·8` grows quietly) and orchestrated in `core.py`; AutoForm GUI with the movie plus detection markers, image-oriented trajectories, the MSD and a per-track table; headless `img-tracking` CLI (exits non-zero when no transport fit was possible) and two RPC methods. Its own ribbon button (it reads its own stack); correct drift first — a drifting sample is indistinguishable from directed motion. Documented in theory ({doc}`concepts/particle_tracking`) and application (guide 50). |
| `microscopy/img_calibration` | Imaging:IRF & BG | Per-detector IRF and background calibration, shared with phasor and MLE steps (skippable pipeline step). |
| `microscopy/psf_determination` | Spectroscopy:Imaging:PSF Determination (own button since 2026-10-20) | 3D Gaussian PSF fitting and bead detection. Candidates are **regions**, not bright pixels: each sampled slice is thresholded, connected components are measured with `regionprops`, and the intensity-weighted centre of each spot seeds the fit. `min_area` is what separates a bead (several pixels) from a hot camera pixel (exactly one). |
| `microscopy/clsm_generator` | Spectroscopy:Imaging:CLSM Generator (own button since 2026-10-20) | Generate a synthetic CLSM photon image from an intensity image + per-detector lifetime map(s) (TIFF/numpy) — ground-truth test data for the analysis tools. AutoForm GUI over `core/fluorescence/imaging/simulate.py::simulate_clsm_from_maps` (per-pixel emitters, lifetime×intensity quantised into species per channel — **both** axes span the observed range of their map and snap to the *nearest* level, so a dim background stays dim; flooring into a bin and emitting the bin's upper edge used to generate a 2 % background at 12 % of peak and cap the generated dynamic range at `n_intensity_levels`:1); browses input maps + reconstruction in the shared `image_browser` and saves the photon stream (.npz/.ptu/.spc/.ht3) + intensity TIFF. |
| `microscopy/imaging_tools` | Spectroscopy:Imaging:Image Tools | The imaging **pipeline** window and the only menu entry of its steps (all `menu_hidden`): Setup, Image Browser, **Resolution** (FRC), Flow, **Colocalization**, the numbered per-pixel steps 1-6 (one shared imaging HDF5), then CLSM Draw, Spot Finder, Region MLE. Every listed step consumes the shared detector setup, the Browser's source, the HDF5 or the IRF & BG calibration; Drift Correction, Particle Tracking, PSF Determination and CLSM Generator read their own input and are Spectroscopy › Imaging buttons of their own (2026-10-20). Align first (Drift Correction): every per-pixel map is built from frames that must already be aligned, and drift lowers the measured FRC resolution. Acquisition *planning* is deliberately not here — the RICS-precision predictor consumes no dataset, so it lives with the [calculators](calculator.md) rather than in a pipeline whose Back/Next walk threads one dataset through the numbered steps. |

These plugins form a pipeline: an HDF5 with a source back-reference is created once
(intensity), then N&B / phasor / MLE steps enrich it, with calibration transferred
between steps. Discovery, activation and declarative panels follow the standard
contract ([plugin system](/architecture/plugin-system.md),
[Plugins target](/specs/plugins.md), [GUI & AutoForm](/subsystems/gui-autoform.md));
AutoForm's `image`/`waterfall` sections drive the 3D-stack viewers and pixel picking.
The per-pixel CLSM pipeline computes on a background thread of the same process (tttrlib releases the
GIL; the longest standstill of the window was 0.14 s for a scan of 93 x 512 x 512 px). Correlation
imaging is a fitting experiment rather than a plugin: one spatiotemporal correlation
carpet covers RICS, STICS, TICS and iMSD, described in
[image-correlation theory](/references/image-correlation-theory.md).

## Rules behind the numbers

Corrected in the review of old findings, 2026-12-28; the tests hold them against simulated truth.

* Pixel and Region MLE fit one detector of the setup (`mle_common/base.py SetupDetectorMixin`); the
  photons of all detectors together are a mixture of the dyes. A setup and the IRF step give
  micro-time ranges in the channels of the file, the fit window counts binned channels: the range is
  kept and converted again when the binning changes.
* FRC: each half is windowed (Tukey) and freed of its mean plane. The edge of a scan and a ramp in
  brightness are the same in both halves and passed for resolution: a true 10 px read 3.6 px, with a
  ramp 2.2 px; now 7.9 and 8.0 px.
* Tracking: a gap of 1 bridges one missing frame. Before, 0 and 1 gave the same tracks.
* CLSM: the mean arrival time of all frames is the mean over photons, not the sum over frames.
* Image correlation plot: the symmetric range box follows the edge that was dragged.

## Pointers

Design context: [PRD-51](/prds/prd-51.md), [PRD-52](/prds/prd-52.md) and
[PRD-67](/prds/prd-67.md) (colocalization + the shared image-source seam that lets
imaging tools read camera image stacks, not only photon streams).
