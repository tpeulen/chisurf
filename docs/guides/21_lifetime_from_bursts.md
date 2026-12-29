---
type: Guide
title: Fluorescence lifetime from photon bursts
description: Beyond photon counts, each burst carries the donor and acceptor micro-times — so a fluorescence lifetime can be fitted per burst.
tags: [guides, tcspc, lifetime, bursts, photons, fret]
---

# Fluorescence lifetime from photon bursts

:::{admonition} Theory
:class: seealso
See {ref}`concept-tcspc-lifetime` for the multi-exponential decay model and Poisson-MLE lifetime fitting.
:::

## What it does

Beyond photon *counts*, each burst carries the donor and acceptor **micro-times**
— so a fluorescence **lifetime** can be fitted per burst. The lifetime is an
independent FRET observable (a shorter donor lifetime = higher FRET), and the
lifetime-vs-efficiency relation separates static FRET (on the static-FRET line
$\tau = \tau_0(1-E)$) from dynamic averaging (off the line) — the second axis of
multi-parameter fluorescence detection.

Because a burst has few photons, the fit is done by **Poisson maximum
likelihood** rather than least squares.

## Measured IRF and buffer from Data Selection

Files assigned to an **IRF** or **reference dye** row of *1. Data Selection* (per colour) are
Burst MLE's IRF sources for that colour's detectors (`irf_files`); **IRF from** chooses among
them (Auto: the reference dye first). A colour without its own files reads the other IRF files
on its channels, and a detector they show nothing keeps the estimate below. In the pipeline
there is no file list in Burst MLE: the files are Data Selection's. Files in the
**Buffer** row are the buffer (`bg_files`): they correct a scatter IRF for its background and are
the fit's background -- its histogram the shape, its rate `Bg_<detector>` the rate -- named in the IRF
source line ("G|G: IRF from the IRF measurement water_irf.ptu (buffer-corrected); background: the
buffer (buffer buffer.ptu: Bg_G|G = 1.39 kHz)"). Without a buffer the background is selected from the
measurement itself (see *The background* below). Without files in these rows the IRF and background are estimated as below
and the line says so. See {ref}`concept-reference-dye-calibration`.

## Extracting patterns from non-burst photons

**Spectroscopy → Single-Molecule → Burst Analysis**, side tool **IRF & Background** (tick **Advanced** to see the side tools). The window remembers its layout, not its analysis: after a fresh
start, open the measurement, apply its detector definition and **Compute** again.

```{figure} figures/burst_irf_bg_native_primary_window.png
:width: 100%

Extraction on the 130,507-photon known-prompt stream with a clean
reader definition. The **Prompt** column gives 1.999 ns for both detectors, where
the simulated pulse is (2 ns). The background rates are 2.498 kHz (`G|G`) and
2.474 kHz (`R|G`); the simulated rate is 2.5 kHz.
```

The **Burst IRF & Background** tool estimates detector patterns from photons
outside the burst-search intervals. Inspect the retained count and detector
selection before sending patterns to Burst MLE: every burst’s first and last
photon are excluded, including intervals at the end of a measurement. The
complement is taken after combining overlapping intervals. Retained photons
are a measured scatter/background sample; they are not automatically a pure,
independently calibrated instrument response.

Micro-time gates select the background inter-photon intervals. The IRF
histogram spans the detector’s full laser period so a gate cannot clip the
prompt. A later MLE-pattern extraction separates a Gaussian prompt from the
slow fluorescence tail; inspect that choice against a measured IRF where one
is available. Use the input’s complete detector and reader definition when
switching files, including LUTs, shifts and timing overrides.

**Micro-time binning** coarsens the exported MLE pattern once. A factor of 2
changes each 4096-bin polarization half to 2048 bins; the full-period display
histogram, raw photon micro-times and physical header clock remain unchanged.
Set binning in the detector definition so every tool reading it
agrees.

For an extraction from a script, save the following as `irf_background.py` and run
`python irf_background.py`:

```python
import tttrlib
from chisurf.core.fluorescence.burst.irf_bg import extract_irf_background

stream = tttrlib.TTTR(
    "chisurf/plugins/burst/burst_selection/tests/data/bh_spc132_sm_dna/m000.spc",
    "SPC-130",
)
detectors = {
    "G|G": {"chs": [0, 8], "micro_time_ranges": [[0, 4095]]},
    "R|G": {"chs": [1, 9], "micro_time_ranges": [[0, 2048]]},
}
results = extract_irf_background(
    stream, detectors, min_photons=60, photon_window=10, time_window=1e-3,
)
for name, result in results.items():
    print(name, result.background_khz, result.prompt_ns, result.n_background_photons)
```

This example uses the photons as the file holds them, without the LUT or shift
of a setup. The tool applies the corrections of the setup, so compare the two
only when both use the same detector definition. **Export MLE patterns** writes the
computed per-detector MLE arrays as NPZ. **Send to MLE** hands them to the
workflow’s receiver; standalone use reports when that receiver is unavailable.

## In ChiSurf

The `burst_mle_analysis` plugin fits the selected registered lifetime model per burst per
detector using tttrlib's C++ maximum-likelihood estimator (the Maus-2001 `2I*`
`Fit23`, `PhotonMLE`, and the `Fit24`/`Fit25` variants), behind one class that needs no window:

```python
from chisurf.core.fluorescence.mle import DecayMLE, DecayMLESettings, assemble_vv_vh

# the IRF and background belong to the *settings* — they are properties of the
# setup, reused across every burst
settings = DecayMLESettings(dt=micro_resolution_ns, period=laser_period_ns,
                         irf=irf_vv_vh, background=background_vv_vh)
fit = DecayMLE(settings)      # Fit23; the Burst MLE window starts with PhotonMLE

# one burst: stack the VV and VH micro-time histograms
data = assemble_vv_vh(burst_vv, burst_vh)
res = fit.fit(data, initial_values=[2.0, 0.02, 0.38, 1.0])

res.as_dict()              # {'tau': ..., 'gamma': ..., 'r0': ..., 'rho': ...}
res.twoIstar               # the 2I* statistic (lower is better; ~1 per d.o.f. is good)
```

`fit.parameter_names` gives the parameter order for the chosen estimator, and
`res.x` holds exactly those free parameters (four for `fit23`). Derived
quantities are named result columns: `res.r_scatter`, `res.r_experimental`,
`res.converged`, or `res.result(name)` for any column in `res.result_names`.
`res.as_dict()` maps names to values.

The estimator variants differ in what they solve for: **Fit23** (`tau`, `gamma`,
`r0`, `rho`) is the single-lifetime + anisotropy workhorse, **Fit24** fits a
two-exponential decay (`tau1`, `gamma`, `tau2`, `A2`, `offset`), and **Fit25**
selects among four fixed lifetimes. **PhotonMLE** takes the parameters of Fit23. Pass
`DecayMLEModel.PHOTONMLE` / `FIT24` / `FIT25` as the
second argument to `DecayMLE` to switch; `fit.parameter_names` always reports the
matching parameter order, and `fixed=` pins individual parameters.

The IRF and background can come directly from the non-burst photons (see
[Background rates](15_background_rates.md)); the same class drives the
pixel-wise image MLE. Batch fits run in the background and export per-burst
tables that open in ndxplorer.

### The Burst MLE tool

Step *3. Burst MLE* of **Spectroscopy → Single-Molecule → Burst Analysis** (no menu
entry of its own; `python -m chisurf.emtk --plugin burst_mle_analysis` opens it alone).
Tabs on the left: **Burst MLE** (input, runs, detector, fit window and the
editable parameter table), **IRF** (where the IRF comes from), **IRF/BG files** (measured
patterns) and **Detector setup** (the shared channel editor). **Save settings**
writes the selected model and its per-model edits; drop the file on ChiSurf and pick it
(a *setup* row) to carry them into another analysis.

The **Decay and fit** plot shows the whole decay of the burst photons: every
micro-time channel, VV then VH, split by a vertical line. That includes the
channels outside the fit window, which the fit leaves out. Two shaded bands mark
the ranges on each half. **Fit window** (green) is where the decay is fitted:
**Window start** / **Window stop**, in bins of the setup's micro-time binning
(**Detector setup**; Burst MLE has no binning of its own). Until you set it,
the window is picked from the decay inside the detector's gate; what you set is
what is fitted, also past the gate. The model is drawn only there. **IRF range** (orange) is where the IRF the fit
convolves with is not zero, inside the IRF clip (settings `irf_start` / `irf_stop`;
the window has no fields for them).
Every edge is a line you can drag, in either half. Letting go of a line of the
fit window writes its field and fits again. Changing a field moves its line, so the plot always
shows what is fitted. The window is a window for the fit too: the model is
normalised over its bins (`DecayMLESettings.fit_window`). Bins outside the window
are left out, not read as zeros: read as zeros they push the model's tail (1.5 %
of a 4 ns decay cut at 18 ns) into the window and bend the fit (a reference dye
then fits at χ²ᵣ 3.6 instead of 1.5, the bursts of a measured FRET sample, a
double-labelled DNA called the DNA sample below, at 14.6 instead of 5.9).
**Min photons** (default 5) is the fewest photons a burst needs in the fit
window to be fitted.

Under the decay, on the same x axis (zoom or pan either and both follow), are the
**weighted residuals** of the fit window of each half,
w.res. = (data − model) / σ, with the Poisson σ the model expects, σ = √model
(√data in a bin where the model is zero, before a tail). A good fit scatters them
about the zero line within about ±2; a wave or a slope is a model, IRF or
background that does not describe the decay. The plot's title gives the reduced
chi-square of the fit windows, χ²ᵣ = Σ w.res.² / (bins − free parameters),
about 1 for a fit at the noise. Burst MLE minimises 2I*, not χ², so χ²ᵣ is the
check, not what is fitted.

```{figure} figures/21_burst_mle_residuals.png
:name: fig-21-burst-mle-residuals
:width: 100%

Burst MLE on the DNA sample (G|G, IRF from Rh110, G 1.436 from Data
Selection): a single lifetime (Fit23) on the summed decay of a FRET sample. The
background (grey, flat) is the flat + scatter model: no stretch of this
measurement is at the background level. χ²ᵣ = 14.8: one lifetime does not
describe a donor-only + FRET mix (below).
```

#### One lifetime and the summed decay

The decay shown is the sum of every burst of the file. Fitting it with one
lifetime checks the IRF, the shifts, G and the background only where the sample
has one lifetime -- a reference dye. A FRET sample is a mix: on the DNA sample the
summed G|G decay needs two lifetimes (1.24 ns, 49 %, and 3.74 ns, a diagnostic
fit with shared VV/VH amplitudes and ρ 0.6 ns: χ²ᵣ 2.9, against 14.8 for Fit23),
and it needs no IRF shift (0 bins best; ±0.5 bin raise χ²ᵣ to 4). Burst-wise
the model is still one lifetime per burst; the summed decay's single-lifetime
χ²ᵣ is not the check of the instrument, the reference fit is.

```{figure} figures/21_burst_fit_steps.png
:name: fig-21-burst-fit-steps
:width: 100%

The DNA sample, G|G: what each part of the fit does to Fit23 on the summed decay. First with G 1.000, the IRF
cut at 2 % of its peak, a decay-shaped background and the window as zeroed bins (χ²ᵣ 27.7);
then with G 1.436 (14.6), the window honoured (5.9), the IRF kept whole (6.2), and the
flat + scatter background (14.9) -- the decay-shaped background acts as a second
lifetime (gamma 0.21). Last: the two-lifetime diagnostic (2.9).
```

The **IRF** tab is there in Simple mode too, because the fit is only as good as
the IRF it convolves with. It holds one choice, **IRF from**, and for a typical
run nothing needs to be set: **Auto** takes the best there is, in this order --
the reference dye of Data Selection, the IRF measurement (water, Ludox), the
photons outside the bursts, an estimate from the burst decay itself. The other
choices take one of them; a choice whose measurement is missing is greyed, its
tooltip says why. Under it one short line says what the IRF is ("Rh110 ·
reference dye"; the files, lifetime and rotation in its tooltip), then the IRF
(thin: as extracted; thick: as the fit uses it) and **IRF tool**.

**IRF tool** opens the IRF in the IRF Estimation tool, which made it: the same
data, how it was extracted, and every setting of it (under **Advanced** there).
Whatever you estimate there comes back to Burst MLE for that detector and is
fitted at once; **IRF from** then says **IRF tool (tuned)**. Picking another
source afterwards asks once before the tuned IRF is discarded. The IRF's shape,
clip and background levels are the tool's: Burst MLE has no fields for them (it
takes no background level off the IRF -- every source is already free of it, and
0.02 of the peak cut a deconvolved IRF's tail). The time shifts are the fit's:
rows of **Fit parameters** (below).

The reference dyes come from **Data Selection**, and only from there: a
measurement brings the buffer, IRF and dye files of its folder into their rows
(marked *found*; Rh110 to *Reference · green*, Alexa 647 to *Reference · red*), G
and the confocal volume are computed from them and written into the setup, and
Burst MLE reads what the rows hold; it does not pick files by name on its
own. A G computed after Burst MLE opened reaches it, and its shifts are
calibrated again with it. (With G left at 1.000 the Rh110 reference of the DNA
sample fits at χ²ᵣ 309.)

With a reference dye in Data Selection the IRF's time shift is calibrated
before any fit, VV and VH on their own: the dye's decay is fitted with the IRF,
the shift free and the dye's lifetime fixed (from the dye database: Rh110
4.0 ns, Alexa 647 1.0 ns; fitted when it has none). A dye measured at
single-molecule conditions is preferred -- a SPAD's timing moves with the
count rate, so only a reference at the bursts' rates has their timing offset --
else the bulk one; a bulk reference at a much higher rate than the bursts is
marked ⚠ (its rate and the bursts' in the tooltip and the report). The status line then says **shift calibrated
(Rh110)**; the shifts, the dye, the files and the lifetime's source are in its
tooltip and in the calibration report.

`R|G` and `R|R` are calibrated once. Under PIE `R|G` (red emission gated
on the green pulse) and `R|R` are the same detector pair, and G, the IRF's shape
and the SPAD timing belong to the detection side: both take the calibration on
the red reference dye in the window that sees it (`R|R`'s), `R|G`'s IRF placed at
the green pulse by the setup's PIE windows (−250 bins in the setup of the DNA
sample). Fitted on its own, `R|G` would rest on the few Alexa 647 photons the
green laser excites.

**Fit parameters** ends with the detector's three time shifts, in Simple mode
too: **IRF shift VV** and **IRF shift VH** (the IRF against the VV and the VH
data, bins) and **Shift VV/VH** (the VH decay against the VV decay, whole bins,
applied to data, IRF and background). *Start* is the calibration (0 without a
reference dye), *Fixed* is ticked, *Result* is what the fit used; hover a row for
where the start came from ("calibrated on Rh110 (*file name*) on G|G, χ²ᵣ
1.40", or "set by hand"). Typing a start refits at once and replaces the
calibration until **Reset shifts** (shown under the table when a shift was set);
unticking *Fixed* lets the fit refine the shift within ±0.5 bin (±1 for Shift
VV/VH) and fits the bursts with the refined value. The edits are kept with the
step's settings, and the calibration report records calibrated and used values.
A tail fit has no IRF and no shift rows. It is the start model of `R|G` and `R|R`. For `R|G` that is on purpose:
the acceptor's sensitised emission is not the IRF convolved with one decay but
the donor's decay feeding the acceptor's -- a rise, then the acceptor's
lifetime -- so a burst fit with PhotonMLE or Fit23 would put the transfer into a wrong
lifetime; the tail after the rise is the acceptor's alone. `R|G`'s IRF (R|R's at
the green pulse) is there for a model with the donor-acceptor kinetics, which the
registry does not have yet; choosing PhotonMLE or Fit23 for `R|G` or `R|R` brings its shift rows.

```{figure} figures/21_burst_mle_shift_rows.png
:name: fig-21-burst-mle-shift-rows
:width: 100%

The DNA sample in Simple mode, G|G after **Fit bursts**: the three shift
rows under the model's parameters, each started at its calibration on
the Rh110 reference (VV +0.01, VH +0.00 bins; Shift VV/VH 0) and fixed.
```

Then the reference dye is fitted with that IRF and **the burst model**: one
amplitude for VV and VH, a flat background each, the shifts free, the lifetime
fixed, the rotation read from the dye and the detector's G, l1, l2
(`reference_fit`). A dye of one lifetime must fit at χ²ᵣ ≈ 1 -- if not, the IRF,
G or the rotation is wrong, and every burst fit inherits it. The status line
shows **reference fit χ²ᵣ**, the tooltip the same fit with G free (the G the
reference asks for); ⚠ when the two disagree: apply Data Selection's G. On
the Rh110 reference of the DNA sample (bulk, 61 kHz) with the setup's G 1.000 it is 309 (G free: 1.428,
χ²ᵣ 1.40); with Data Selection's G 1.436 it is 1.45. The IRF tool's **Reference
fit** view draws it with its residuals; the calibration report keeps its χ²ᵣ,
G and residuals.

On the measured session (the DNA sample with a Rh110 and an Alexa 647
reference found beside it), each dye is described once -- its IRF, its shifts and its
reference fit with one lifetime, rotation and initial anisotropy:

| Detector | Dye | τ (ns) | ρ (ns) | r0 | G | Shifts VV / VH (bins) | χ²ᵣ |
|---|---|---|---|---|---|---|---|
| G\|G | Rh110 | 4.00 (database) | 0.17 | 0.38 | 1.436 | +0.01 / +0.00 | 1.40 |
| R\|R, R\|G | Alexa 647 | 1.16 (tail; database 1.0) | 1.04 | 0.15 | 1.564 | −0.00 / −0.00 | 1.66 |

The `R|R`, `R|G` row holds only with the VV and VH routing channels of `R|R` in the right order: as the setup was
defined, Alexa 647's anisotropy starts at −0.10 -- its VV and VH are swapped --
and Data Selection marks the red reference *VV/VH swapped?* (Burst MLE ⚠): G
reads 0.629 and the reference fit 13.2 until the order is changed in step 0.
The 1.0 ns of the dye database (the Molecular Probes handbook, water) does not
describe this measurement: both polarisations' tails give 1.15--1.16 ns, so that
is used and said. The remaining 3 % between the tail-ratio G (1.564) and the G
the fit asks for (1.511, χ²ᵣ 1.15) is the dye's slow rotation still in the tail.
An IRF deconvolved at 1.15 ns with the shifts fitted at 1.0 ns gives
χ²ᵣ 31 and shifts of +0.55 / +0.47 bins that are no shifts at all.

```{figure} figures/21_reference_fits_per_detector.png
:name: fig-21-reference-fits-per-detector
:width: 100%

The reference fits of the three detectors on the measured session, with the
red VV and VH put in order: G|G on the Rh110 reference (χ²ᵣ 1.40); R|G and R|R one
calibration on the Alexa 647 reference in R|R's window (τ 1.16 ns, ρ 1.04 ns, r0 0.15,
χ²ᵣ 1.66). Weighted residuals below.
```

```{figure} figures/21_data_selection_vv_vh_swapped.png
:name: fig-21-data-selection-vv-vh-swapped
:width: 100%

Data Selection with the setup as it was defined: Rh110 and Alexa 647 found beside
the DNA sample, and the red reference marked *VV/VH swapped?* (its anisotropy starts
at −0.10; the tooltip says what to do).
```

```{figure} figures/21_irf_tool_reference_fit.png
:name: fig-21-irf-tool-reference-fit
:width: 100%

The IRF tool opened from Burst MLE's **IRF tool** on the Rh110 reference: the
**Reference fit** view, the dye fitted with the IRF deconvolved from it, the
lifetime fixed at 4.00 ns and G 1.436, χ²ᵣ 1.45 (G free: 1.428, 1.40).
```

```{figure} figures/21_reference_fit_steps.png
:name: fig-21-reference-fit-steps
:width: 100%

The Rh110 reference fitted with Fit23 itself, τ 4.00 ns fixed: with G 1.000, the IRF cut at 2 % of its
peak and the window as zeroed bins χ²ᵣ 269, with G 1.436 6.1, the window honoured 3.6, the IRF kept whole (no
2 % level taken off it) 1.49; last, the reference fit Burst MLE shows, 1.45.
What is left: a slight rise of VV late in the window (the dye's 4.02 ns from its
tail against the database's 4.0 ns) and a bulk measurement at 61 kHz.
```

```{figure} figures/21_burst_mle_irf_auto.png
:name: fig-21-burst-mle-irf-auto
:width: 100%

The **IRF** tab on the DNA sample with its Rh110 reference in Data Selection's
reference-dye row: **IRF from** Auto took the reference dye (τ 4.02 ns from its
tail, rotation 0.17 ns, deconvolved -- in the tooltip) and calibrated the IRF's
time shift against it (VV +0.04, VH +0.06 bins, Rh110's 4.0 ns fixed). No IRF
measurement was made, so that choice is greyed. Thin: the IRF as extracted;
thick: as fitted.
```

Select **Fit model** before running the preview or batch:

| Model | Inputs in parameter order | Interpretation |
|---|---|---|
| PhotonMLE | `tau`, `gamma`, `r0`, `rho` | Single lifetime with polarization, computed photon by photon. The start model of the donor (`G\|G`). |
| Fit23 | `tau`, `gamma`, `r0`, `rho` | The same model fitted to the burst's VV/VH histogram. |
| Fit24 | `tau1`, `gamma`, `tau2`, `A2`, `offset` | Two-lifetime mixture; `A2` is the effective second-component amplitude. |
| Fit25 | `tau1`, `tau2`, `tau3`, `tau4`, `gamma` | Four editable, fixed candidate lifetimes; the result reports the winning `selected_index` (0-based). |
| Tail fit (single-exp) | `tail_start`, `tau` | One exponential fitted to the tail of the VV+VH decay from channel `tail_start`; no IRF is deconvolved. The start model of `R\|G` and `R\|R`. |

(photonmle-or-fit23)=
**PhotonMLE or Fit23?** Both describe one lifetime with a rotation, take the same four parameters and use the
same rule for a free `rho`, so their results can be compared directly. Fit23 allows two scores that PhotonMLE does
not have, **2I\*: P+2S** and **BIFL scatter**: they are greyed out with PhotonMLE. To use either, choose Fit23
first. In a simulation (300 bursts, τ 3.0 ns, ρ 1.2 ns, 10 % flat background,
fit window 230 of 256 bins, `tau`, `gamma` and `rho` free) the median lifetimes with their spread were:

| Photons per burst | PhotonMLE (ns) | Fit23 (ns) |
|---|---|---|
| 30 | 2.81 ± 0.85 | 2.75 ± 0.76 |
| 100 | 2.96 ± 0.59 | 2.85 ± 0.50 |
| 500 | 3.02 ± 0.29 | 2.87 ± 0.23 |

PhotonMLE is closer to the true value, Fit23 scatters less. Use one of them for all bursts that you compare.

**Fit bursts** fits each detector's bursts in chunks of 256 with one
`DecayMLE.fit_many` call per chunk, on as many threads as there are cores but one
(fewer when memory is short; `CHISURF_FIT_WORKERS` sets the count). The call
fits in C++ with the Python interpreter released, so the threads run in
parallel inside ChiSurf: no worker processes are started and the photons are
not copied. The rows come back in burst order, the same as a fit on one
thread, and **Stop** ends the fit after the chunks in flight.

Double-click **Start** to edit a value; use **Fixed** to hold a fitted parameter.
Each model retains its own edits when you switch away and back, including in
saved settings. Fit25 candidate lifetimes remain fixed inputs; `r0` is supplied
by its provider and is not a free table parameter. Fit26 needs two reference
patterns and `fit_nexp` needs its array-input workflow, so neither is offered by
this tool.

#### Ahead of Next

In the pipeline Burst MLE does not wait for the bursts to be stored: once Burst
Selection's search ahead has found them (on show, not written), Burst MLE takes
those bursts as they are in memory, prepares the IRF and background as below,
calibrates the time shifts, and fits every burst on half the fit's threads, all
in the background while the search settings are still on screen. Changing a
search setting drops that work and starts it again on the new bursts. **Next**
stores the bursts; the prepared and fitted state then becomes that run's, so the
step opens fitted (**Fit bursts** reports the result unchanged) and the
lifetimes are written into the run at that moment. The photons are those the
search read; nothing is read twice.

#### Where the IRF comes from

In the pipeline the IRF of each detector is taken, in this order (Auto), from:

1. **A reference dye of known lifetime** (Rh110, Rh6G, Fluorescein, Alexa488,
   Alexa647, Cy5; their lifetimes come from the dye database; a dye without one there, such as Cy5, has it fitted to its tail),
   Data Selection's reference-dye row of the detector's colour. It comes first:
   it is measured in the same conditions as the sample.
   Each polarisation of its decay is the IRF convolved with the dye's rotating
   exponential, (1 + 2r(t))·exp(−t/τ) in VV and (1 − r(t))·exp(−t/τ) in VH; the IRF is recovered by Richardson–Lucy
   deconvolution of that kernel, τ fitted to the tail of VV + 2VH and the
   rotation read from VV and VH ([extracting the instrument
   response](../concepts/irf_extraction.md)). The exact difference,
   IRF[i] = D[i] − exp(−Δt/τ)·D[i−1], is not used: it gives the noisy, broad hump of a single
   polarisation's rotation; on a simulated Rh110 its VV IRF is 0.12 ns early
   and a 2.5 ns sample comes out 2.63 ns (with the deconvolution: 2.50 ns). Of several dyes, each
   detector takes the one with the most photons in its gate: Rh110 for
   `G|G`, Alexa647 for `R|G` and `R|R` of a PIE set-up. A colour
   without a reference dye falls through to the next source for that colour only.
2. **A scatter measurement** (Data Selection's IRF row, or a file named `H2O`,
   `water`, `Ludox`, `scatter`, `IRF` or `prompt` beside the data). The buffer
   measurement, when there is one, is scaled to the scatter's acquisition time
   and subtracted; then the flat floor. **IRF from → IRF measurement** takes it
   when a dye is there too.
3. **The photons outside the bursts**, fitted with a skewed Gaussian. Those
   photons are mostly fluorescence of dim molecules, not scatter, so only their
   prompt is used.
4. **The burst decay itself**, the last resort, when fewer than 500 photons lie
   outside the bursts in the detector's gate: the blind estimate of
   [IRF Estimation](irf_estimation.md) (the lifetimes of the decay's tail, taken
   out of its prompt by Richardson-Lucy deconvolution).

Every one of these is extracted by the **IRF Estimation** tool, the one
implementation in ChiSurf (`irf_estimator/core/extraction.py`); Burst MLE only
histograms the files with its reader settings, channels and binning. **IRF tool**
in the **IRF** tab opens that tool with what the current detector's IRF was
extracted from -- the same histograms, gate and source -- so it shows the same
IRF with its lifetime, rotation and counts, and its settings can be tried there.

```{figure} figures/21_burst_mle_irf_tuned.png
:name: fig-21-burst-mle-irf-tuned
:width: 100%

After **IRF tool**: an IRF estimated there (here with another rotation of the
dye, to show the round trip) came back; **IRF from** says **IRF tool (tuned)**
and the decay was fitted with it.
```

```{figure} figures/21_burst_mle_irf_difference.png
:name: fig-21-burst-mle-irf-difference
:width: 100%

The same IRF by the exact difference, for comparison: a noisy hump, cut off
where the difference sinks into its noise.
```

A detector that a reference file shows nothing (a green dye in the red
detectors after the red pulse) falls back to the next source. The **IRF** tab
names the source of the selected detector. The scatter fraction **gamma** is
fitted, not fixed: on the DNA sample a fixed gamma of 0.1 gave 2I* = 570 and a
free one 133. With the IRF from Rh110, 2I* was 87.

#### The background

The photons outside the bursts are not a buffer. Molecules too dim to make a
burst pass the focus, and every burst has flanks (the molecule entering and
leaving) the search left out: their histogram is a fluorescence decay, and as
the fit's background it gives a single-lifetime fit a second lifetime through
gamma. The background of the fit is therefore, in this order:

1. the **buffer** of Data Selection: its histogram is the shape, its rate the rate;
2. the **strict background selection** of the measurement
   (`strict_background_mask`, shared with Burst IRF & Background): every burst
   widened by 2 ms plus half its duration on both sides, then the local count
   rate over 10 photons (as in the burst search) and every stretch faster than a
   Poisson background reaches with 1 % probability (≈ 2.5 × its rate) dropped;
   the rate starts as the exponential tail of the inter-photon times and is
   re-estimated from the stretches kept until it holds still; when the kept
   photons' histogram still holds fluorescence (more than 10 % of it, by a fit of
   flat + scatter + exponentials) the threshold is lowered until it does not or
   too little is left. Kept when it is a background's histogram: its photons over
   its time (corrected for the background's own fluctuations the cut drops);
3. else a **flat + scatter model** (`flat_scatter_background`): the flat level
   before the prompt (and in the gate's last tenth, the lower), a scatter of the
   IRF's shape from that same fit -- never the decay.

**The flat part is the burst decay's own floor.** The rate counts dark counts
and uncorrelated light over the bursts' time, but not the afterpulsing of the
burst photons themselves (a share of every detected photon, so it is higher
inside a burst than outside). So the flat part of the background is read from
the burst decay: the mean of the bins of the detector's gate before the prompt
(before the IRF rises, less 3 bins; `decay_floor`), where nothing of this pulse
has arrived; the scatter above the background's own floor is kept (`with_floor`,
setting `floor_from_bursts`, on by default). Fewer than 8 such bins (a prompt at
the gate's start) leave the rate's floor. On the DNA sample, G|G, the floor before the
prompt is 21 (VV) / 26 (VH) photons per bin, the rate gave 13.5 / 23; on the
Rh110 reference the same fit (Fit23, ρ free) went from χ²ᵣ 2.40 to 1.21. The
**Background (fit)** line of the plot is the background the model added (γ of
the window's photons on that pattern), not an expected one beside it.

Its rate times the time in the bursts is the count the plot draws. The fit text
names which it is ("Background: 1.9% of the photons in the window (flat +
scatter model)"); the detector line gives its rate, the rate of all photons
outside the bursts and the share of the time the strict selection kept, or ⚠
when no stretch is at the background level; the status line says why
(`MleSession.background_info`, `strict_background`). On a simulation (1 kHz flat + scatter, dim molecules
and bursts) the strict selection keeps 80 % of the time at 1.04 kHz with the
buffer's shape, where the photons outside the bursts give 1.81 kHz and a decay.
On the DNA sample no stretch is at the background level: the sub-threshold molecules
are in the focus nearly all the time (their own long gaps give a 3.5 kHz
"background"); at a local rate below 2.6 kHz, 3 % of the time, the flat floor
falls to a fifth of the non-burst one -- that floor is the molecules'
afterpulsing, not dark counts -- but the prompt still decays, so the model is
used.

#### Background from the rate

The background *fraction* γ of each burst is held at what this rate predicts
(**Background from the rate**, setting `background_prior`, on by default, fit23
and PhotonMLE). The γN background photons of a burst of N photons are Poisson
with mean rate × burst duration, and that prior is part of the burst's
likelihood: PhotonMLE's `background_count_prior`, and for fit23 soft BIFL with
each burst's expected count. The rate is the one above (buffer, strict
selection, model) inside the fit window, VV + VH.

Without it γ is free per burst, and when the background pattern looks like the
fluorescence (free dye in the focus, or photons outside the bursts that are
fluorescence) γ trades off against the lifetime. *r Scatter*,
(S − γB)/(1 − γ), then rises past r0. On HBDNA (liposomes with free
Alexa488) the free γ of G|G had a median of 0.55--0.65 where the buffer rate
predicts 0.14--0.18; on simulated bursts whose background is free dye of the
same lifetime, γ spread from 0 to 0.56 burst by burst with the right median,
and the prior keeps it within 0.12--0.15.

The burst table records *Expected background* (rate × duration, photons) and
*Background count NLL* (the prior's share of the objective, zero when γN equals
the expected count) per burst. The run's background record says which rate was
used and whether it held γ (`count_prior`). A held γ (γ fixed) or the
experimental duration likelihood (*Background from burst duration*) turns the
prior off. fit23's soft BIFL without a rate keeps its historical term, which
weighs one photon.

```{figure} figures/21_background_selection.png
:name: fig-21-background-selection
:width: 100%

Left, simulated: the photons outside the bursts (blue) against the strict
selection (orange) and the buffer that made them (dashed). Right, the DNA sample, G|G
VV (no buffer measured): outside the bursts, the strict selection at its own
rate, a stricter one (3 % of the time) and the flat + scatter model the fit uses.
```

#### Measured IRF, buffer, Optimize settings, Save fit

The tab **IRF/BG files** replaces the IRF estimate from the non-burst
photons by measurements; background (buffer) files correct a scatter IRF
for its background and are the fit's background. An IRF file may be a scatter or a reference dye: a dye
is recognised by its name and its IRF is recovered as above. The lists **Measured IRF** and
**Measured background** show the photon files of the workspace (drop them on the ChiSurf window):
select the rows and press **Use selected**; **Clear IRF** and **Clear background** take them out.
Any TTTR measurement can be used; each detector reads its own channels, the histograms of
several files are summed, the IRF is normalised to one per polarisation and the
buffer to counts per second. With **IRF: one for all** (**Background: one for all**) the files serve every
detector, without it only the selected one. **1. Auto IRF/background** keeps a
measured IRF; a new binning in the setup re-reads the files. **Save VV/VHs** writes each file's VV|VH histogram beside it
(`<file>_<channels>.dat`). The shape that **1. Auto IRF/background** estimates is the setting `irf_model`
(`skewed`, the default; `gaussian`; `experimental`); the window has no field for it.

**Optimize settings** searches the VH shift, the sub-bin shifts, the IRF window and the IRF
thresholds (**Fit options → Optimization iterations**) for the lowest 2I* of the
current decay: a Latin-hypercube exploration, then a coordinate line search,
starting from the current settings, so the result is never worse than them. The
fit window is not searched, because a narrower window lowers 2I* by leaving out
the bins the model describes badly. **Save fit** stores the detector's window,
thresholds, shifts, 2I*/BIFL options and fix flags on the selected detector
setup; selecting that detector applies them again.

For a self-contained walk-through, press **Guide**, then press the highlighted
**Load example** yourself. It replaces working inputs with 16
synthetic bursts of 1000 photons each, a known input lifetime of 2 ns and a
32 ps micro-time clock, stored in the settings cache. It does not fit for you.
Choose a model, press **Auto IRF/background**, inspect the decay, then press
**Fit bursts**. The generated ground truth is not an acquisition calibration;
finite-photon estimates fluctuate. With measured data use your measured IRF and
background wherever available.

The input of the tool alone is the `.pto` container of a measurement, with the
bursts that Burst Selection stored in it: drop it on the ChiSurf window, select it in
the **Input** section and press **Use selected**. A burst folder of another program (`.bur`
files) is imported first: drop it on the ChiSurf window, and its bursts are in a container. The **Runs** table under the burst files lists the burst
searches stored in the container; the run you click is the burst table that is
fitted, over the photons stored in the same file (a bare container opens its
newest run). Every finished **Fit bursts** writes the per-detector fits at once
-- in the pipeline, which has no Save button, too -- as members of the run they
were fitted from (`<run>/mle G|G`, `<run>/mle R|G`, ...: one row per burst,
skipped bursts included, derived from that run's burst table, as its 2CDE is),
with the pooled states and the IRF/background curves (`<run>/irf G|G`). So ndX
opens the run with `Tau (G|G)`, `Tau (R|G)`, `Tau (R|R)`, `gamma`, `r0`, `2I*`
... beside the burst columns, the workspace lists them under that run, and a new
search (another run) does not inherit them; a refit replaces them. **Save
results** writes them again. **File → Data → Burst folder export** writes them as
`bg4`/`br4` tables for other programs. **Split by H2MM state** reads
the H2MM run that is stored in the container.

Saved detector definitions carry LUTs and channel shifts to the photon reader.
The file header's timing is used unless a timing value is typed into the
*Detector setup* reading fields, which overrides it; micro-time values there are
in ps, macro-time and period in ns, and binning is applied once. A completed batch
retains its original model/schema when you subsequently change the selector,
so **Save results** cannot relabel earlier results as a different model.

```python
from chisurf.plugins.burst.burst_mle_analysis.demo import SETUP, make_demo
from chisurf.plugins.burst.burst_mle_analysis.engine import MleSession

run = make_demo("/tmp/burst-mle-demo")  # synthetic_mle.pto/demo
session = MleSession()
session.set_definition(SETUP)
session.add_burst_files([run])
session.set_model("fit24")
session.auto_extract()
rows = session.run_batch(max_workers=1)
paths = session.export_results()
```

Run the same script without a window through `python demo_fit.py`.
Use a fresh dedicated output directory for the demo. Its generated files can
also be loaded through the normal burst-file selector.

```{figure} figures/21_burst_mle.png
:name: fig-21-burst-mle
:width: 100%

Burst MLE on `m000` of the BH SPC-132 sample folder (`G|G` = routing 0/8, `R|G` =
1/9), after **1. Auto IRF/background**: binning 32, window 15:116, and a PhotonMLE fit of
all selected `G|G` photons at τ = 2.289 ns (r₀ and the shifts fixed), χ²ᵣ = 2.44. Right:
the VV and VH decays (orange), the Gaussian IRF (red), the background of the fit (blue) and
the model (green); top, the weighted residuals.
```

A measured IRF and background give better lifetimes: the Gaussian stand-in leaves the
systematic residual on the rising edge seen here.

```{figure} figures/21_burst_mle_model_selection.png
:name: fig-21-burst-mle-model-selection
:width: 100%

The same data with **Fit model** switched to *Bi-exponential (Fit24)*: the parameter table then
holds `tau1`, `gamma`, `tau2`, `A2`, `offset`. A small second component (`A2` 0.044 at 8.1 ns)
beside τ₁ = 1.83 ns halves χ²ᵣ, from 2.44 to 1.22. 8.1 ns is longer than the lifetime of the
donor alone, so this is not a second FRET state: most likely the second term takes up what the
estimated IRF and background leave over. Measure them before reading more into it.
```

```{figure} figures/21_burst_mle_synthetic_demo.png
:name: fig-21-burst-mle-synthetic-demo
:width: 100%

**Load example** (16 synthetic bursts, 2 ns input lifetime), then **Auto
IRF/background** and **Fit bursts** with the model the window starts with
(PhotonMLE): the decay fit gives 2.014 ns, the lifetimes of the single bursts
have a median of 2.07 ns. Finite counts, the fit
window and the estimated IRF keep the recovery from being exact. The photons of
the example are not polarised: r0 is 0, and rho is held fixed.
```

#### Rotation, objective and the excluded fits

**rho is fitted by default** (r0 stays fixed). Fit23 does not search it: with
rho free it takes it from the decay's steady-state anisotropy (Perrin,
$\rho = \tau/(r_0/r - 1)$, $r$ corrected for the background fraction γ), so a
free rho costs no stability -- on simulated bursts it never failed a fit. A
fixed 1.22 ns described no dye: Rh110 rotates in 0.17 ns, and its Fit23 fit
went from χ²ᵣ 212 (ρ 1.22 fixed) to 1.21 (ρ free, the burst floor). Below ~50
photons a burst's ρ is biased low (−40 % at 20 photons): read it from the
distribution or the summed decay.

By default VV and VH are scored as two Poisson channels.
**2I\*: P+2S** (off by default) scores the sum $C_p + 2C_s$ instead, the rotation-free
total intensity, with the exact likelihood of such a sum; 2I* itself is the statistic of
{cite}`maus2001`. **BIFL scatter** subtracts a soft term for the expected background
photons from the score. Benchmarked on simulated bursts (τ 4 ns, ρ 1.2 ns, 20-600
photons, 0-30 % background, 400 bursts each) the four combinations agree within the
noise: median τ bias −3 to −8 % at 20 photons, within ±1 % at 600; spread 21 → 5.5 %
(0 % background) and 38 → 9.5 % (30 %). P+2S with BIFL scatter rejects 0.5-1 % more fits.
On the DNA sample (5231 bursts) Poisson and P+2S give the same G|G median (2.34 ns), BIFL
scatter moves it (Poisson + BIFL 2.90 ns, 23 fits not converged). BIFL scatter changes
nothing on a summed decay: with the background pattern of unit area its term is nearly
constant. So both stay off by default. Fixing γ to the known background fraction narrows
the spread more than any objective (30 % background, 600 photons: 9.5 → 7.4 %).

**Excluded fits.** A burst whose fit is not a lifetime is written as the
companion's skipped sentinel (NaN in the container, 0 in an export), never a
number, and the **Burst lifetimes** table counts it under **Excluded** (the row's
tooltip says why): too few photons, not converged, not finite, a lifetime at or
below half a bin or longer than the fit window (the 882 ns "mean" was such
fits), or γ ≥ 0.99. The mean is the arithmetic mean of the others; on
the DNA sample, G|G: median 2.42, mean 2.66, 10 % trimmed mean 2.59, photon-weighted
2.94 ns -- the spread there is the sample's FRET heterogeneity, not outliers.
R|R excludes 2136 of 5231 bursts for too few photons (no acceptor).

```{figure} figures/21_burst_mle_decay_strip.png
:name: fig-21-burst-mle-decay-strip
:width: 100%

Burst MLE on the DNA sample (G 1.436 from Rh110), G|G: the weighted
residuals in a strip over the decay (one x axis, symmetric about zero, zero a
thick line), the **Background (fit)** at the decay's floor. One lifetime does
not describe this FRET mix (χ²ᵣ 11.6); the reference dye is the instrument check.
```

```{figure} figures/21_burst_mle_excluded.png
:name: fig-21-burst-mle-excluded
:width: 100%

After **Fit bursts**: the **Burst lifetimes** table with the **Excluded** count
per detector (hover a row for the reasons).
```

```{figure} figures/21_mle_reference_before_after.png
:name: fig-21-mle-reference-before-after
:width: 100%

Fit23 on the reference dyes with the Burst MLE background: before (the rate's
floor, ρ fixed 1.22 ns: G|G Rh110 χ²ᵣ 212) and after (the decay's floor, ρ
free: 1.21). R|R (Alexa647) stays at 19.5: the red VV/VH of this setup are swapped
(ρ hits 0), the setup must be corrected in step 0.
```

```{figure} figures/21_mle_objectives_simulated.png
:name: fig-21-mle-objectives-simulated
:width: 100%

The four objective choices on simulated bursts (γ and ρ free): median τ bias,
spread, rejected fits and median ρ bias against photons per burst.
```

## Result

A single burst carries only tens to a few hundred photons, so its decay is sparse —
which is exactly why the fit is done by maximum likelihood rather than least squares.
Read against the donor-only lifetime $\tau_0$, the per-burst lifetimes separate static
from dynamic molecules.

```{figure} figures/burst_lifetime.png
:name: fig-burst-lifetime
:width: 95%

**Left:** the VV/VH micro-time histograms of one ~2000-photon burst with the IRF
and the reconvolved MLE model. **Right:** the E–$\tau$ plot. Static populations
sit *on* the static FRET line $E = 1-\tau/\tau_0$; a species exchanging between
two states falls on the **dynamic line**, which bows to the right because the
decay reports the fluorescence-weighted lifetime while $E$ follows the
species-weighted one.
```

## Splitting a burst by H2MM state

A burst that changes conformation part-way through has no single lifetime: fit
all its photons together and you get a blend that belongs to neither state. On
synthetic bursts holding a 3.6 ns and a 1.0 ns population, the all-photon fit
lands at 2.2 ns — a number nothing in the sample has.

Tick **Split by H2MM state** and each burst is additionally fitted once per Viterbi
state, using the same IRF, background and model as the ordinary fit. It needs a
segmentation of the same bursts (step 3.1, *Burst segmentation (H2MM)*, in *Advanced*);
without one the option says so and the batch proceeds normally.

In Burst Analysis: run step 3.1, go back to step 3, tick the box and press **2. Fit bursts**
again.



The results are extra **columns on the same burst row** — `Tau S0 (G|G)`,
`Tau S1 (G|G)`, … beside the all-photon `Tau (G|G)`. That is deliberate and
it is the only shape that works: a burst table has one row per burst, every
companion is merged onto it by position, and the number of dwells varies from
burst to burst. **A sub-population is a column, not a row.** The burst stays the
unit of observation; the state is a label on the photons inside it.

Two practical points:

* A burst split by colour *and* state holds far fewer photons than the whole
  burst, so the per-state passes have their own floor, **State min photons**. Below it the
  row is still written, with the photon counts and an empty fit — never omitted,
  because the exported tables of a burst folder are matched to the bursts by their
  row, and a missing row would shift every later burst.
* Photons H2MM did not assign to any state (outside a burst, or dropped by its
  stream definitions) take part in the all-photon fit only.

## The lifetime of a state, not of a burst

A single burst's state holds tens of photons, so its per-burst lifetime is a
noisy number — useful as a distribution, not as a value to quote. The run
therefore starts by pooling: every burst's photons of state *i*, over the whole
measurement, added into one decay per detector, fitted once with the same model,
IRF and background. That is **the** lifetime of the state. The panel **H2MM states**
lists it, one line per detector and state with the lifetime and the number of photons, and it is
stored in the run beside the per-detector fits, with these columns:

| Detector | Colour | State | Photons (parallel) | Photons (perpendicular) | Photons | Tau | 2I* | … |
|---|---|---|---|---|---|---|---|---|

One row per *state*, not per burst: this table is kept apart from the burst table.

The pooled fit also runs **first**, and each state's fitted lifetime becomes the
start value for that state's per-burst fits. Started instead from the panel's
single guess, every state is pulled toward the same answer — the thing the split
exists to tell apart.

```{note}
Pooling only helps when the model describes the data. The pooled decay has tens
of thousands of counts, so a systematic mismatch that a 300-photon burst cannot
see — a shifted IRF, a decay that does not wrap into the excitation period —
shows up as a biased τ rather than as noise. If the pooled τ and the median
per-burst τ disagree strongly, look at the IRF before believing either.
```

## See also

- `chisurf/plugins/burst/burst_mle_analysis/`, `chisurf/core/fluorescence/mle/`.
- The ensemble decay fit: [Lifetime & anisotropy](10_lifetime_anisotropy_fitting.md).
- The same estimator per pixel: [confocal scan images](24_scan_images.md).
- Where the IRF and background come from: [background rates](15_background_rates.md).
- Concept: {ref}`concept-tcspc-lifetime`.
