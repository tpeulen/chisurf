---
type: Reference
title: Known issues
description: Open, resolved and withdrawn defects with their measurement, owner and status, newest first.
---

## A modelled response leaves an error in the lifetimes (found 2026-12-28)

status: open — a limit of the approximation, visible as a χ²r above 1; nothing is planned.

Without a measured response the decay models take a peak at the rise of the decay, with its values at the starts of the
channels. Means of 20 simulated decays (1e6 photons, channels of 50 ps, peak about 2 channels wide, shift and background
fitted); standard errors below 0.004 ns for one lifetime and 0.004 to 0.025 ns for two:

| Photons simulated | Rise in channel | 4.0 ns | 1.0 and 4.5 ns | χ²r |
|---|---|---|---|---|
| by the model's own rule | 1 | 3.997 | 0.99, 4.45 | 1.0 |
| the same, background known | 1 | 3.998 | 1.00, 4.49 | 1.0 |
| by the model's own rule | 4 | 4.006 | 1.05, 4.47 | 1.9, 2.3 |
| one by one, at any time in the channel | 1 | 3.953 | 0.82, 4.18 | 3.6, 4.5 |
| one by one, at any time in the channel | 4 | 4.019 | 1.10, 4.56 | 1.7, 1.8 |

The first two rows show that the convolution is right: what is left there comes from the background, which cannot go below
0. The other rows come from the shape: the peak is taken at the starts of the channels instead of over them, its place is
the first channel above a tenth of the maximum, and the window cuts its beginning. Until December 2026 half of the light of
the first channel was missing as well: 3.909 ns, and 0.67 and 3.91 ns, in the fourth row. A measured response does not have
this error.

## Six shipped examples use modules that are gone (found 2026-12-28)

status: open — with the owner: remove them or write them anew. They stop at the first import; no other example is concerned.

| Example | What is missing | Successor |
|---|---|---|
| `examples/fdb_burst_selection_roundtrip.py` | `chisurf.core.mmfdb` (`FluorescenceDatabase`, `BurstPipeline`) | `mmfdb.repository.MFDatabase` and the burst analysis workflow |
| `examples/notebooks/fdb_burst_selection_roundtrip.ipynb` | the same | the same |
| `examples/fret_examples.py` | `docking`, `refine` and `bootstrap` of `chisurf.plugins.modelling.fret` | partly: `chisurf/plugins/modelling/fret/core/` |
| `examples/notebooks/mem_sampling_minimal.ipynb` | `maxent_decay.fmem.sampling` | none |
| `examples/notebooks/old/FRET-BVA_int.ipynb` | its modules | the Burst Variance Analysis tool |
| `examples/notebooks/Reaction_SSA_Example.ipynb` | the file is not valid JSON | `Reaction_SSA_Demo.ipynb`, nearly the same |

`test/test_shipped_examples.py` names them in `GONE`. Recommendation: remove the last two and the MEM notebook, write the round
trip anew.

## Three-colour PDA: rates of three and more states come out too fast (found 2026-07-26)

status: open — by some tens of percent; two states are right since 2026-12-28.

With two states the fit finds 200 and 300 per second within the error bars. With three and more states each state still
counts with its mean probability per photon, and the times spent in the states are sampled, so the width of the distances
is missing in the bursts and the exchange looks faster (two states gave 285 and 380 before the repair). The model does not
become the static one when nothing exchanges.

What to do: compare rates of such fits only with each other, or fit two states.

**Where to pick this up.** `Pda3cModel._two_state_log_likelihood` shows what works: a fixed set of points, each with its own
distances and its own quantile of the exact law of the occupation times. For three states that law has two dimensions.

## Records are lost without a message when the disk is full during an acquisition (found 2026-12-28)

status: open — in libphacq (`modules/core/src/spc_writer.cpp`, `ptu_writer.cpp`); the library is not in ChiSurf's installers.

`SpcWriter` ignores every failed write; `PtuWriter` reports a failed block during the measurement, but not a failure in
the last small block, in the header numbers or in `fclose`. So on a full disk or a lost network drive an `.spc` file ends
early without a message, and a `.ptu` file can lose its last block and its numbers. Measured with `/dev/full` at d48047c
with 500, 60 000 and 200 000 photons. tttrlib's writers had the same fault; there it is repaired.

**Where to pick this up.**

- Open: check every write and `fclose`, raise `PhacqError`, and have the acquisition stop with the message. Test with a
  small full file system (`/dev/full` on Linux).

---

## Circularity of a small region is above 1 (found 2026-12-28)

status: open — in ChiSurf (`chisurf/core/roi/props.py`: `RegionProperties.circularity`, `perimeter`); the owner decides between a cap at 1 and another perimeter.

Circularity is 4πA/P², with A the number of pixels and P the perimeter counted from the border pixels (1 for a straight
step, √2 for a diagonal one). For a region of a few pixels this P is shorter than the outline, and the value exceeds 1,
which no shape has. Spot Finder shows it as it comes: a region of 3 × 3 pixels has A = 9, P = 8 and circularity
4π · 9 / 64 = 1.767 (seen in the table of the example, 2026-12-28); a square of 7 × 7 pixels has P = 24 and 1.07.

The docstring of `circularity` and the page `docs/concepts/region_properties.md` say so and advise to use the value of
small regions for sorting only. The table and the saved region file (`region.circularity`) carry no such note.

**Where to pick this up.**

- Open: cap the value at 1, or take the perimeter of `perimeter_crofton` (less biased for large convex regions, noisier
  for small ones). Either changes the numbers in saved region files, so not without a decision.

---

## Plugin Check lists helper packages as plugins (found 2026-12-28)

status: open — in ChiSurf (`chisurf/plugins/core/plugin_check/gui/model.py`, `discover`): the packages `imaging_common` and `mle_common` (manifest `"library": true`, no entry point) get rows *Imaging Common* and *Mle Common* with the status *no GUI*; rows of libraries should be left out or marked as libraries.

---

## Histogram-Microtime names the curves VV and VH for an unpolarised stream (found 2026-12-28)

status: open — in ChiSurf (`chisurf/plugins/tttr/microtime_histogram/gui/app.py`, `draw_plot`, the lists `flags` and `vectors`, and the line "FWHM (VV + 2G VH)"): with **Polarization resolved** off, the one stream is still drawn as *VV*, and the toggles *VH* and *VV + 2G VH* stay; the captions should follow `model.polarized`.

---

## Synthetic Decay Generator shows a temporary path for an IRF from the workspace (found 2026-12-28)

status: open — in ChiSurf (`chisurf/plugins/fluorescence_decay/synthetic_decay/gui/app.py`, `receive_irf`, lines 322 to 327): a curve of the session that is handed over as IRF is written as counts into `<temporary folder>/chisurf-synthetic-decay-input/<name>.txt`, and the read-only field **IRF** shows that path instead of the name of the dataset; the field should name the dataset, and the file should lie in the settings folder or not be needed at all.

---

## Synthetic Decay Generator: the IRF table says "No decays yet" beside an IRF that is set (found 2026-12-28)

status: open — in ChiSurf (`chisurf/core/plugin/workspace_input.py`, line 704, the text of an empty workspace table; `chisurf/plugins/fluorescence_decay/synthetic_decay/gui/app.py`, `receive_irf`): an IRF given as a path (from a script, or a restored session) fills the read-only field **IRF**, while the table above it says that there are no decays and how to add data; the table should name the IRF in use, or say nothing.

---

## The last point of every dataset takes part in no fit (found 2026-12-28)

status: open — in ChiSurf (`chisurf/core/fitting/fit.py`: `Fit.xmax`); the owner decides.

`Fit.xmax` cuts the end of the range at `len(data) - 1`, and the range does not include its end. So the last point of a
decay or curve, and the last bin of a map (last row, last column, last frame lag), is never fitted, also when the
range is all of the data.

Consequence: small. One simulated decay (512 channels, 1e6 photons, 4 ns, 5 counts of background per channel, range
from channel 20), three seeds, without and with the last point:

| seed | n_points | chi2r | lifetime (ns), error 0.0043 |
|---|---|---|---|
| 0 | 491 / 492 | 0.97245 / 0.97130 | 4.00061 / 4.00057 |
| 1 | 491 / 492 | 1.28846 / 1.28876 | 3.99475 / 3.99468 |
| 2 | 491 / 492 | 1.13110 / 1.12882 | 4.00034 / 4.00033 |

**Where to pick this up.**

- Open: let `xmax` reach `len(data)`. It changes the number of points and chi2r of every fit whose range ends at the last
  point, and expected values in tests, so not without a decision.

---

## Browser version: two writers of one container are not kept apart (found 2026-12-28)

status: open — a limit of the browser. Two programs that write the same `.pto` file wait for each other
through a file lock (`chisurf/plugins/core/formats/pto.py`). In a page such a lock has no effect: Emscripten answers
"locked" without locking anything, and no lock file appears.

Inside one page this does no harm, because the work runs one after the other. In a folder opened with
**Mount folder…** the container is a file of the user's disk: two tabs, or a tab and the installed program,
that write the same container at the same time can lose what one of them wrote. The documentation page of the
browser version says to open a folder in one place at a time. Re-derive:
`test_a_queued_writer_also_waits_for_the_container_itself` in `test/fio/` passes on the desktop and fails when
run in Pyodide ([Browser version](../workflows/browser-version.md) says how).

---

## G of a slowly rotating reference dye stays 2 to 3 % too large (found 2026-12-28)

status: open — in ChiSurf (`burst_analysis/samples.py`: `_after_the_rotation`); the tooltip of the row and the help say it.

The G factor of a reference dye is VV / VH in the tail of its decay. The tail starts 1.5 ns after the peak, or later in
steps of 0.5 ns until the ratio no longer falls by more than two standard errors. A dye that rotates about as slowly as it
emits still has some polarisation there, below the noise, and a later tail has too few photons. The uncertainty of G in the
analysis report is that of the counts and does not contain this error.

Error of G on simulated dyes (mean of 8 decays with 3 million photons, 64 ps channels, G 2.0). The last two columns are a fit
of the rotation and G together (`_fit_rotation` in `irf_estimator/core/extraction.py`, commit b83c43200):

| lifetime / rotation (ns), r0 | tail from 1.5 ns (before) | tail after the rotation | fit, right lifetime | fit, lifetime 10 % too long |
|---|---|---|---|---|
| 1.15 / 1.0, 0.25 | +6.9 % | +2.0 % | +0.2 % | -1.2 % |
| 1.15 / 0.6, 0.30 | +2.0 % | +0.5 % | 0.0 % | -6.9 % |
| 1.0 / 0.4, 0.38 | +0.6 % | +0.5 % | -0.2 % | -9.6 % |
| 4.0 / 0.2, 0.38 | +0.1 % | +0.1 % | -0.4 % | -3.3 % |

With 300 000 photons the first row is +7.0, +2.7, -0.5 and -1.4 %.

What to do: take G from a dye that rotates fast, or edit G in the detector setup; an edited G is kept.

**Where to pick this up.** Open: one function for the G of the setup and for the rotation of the IRF Estimation. The fit
is better when the lifetime is right and worse when it is not, so first show it with the lifetime taken from the same
data, with detectors of different response and with l1 and l2.

---

## The errors of the confocal volume are too small (found 2026-12-28)

status: open — with the owner; unchanged in ChiSurf (`burst_analysis/samples.py`, `confocal_volume`).

Data Selection fits the correlation curve of the reference dye and states errors of the diffusion time, z0/w0, w0 and the
effective volume. 20 runs of the Burst Analysis example with other random numbers scatter more than these errors say:

| quantity | simulated | mean | scatter | stated error |
| --- | --- | --- | --- | --- |
| diffusion time (µs) | 145.3 | 146.3 | 4.8 | 3.1 |
| z0/w0 | 3.0 | 3.26 | 0.73 | 0.25 |
| w0 (µm) | 0.500 | 0.507 | 0.008 | 0.005 |
| effective volume (fL) | 2.09 | 2.35 | 0.43 | 0.20 |

Reason: the fit takes the points of the curve as independent. They are not: neighbours come from the same photons, and
points five apart still correlate with 0.53. The reduced chi-square is 0.7, so it does not show the fault.

What helps: the curve is already made of ten parts of the measurement. Leaving out one part at a time and fitting again
gives 5.2 µs for the diffusion time (40 runs; their scatter is 4.8 µs) and 0.54 for z0/w0 (scatter 0.67); the true value lies
within one such error in 68 % and 65 % of the runs, with the stated errors in 40 % and 35 %. It costs ten small fits.

w0 is 1 % too large in the mean for another reason: the window calculates it from the diffusion coefficient of Rhodamine
110 at 22.5 °C (440 µm²/s), the example simulates 430 µm²/s.

---

## The rotation of a reference dye was found too long, its response too wide (found and resolved 2026-12-28)

status: resolved 2026-12-28 — in ChiSurf (`irf_estimator/core/extraction.py`, `reference_rotation`).

Burst MLE and the IRF Estimation take the response from a reference dye with one lifetime. The rotation this needs was the
one at which the responses of VV and VH looked most alike after 100 steps of the deconvolution. After 100 steps neither is
finished: on ideal decays without noise the search gave 0.61 ns for a rotation of 0.40 ns, and 0.27 ns for 0.20 ns. After
10000 steps the smallest difference was at 0.40 ns.

Consequences: the example of Burst Analysis gave 2.96 ns for 3.0 ns (3.00 ns with the scatter file as response), and the
reference fit preferred G 0.88 where 0.92 is right.

Now one response is taken from VV + 2 G VH, in which the rotation cancels (with l1 and l2 in the weights). The rotation, G
and the time shifts are then fitted to VV and VH by maximum likelihood. Each detector's own response is deconvolved from
its own decay as before, but starts from the common one. `polarised_kernels` knows l1 and l2, as the burst fit does. On
ideal decays the rotation is 0.399 +- 0.003 ns for 0.40 ns; the example gives 2.996 ns.

The two detectors may respond with unequal width; that is one more parameter of the fit. Without it the rotation came out
at 0.07 ns for 0.20 ns when VH responded 0.7 times as wide as VV (471 ps).

A too high r0 looks like unequal widths. So when G is known, the lower r0 of `R0_STEPS` are always tried, and one is taken
when it lowers chi2r by more than a tenth. A dye of 1 ns lifetime, 0.4 ns rotation and a true r0 of 0.15 to 0.25 gave
burst lifetimes of 1 ns that were 1.1 to 1.3 % too short; with 1e6 photons of the dye they are now right within 0.2 %. With
1e5 photons the gain in chi2r stays below a tenth, r0 0.38 is kept, and they are 0.6 to 1.1 % too short (1.6 to 2.1 %
without the difference in width).

Tried and reverted: trying the lower r0 only where the fitted difference in width was above 0.02 or chi2r above 2. Of 20
equal measurements 1 to 5 fell below that limit and gave a burst lifetime of 0.988 ns, the others 1.000 ns. With the
steps always tried the largest such gap is 0.006 ns at 1e6 photons and 0.014 ns at 1e5.

What 1e6 photons do not show: a low r0 (0.15, 0.25) of a dye with 4 ns lifetime and 0.2 ns rotation, behind equal or
unequal detectors. A difference in width describes these data as well. r0 0.38 is kept, the rotation comes out at 0.07 to
0.15 ns, and burst lifetimes of 1 and 3 ns are 4 to 13 ps too short. With 1e7 photons the lower r0 is taken (r0 0.15).

The measured dye in `test/data/tcspc/Jordi` proves nothing here. No single lifetime describes it (chi2r 22 to 76 with the
water response of the same setup; about 6 % of its light comes as early as scatter), and its response gives burst
lifetimes 10 % too long at 3 ns for every rotation, with the old program as well. For such a dye the windows now say
that the IRF is uncertain and what helps. They go by the Poisson deviance of the dye's own fit (limit 2 per degree of
freedom; good dyes stayed below 1.6). chi2r reached 5.5 for good dyes with 1e4 photons.

Tried and reverted: fitting the rotation without any deconvolution (the rotating part follows from the sum curve alone). It
is exact without noise, but scatters two to four times more at 500 000 photons.

Left as it is: `reference_fit` weights each bin by its measured counts. With 9 counts per bin of background it finds 7.7,
and chi2r is 0.2 too high.

---

## Red reference G from Alexa647 ~6 % high: the tail starts before the dye depolarised (found 2026-11-23)

status: resolved 2026-12-28 — the tail starts after the dye has depolarised (commit 82b1337aa): 7 % became 2 to 3 %; see "G of a slowly rotating reference dye stays 2 to 3 % too large".

The tail of the VV / VH ratio began a fixed 1.5 ns after the peak. A measured Alexa 647 still carried polarisation
there: the ratio was 2.67, then 2.19, and 2.02 / 2.01 on the plateau, and the calibration took 2.14.

---

## emtk: the tooltip of a plot showed only over its legend (found and resolved 2026-12-28)

status: resolved 2026-12-28 — emtk 0.1.62 (commit 7d34c1b). After `implot.end_plot()` the last item is now
the plot itself: `im.is_item_hovered()` in the middle of a 400 x 300 plot is `True` and `im.get_item_rect()` gives
(0, 0, 400, 300). Before, the last item was the last entry of the legend, so `im.set_item_tooltip(...)`
after `end_plot()`, which ChiSurf writes in 37 places, never showed over the plot, and a guided tour marked
a scrap of about 70 x 11 pixels.

The tools whose tour names a plot take its place inside the plot
(`implot.get_plot_pos()`, `implot.get_plot_size()`); this stays right.

---

## Two writers of the program itself: the second was sometimes refused instead of waiting (found and resolved 2026-12-28)

status: resolved 2026-12-28 — in ChiSurf; the lock of tttrlib still leaves out the number of the holder.

In one of seven walks through Burst Analysis on a loaded server the Background step said "could not write the
container ... is open for writing by another process", although only ChiSurf had the file open.
`Measurement._writer_lock` (`chisurf/plugins/core/formats/pto.py`) let a writer wait only when the refusal named a
process of its own. tttrlib does not always name one: four threads that take turns at one
`PtoWriteLock` for 5 s were refused 9016 times, 4953 times without a pid (the holder has made the
lock file but not yet written its number).

Now a refused writer asks again (`Measurement._acquire_waiting`). It waits 120 s for a writer of this program,
and 3 s (`FOREIGN_WRITER_S`) for a process that it does not know or that is not named; these 3 s begin again
whenever the lock file is a new one, so a program that writes many small results is not taken for
one that hangs. A program that keeps the container open is reported with its pid after 3 s, no longer at once.

In tttrlib, `PtoWriteLock.acquire` (`ext/python/PtoMfdb.py`) could name the holder always: when the text of the
lock file is empty, read it again for a few milliseconds before "another process" is said.

---

## The example of Burst Analysis gave 3.14 ns for a dye of 3.0 ns (found and resolved 2026-12-28)

status: resolved 2026-12-28 — in ChiSurf (`chisurf/plugins/burst/burst_analysis/sample_session.py`).

**Load example**, **Run remaining** fitted 3.135 ns to the decay of all bursts; the mean of the single bursts was
3.110 +- 0.016 ns. The fit was right. `_polarised` sent every photon to VV or VH, with the odds
(1 + 2 r) : (1 - r). A detector pair does not see the light polarised along the beam, so it sees only
(2 + r) / 3 of the photons, more of the early ones. Without this loss VV + 2 G VH is
3 f(t) / (2 + r(t)) and no longer the fluorescence decay f(t).

Now a photon is kept with the probability (2 + r) / 3, and the emission rate is higher by the inverse of its
mean, so that a burst has as many photons as before.

A second fault of the same example, smaller: the simulation engine gives the channel of a delay, and the example took it for
the delay itself, so every photon was half a channel (16 ps) early. The photons are now spread over their channel.

Checked with 8 seeds of the repaired example, summed decay of all bursts, truth 3.0 ns: 3.000 +- 0.008 ns with the
response of the simulation, 3.000 +- 0.008 ns with the response from the scatter file, but 2.949 +- 0.010 ns with the
response that the window takes from the reference dye (20 seeds: 2.951 +- 0.006 ns). The rest was the fault
"The rotation of a reference dye was found too long" (resolved the same day; now 2.996 ns).

Checked for the same fault: `burst/simulate.py` (VV + 2 G VH within two standard errors of tau, r within 0.001, six
settings), `test/pipelines/truth.py` (draws from the sum curve of both detectors), tttrlib's `SimEngine` with `r0` (photons
along the beam are lost; right for many molecules), the curve examples (both curves have one scale). The
pixel-wise MLE example had the fault in its code, without effect because its r0 is 0; it is corrected too.

---

## The example of Region MLE and Spot Finder had an impossible polarisation (found and resolved 2026-12-28)

status: resolved 2026-12-28 — in ChiSurf (`simulate_molecule_mixture`).

The fit of the example found the lifetimes within 3 %, but 2I\* was about 60 and the weighted residuals
reached +-100. The counts of VV and VH in the four regions were 4180/53312, 10941/46249, 125084/4562
and 127434/13052, ratios from 0.08 to 27; with r0 = 0.38 the ratio lies between 1 and 2.8.

Cause: `simulate_molecule_mixture` (`chisurf/core/fluorescence/imaging/simulate.py`) handed `r0` and `D_rot` to
`SimSpecies`. The simulator then gives each molecule one random direction, and each region was one molecule:
its direction set the ratio and the brightness. This was also the "photon yield depends on the index" below.
Measured with four equal molecules (brightness 20000, tau 2 ns, 48 x 48 pixels, photons VV + VH):

| | 1 | 2 | 3 | 4 |
|---|---|---|---|---|
| r0 = 0 | 129601 | 129877 | 129506 | 129375 |
| r0 = 0.38, seed 7 | 659 | 32336 | 365707 | 228493 |
| r0 = 0.38, seed 8 | 77746 | 33 | 42235 | 62276 |

`rho > 0` was no way out: the emission then turns while the dye is excited, but the direction in which the
molecule absorbs stays the same for the whole measurement. The mean over many molecules is right (2000
molecules, r0 = 0.38, tau 4 ns, rho 1 ns: r = 0.073 to 0.078, expected 0.076); one molecule gives r from
-0.11 to 0.19, depending on the seed. In tttrlib, `rot_step_` (`modules/simulation/src/SimEngine.cpp`)
is computed for the rotation between two photons and never used.

Now each place holds two species, one that emits only into VV and one only into VH, each with its own decay
(1 + 2 r(t) and 1 - r(t), r(t) = r0 exp(-t/rho)), as in `chisurf/core/fluorescence/burst/simulate.py`;
`r0` and `D_rot` of the species stay zero, and the compensation of the brightness is gone. Thirty
simulated scans of 60 000 photons per region, fitted with r0 = 0.38 and rho = 1 ns:

| true tau / ns | 1.0 | 3.6 | 2.2 | 0.6 |
|---|---|---|---|---|
| fitted tau, mean +- scatter | 1.008 +- 0.005 | 3.618 +- 0.030 | 2.206 +- 0.011 | 0.607 +- 0.003 |

The anisotropies agree within 0.001 (12 scans, scatter 0.003 to 0.004) and 2I\* is 0.96, 1.03, 1.00 and 1.21.
The 1 % on the two short lifetimes comes from `irf_threshold_fraction` = 0.08 of `build_irf_vv_vh`, which
cuts the foot of the IRF; with 0.02 or 0 it is gone (0.601 and 0.599 ns for 0.6 ns).
`test/core/test_mixture_dataset.py` holds the numbers.

---

## Pixel intensity: the count-rate map was 1000 times too small (found and resolved 2026-12-28)

status: resolved 2026-12-28 — commit 7a434d792.

`chisurf/plugins/microscopy/img_pixel_intensity/gui/view_model.py` had `rate = n_all / (dwell * 1000.0)`:
`dwell` comes from tttrlib's line duration in ms, so `n_all / dwell` is already kHz. A pixel with 125
photons in 20 µs has 6250 kHz; the map showed 6.25, and the background in kHz of the IRF & BG step was
subtracted from the wrong number. The tool's own test computed the expected rate with the same
factor and passed.

---

## Accurate FRET never got its check mark in Burst Analysis and the ALEX Suite (found and resolved 2026-12-28)

status: resolved 2026-12-28 — commit f716ea73a. `step_done()` in
`chisurf/plugins/burst/burst_analysis/gui/native.py` had no branch for `accurate_fret` and four
other steps; a step now has its mark once its model holds a result.

---

## Doc render sweep: inline code spans overlap the text after them (found 2026-10-25, resolved 2026-12-28)

status: resolved 2026-12-28 — with emtk 0.1.61 `chisurf/plugins/core/help/test/test_emtk_doc_render_sweep.py`
passes completely (21 tests, all help pages at 800x600 and full size). It had reported 18 overlaps, each an
inline code span against the text right after it.

## Uncommitted work held back after the 2026-11-24 targeted commits (found 2026-11-24)

status: resolved 2026-12-28 — the work is committed: the count prior of the background and the other parts are in the program.

The shared tree's other-session work was split into tested units and committed on 2026-11-24
(formats, ndX, shell/Datasets, agent, burst selection, FCS on bursts, emtk 0.1.49, ...). These
stay uncommitted because they fail their own tests or depend on something that does; each was
checked on a HEAD export plus only its files:

1. **Burst MLE** (`burst_mle_analysis/**`, `core/fluorescence/mle/decay_mle.py`, `burst/irf_bg.py`,
   `fused_pipeline.py` except the search-detector hunk, `formats/fluorescence/run_background.py`):
   3 red — `test_emtk_mle_models` (×2) still expect fit23 as default (code: PhotonMLE), and
   `test_fused_photon_duration::test_scalar_photon_fit_reaches_native_without_anisotropy`
   (`KeyError 'r0 (G|G)'`: the scalar export drops r0, the test wants NaN).
   Riding on it since 2026-11-24, also uncommitted: the background count prior (setting
   `background_prior`, `fused_pipeline.background_prior_rate`, `_photon_mle_config`, the
   *Expected background* columns, guide 21 "Background from the rate") and the single entry
   builder (`DecayMLE.from_batch_config` / `pipeline_entry`); tttrlib's PhotonMLE
   `background_count_prior` is likewise in the uncommitted PhotonMLE code. It blocks **Burst
   Analysis** (`burst_analysis/gui/*`, `more_samples.py`, `emtk/tool_hub.py`; 55 green on top of
   it; its `more_samples.view.json` fix also clears the HEAD `test_ui_schemas` failure) and
   **Pixel MLE** (`img_pixel_mle/**`, needs `decay_mle.py`'s `polarization_resolved`).
2. **PCH on selected bursts** (`plugins/pch/**`): `test_selected_burst_handoff…` red —
   `container_of("sample.pto/run")` of a missing path does not reduce to `sample.pto`.
3. **Burst FCS diffusion-time dock** (`burst_fcs_correlator/gui/app.py` layout/dock/draw hunks):
   breaks `test_every_tab_draws_and_the_layout_is_clean` ('Curves' overlaps '4').
4. **emtk table stepping** (`emtk/widgets/data_table.py`, `step_call`): not in `TABLE_KEYS`, no
   tests, a single click no longer edits; committed ndX already uses `step_call`. Needs an emtk
   version bump and fingerprint when it lands (record it from a HEAD export, not the tree).
5. **AI Settings take the agent switches** (`ai_settings/**`, `code_editor/gui/chat_app.py`,
   `core/agent/gui/panel.py`) need plugin `settings_panel` support, whose schema says string while
   `ai_settings/manifest.json` declares an object. **Web agent** (`core/agent/providers`,
   `web/agent*.py`, `emtk/agent_overlay.py`, emtk `web/wllama_bridge.js`) is a prototype with stubs.
6. **Floating calculators** (`default_float_size`): manifest schema not regenerated, default null.
   **Reinitialize clears everything** (`shell_session.py` hunks 2–4) needs
   `core/project/analysis.clear_containers` and a review of its `except: pass` chain.
7. Smaller, untested: ALEX/APBS CSV detection (`formats/classify.py`), `burst/cleanup.py` signed
   TGX−TRR, `core/data.py` group setters + `server/services/*`, agent `tools/burst.py`.

HEAD failures seen in the same check, not from these commits: microtime-histogram clicks/layout
×4, burst FCS detector-setup tab, ndX `test_send_result_opener…pda_receiver`, and
`test_declared_dependencies` on the acquisition plugin's module-level `cmc_light` imports.

## VV/VH G-factor batch test expects no "add" button on the batch list (found 2026-11-23)

status: resolved 2026-12-28 — the test passes.

Predates the G-estimator change (red on a clean HEAD worktree).
`vv_vh_g_factor/test/test_emtk_vv_vh_g_factor.py::test_batch_input_queues_and_selected_remove_and_clear_are_real_actions`
asserts `batch_files.add` is absent ("the batch comes from the workspace"), but the GUI draws
it. Either the `path_list` section now always shows add, or the view spec gained it; left to the
owner of the batch-input design.

## Burst FCS detector-setup click test red: "Add" is now "Add detector ..." (found 2026-11-16)

status: resolved 2026-12-28 — the test passes.

`burst_fcs_correlator/test/test_emtk_burst_fcs_clicks.py::
test_the_detector_setup_tab_embeds_the_shared_editor_and_adds_detectors` clicks a button
`Add` that the shared detector editor now labels `Add detector ...` (committed 4 days ago in
`chisurf/emtk/channel_definition.py`). Unrelated to the alternation fold; left to the owner of
the editor change.

## µs-ALEX containers converted before 2026-11-16 carry micro-time resolution 1 s (found 2026-11-16)

status: resolved 2026-12-28 — such containers are read with the right period (commit 47a442423); a test holds it.

(mitigated). The ALEX conversion (`ptu_alex_creator.core.apply_alex`) folded the
alternation into the micro time but left the source header: a `.sm` gives
`MeasDesc_Resolution 1.0`, `MeasDesc_NumberMicrotimes 1`. Fixed for new conversions (the
header now says one macro tick, `period` channels). Existing containers (the BmrA
`*_alex.pto`) are read through `formats.micro_time.micro_time_resolution`, which takes the
macro tick when a header claims a micro channel at least as wide as it -- used by
`tcspc.from_bursts` and the Microtime Histogram. Still wrong on them:
`micro_time.channels_per_period` returns 1 (Burst MLE, IRF/background tools), so those
consumers see a one-channel period. The alternation fold (`alternation_fold_for`) cannot find the
period either and leaves such containers unfolded, with a warning. Re-derive: `open_tttr("<file>_alex.pto").header`.
Fix: re-convert, or teach `channels_per_period` the same rule (with the occupied range).

## Microtime Histogram tests red before the ndX selection change (found 2026-11-16)

status: resolved 2026-12-28 — the tests pass.

Red on a clean worktree of `d2fd02d52`: `test_emtk_histogram_clicks.py::
test_picked_streams_and_their_setup_row_are_used` (detectors `['B|B']`, expected `['blue']`)
and, when the clicks module runs first, the three `test_emtk_histogram_layout.py` layout
tests (`detector_setup.json` overlaps the Input hint: workspace rows left by the clicks
tests). Alone, the layout module passes. Also red there:
`chisurf/plugins/ndxplorer/tests/test_calibration_options.py::test_the_options_map_onto_the_bridge`
(the bridge passes `run`, which `accurate_fret` does not accept yet).

## Light-path priors count the dye quantum yields twice when they are passed (found 2026-11-16)

status: resolved 2026-12-28 — the quantum yields are counted once (commits 74405b5a6 and 85484494c); a test holds it.

The light-path simulator's emission matrix (dye × detector) already contains the dye quantum yields of the
sample node (Cordes µs-ALEX path, Alexa555 QY 0.10 / Alexa647 0.33: donor channel 0.0464 = 0.10 × 0.46,
acceptor channel 0.163 = 0.33 × 0.49). `lightpath_correction_factors(..., qy_d, qy_a)` and
`accurate_fret.core.lightpath_prior(..., quantum_yields=...)` multiply by the yields again, so passing them
gives γ = 11.6 instead of 3.5 (a factor (QY_A/QY_D)). Measured in ~/projects/BmrA/pipeline/cordes_beampath.py.
Workaround: leave the yields at 1 (the defaults). Fix: decide one place for the yields (the matrix or the
algebra) and guard it with a test; not changed here because both call sites have users.

## PDA 1-D axis "S1/(S0+S1)" plots the green fraction, its comment says red (found 2026-11-16)

status: resolved 2026-12-28 — the comment is corrected (commit f8860b3b4).

Measured on a real burst-wise S1S2 (rows green, columns red, the orientation
`tttrlib.Pda.get_S1S2_matrix` uses): the data's mean red fraction is 0.39, the
`S1/(S0+S1)` axis of `get_pda_distribution` averages 0.61 for the same data, and a model
at E ≈ 0.88 averages 0.13. Data and model use the same convention, so fits are right;
the comment in `chisurf/core/models/pda2c/common.py` (`_PDA_HISTOGRAM_AXES`, "S0=green,
S1=red") and the label a user reads are not. Not changed: renaming the axis changes what
every saved PDA session plots — decide the convention first (tttrlib's `get_1dhistogram`
passes `(ch1, ch2)`; find which is green there).

## Three Burst Background tests red at e89a1efd7 (found 2026-11-05)

status: resolved 2026-12-28 — the tests pass.

Red on a clean worktree of `e89a1efd7` (before the native strict background
`40295d72a`), so not caused by it: `test/core/test_burst_background_provenance.py`
`test_worker_publication_uses_frozen_reader_and_result_context[False|True]` (the worker opens
`m000.pto` in the test's tmp dir and it is not there: `PtoMfdbError ... No such file or
directory`) and `test/native_emtk/test_burst_background_window_contract.py`
`test_resize_preserves_real_background_worker_physics`. Re-derive: `git worktree add --detach
<dir> e89a1efd7`, run both files in the arm64 env. Owner: the lane of the per-run background
record (`7daf4210c`); the container the worker publishes into is likely created later than the
test expects.

## Six Burst MLE model-selection tests red before the fit_many change (found 2026-11-05)

status: resolved 2026-12-28 — the tests pass.

Red on the tree before it (a `ssh home` copy of HEAD's plugin):
`test/native_emtk/test_burst_mle_model_selection.py` `test_physical_preview_and_worker_match_actual_facade[fit24]`
(the row's Tau is NaN, the direct fit -1.0: the rejected-fit rule writes NaN for tau <= 0 and the
test still compares raw values), `test_fit23_matches_frozen_physical_preview_and_finite_exports`
(frozen hashes of x/curve, taken before rho was fitted by default), and
`test_registered_vectors_and_per_model_edits_survive_settings[fit23|fit24|fit25]` /
`test_actual_native_choice_pointer_commits_and_notifies_used` (the parameter table now lists the
three shift rows `IRF shift VV`, `IRF shift VH`, `Shift VV/VH` after the model's own). Owner: the
lane of the rho / shift-parameter changes; re-pin with the rejected rule and the shift rows.

## tttrlib fit24's soft-BIFL term is never applied (found 2026-11-05)

status: open — in tttrlib; still so on 2026-12-28 (`DecayFit24.cpp`). Soft BIFL is off by default; with fit24 the option does nothing.

Tttrlib's to fix.

- `DecayFit24::correct_input` never sets `fit_corrections.gamma`, so
  `Bexpected = gamma * B` stays 0.
- The term in its objective is guarded by `Bexpected > 0`, so a fit24 with soft BIFL is the
  fit24 without it.
- This is deterministic (no order dependence), but the flag does nothing. ChiSurf's MLE
  offers fit24, and soft BIFL is off by default.
- Fix: `set_gamma(xm[1])` in `correct_input`, and recompute `Bexpected` at the objective's
  gamma as fit25 now does. Then decide whether its `Bgamma*log(Bexpected)` form is the
  intended likelihood (fit23 uses `Bexpected*log(Bexpected)`).

## Burst MLE "IRF tool" reported hanging; not reproduced (found 2026-11-05)

status: open — reported once, not reproduced, also not on 2026-12-28.

The owner saw the shell hang after Burst MLE's *IRF tool* button. A native sample of the
live process showed every thread idle (main loop in kevent, pool workers on their queues):
no deadlock and no running compute, so the estimate had finished or never started and
nothing collected it. Not reproduced headless: `scratchpad`-style replay of setup RVZMT150,
DNA13bp_3.ptu, search, MLE, then three clicks (G|G, R|R, G|G) drawing **only** when the
shell's `animating()` / `next_frame_in()` / `request_frame()` ask (the native host's rule)
-- each IRF arrived in 100-200 frames. Next time it hangs: `kill -USR1 <pid>` (no root)
appends every Python stack to the newest `~/.chisurf/crash_*.log`; that names the waiting
line. Suspects not yet excluded: the real wgpu painter (`DrawCancelled` on an occluded
window), a burst fit still running when the button is pressed, data other than DNA13bp_3.

## Red before the nomenclature sweep (found 2026-11-05)

status: resolved 2026-12-28 — the tests pass.

Red on the commits the sweep started from (chisurf 06a445974, ndX 4490dcd) or on HEAD without its changes:
ChiSurf `test/fio/test_batch_run_lineage.py::test_mle_batch_rows_carry_the_run_and_two_searches_keep_two_fits`
(no fits derived per search), `test/native_emtk/test_emtk_shell_datasets_stretch.py::test_the_tables_take_the_dock_and_the_status_one_line[size0-0.7]`
(tables 185 of 274 px, red on HEAD 1585c3c9c without the sweep's working tree), about 20 further `test/native_emtk` shell tests
red on both trees (MMFDB RPC timeouts in the run); ndX `tests/test_project_burst_runs.py::test_the_runs_of_an_embedded_container_are_stores_of_the_project`
(`p.cs.pto/m000.pto: Not a directory`) and `tests/test_works_without_chisurf.py::test_overlay_curves_and_the_curve_fit`
(the curve fit imports `chisurf.core` with ChiSurf blocked). tttrlib's
`test_a_range_written_lo_colon_hi_is_a_gated_stream` is red until the arm64 tttrlib is built from f2f21e89e.
ndX `test_cal1_keeps_its_numbers_in_every_mode` was red since the rate x duration background (re-pinned in ndX 5e67463: γ 0.7952).

## ndX and mmfdb tests red before the Bg_<detector> change (found 2026-11-04)

status: resolved 2026-12-28 — the named files pass: 39 tests of ndX, 4 of mmfdb.

Not caused by it (red on ndX HEAD bd109c7 run from a `git archive` copy):
ndX `tests/test_app/test_overlays.py::test_a_static_line_is_drawn_over_the_map_and_follows_its_parameters`,
`::test_save_csv_writes_the_visible_curves`, `tests/test_fret_population_options.py::test_cal1_keeps_its_numbers_in_every_mode`
(off/auto/on), `tests/test_project_burst_runs.py::test_the_runs_of_an_embedded_container_are_stores_of_the_project`,
`tests/test_works_without_chisurf.py::test_overlay_curves_and_the_curve_fit` (the child process
finds a `chisurf` that "is not a package"); mmfdb
`tests/test_rpc_surface_manifest.py::test_manifest_declares_exactly_the_registered_surface`
(12 `project_browser.*` handlers missing from the manifest). Measure: run each on HEAD with
`PYTHONPATH=<archive>`; link `tests/` into the archive or the app tests error for want of data.

## Order-dependent and SDK-drift test failures in the burst / core suites (2026-11-02)

status: resolved 2026-12-28 — the ten test files pass in one run.

Found while verifying the burst setup / MLE / speed change; all reproduce with that change's
caches switched off, so they predate it.

- `test/core/test_burst_fcs_gate_boundaries.py::test_actual_burst_worker_includes_zero_microtime_photon`
  pins tttrlib's `TTTRMask.select_microtime_ranges` at 215 photons; the installed tttrlib includes
  the zero-microtime photon (216). The SDK contract changed -- update the pin or the tttrlib side.
- `test/core/test_photon_dataset.py` (7 tests) and `test/core/test_project_links.py::test_embed_then_unembed...`
  fail only when `test/core` runs as one batch (pass as a file): state leaks from an earlier test
  (`too many values to unpack`, a patched hash helper called with 2 arguments).
- `test/core/test_burst_fusion_detector_draft.py` (3): the draft now carries
  `micro_time_resolution_ps: None` -- another lane's uncommitted gates work.
- `burst_selection/tests/test_run_picker.py` (3), `burst_mle_analysis/tests/test_container_input.py`
  (1), `burst_irf_bg/test/test_emtk_irf_bg_clicks.py` (1): order-dependent, a burst run left by an
  earlier test is listed; pass per directory. `burst_selection/tests/test_real_data.py`: an
  `alex_phase` key from the uncommitted ALEX work.
- `alex_suite/tests/test_step_apps.py::test_titration_takes_burst_runs_from_the_workspace` fails
  when `alex_suite/tests` runs as a directory (passes as a file; reproduced on a clean HEAD worktree
  2026-11-04): burst runs left in the workspace by earlier ALEX tests are listed instead of
  `runBursts#1`. Same family as the order-dependent run-picker failures above.
- **tttrlib `BVA` slices over every photon of a burst, not over the donor + acceptor photons**
  (`modules/spectroscopy/burst/src/BVA.cpp`, `make_reducer`: photon mode chunks `n_events`, the
  last partial chunk included; an empty slice counts as PR = 0). Under PIE / µs-ALEX a "5-photon"
  slice then holds ~2.5 FRET photons and the SD is 1.5–3x shot noise (BmrA C436A-L62C: 85 % of the
  population looked dynamic; bursts 6/7/15/16 PR 0.677/0.639/0.75/0.671 against 0.75/0.714/0.92/0.867).
  **Worked around in chisurf** (2026-11-16): `burst_bva.core.computation._compute_bva_tttrlib` hands
  the engine the gated donor + acceptor photons only (`tttr[selected]`) and whole slices; guard
  `burst_bva/tests/test_bva_gated_slices.py`, agrees with a direct computation to 3e-16 on the real
  container. The engine itself is not fixed: tttrlib's tree carries other agents' uncommitted
  burst-module work, so it was not rebuilt from here. SD is the population SD (ddof 0), as before;
  a direct ddof=1 reference differs by sqrt(m/(m-1)).

## Test noise seen while wiring the window pre-flight (found 2026-10-29)

status: resolved 2026-12-28 — the tests pass.

Not caused by it: `bid_to_analysis/test/test_native.py::test_native_conversion_outputs_and_original_provenance`
failed once in a long combined run and passes alone; `test/native_emtk/test_burst_fusion_window_contract.py::test_real_fragment_demo_worker_maps_and_curves_survive_views`
is stopped by resource_guard at ~4.2 GB (also with the check disabled); `test_i18n_extraction`
lacks de/fr catalogue sources for the new view.json/help strings (the `.ts` files were out of this
lane's scope); `test_package_data_covers_shipped_files::test_the_known_uncovered_list_does_not_rot`
(`.icns`/`.ico`/`.ini` no longer gaps).

## Two burst-run naming tests red with the uncommitted burst_container change in the tree (found 2026-10-29)

status: resolved 2026-12-28 — the tests pass.

Not this lane's: `burst_selection/tests/test_run_picker.py` (3) and
`alex_suite/tests/test_step_apps.py::test_titration_takes_burst_runs_from_the_workspace` expect run
names `countrate_All 0.1000#60` / `runBursts#1` and get `sliding_window_All 0.1500#60`, with
another session's uncommitted edits to `core/fio/fluorescence/burst_container.py`,
`core/fio/analysis_path.py` and `burst_selection/api/io.py` in the working tree.

## tttrlib `auto_calibrate` returns zero leakage on PIE data with donor-only molecules (found 2026-10-26)

status: resolved 2026-12-28 — the leakage is found: 0.055 to 0.065 on simulated PIE data with 0.06.

Owner tttrlib (calibration); found while fixing fret_check's background subtraction.
On the PIE scenario of `test/agent/test_pie_chain.py` (simulated leakage α = 0.06, 15 % donor-only
molecules) `tttrlib.auto_calibrate` returns α = 0.0 while β (0.80) comes out plausible. Corrected E is then
biased by the uncorrected leakage. Measure: run the scenario with `auto_calibrate=True` through
`chisurf.plugins.burst.fret_check.jobs.analyse` and print `factors_used`; compare with the simulator's
`Scenario` leakage. Blocks: trusting auto-calibrated α on PIE; explicit factors are unaffected.

## `test/plugins/burst_selection/test_export_guards.py` fails on this branch, before the agent changes (found 2026-10-25)

status: resolved 2026-12-28 — the tests pass.

`test_export_bur_writes_non_empty_frame`,
`test_export_without_data_reports_instead_of_writing[export_bur-none]` and `[export_bur-empty-store]`
fail at the agent base and at `ef50a477f` with the agent work stashed, so they are pre-existing and
unrelated to the burst tool group; 3 failed / 28 passed alongside it. Diagnose the guard's
expectation (empty-frame reporting) against the current export code before the release cut.

## ndX ranking panel: "Islands" header has no catalogue entry (found 2026-10-20)

status: resolved 2026-12-28 — ndX's German and French catalogues have the entry.

Owner: the queued i18n catalogue job. The clean-room view ranking (ndxplorer a78db6d) marks the
population table's "Islands" header for translation, as the spec's clarification 10 requires. The de/fr
catalogues (`modules/ndxplorer/ndxplorer/locale/ndxplorer_{de,fr}.ts`) lack it, so
`ndxplorer/tests/test_i18n.py::test_every_string_is_translated[de|fr]` names exactly that one string until the
entries land: **de "Inseln", fr "Îlots"**. Until then the header falls back to English. No other string is missing.

---

## chimol silhouette / depth cue in the viewport (found 2026-10-13)

status: open — in chimol; on 2026-12-28 the depth cue changes 0.13 % of the brightness and the silhouette 0.3 % of the pixels.

**2026-10-13.** Two pixel tests in `chisurf/plugins/chimol/test/test_lighting.py` ran for the
first time when the chimol suite moved off the Qt window: under the Qt offscreen platform they
had always skipped (no GL context). On the toolkit-free frame (`ChimolApp`, offscreen canvas,
148L) `lighting silhouette=on` moves **0** pixels, and `set depth_cue, on` fogs **0.008 %** of
the molecule's pixels where the test wants > 0.5 % fogged and > 20 % untouched. Both are strict
xfails (`test_an_effect_pass_leaves_the_rest_of_the_frame_alone`,
`test_the_viewport_depth_cue_grades_instead_of_dimming`) so a fix flips them. Not yet known
whether the frame is wrong or the assertions were written against the Qt backend's numbers:
`chimol/render/depth_cue.py::fog_planes` is read per frame by `WgpuMeshRenderer` and the
`depth_cue` setting does reach it (`test_turning_the_depth_cue_off_reaches_the_viewport`); the
silhouette's `WgpuMeshRenderer._silhouette_params` reads the display config, and where `lighting
silhouette=on` writes is the first thing to check. Not fixed in the chimol-off-Qt change: a
render fix needs its own before/after images.

## The pixi test environment builds IMP.bff without RMF and without IMP (found 2026-10-12)

status: open — in IMP.bff: the installed flavour `core` has no RMF, no docking and no IMP; still so on 2026-12-28.

Owner: the IMP.bff build in the pixi environment.

`pixi run -e test test` installs `imp-bff` from the fork's `dev` branch through uv, which builds the `core` flavour:
`IMP.bff.get_build()` is `core`, with no `RmfStructureWriter`, no docking engine (`IMP.bff.dock`) and no IMP kernel
(`import IMP.atom` fails; only the `IMP` namespace and `IMP.bff`/`IMP.cgmol` exist). The wheel is built without RMF
because RMF pulls Boost.Iostreams, and without IMP because the build links it only when asked. The shipped app uses all
three: ProteinMC writes its trajectory through `RmfStructureWriter`, FRET docking runs `IMP.bff.dock`, and the PDB
reader's CHARMM radii come from `IMP.atom`. The tests that need them skip, each naming this entry:
`test/project/test_structure_snapshot_contracts.py` (three sampling cases),
`chisurf/plugins/modelling/proteinmc/test/test_plugin.py` (four RMF cases),
`chisurf/plugins/modelling/structure_tools/test/test_cards.py` (two docking runs) and `test/fio/test_pdb_native.py`.
Fix path: build imp-bff with RMF and IMP in the pixi environment (`rmf`, `eigen`, `cereal`, `libboost-headers` are
already declared there for a from-source build; the build needs `-DIMP_BFF_WITH_RMF=ON`-style options passed through
scikit-build-core, or a conda-forge `imp` for the kernel), then delete the skips. The `arm64` conda env has the local IMP
kernel build but no `IMP.cgmol`, so the ProteinMC sampling cases skip there too.
The same missing IMP kernel changes `Structure.vdw` (CHARMM radii fall back to element radii), so the clash potential of
`chisurf/plugins/traj/potential_energy` reads 0.574 where the Qt capture says 0.776; the two energy-parity tests there skip
on `IMP.atom` for the same reason.

## Red in the 2026-10-12 click matrix, not from the table-fill / stretch change (found 2026-10-12)

status: resolved 2026-12-28 — the named test files pass, and the untranslated captions have their entries.

Owners: the plugins named.

`CHISURF_E2E_MATRIX=resize,size_800x600,lang_de` over the 28 plugins whose specs lost `reserve` or gained
`stretch`, run against the emtk working tree (the harness imports `emtk.testing_realistic.held_overlays`, which
is not pushed yet, so it cannot run against the pinned emtk): 101 passed, 11 failed, none in table layout.
Each was re-checked against the pre-change baseline where it touched a changed spec.
- **Burst-wise FCS**: the harness's new auto-range check finds no "A" on the correlation and distribution plots
  after zoom/pan (all variants) -- the plots predate the auto-range button (emtk aea9d8b).
- **Audifier** (resize, 800x600): "Optical Setup…" and "Read" are clipped horizontally in the Detector setup
  toolbar. **MMFDB admin** (resize): the "📖 Guide" caption is clipped.
- **lang_de** untranslated: ~~Boarding "Detector setup", "FCS channels"~~ (resolved 2026-10-12: the wizard's step
  list, step title and subtitle go through `tr`; the Settings hub's "none" was a QSS file's `border: none;`, which the
  harness now reads as document content like a table cell); HMM "counts"; Spectra "to"; VV/VH anisotropy "Load a
  VV/VH file". Burst Analysis' "All", "All photons", "Selected photons", "Unsaved" resolved the same day (help-window
  category pill, Burst Selection legends, Burst Browser detector choice, BVA setup choice).
- In-process plugin suites, also red at the old emtk with the old specs: TTTR image browser drag/wheel/resize
  clicks (3), VV/VH `test_save_outputs_and_its_error_path`; ~~the shell suites fail on
  `emtk.overlays.dismiss` (chisurf code calling an unpushed emtk function)~~ — resolved by the emtk pin 6d998ed
  (2026-10-12): every `test/native_emtk/test_emtk_shell*.py` file and `test_ndx_context_menu_release.py` collect and
  pass against it. That last file imports `emtk.testing_realistic.assert_input_released` (emtk af31641), so against an
  older emtk its ImportError stops the collection of the whole run — refresh the env (`pixi install -e test`), not the test.
- **Open, not reproduced**: `test_emtk_shell_readers.py::test_a_burst_table_dropped_on_the_pda_form_is_read_into_the_datasets`
  went red once (the read's status said *failed*; the file took 145 s instead of 45 s, while another lane's suite ran)
  and then passed in three whole-file runs. The status text was not kept; if it recurs, record `data.status` first.

## emtk: two golden-image tests red at emtk HEAD (found 2026-10-11)

status: resolved 2026-12-28 — both test files pass at emtk 4d8cad7.

Owner: emtk (whoever changed the type scale / font metrics). `tests/test_autoport.py::
test_the_autoported_knob_draws_the_same_picture_every_time` (479 px differ) and `tests/test_docs.py::
test_the_readme_quick_start_draws_the_screenshot_beside_it` (1702 px) fail on a clean checkout of emtk `77036d1`
(re-derive: `git worktree add /tmp/e HEAD` in `~/dev/emtk`, run those two). Golden drift, not a crash: the goldens
need regenerating by someone who judges the new pictures; not done in the W9 whole-gaps lane.

## Qt main-window tests leave a GUI-thread owner behind (found 2026-10-11)

status: resolved 2026-12-28 — the Qt main window and its tests are gone.

Owner: test isolation. Run `test/gui/test_menu_switch_main_window.py` before
`test/native_emtk/test_emtk_shell_session.py` in one pytest and two session tests fail ("Project replacement
requires its owning GUI thread", "Scientific history publication was not acknowledged"); each file alone passes.
The Qt main window registers itself as the project owner process-wide and nothing unregisters it.

## emtk shell / Qt gaps seen in the 2026-10-11 QA walk, outside the walker's lanes (found 2026-10-11)

status: resolved 2026-12-28 — all bullets but two were repaired in October 2026; `emtk.type_scale` is part of emtk since, and the Qt shell is gone.

Full text: commit def99bed7 of this file.

## Guide screenshot scripts still import the Qt burst tools retired in W9 phase 1 (found 2026-10-10)

status: resolved 2026-12-28 — the list of exceptions in `test/test_guide_screenshot_imports.py` is empty.

Partly ported 2026-10-11 (2CDE, BVA, accurate FRET ×3, H2MM ×3, ALEX alternation/titration); the rest is tracked by `test/test_guide_screenshot_imports.py` and its allow-list. Original note: `docs/guides/make_screenshots.py` (burst_browser ~286, burst_gs ~435, accurate_fret ~599, burst_ebfret ~1150, alex_suite ~1510/1544), `docs/guides/screenshots/guides_02_14.py` (accurate_fret ~335, burst_bva ~154), `guides_15_25.py` (burst_background ~182, accurate_fret ~556), `guides_26_36.py` (burst_analysis ~165), `guides_39_53.py` (burst_analysis ~154) and `spectra_mfd.py:51` (mfd_prepare) still import the deleted `gui/tool.py` / `gui/sections.py` of accurate_fret, burst_analysis, alex_suite, burst_background, burst_browser, burst_bva, burst_2cde, burst_ebfret, burst_fcs_correlator, burst_gs, burst_irf_bg and mfd_prepare, so those grab functions raise ImportError. Re-derive with `grep -rn "gui.tool import\|burst_background import\|burst_browser import" docs/guides`. Fix: build the emtk app with `emtk_shot.app_from(<plugin id>)` and render it with `emtk.testing.Driver` (see `guides_56_65.py`).

## emtk tests red at HEAD, seen while building the matrix (found 2026-10-11)

status: resolved 2026-12-28 — the named test files pass at emtk 4d8cad7.

Owner: emtk (font/atlas lane for the first two); the third is fixed

* `tests/test_autoport.py::test_the_autoported_knob_draws_the_same_picture_every_time` fails with 479 differing
  pixels against its golden image. This is pre-existing at `84ce461`, probably the glyph rasterisation change
  `aceb942`.
* `tests/test_imgui_demo_remaining.py::test_configuration_style_fonts` and
  `tests/test_i18n_seam.py::test_emtk_catalogues_cover_every_builtin_string` are pre-existing at HEAD.
* `tests/test_i18n_render.py` followed by `tests/test_i18n_seam.py` failed four tests, depending on order:
  `emtk.i18n.testing.isolated` dropped a built-in catalogue first loaded inside the block but kept its "registered"
  flag. Fixed in emtk `2c55a95`.

## Pre-existing red plugin tests seen during the W6 UI-debt sweep (found 2026-10-10)

status: resolved 2026-12-28 — the tests pass.

Each fails identically on HEAD with the lane's edit undone (A/B by the sweep lanes), so none is caused by
the sweep; listed so the owning families pick them up. **Burst (W6b):** burst_fusion 5 (wheel zoom,
inert-while-running, picker, status line, tour), burst_gs 4 (tour, keyboard), burst_h2mm tour + 4
`test_surrogate`, burst_irf_bg 2, burst_mle_analysis `test_the_fit_step_waits_for_the_real_press_of_fit_bursts`,
mfd_prepare tour, burst_selection `test_cli`/`test_real_data`/`test_server` + six `test_new_gui` FakePlot cases.
**Microscopy (W6c):** greyed-while-worker-runs (flow, frc, psf), drop-loads-file, and
`test_zz_the_real_user_settings_were_never_touched` families; region_mle tmp-dir errors under load.
**W6a:** vv_vh_g_factor parity 7 (frozen Qt numerics/sha256), fcs_channel_preset (`setup_store` has no
`resolve_database_path`), tttr_image_browser (`tifffile` missing, manifest, colormaps). **W6e:**
psf_calculator export (`tifffile`), lltf optimizer-warning status text, structure_tools docking ("no
docking engine" in this IMP.bff build). **W6f:** lightpath_simulator MMFDB-dialog Cancel 2, code_editor
indent 2, pto_inspector `vv_vh_g_factor` declaration.

## Background view loader strict typing — inherited, 2026-10-09

status: resolved 2026-12-28 — `mypy chisurf/` reports nothing.

The recorded strict typing failure is not a claimed runtime failure.

With `--check-untyped-defs`, BackgroundViewModel.view_spec accesses sections on
an emtk Section union without narrowing to its declared dock_area type. Two
errors reproduce unchanged on frozen HEAD and the provenance candidate;
standard scoped mypy passes. No runtime or calculation failure is evidenced.
Retained while repairing exact parent identities and frozen result metadata;
source and strict baseline outputs are in
`/private/tmp/prd154-background-provenance-owner-fix/receipt.json`. Narrow the
actual declared section type in its owner when this method is changed; do not
widen Any or suppress errors.

## MEM solver strict typing retains two duplicate-name diagnostics (2026-10-09)

status: resolved 2026-12-28 — `mypy chisurf/` reports nothing.

The sampler objective/prior/step-count repair passes66targeted tests and scoped
sampling typing. The solver has two duplicate-name mypy diagnostics at its
model-construction helpers; both reproduce against committedHEAD, and no new
errors are introduced by the owned prior-export hunk. Resolve the owning
annotations in the programme static gate without reverting scientific contract
repairs or hiding diagnostics.

## LLTF scientific-owner strict typing remains incomplete (2026-10-09)

status: resolved 2026-12-28 — `mypy chisurf/` reports nothing.

The verified nested-selection repair reduces strict mypy diagnostics in the
fitter from74to66 with zero new errors. Existing broad annotations/config
inference still fail; this is not a clean static-analysis claim. Resolve those
owner declarations during the programme static-cleanup gate while preserving
the actual physical regressions and cold-fit reference.

## H2MM settings JSON omits the detector definition promised by toolbar help

status: resolved 2026-12-28 — the file carries the detector definition (commit 03fb884b8); a test holds it.

The recorded custom detector setup round-trip is not covered by geometry acceptance.

Observed2026-10-09 during the native host unit at HEAD6bcec3cb5.
`burst_h2mm/gui/model.py::settings_dict` exports only SETTING_FIELDS, which do
not include setup; save_settings serializes that dict and load_settings restores
only those fields. The native Save settings tooltip promises detector definitions.
Custom detector routing/micro-time windows therefore need separate retention.
The host-size candidate preserves this pre-existing behavior, documents it and
queues a bounded settings-file contract repair with custom-setup round-trip tests.
Do not claim the current geometry-only native persistence restores a computed
fit or a custom detector setup. Owner: W6g/W3 settings integration.

## Three generated parameter-context pages need shared-edit reconciliation (2026-10-08)

status: resolved 2026-12-28 — the documentation tests pass (29), the pages are committed.

The catalogue now retains reused adapter attributes within distinct parameter
panels, so Fit23 and Fit24 meanings cannot collapse. Generation succeeds against
the prospective committed package. Owned before/after deltas merge into ten
pages; they conflict with existing document edits in
`docs/reference/plugins/batch_analysis.md`, `phasor_calculator.md` and
`tr_anisotropy.md`. Those files were preserved. This blocks claiming a fully
fresh generated catalogue, not the verified primary-spec GUI changes.

Reconcile only parameter-context rows against the archived old/new generator
outputs in the W6g primary-spec evidence, preserving the existing document
edits. Re-run `pixi run -e docs docs-plugins` in a private owned-source tree and
compare the three pages. Do not overwrite them from a dirty-tree generator.

## Demo documentation validation: foreign source metadata drift (2026-10-08)

status: resolved 2026-12-28 — `test/test_docs_sources.py` passes.

The active demo unit's link checks pass. Its source-attribution guard sees1,617
scalar entries in four unrelated foreign working-tree pages: factor_graphs,
frap, us_alex and fundamentals/instrumentation. The corresponding committed
HEAD has zero malformed entries; none is introduced by these21doccandidates.
Do not absorb or overwrite those foreign edits to obtain a green local test.
Re-derive with targeted test/test_docs_sources.py.
Resolve with those pages' owner during W0/W14 integration.

## ndX inherited frame/launcher static diagnostics (2026-10-08)

status: resolved 2026-12-28 — `mypy chisurf/` reports nothing.

The declared-window unit preserves eight existing Ruff findings (import sorting,
quoted annotation, legacy Dict spelling) and eight mypy findings in frame.py
(names annotation, optional tuple/message/drag state, and pointer_release call
inference).
No suppression was added. Owner45geometry/data tests pass; these do not prove
all unrelated callback paths. The callable pointer_release signature accepts
x/y/button/modifiers; its starred tuple inference is not a demonstrated runtime
failure. Static cleanup requires a separate bounded behavior-preserving plan;
the geometry source excludes six foreign sibling changes. Re-derive with the
same ChiSurf Ruff config and test-environment mypy follow-imports=skip as the
recorded before/after commands. Programme root owns this follow-up; do not
interpret unchanged baseline counts as clean static analysis.

## FPS card inherited typing diagnostics (2026-10-08)

status: resolved 2026-12-28 — `mypy chisurf/` reports nothing.

Thirteenexisting mypy findings in fps_json.py remain unchanged by the host
geometry declaration: dynamic _View.card/ed attributes assigned via
object.__setattr__, cache/drawsignature annotations, sideeffect tuples involving
None-returning sync_status.
No suppression ornewruntime failure is introduced. Actual11AV computation,
scoring/FlexFit/renderer andsavedgeometry tests pass; these do not prove all
unrelated callback paths. Re-derive using recorded before/final commands and
same testenvmypy. Rootowns a separate bounded behavior-preserving typing cleanup
plan; geometry acceptance is qualified, not a cleanstatic claim.

## Spectral model inherited typing limits (2026-10-08)

status: resolved 2026-12-28 — `mypy chisurf/` reports nothing.

FLCSgui/model.py retains16exactbefore/finalmypy identities; corelifetime-FCS
simulate.py retains its dataclass total_decay ndarray=None annotation. No new
runtimefailure orsuppression is inferred.
ActualNNLS/MEM/correlation anduniformbackground/zero-signalphysics tests pass;
this is not cleanstaticanalysis. Rootowns a separate boundedtypingcleanup with
existingbehavior locked; do not alter numericalalgorithms orregolden spectra
to silence these diagnostics.

## Native detector caller and mixin static declarations incomplete (2026-10-07)

status: resolved 2026-12-28 — `mypy chisurf/` reports nothing.

The shared reference source and real-control tests introduce no new diagnostics after optional-child invariants and explicit numerical oracle arrays were corrected. Exact shadow comparison retains74 inherited native caller/mixin typing messages; no messages were removed or suppressed. Resolve their existing model/host/painter contracts in the owning modules during W0 review, with their real factory/control regressions. A broad declaration rewrite cannot be treated as mechanical cleanup of a host_app wiring change; do not add per-caller casts or blanket ignores.

## MMFDB result-registration static declarations incomplete (2026-10-07)

status: resolved 2026-12-28 — `mypy chisurf/` reports nothing.

The focused archival session fix exposes12 inherited MMFDB registry/base/payload typing diagnostics under exact before/after shadow comparison with the test Python and separate cold caches. The initial shared-cache13-count contained one environment/cache artifact; it was not a source fix. The new session forwarding, archival service and tests add no diagnostics, and all four touched files pass Ruff. Finish the owning repository/codec type contracts with their payload regressions during W0 review; per-caller casts or blanket ignores would hide that boundary. Those broader contracts cannot be rewritten safely as mechanical annotation cleanup in this narrow actor handoff.

## Native form static type declarations incomplete (2026-10-07)

status: resolved 2026-12-28 — `mypy chisurf/` reports nothing.

SDK0.1.7 view_form.py retains15 inherited diagnostics unchanged under exact
pre-edit shadow comparison:5 dynamically installed InputTextFlags members,
2 numeric local int/float assignments,1 optional item rectangle,1 packing-list
annotation,1 dynamically installed tab-bar layout stack and5 TextEditor
binding attributes. Runtime APIs exist and261 installed owner checks pass.
Complete typing in the classes/functions that own these contracts; avoid
source ignores or per-application casts. This is broader declaration work
than the one-line code-editor tooltip root and remains a programme gate.

## Mixed targeted Qt/pyqtgraph process teardown (2026-10-07)

status: resolved 2026-12-28 — ChiSurf has no Qt part any more.

A19-file targeted FCS/layout/chiplot group can fail late in ViewBox.resizeEvent
via childrenBounds/mapFromItemToView/updateMatrix when ChildGroup is deleted,
then SIGSEGV. Its previous run reached279passes/3old skips/4resize failures;
a fresh isolated chiplot family passes59 with normal exit. Splitting verifies
individual source behavior but does not fix the native lifetime problem. No
skip/retention/forced-exit workaround is added. A deterministic minimal owner
reproduction is not yet established; the chiplot/Qt retirement owners must
close this lifetime gate before programme completion. Keep original crash
evidence, diagnose ownership, and do not infer a product fix from isolation.

## ALEX Suite hub: a long status line disables Back / Next, and what is left of the port (2026-10-06)

status: resolved 2026-12-28 — the old shells are gone, `alex_suite/gui/native.py` is the only one.

Found while building the native ALEX Suite (T-20261006-ALEXHUB, `alex_suite/gui/native.py`):

- **Retire the legacy ALEX shells with the typed-field lane**: `alex_suite/gui/tool.py` and its Qt panels, and the
  three-tab `AlexSuiteApp` in `alex_suite/gui/app.py` (superseded by the hub; `tests/test_emtk_typed_fields.py`,
  untracked, still drives it, and `app.py` carries that lane's uncommitted edits).

## Burst Selection Qt tool records wrong values beside a correct search (2026-10-05)

status: resolved 2026-12-28 — the Qt tool is gone.

Found while measuring the Qt baseline for the native port (198 bursts on copies of
`burst_selection/tests/data/bh_spc132_sm_dna/m000.spc,m001.spc`, setup green 0,1 / red 8,9,
SPC-130). The registry search reads none of these fields, so **the bursts are right**; the
values written beside them are not:

- `BurstSelectionTool._settings_from_controls` sets `burst_detection.time_window` to
  `min_photons / 1000` (it reads the "Max/Min #Ph" spin box and divides by 1000): 0.06 s for
  60 photons. It lands in the run's output manifest through `_manifest_settings`.
- `_legacy_parameters` (→ the `Info` file) reports `dT_min` from the dT plot's region
  selector (1e-4, not the 0.001 in force) and `use_gap_fill` from the hidden `checkBox_5`
  (False while gap filling is on).
- `WizardTTTRPhotonFilter` reads the CUSUM / Kalman / BOCPD fields from the wrong places:
  `kalman_q` returns `filter_settings.beta`, `kalman_merge_gap` the shared `merge_gap`, and the
  CUSUM setters write spin boxes the getters never read, so `AnalysisSettings` carries
  q 20, alpha 0.45, beta 20, background 1.

Status: **fixed in the native path** — `burst_selection/gui/model.py` writes the macro-time
cut (`dT_max / 1000` s), this run's own parameters and the dataclass defaults, and its
parity test (`tests/test_emtk_native_model.py::test_same_bursts_as_the_qt_tool`) pins both
the identical tables and the corrected values. The Qt tool and the shared wizard are legacy
(both import pyqtgraph directly, so touching them obliges a chiplot port); they keep the
defects until they are retired with the Qt Burst Selection.

Since 2026-10-06 the Burst Analysis window is the native hub, whose step 2 is the native Burst Selection, so these defects are reachable only by opening the Qt tool explicitly (GUI mode `qt`).

## FCS diffusion calculator vs the hermetic MMFDB test env (2026-10-05)

status: resolved 2026-12-28 — the calculator opens without a database and says so (commit 33c656d8a).

With `MMFDB_DATABASE_PATH` pointing at a file that does not exist (as hermetic
test fixtures do), `chisurf/core/fluorescence/dyes.py::_entries_from_database`
raises *"configured MMFDB reference database is absent"* instead of falling back to
the packaged `reference_diffusion.json`. This first surfaced as two failing
calculator-hub tests. Those passed after the regrouping because the Calculators hub
no longer hosts the FCS calculator (it is in FCS only), but the behaviour itself is
unchanged. It is left alone because `fcs/fcs_calculator/` carries another session's
uncommitted edits. The decision belongs to that lane: fall back with a warning when the
configured file is absent, or stop the fixture configuring one.
**Finding (later the same day):** the raise is deliberate. `dyes.py`'s docstring
says an explicitly configured database's errors propagate, and
`chisurf/core/models/fcs/dye_shape.py` already catches `ReferenceSourceUnavailable`
and falls back. So the fix is the same catch in the FCS calculator's model, not a
change to `dyes.py`.

## Project restore: what "reopens 1:1" covers (2026-10-05)

status: withdrawn 2026-12-28 — a description of what is restored, not a defect; `test/gui/test_project_window_restore.py` holds it.

Measured by `test/gui/test_project_window_restore.py` (save in one process, open in
a fresh one, compare widget-level facts; plain, one window maximized, and tabbed
view mode): main geometry and docks, MDI view mode, active window and stacking,
each fit window's geometry, maximized/minimized state, plot tab, code view, plot
dock layout, every plot's and controller's state, and on-screen panel ranges
including a mouse zoom -- all equal. Out of scope by the owner's decision
(2026-10-05, "omitting plugins is fine", "no need to restore all"): open
tool/plugin windows and scroll positions inside the Analysis dock editors.
The Fit page's ~1.4e16 counts axis (an IRF tail underflowed to 1e-313 on a log
axis) is fixed in chiplot (`LOG_AUTOSCALE_DECADES`, 12); the IRF tail still fills
the lower part of that panel -- a tighter cap is a judgment call, not a defect.

## ndX recovery: intermittent mixed-Qt test-process crash (2026-10-03)

status: resolved 2026-12-28 — ChiSurf has no Qt part any more.

During recovery, an early combined ndX-host/FRET/ALEX pytest process exited 139.
The cause was not isolated; do not attribute it to the overlay-axis or native
provenance fixes. Subsequent replays using a scratch copy of the pre-fix ndX
sources and the fixed sources both exited 0. The final affected-suite run
(`chisurf/plugins/ndxplorer/tests`, FRET-line parity, ALEX Suite tests) passed
121 tests in one process. Isolated suites also pass. If it returns, capture
faulthandler output and bisect test order before modifying application code;
the earlier QApplication/deferred-delete issue below is a hypothesis, not a
confirmed diagnosis for this occurrence. No reproducible crash remains in this
verification scope, so no speculative Qt lifecycle patch was applied.

## ndX recovery: shared documentation inventory baseline (2026-10-03)

status: resolved 2026-12-28 — the documentation tests pass (29).

The global documentation-register guards report **9 passed, 2 failed**: 132
unregistered image origins and stale figure/table/code indexes. A scratch replay
with the pre-edit ndX guide, concept, provenance, and original register snapshot
reports the same 132 origins and the same three stale indexes. Do not attribute
these shared documentation-migration failures to the recovered ndX functionality.
The new measured-data screenshot and Python example have scoped inventory entries;
all 14 ndX guide code checks pass. Regenerate the global indexes and assign real
origins in the documentation lane rather than sweeping its concurrent edits here.

## Importing a tttr plugin moves `modules/ndxplorer` to the front of `sys.path`; its `test` package shadows the repo's (found 2026-10-02)

status: resolved 2026-12-28 — `sys.path` is the same before and after the import.

**Measured**: with the repo root at `sys.path[0]`, `import chisurf.plugins.tttr.tttr_microtime_shifter.tests.demo_data` leaves
`sys.path[0] == ".../modules/ndxplorer"`, and a following `import test` resolves to `modules/ndxplorer/test/__init__.py` —
so `from test.gui.emtk_port_parity import …` fails with `No module named 'test.gui'` in a script (pytest is unaffected when
the repo's `test` is imported first). The move is not a `list.insert` on `sys.path` (a profile hook on it saw nothing), so
probably a slice assignment or an import hook; the guarded insert in `chisurf/plugins/ndxplorer/__init__.py` only runs as a
plugin. Workaround: import `test.gui` before any plugin. *Not fixed here:* find the mover, and rename ndxplorer's top-level
`test` package (or stop putting the module root on the path) so the two cannot collide.

## `trajectory_data.load` reads a multi-model PDB as its first model (found 2026-10-02)

status: resolved 2026-12-28 — all models are read as frames (commit adb490d67); a test holds it.

**Measured** in the traj_convert upgrade: Convert writes frames 0, 10, 20 of hgbp1 to one `.pdb` with three `MODEL`
blocks (correct), but `chisurf.core.structure.trajectory_data.load` returns one frame for it — by its docstring a
structure file is "read as a single frame" (`Topology.from_file` reads the first model). So a multi-frame PDB ChiSurf
writes cannot be read back by ChiSurf as a trajectory; the converter's parity test reads the models from the PDB columns
instead. *Not fixed here:* reading every `MODEL` block into the frame axis belongs in core (`trajectory_data.load` /
`chisurf/core/fio/structure`), with a round-trip test; guide 81 lists it under Known defects.

## Ported burst apps draw invented data (found 2026-10-01)

status: resolved 2026-12-28 — the tools are empty until data are loaded; an example is loaded only by its button.

`chisurf/plugins/burst/burst_mle_analysis/gui/app.py` (around lines 280-340) and
`chisurf/plugins/burst/burst_h2mm/gui/app.py` (around lines 395-505) fill their plots and tables with
synthetic values -- a model IRF and decay built with `np.exp`, a lifetime histogram from `tau1`/`tau2`, a hard-coded
rate table, a seeded `np.random.normal` FRET scatter -- instead of the analysis result, so the window looks like an
analysis of the user's data and is not. In the burst-analysis MLE step the real wizard is created and hidden and the
mock is what is shown. Reproduce: open either app with no data and read the plot calls. Fix: draw only model results
(an empty-state message when there are none); a demo is allowed only behind an explicit, labelled Demo action.
PRD-153 now forbids invented data in a port.

## chimol: the toolkit-free host loads a PDB through a different route than the Qt window (found 2026-10-01)

status: resolved 2026-12-28 — there is one host left; chimol's Qt window is gone (chimol a53e512).

**Measured** with chimol's demo `148l.pdb`, same command `load <path>` on both hosts
(Qt vs emtk at 1200x800): both report 1363
atoms and the same object list, but the Qt window draws the ligands/hetero groups as spheres and its sequence strip
starts at residue 0 with an extra leading code and an "… and 1 more chains" line, while the emtk host (chimol's
`ChimolApp`, the same one `python -m chimol` opens) draws no hetero spheres, numbers from 1 and shows the system-info
panel on load. *Cause:* `chimol.hosts.qt.window.MolViewPluginWindow.load_structure_from_path` reads through
`load_structure_payload(path, structure_factory=chisurf.core.structure.Structure)`; `chimol.hosts.base.ViewerHost.
load_structure_from_path` passes no factory, so the built-in PDB parser and `viewer.apply_payload` build the scene
(log: "No structure factory available ... falling back to the built-in PDB parser"). The info panel on load is
deliberate in `ViewerHost` (unpinned, a click dismisses it). Reproduce (5 lines):
`from chimol.io.structure import load_structure_payload; from chisurf.core.structure import Structure`;
`p = Path(".../chimol/data/demos/148l.pdb")`; `load_structure_payload(p)` returns `(None, payload)`;
`load_structure_payload(p, structure_factory=Structure)` returns `(Structure, None)`; render each.
*Not fixed here:* the fix belongs in chimol (a structure-factory hook on `ViewerHost` that ChiSurf's plugin package
injects, the way it injects the settings directory), not in the ChiSurf adapter, and chimol is a separate repository.
Which rendering is right (hetero spheres; residue 0) is chimol's call.

## region_mle: the simulated demo reads as an empty image (found 2026-09-30)

status: resolved 2026-12-28 — the example is written anew and gives an image.

`region_mle`'s `preview_regions` / `fit_regions` (`core/region_mle.py`, around line 826) build
`tttrlib.CLSMImage(tttr, channels=..., fill=True)` directly. The simulated demo written by
`spot_finder/demo.py` does not carry the scanner's marker layout, so that call returns an empty
image (`intensity.shape == (1, 1, 0)`), and Load demo then Run/Preview fails with
`the regions are (48, 48) and the image is (1, 0)` -- in the shipped Qt tool as well, not only in the
emtk port. `run()` then clears its own `status_text`, so the user sees the intro text and no error.
Reproduce: `create_demo(tmp)` then `np.asarray(tttrlib.CLSMImage(tttrlib.TTTR(str(path)), channels=[0, 1], fill=True).intensity).shape`.
Fix direction: read through the shared loader Spot Finder uses
(`imaging.simulate.clsm_from_scan` with the sidecar `scan_layout`; another stream is moving this into
`core/fluorescence/imaging/intensity.py`), and keep the error text in `run()`. The emtk port's tests
and populated screenshots wrap `CLSMImage` in a test-side shim (the `workdir` fixture) until then.

### emtk: docked tab strips do not scroll (found porting flc-2d; the radio-tooltip half is fixed)

`emtk.view_form._draw_choice` calls `_tooltip(section)` only for the combo branch, so a
`choice` with `style: radio` leaves its radio buttons untooltipped and the port parity tool
lists them in `controls_without_tooltip`. Repro: `draw_form({"sections":[{"type":"choice",
"attr":"m","options":["a","b"],"style":"radio","description":"x"}]}, model, FormState())`
under `test.gui.emtk_port_parity` recording. flc-2d uses a drop-down for its solver meanwhile.
**Radio tooltips: fixed 2026-09-30** (emtk `608be8c`, `view_form` sets the description on every radio button).
Still open: `emtk.docking` tab strips neither scroll nor wrap: seven tabs need ~670 px, a narrower
region cuts the last tab (flc-2d avoids it with one full-width strip). Fix direction: tooltip
after the radio loop; an overflow menu or scrolling for tabs.

## ndX menu/ribbon route vs manifest emtk entrypoint (found 2026-09-29)

status: resolved 2026-12-28 — there is one route left, the emtk app; the Qt window is gone.

The ndxplorer manifest gained `entrypoints.emtk`
(`chisurf.plugins.ndxplorer.gui.app:make_app`) while
`chisurf/plugins/ndxplorer/tests/test_window_routes.py::test_menu_and_ribbon_host_the_emtk_app`
still asserts the menu opens the `NdxWindow` (`build_ndxplorer_window`). The
launcher dispatches through `select_gui_entrypoint`, which prefers `emtk`, so
the menu now yields a bare `ControlHost` and the test fails. The emtk factory
does not (yet) give the window-level features `NdxWindow` adds: the Global
View slot withdrawal, `session_autosave`, the geometry persistence, the MMFDB
opener wiring. Decide the direction (wrap the emtk app in `NdxWindow` when a
Qt host is available, or port the missing pieces) and fix one side.

**Resolved 2026-10-01 (EMTK-1, commit dddeb4d1f):** the missing pieces were ported into `make_app`: the
in-process RPC client, `session_autosave=True`, closing with the host (session kept, Global View slot
withdrawn); the MMFDB opener is the emtk `DatasetPicker` under the Qt label "From MMFDB…". Geometry is the
host's; the dock layout lives in ChiSurf's native-state store instead of ndX's settings file. The route test
now checks the app's wiring on either host.

## TTTR: Generate Decay / TTTR: Correlate compute wrong axes and error bars (found 2026-09-23)

status: resolved 2026-12-28 — both tools are gone; decays and correlations are made by the readers and the correlator.

Found while documenting both tools (`docs/guides/73_tttr_decay_and_correlation.md`,
"Known defects"); the docs session was not cleared to edit plugin code, so none
is fixed. Re-derive with the grab script's probe: load
`test/data/tttr/BH/132/BH_SPC132.spc`, histogram detector 0, correlate 0 × 8.

1. **Correlate — error bars inverted.** `Correlator.run` builds
   `ey = 1.0 / w.mean(axis=0)`, but `Correlator.weight` returns
   `fcs.noise(...)`, which is a *standard deviation* (every reader in
   `core/fio/fluorescence/fcs/` inverts it to get a weight). Measured: `ey` 0.32
   at 13.5 ns (G = 12.8) and 15.9 at 127 ms (G = 1.08). Fix: `ey` = rms of the
   split σ over √n_splits; guard test: `ey` at the longest lags < `ey` at the
   shortest. Blocks any weighted FCS fit of this tool's output.
2. **Correlate — Fine mislabels the lag axis.** With `set_microtimes` the
   correlator's lags are micro-time ticks, but `tau = x * mt_clk * 1e3` scales
   by the macro clock. Measured: fine curve ends at 31 µs, labelled 127.4 ms.
   Fix: scale by `self.p.dt` (already mt_clk / effective_n_tac when fine).
3. **Generate Decay — axis in seconds and TAC div ignored.** `make_histogram`
   uses `photons.dt` (seconds, undivided) and `minlength=photons.n_tac`, so
   x is in s (lifetime models expect ns) and with TAC div 16 the decay is drawn
   over 0.84 ns followed by empty channels. `onTacDivChanged` shows
   `(nTAC + 1) / div` (4097 at div 1). Fix: ⌈n_tac/div⌉ channels at
   `self.dt` (ns, divided).
4. **Generate Decay — curve list never shows curves.** The selector is built
   with `experiment=tcspc` and filters on `isinstance(d.experiment, ...)`; the
   tool's `DataCurve`s have no experiment. `add_curve` also refreshes list and
   plot *before* `super().add_curve(v)`, so the plot lags one press.
5. **Both — context-menu Save writes nothing.** `ExperimentalDataSelector.
   onSaveDataset` saves `file_type="pkl"`, which `Base.save` does not support
   (`supported_save_file_types = ["yaml", "json"]`); it returns silently.
   Neither tool therefore has a GUI route to a fit.
6. **Correlate — `default` Type** is not a tttrlib method; tttrlib keeps `wahl`
   without warning.
7. Neither tool has `help.md` or `gui/guide.json` (legacy Qt, no AutoForm spec).

## Two fitting tests red on 2026-09-17, in files other sessions changed that day

status: resolved 2026-12-28 — the tests pass.

**Measured 2026-09-17** (aGrUM-to-bff session, arm64 env, `pytest test/fitting`,
1125 passed): both also fail run alone, and neither touches the engine, the
canonical form or `GlobalFitModel` that session changed.
`test_parse_uses_bff.py::UpdateModelRunsInCppTests::test_the_counters_would_catch_a_regression`
— with `_expression = None` the interpreter fallback of `ParseModel._update_model`
raises `NameError: name 'a' is not defined` for `b+a1*exp(-x/t1)` (the fallback
`eval(self.code)` no longer finds the parameter names), so a model whose C++
expression is dropped cannot evaluate at all. `test_experiment.py::Tests::test_FCS_Reader`
— the FCS reader's `__str__` now ends each row with `   \t` and the reference
string does not. **Blocks:** the first means the documented "fallback still
produces a curve" guarantee is gone; the second is cosmetic.

## The flow-map demo PTU reconstructs to an empty image

status: resolved 2026-12-28 — the example gives an image, and the flow map has its arrows.

**Measured 2026-09-17.** `chisurf/plugins/microscopy/img_flow/demo.py::create_demo`
writes a scan whose frame, line-stop and line-start markers share macro-time
ticks with each other and with the first pixel's photons (that is the layout the
tttrlib scanner simulator emits). Read back through `load_image_stack` /
`CLSMImage` (tttrlib 0.27.0 in the `arm64` env) the stack is **all zeros**, one
frame short: `create_demo('tiny.ptu', n_pixel=16, n_frames=3, n_molecules=900)`
has 17 790 photons and `load_image_stack('tiny.ptu').data.sum() == 0`. Two reader
behaviours cause it, both found while building the N&B demo: a line-stop marker
on the same tick as the next line start is paired with that start (every line
zero ticks long, `get_start_stop_time` → `(2304, 2304)`), and photons on the tick
of their line-start marker are dropped. An in-memory TTTR with the same arrays
fills correctly, so it is the marker-to-line pairing on a file-backed stream, not
the arrays. The N&B demo (`img_pixel_nb/demo.py`) sidesteps it with two ticks per
dwell and no shared marker ticks, and round-trips bit-exactly
(`test_demo_photon_stream_round_trips_and_carries_its_truth`). **Blocks:** the
flow tool's demo and guided tour show nothing. Fix either the simulator's marker
layout or the CLSM line pairing in tttrlib; not done here (outside the PAM
harvest).

## `_flr_fret_calibration_parameters.phi_donor` is uncommitted

status: resolved 2026-12-28 — the term is in mmfdb's committed dictionary (`mmfdb_flr_ext.dic`).

**2026-09-08.** IHM-FLR defines `phi_acceptor` and no donor counterpart,
although γ = (gR·φ_A)/(gG·φ_D) needs both. The term was added to
`mmfdb_flr_ext.dic` (the central spot, per the rule) and **cannot be committed**:
that file carries another agent's in-flight rewrite — 1791 insertions, 981
deletions — so committing it would take their work.

**Consequence:** `accurate_fret/calibration_columns.yaml` references a term that
resolves only in *this* working tree. `test/core/test_analysis_feature_terms.py`
passes here and would fail on a checkout without the addition. Whoever lands
that dictionary rewrite should check `phi_donor` survives it; if their version
defines an equivalent, the declaration should point at theirs instead.

## The background estimator's default tail window can fit an empty range

status: resolved 2026-12-28 — the window follows the pulse (commit 5e027ea96).

**Measured 2026-09-08** on `001_60g_25r_cal1_cy3b_8_18_33bp_atto647n_alex.pto`.
The tail fit took every bin above `tail_fraction × max(inter-photon time)` and had
**no upper edge**. With the shipped `tail_fraction = 0.8` that is 17.4–21.8 ms on
this measurement — the sparse far tail, where the red detector has no counts at
all:

| fit window | green | red |
|---|---|---|
| 17.4–21.8 ms (the old default) | 0.74 kHz | **0.00 kHz** |
| 1–6 ms (where the points are dense) | 2.24 kHz | 3.17 kHz |

A background of exactly zero is not obviously wrong on a plot, and every
corrected quantity downstream is a count *minus a background*, so it propagates
silently.

**Fixed by making the window explicit rather than derived**
(`fit_from_ms`/`fit_to_ms`, sliders coupled to a draggable band on the
inter-photon-time plot; `tail_range_ms` in
`chisurf.core.fluorescence.burst.background`). `tail_fraction` now only *seeds*
the window on the first estimate, and headless callers that never set a window
get exactly the old behaviour — **which means the defect is still reachable from
`csc burst-background` and the RPC service.** Fixing that properly means
choosing the window from the data (the last bin with more than `min_counts`
would do), and that changes numbers for every existing caller, so it was not
done here.

## A burst table's per-stream count *rates* are not proportional to its counts

status: resolved 2026-12-28 — ndX divides the counts by the duration of the burst; tables carry counts beside rates.

**Found 2026-09-08.** `E` and `S` are ratios of photon counts. The `.bur` schema
writes each PIE window x detector stream as a **count rate**
(`S prompt G|G (kHz) | …`), and `_span_features`
(`chisurf/core/fio/fluorescence/burst.py`) computes that rate as

```
count_rate_khz = n_photons_in_the_stream / duration_of_that_stream's_own_span
```

— the span of the *selected* photons, not of the burst. So the four rates of one
burst have four different denominators, and their ratios are not the count
ratios. An `E` built on them carries a per-burst bias that no histogram looks
wrong for. The same holds for the whole-detector `G|G Count Rate (KHz)` /
`R|G Count Rate (KHz)`, from which `Proximity ratio` is defined.

Two more artefacts of the same definition: an empty stream is written as `-1`
(the `_SPAN_EMPTY` sentinel), and a one-photon stream as `NaN` (zero span).
Both propagate straight into a ratio.

**Half fixed.** `burst_features.yaml` now declares a photon-**count** column
beside every rate (`S {window} {detector} (photons) | {r0}-{r1}`), and
`chisurf.core.fluorescence.burst.table.guess_columns` prefers the counts, so
everything that maps channel roles through it (Accurate FRET, Burst Browser, the
ALEX Suite, the burst-table API) is now correct. Additive: nothing that reads
the kHz columns changed.

**Still wrong: ndX's shipped MFD equations.**
`modules/ndxplorer/ndxplorer/settings/mfd.equations.yaml` defines `Sg`, `Sr`,
`Sg(PIE)`, `Sr(PIE)` and `Sy(PIE)` on the kHz columns, so ndX's
`Proximity ratio`, `FRET efficiency` and `Stoichiometry (PIE)` still carry the
bias. Not changed here because it moves every existing ndX session's numbers,
and because a `.bur` written before today has no `(photons)` column to fall back
to — the equations need a fallback or the analysis needs re-running. Decide
deliberately; do not swap the column names in passing.

## Four burst tools silently reject a `.pto` burst analysis

status: resolved 2026-12-28 — all four read a run inside a `.pto` container.

**Found 2026-09-08.** A burst search over a `.pto` container keeps its results
**inside the measurement** and writes no folder at all: its output is a path like
`m000.pto/sliding_window_All 0.1500#60`, addressed like a folder but not one.
That is the *default* output of the burst pipeline.

Every tool that takes an "analysis folder" guards with `pathlib.Path(p).is_dir()`
and returns without a word when it is `False`, so handing one its own upstream
output leaves the panel reading "Select a data folder first" with the analysis
already made.

Fixed on the burst workflows' path: `burst_browser.load_folder`,
`burst_bva._set_folder` (and its drop handler), and
`chisurf.core.fluorescence.burst.table.read_burst_table`, which now reads a
container run.

Still silent, each one line plus a check that the reader behind it copes:

| tool | site |
|---|---|
| `burst_2cde` | `gui/tool.py:270`, `:299` |
| `burst_h2mm` | `gui/tool.py:852` |
| `burst_fcs_correlator` | `gui/tool.py:301` |
| `burst_fusion` | `gui/view_model.py:255` |

The predicate is `p.is_dir() or burst_tree.is_container_path(p)`.

## Six plugin-suite failures that predate the dependency work (open) — 4 of 6 fixed 2026-09-03

status: resolved 2026-12-28 — the remaining two pass as well.

**Found 2026-08-20, during the plugin-dependency change's `pytest test/plugins`
run.** All six reproduce on HEAD content and are unrelated to manifests,
discovery or load order; verified by checking the relevant files with
`git show HEAD:<path>` rather than by assuming.

State after the 2026-09-03 sweep (arm64 env, `QT_QPA_PLATFORM=offscreen`):

- ✅ **FIXED** `burst/test_mmfdb_h2mm_simulation.py::test_model_selection_scan_is_exposed`
  — the scan is a `tttrlib.DataStore` now, not a frame: `.columns` is the list
  of `Column` objects and `Column == str` raises the truth-value ambiguity the
  test showed. The test's spelling moved to `.names`
  (`list(h2mm.scan.names) == [...]`); the store's column order is first-seen,
  which is the order `store_from_rows` builds, so the assertion holds. Whole
  file: 5 passed.
- ✅ **FIXED, and it was hiding a real defect**
  `burst_selection/test_export_guards.py::test_export_bur_writes_non_empty_frame`
  — the test fed a `pandas.DataFrame` where production holds a `DataStore`, and
  `write_csv_table` no longer converts frames, so the export silently reported
  "Export failed". **Behind it, both exporters (`export_bur`,
  `export_flr_cif`) guarded on `self._last_frame.empty` — a pandas attribute
  the DataStore does not have — so in production, with a real table, the
  guard itself raised `AttributeError` and neither export could run at all.**
  The guards now test `n_rows() == 0`; the test builds its table through
  `store_from_rows`, the way the pipeline does. 6 passed.
- ✅ **FIXED** `test_plugin_entrypoints_import[fps_json_editor]` and `[fret]`'s
  root cause is unchanged — `IMP.bff.fret` does not exist — **but the
  environment question is now answered**: the forwarders
  (`plugins/modelling/fret/core/*.py`) name a Python subpackage that exists
  only in `/Users/tpeulen/dev/imp.bff/cmake-build-debug`, and that build
  cannot even initialise under the arm64 env (its `IMP/__init__.py`
  path arithmetic fails before any import). The env's installed build
  (`/Users/tpeulen/dev/imp/cmake-build-arm64`) has the flat C++ surface —
  `fret_efficiency`, `FretSpectrum`, `histogram_rada`, … — and no `fret`
  subpackage. So this is the PRD-97 stream's decision, on the record now:
  either install the `IMP.bff.fret` Python portion into the active imp build,
  or de-forward `fret/core` onto the flat surface. **Still open.**
- **Still open on purpose** `test_plugin_demo_gating.py::test_every_game_declares_itself_a_demo`
  and `::test_opting_in_brings_the_demo_hub_back` — the three game manifests
  still carry `"demo": false` and `chisurf/gui/chigame/` is still modified in
  the shared tree (re-verified 2026-09-03). It belongs to whoever owns the
  chigame work; flipping the flag hides the Games entry from the default menu.

Tally at the end of the original change: 6 failed, 319 passed, 1 skipped (down
from 18 failed, since 12 of the original failures *were* caused by the change
or by manifest-scanning tests that mistook chimol render baselines for plugin
manifests, and were fixed).

## `.native` calls outlive the backend they were written against

status: resolved 2026-12-28 — chiplot has one backend, emtk; the list of exceptions is gone.

**2026-09-02.** `lightpath_simulator/gui/node_types.py` reached past chiplot
with `plot_w.native.hideAxis('left')` and three more, under a comment saying
chiplot had no verb for it. chiplot has had `set_axis_visible` for a while, so
the comment outlived the gap it described -- and when chiplot's native backend
stopped being pyqtgraph, `hideAxis` became an `AttributeError` that took the
whole node factory down with it and left the beam-path simulator unable to
build its default path.

Fixed there. The general shape is the risk: **a `.native` call is a bet on
which backend chiplot happens to have**, and it is invisible to the import
guard because it reaches pyqtgraph without importing it.
`test/chiplot_native_allowlist.txt` is the list of remaining bets.

## The ray tracer draws a mesh contour as streaks (found 2026-08-31)

status: open — in chimol; still so on 2026-12-28.

`ray` draws an `isomesh` as a bundle of streaks; the window draws it right.

Cause: `chimol/render/raytracer.py`, `_line_segments`, takes the points in pairs in the order of the array and ignores
`geom.indices`, which the mesh passes (`chimol/core/viewer/volumes.py`). With `pos[idx[:, 0]]` and `pos[idx[:, 1]]` when
there are indices the wireframe is clean (tried in memory).

What to do: use `isosurface`, or save the picture of the window.

## `orient` with no target resolves nothing on a bare viewer

status: resolved 2026-12-28 — `orient` works on a bare viewer (chimol 686ea7c).

Commands without a selection, `orient` first of all, did nothing on a viewer without ChiSurf around it.

Full text: commit def99bed7 of this file.

## Clicking empty space does not clear the selection (open)

status: resolved 2026-12-28 — chimol's tests of clicks in the browser pass (chimol 686ea7c).

`MolView.handle_mouse_click` documents the reference viewer's rule -- *"left-clicking away
from any atom should deactivate the selection"* -- and says that with nothing
picked it falls through to a `set` of no indices. It does not: a selection
survives a click on an empty point **inside** the viewport.

Found while wiring picking into the browser host and **not browser-specific**;
the toolkit-free path is simply where it was first exercised, because that is
the configuration the page runs. Guarded by a strict `xfail` in
`chisurf/plugins/chimol/test/test_browser_picking.py`, so it flips to a
failure -- and starts guarding the behaviour -- the moment it is fixed.

To reproduce, take a point at least 40 px from every projected atom rather
than a coordinate off the surface: a click the viewer never considers proves
nothing about the rule, and `(-10000, -10000)` was the first thing tried.

## The screenshot helper predates the WebGPU port, and returns a blank image (open)

status: resolved 2026-12-28 — the helper is gone; pictures are made by the emtk renderer.

`test/screenshot.py` is the tool the project rule *"never implement a GUI
blind"* depends on. It cannot photograph chimol any more, and it **fails
silently**: the image is a uniform grey rectangle of the right size rather than
an error.

Cause. The helper finds the 3-D view with
`widget.findChildren(QtWidgets.QOpenGLWidget)` and captures it with
`gl.grabFramebuffer()`. chimol's renderer is `WgpuRenderer` -- a plain
`QWidget` presenting a WebGPU surface -- so there is no `QOpenGLWidget` to
find. Its whole docstring argues about the offscreen platform plugin and GL
contexts, which is the *previous* renderer's problem.

Both routes are dead, and neither says so:

* `QT_QPA_PLATFORM=offscreen` + `win.grab()` -> uniform grey. A presented
  WebGPU surface is not in the widget's backing store.
* the documented route (real window server, `WA_DontShowOnScreen`,
  `shoot(win, ..., area="window")`) -> also uniform grey, because the
  `QOpenGLWidget` search finds nothing and the fallback is the same
  `widget.grab()`.

Consequence. Any chimol GUI change "verified by screenshot" since the WebGPU
port was verified against a blank image. The rule has been unenforceable for
this plugin and nothing reported it.

What a fix needs. The renderer already composites its chrome into the frame
(`host/qt_overlay.paint_chrome_into`) and `WgpuMeshRenderer` can render
offscreen -- `test/chrome_baseline.py` and the visual-rendering tests both get
real pixels that way. So the capture should go through the *renderer*, not
through Qt: draw a frame into a texture, read it back, and composite the
chrome, which is also the only route that works for the browser host. Until
then `screenshot.py` should raise rather than return grey.

## Browser clicks land in the wrong place -- two boxes, not one (open)

status: resolved 2026-12-28 — chimol's tests of clicks in the browser pass (chimol 686ea7c).

Picking now runs in the page, and it misses. Not a constant shift: the error
grows toward the bottom and the right, because the projection and the render
use **differently sized rectangles**.

The renderer draws with (`hosts/web/page.py`):

    viewport=(0.0, 0.0, self.scene_width() * dpr, self.scene_height() * dpr)

where `Viewer.scene_width/height` *do* subtract the panel column and the
sequence strip. So the molecule is drawn into a shorter, narrower box -- but
anchored at **y = 0**, where the desktop anchors it under the strip
(`CanvasRenderer._scene_viewport` returns `(0, strip, ...)`).

The projection runs on `SceneSink`, which inherits `CameraState.scene_width()`
and `scene_height()`. Those return the **full** surface -- their docstrings say
so outright: *"No panel is reserved"*, *"No strip is reserved"* -- so
`scene_origin_y()` is 0 and the aspect used for the projection matrix is the
whole canvas rather than the scene box.

So: drawn in one rectangle, projected in another. `scene_origin_y()`'s own
docstring is the statement of the invariant being broken -- *"both the
projection and the render viewport need it and they must not disagree by a
pixel: they are what decides whether a click lands on the atom under the
cursor."*

**Same root cause as the five missing host features.** `SceneSink` is a sibling
of `CanvasRenderer`, not a child, so it has no `_internal_gui` and cannot know
what the chrome reserves; `Viewer` therefore hand-rolls the scene metrics and
the two halves drift. Re-basing `SceneSink` fixes the offset and the missing
features together -- see the relocation concept.

**Why the test suite did not catch it.** `test_browser_picking.py` projects an
atom and clicks at the projected coordinate. That is self-consistent under any
projection, correct or not: it proves the pick *path* is wired, never that the
projection agrees with what was drawn. A real check has to render a frame and
find the molecule's pixels, then click those -- the same "measure it, do not
re-derive it" rule the trajectory test now follows.

## test_keyboard_layout's browser-host case fails on T-20260814-01's in-flight rewire (open)

status: resolved 2026-12-28 — the test passes (chimol 686ea7c).

**Found 2026-08-14, during the relocation's full-suite run.** The test builds
`object.__new__(Viewer)` and stubs `viewer.gui`; the half-finished
`hosts/web/page.py` on disk routes `key()` through `self.sink.on_key_press`
instead. Fails identically on the pre-move disk state — carried verbatim to
`~/dev/chimol` — so it is that ticket's to finish, not relocation fallout.
Full-suite tally after the relocation: 3625 passed, 41 skipped, and this one
failure.

## The whole chimol suite segfaults in one process; the files do not

status: resolved 2026-12-28 — the crash was in the teardown of chimol's Qt view, which is gone (chimol a53e512). The whole suite was not run again in one process.

The suite of 3500 tests ended with a segmentation fault although every file passed alone.

Full text: commit def99bed7 of this file.

## flc_2d cannot delegate to tttrlib yet: importing it segfaults the widget tests

status: resolved 2026-12-28 — the widget tests that crashed were Qt tests and are gone.

The kernels of tttrlib give the same numbers bit for bit; ChiSurf kept its own, because loading tttrlib in the same process crashed the Qt tests.

Full text: commit def99bed7 of this file.

## The acquisition plot controllers paint over the window title with no host

status: resolved 2026-12-28 — the Qt windows of the acquisition are gone.

**Found 2026-08-11**, in the PRD-98 screenshots. Each acquisition window builds
its plot controller parented to itself (`DecayPlotController(self)`, and the
four siblings). Inside ChiSurf the controller is re-homed into the main window's
controller area; **without a host window** — headless, a test, the standalone
entry point — it has nowhere to go and renders at the window's top-left corner,
on top of the title bar. Every acquisition window does it, including the ones
untouched by that change, so it is not new; it is recorded because it is the
first thing anyone screenshotting this plugin will see and it is not a defect in
what they are looking at.

**What closes this:** the controller should be hidden (or docked into the window
itself) when `chisurf.cs` is None, decided in the window rather than by whoever
happens to construct it.

## `core/math/hmm.py` needs a tttrlib that is not committed anywhere

status: resolved 2026-12-28 — the functions are in tttrlib (`modules/math/src/HmmLattice.cpp`).

**Found 2026-08-11**, by landing it. The HMM lattice delegation
([numba retirement](/subsystems/numba-retirement.md) item 3) calls
`tttrlib.hmm_forward_log` and its four siblings. Those exist and are verified —
this machine's installed tttrlib has them and ChiSurf's parity suite is green
against the numba fixture — but on the tttrlib side they live **only in the
shared working tree**. The session that wrote them has made no commits, by
choice: the shared index holds several sessions' staged work, so it left the
commit to a human.

So a **clean tttrlib checkout does not build a working ChiSurf HMM**. The
failure is at least loud rather than silent: `_require_lattice()` raises
`RuntimeError` naming the missing functions and telling the reader to rebuild,
instead of falling back to a second implementation — which is the whole point
of the change.

**What closes this:** committing tttrlib
`modules/math/{include/HmmLattice.h,src/HmmLattice.cpp,CMakeLists.txt,README.md}`,
`ext/python/{HmmLattice.i,tttrlib.i}`, `test/python/misc/test_hmm_lattice.py`,
`test/data/reference/hmm_lattice_numba_parity.npz`, plus its `CHANGELOG.md` and
`okf/prds/PRD-035-*.md`. Not done here because those are another session's
uncommitted files and committing them would be committing work that is not
mine.

**The trap:** a `git stash` or a clean checkout in tttrlib makes the lattice
vanish, and ChiSurf's HMM stops working with an error that points at a rebuild
rather than at the real cause. Check `python -c "import tttrlib;
tttrlib.hmm_forward_log"` before believing any other diagnosis.

## `test_numba_seam` is red at HEAD: six allow-list strikes landed without their code

status: resolved 2026-12-28 — the test is gone, and with it the list.

**2026-08-11.** `test/test_numba_seam.py::test_no_new_numba_imports` fails on
six files that import numba and are no longer listed in
`test/numba_import_allowlist.txt`:

```
chisurf/core/fluorescence/burst/bocpd.py
chisurf/core/fluorescence/tcspc/corrections.py
chisurf/core/fluorescence/tcspc/tcspc.py
chisurf/plugins/fluorescence_decay/lltf/core/convolve.py
chisurf/plugins/fluorescence_decay/lltf/core/fitter.py
chisurf/plugins/fluorescence_decay/lltf/core/scaling.py
```

All six are **already ported in the shared working tree** — none imports numba
there — so the failure is invisible to anyone running the suite from that tree
and appears only against a clean checkout. The allow-list strike was committed;
the ported source was not. Fixing it means committing another session's
uncommitted work, which is off limits, so it belongs to whoever owns those
files.

**The shape is what to carry forward, because the retirement will keep hitting
it:** striking a line and porting the kernel are *one* change. Split across two
commits, the tree is red for everyone who did not inherit the working tree —
and the guard, which exists precisely to keep the list from drifting from the
code, reads as broken rather than as correct. Verified pre-existing: identical
at `HEAD~1` and at HEAD, in an isolated `git worktree`, with the same six files.

## ChiMOL's WGSL backend silently ignores `px_mode`, and selection markers look wrong

status: resolved 2026-12-28 — `px_mode` was a property of the OpenGL renderer, which is gone.

**Found 2026-08-11** from a user screenshot: selected atoms draw as red dots of
wildly varying size scattered through the cartoon, where the reference viewer draws even pink
markers of a fixed pixel size.

`core/viewer.py` sets `meta["px_mode"] = True` in **three** places — the
`dots` representation (`:8492`), an overlay path (`:8564`) and the selection
indicator (`:8942`) — and `px_mode` appears **nowhere** in `wgpu_backend.py` or
`compute.py`. The backend's geometry signature reads only `meta["size"]` and
`meta["world_radius"]` (`wgpu_backend.py:906`), so a builder asking for
pixel-mode markers gets whatever that pair happens to mean. Size varying with
depth is what world-radius spheres do and what pixel-mode markers must not do,
which matches the screenshot. `_selection_marker_width` computes its value in
**pixels**, clamped to the reference viewer's 3–10 band, so the units are certain at the
producing end.

**Not fixed, and not diagnosed past this point.** The open question is what the
impostor pipeline does with `size` when `world_radius` is false, and whether the
fix belongs in `impostor.wgsl`, in the interleave, or in teaching the backend to
honour `px_mode`. This is the "silently degraded path" shape the project rules
warn about: the flag is not rejected, it is simply never read.

## ChiMOL's test suite cannot collect while `chimol/` is on `sys.path`

status: resolved 2026-12-28 — the suite is collected and runs from chimol's own folder.

**Found 2026-08-11.** `pytest chisurf/plugins/chimol/test/...` fails at
configure time:

```
INTERNALERROR   File ".../pdb.py", line 74, in <module>
    import cmd
ImportError: attempted relative import beyond top-level package
```

chimol has a top-level `cmd` package, so anything putting
`chisurf/plugins/chimol/chimol` on `sys.path` shadows the standard library's
`cmd` — which `pdb` imports, which pytest's debugging plugin imports at
configure time, before a single test runs. Same hazard CLAUDE.md already records
for `chisurf/math/` and the stdlib `math`, and the reason chimol's `host`
package is deliberately not called `platform`.

The suites run when the path is clean. Find what inserted it before trusting a
green *or* a red run — a collection error here says nothing about the tests.

## chimol: C > "by element" sets an object-wide colour *mode*, so it paints the whole molecule and not the selection

status: resolved 2026-12-28 — the menu colours only the selection (chimol 686ea7c). The command `color byelement, sele` still colours the whole object.

**Found 2026-08-11, reported by tpeulen:** "the coloring menu color by atom of
selection just colors the entire protein by residue color not by atom". Two
defects in one menu entry, and a missing menu.

**1 — the selection is ignored.** `chrome/object_menus.py:537` issues
`color byelement, {sele}`. In `cmd/rendering.py`, `color()` normalises
`byelement` to the mode `by_element` (`_normalize_color_mode`, l. 1601) and
hands it to `_apply_color_mode` (l. 1612), which is explicit about what it then
does — l. 1626: *"The colour mode is a property of an object, not of individual
atoms, so a selection here picks which objects it is set on"*. So the selection
is resolved only far enough to name the objects it touches; every atom of each
of those objects is repainted. Selecting one residue and colouring by element
recolours the whole protein. Worse, `_apply_color_mode` calls
`clear_color_overrides()` first, so it also **discards** whatever per-atom
colours were already there.

The correct path already exists in the same package and is unused by the menu:
`cmd/presets.py:252` `_color_by_element(sel, carbon=None)` writes per-atom
overrides through `viewer.set_atom_color_override` and its docstring gives the
reason — *"because a mode belongs to a whole object and this has to reach a
subset"*. The presets (`preset simple`, `ligands`, …) get this right; the C
menu does not.

**2 — "by residue colour, not by atom" is the cartoon path.** For a molecule
shown as cartoon the mode is consumed at `core/viewer.py:9287`, which builds
`_colors_per_ca` from the **CA atoms' elements** — every CA is carbon, so the
by-element mode has nothing to vary over and the ribbon does not turn CPK. What
the user sees instead is the previous per-residue colouring, unchanged.

**3 — the CNOS menu is missing.** the reference viewer's C > "by element" is not one entry, it
is 49 (`junk/pymol-open-source/modules/pymol/menu.py:404`, `by_elem`):

- the first entry, `util.cnc(sele)` — the **CNOS** case the user asked for:
  colour H/N/O/S by element and **leave carbon alone**;
- 8 x `util.cba(<carbon_colour>, sele)` — colour by atom with a chosen carbon
  (tv_green, cyan, lightmagenta, yellow, salmon, grey90, slate, orange);
- submenus "set 2" … "set 5" (8 more carbon colours each, `by_elem2`–`by_elem5`)
  and "set 6/H" (`util.cbh`, 8 hydrogen colours).

chimol's `COLOR_MENU` has a single child, `by element`. `_color_by_element`
already takes the `carbon` argument these 40 entries need, so the menu data is
the gap, not the machinery.

**Where a fix goes:** make `COLOR_MENU`'s by-element children call the per-atom
path (a `cnc` / `cba` command, or `util.cnc`-equivalents) instead of
`color byelement`, and leave `color by_element` as the object-wide mode it
documents itself to be. Do not "fix" it by teaching `_apply_color_mode` to mask
atoms — the mode genuinely is per object, and `by_residue`/`by_ss`/`by_chain`
share that path.

**Not verified in a running viewer.** Read from the source; no screenshot taken.
The cartoon claim in (2) in particular should be confirmed against a rendered
frame before it is treated as settled.

## chimol: the mutagenesis wizard leaves a second sequence row behind

status: resolved 2026-12-28 — the preview object is gone when the wizard ends (chimol 686ea7c).

**Found 2026-08-11, reported by tpeulen with a screenshot.** After a mutation
the Sequence strip shows two rows — `1f5n` and a second row labelled
`mutation` — while the object panel on the right lists only `all`, `1f5n`,
`sele`. The extra row persists after the wizard has finished.

`mutation` is a real object by design: `cmd/interactions.py:621`
`_wizard_show_states` creates it (the reference viewer's `do_library` does the same, one state
per rotamer) and `PREVIEW_OBJECT = "mutation"`. The sequence view builds one row
per entry in `_object_store` (`hosts/qt/window.py:1178`), so while the
preview exists a `mutation` row is expected.

**The leading hypothesis is refresh ordering in `_wizard_finish`**
(`interactions.py:838`), which runs:

1. `_wizard_commit` → `_apply_mutation`, and *that* is what refreshes the UI —
   `interactions.py:396` calls `_refresh_objects_from_viewer`,
   `_update_sequence_view`, `sync_internal_gui`. The `mutation` object is
   **still present** at this point, so the sequence view is rebuilt *with* its
   row;
2. `_wizard_delete_preview` (l. 805) → `viewer.remove_object(preview)`;
3. `viewer._update_view()` — a 3D redraw only.

Nothing re-runs `_update_sequence_view` after step 2, so the row outlives the
object. The same hole is in `_wizard_show_states`, which refreshes the object
list when the preview appears but never the sequence view.

**What does not fit, and should be checked first.** If both refreshers ran at
step 1 the *object panel* should be equally stale, and the screenshot shows it
clean — so either something else re-lists objects afterwards, or
`remove_object` reaches the panel by a route the sequence view does not.
Establish which before writing a fix.

**Also worth confirming:** the `mutation` row in the screenshot appears to span
the full 479–555 axis, but the preview carries a *single* residue — every atom
row is stamped with the source residue's `res_id`/`chain`
(`interactions.py:640`). Under `build_residue_alignment` that should render as
one letter in a row of gaps. If the row really is full-length, there is a
second defect in how a one-residue object is aligned, independent of the
staleness above.

## The OpenGL point glyph renders at half the size it is asked for

status: resolved 2026-12-28 — the OpenGL renderer is gone.

**Found 2026-08-10** while porting point geometry to the WebGPU backend, by
comparing the same scene through both renderers.

`dots` on 148L carries `meta["size"] = 8.0`. `qtgl` sets both `gl_PointSize` and
`glPointSize` to `size * devicePixelRatioF()`, and the fragment shader keeps the
inscribed circle of the sprite, so the dot should be **8 px across**. Measured on
`test/renders/gl_baseline/dots_view.png`, the modal lit run per row is **4 px**
(2,112 rows at 4, tailing off by 8). Ruled out: the device pixel ratio is
genuinely `1.0` for both the window and the GL widget, and
`GL_ALIASED_POINT_SIZE_RANGE` is `[1, 64]`, so neither scaling nor clamping
explains it. Apple's GL-over-Metal sprite path is the remaining suspect.

**Resolved by deletion (2026-08-10).** `qtgl.py` is gone, so nothing draws the
half-size glyph any more. The entry stays because the *baseline* does: the
frozen `dots_view.png` in `test/renders/gl_baseline/` still shows a 4 px dot,
and `compare_wgsl dots` therefore shows the WGSL renderer drawing a glyph twice
the size of the reference. That row is **correct and expected** — do not "fix"
the renderer toward the baseline.

## `test/gui` crashes the interpreter mid-run, and 20 of its failures are contamination

status: resolved 2026-12-28 — the crash was in the teardown of Qt, which is gone. A run of `test/fitting`, `test/models` and `test/gui` in one process passed 2608 tests without a failure and was ended by hand at 94 %.

Full text: commit def99bed7 of this file.

## Superseded first diagnosis, and the other two settings

status: withdrawn 2026-12-28 — the first diagnosis of an entry that is resolved.

Full text: commit def99bed7 of this file.

## structure: `ProteinCentroid` cannot coarse-grain nucleic acids

status: open — nucleic acids still have no residue-level model; since 2026-12-28 the message names the unknown residues.

**2026-08-10.** Found while making `calc_internal_coordinates_bb` survive
crystallographic PDB files (three separate crashes, all fixed:
`KeyError: 'H'` on structures without hydrogens, `KeyError: 'CA'` on waters,
`ValueError: -1 is not in list` on the absent-atom sentinel). One failure was
left, because it is a capability gap rather than a guard:

```
>>> ProteinCentroid('test/data/atomic_coordinates/pdb_files/1rtd.pdb')
KeyError: np.str_('DG')      # protein.py, to_coarse
```

`residue_atoms_internal` is keyed by amino-acid name only, so `to_coarse`
raises on the first nucleotide. **1RTD is this project's designated
protein + DNA/RNA fixture** ([testing](../workflows/testing.md)), which means
the coarse-grained path has never been exercised on the structure class it was
supposed to be tested against — the two combined-molecule tests in the tree use
the all-atom path.

Not fixed here for one reason worth stating: `chisurf/core/structure/protein.py`
is route `imp` in the [numba retirement](../subsystems/numba-retirement.md) —
its counterpart already exists as `IMP.cgmol.protein`, and CLAUDE.md records
that molecular modelling has migrated to imp-tricks. Adding nucleotide
templates here would be work thrown away at that port. **Check whether
`IMP.cgmol` already handles nucleic acids before writing any**; if it does, this
closes by deletion.

## Registering a dropped measurement in MMFDB fails on a foreign key

status: resolved 2026-12-28 — mmfdb a6b1fb5 writes the parent row first; its tests pass.

**2026-08-07.** Dropping eleven `.spc` files into the burst workflow, with the
`tttr_to_pto` guard converting them, stores the object and then fails to
register it:

```
INFO  mmfdb.store.object_store - Stored new object: a3dbd6be... (13227189 bytes)
ERROR mmfdb.store.transactions - Database transaction failed and was rolled back: FOREIGN KEY constraint failed
ERROR root - MMFDB RPC failed: raw_data.register: FOREIGN KEY constraint failed
```

The object store keeps the blob; the metadata row is rolled back — so the
container is on disk and MMFDB does not know about it, which is the state that
makes "open it in ndX from MMFDB" fail later with nothing to point at. The
analysis itself continues, so nothing surfaces in the window.

Not diagnosed here: the failing constraint is not named in the message, and
`raw_data.register` lives in the **mmfdb repository** (`modules/mmfdb` is a
symlink to its own checkout), where the fix and its test belong. Whoever picks
it up should first turn the bare `FOREIGN KEY constraint failed` into a message
that says *which* key — SQLite will report it with
`PRAGMA foreign_key_check` after the failure — because the same message will
otherwise be re-diagnosed from scratch every time.

## `NUMBA_NUM_THREADS` collides when the fio suite runs as a whole

status: resolved 2026-12-28 — the tests pass in one run.

**2026-08-07.** `test/fio/test_vv_vh.py::test_vv_vh_spectrum_equals_concatenated_components`
and `test/fio/test_ndxplorer_rpc_bridge.py::test_lines_service_phasor_and_fret_over_inprocess_client`
fail with `RuntimeError: Cannot set NUMBA_NUM_THREADS to a different value once
the threads have been launched (currently have 7, trying to set 8)` when
`pytest test/fio` runs the directory, and **both pass in isolation**. Something
earlier in the directory launches numba's thread pool at 7 and something later
asks for 8; neither of the failing tests is the one setting it. Pre-existing and
unrelated to the burst/`.pto` work that surfaced it. The fix is to find the
setter and have it either run before any numba entry point or not set the count
at all — the same "one process-wide global, so one test breaks *other files*"
shape as chimol's `_DISPLAY_CONFIG`, and it wants the same treatment: bisect by
explicit node ids, not `-k`.

## img_flow: the demo PTU is one frame short of what it simulates

status: resolved 2026-12-28 — the example has all frames it simulates.

`test_the_demo_is_a_readable_ptu_whose_flow_comes_back` asks `create_demo` for
30 frames and `load_image_stack` reports 29. Pre-existing and deterministic —
it reproduces with no local changes to the plugin.

The cause is the marker convention rather than a lost frame. `demo.py` calls
`engine.run_scan(scanner)` once per frame and the simulator emits a frame
marker at the **start** of each, so 30 markers arrive. A CLSM reader builds a
frame from one marker to the next, which makes 30 markers 29 closed frames; the
last frame's photons are in the file with nothing to terminate them.

Not fixed here because the fix is not local. Emitting a 31st marker by running
one more scan would add that scan's photons too, so closing the last frame
means either a simulator API for a trailing marker (tttrlib's `SimScanner`) or
a reader that treats end-of-file as a frame boundary. Which of those is right is
a question about the simulator, not about this plugin, and changing the demo
changes both the guided tour's data and `expected_profile`.

Worth checking first: whether a real PTU from a scanner has a trailing frame
marker. If it does, the simulator is wrong; if it does not, the reader is, and
every measured file has been one frame short all along — which would be the
more interesting answer.

## acquisition: the SPC-130 record decoder exists twice, because the library exposes its own only behind a file reader

status: resolved 2026-12-28 — ChiSurf's copy of the decoder is gone.

Full text: commit def99bed7 of this file.

## imaging: a 30-frame acquisition reconstructs as 29, and the flags that would fix it do not reach the reconstruction

status: resolved 2026-12-28 — 30 frames are read as 30.

Full text: commit def99bed7 of this file.

## PDA: the dynamic two-state fit lands just past its convergence threshold

status: resolved 2026-12-28 — the fit converges; the tests of PDA pass (217).

**2026-08-06.** `test/gui/test_pda2c_model_editor.py::test_dynamic_pda_recovers_
exchange_and_rejects_the_static_model` fails on `assert fit_dyn.chi2r < 1.5` with
**chi2r = 1.5339**, deterministically — the same value on every run and on the
commit before the PRD-38 cleanup, so it is not a flake and not caused by that
work (verified in a detached worktree at `b5f6eec0c^`).

Everything the test is *about* passes: it recovers `k_ex`, `R1`, `R2` and `x1`
within tolerance and does reject the static model. Only the absolute goodness-of-
fit is 2 % over the line, so the question is whether 1.5 is the right threshold
for this fixture or whether the dynamic model leaves a small systematic residual.
Do not "fix" it by moving the number without answering that.

## chimol: the mouse-mode block's text is clipped at the panel's column width

status: resolved 2026-12-28 — the column has a minimum width (chimol 686ea7c).

**2026-08-06.** Seen while composing the object panel over a `ray` result on a
902x562 viewport: the bottom-right block reads `Mouse Mode 3-Button Viewin`,
`Whee`, `MovS`, `+Box-BoxClipMovS` — every line runs out of column. The column
is a fixed `column_width = 220`, and the block is laid out to that regardless of
what its longest line needs, so it is clipped at every window size rather than
at small ones.

Not caused by the ray-image change (it is the same before and after, and the
panel is a fixed-width column either way), and not chased there because the fix
is a layout question for the panel: either the block measures its own text and
the column takes the wider of the two demands, or the mode names abbreviate.
The reference viewer sizes the internal-GUI column from the text. Reproduce with the composer
in `chisurf/plugins/chimol/test/test_ray_keeps_the_panel.py` — paint
`paint_screen_space` onto a `QImage` and read the bottom-right corner.

## ndX: the mask event filter reads a deleted check box during start-up (2026-08-06)

status: resolved 2026-12-28 — the Qt mask tool is gone.

Full text: commit def99bed7 of this file.

## okf: the update log is ~40 % duplicated entries (2026-08-06)

status: resolved 2026-12-28 — 1705 entries, 1677 of them different.

`okf/log.md` holds **1977 entries of which 1180 are distinct** — 765 appear more
than once, some four times, and the repeats go back months (`chimol: sessions`,
`Parameter error estimates were wrong by √2`, `German catalogue brought to ~90 %`).
It is not one bad commit: several instances work this file at once, each inserting
at the same `## <date>` anchor and each committing a *view* of the file that
overlaps the others'.

Re-derive it before touching anything:

```python
# split on lines starting with "## " (date headings) or "* **" (entries),
# then count distinct entry bodies
```

**Not fixed here, deliberately.** De-duplicating touches ~11 500 lines of a file
that other instances are committing to *right now*, and a mechanical pass that
drops one entry by accident is worse than the duplication. It needs a dedicated
change made when nothing else is mid-edit, with the check being that the set of
**distinct** entries is identical before and after.

**One trap already paid for.** A first attempt at that pass, run casually while
doing something else, cut the file from 29 265 to 17 759 lines in one write —
because "drop exactly-duplicated blocks" is only safe if the block splitter is
right, and there is no undo for a working-tree write. It was restored from
`HEAD` (the file happened to be clean), but that was luck, not design: **build
the new content, diff it against the old, and only then write.**

## testing: `fret_trajectory`'s suite crashes the interpreter *after* every test passes

status: resolved 2026-12-28 — the crash was in the teardown of Qt, which is gone.

Full text: commit def99bed7 of this file.

## `import tttrlib` is broken in the `arm64` env — a half-finished rebuild

status: resolved 2026-12-28 — tttrlib is installed as a package in its own folder and loads.

**Found 2026-08-06**, mid-session, between two test runs that both passed:

```
ImportError: dlopen(.../tttrlib/_tttrlib.cpython-312-darwin.so):
  symbol not found in flat namespace '__Z18isFlimLabsITT1File...'
```

Nothing in ChiSurf caused it. `~/dev/tttrlib` has moved several commits ahead
and carries a large uncommitted change (`CMakeLists.txt`, new format docs), so
the installed `_tttrlib.so` references a symbol the currently-linked per-module
dylibs do not have — the package is a **directory of dylibs** now, and the link
step runs without a rebuild, so a partial rebuild leaves exactly this.

**Do not "fix" it by running `pixi run build-tttrlib`** unless you own that
tttrlib change: it compiles whatever C++ is in the working tree into the shared
env, and another instance's half-finished work will land on everyone. Either
wait for them to finish, or build from a clean checkout at a known commit.

**What it costs meanwhile:** any suite touching `tttrlib` cannot even be
collected — 37 collection errors across the plugin tests — so a green run is
not obtainable while it lasts, and a red one says nothing.

## A 3-atom AV fixture segfaults LabelLib

status: resolved 2026-12-28 — LabelLib is no longer used.

**Found 2026-08-06** finishing the mdtraj port. `test_pair_selection.py`
reaches `compute_efficiency_matrix_from_evaluators_trajectory` on a **3-atom**
"protein" (one ALA: CA, HA, N) and LabelLib's C extension segfaults:

```
Fatal Python error: Segmentation fault
  av.py:141 in _av_labellib   <- compute_av <- compute_avs_for_structure
  evaluate.py:234 in evaluate_trajectory
  pair_selection.py:292 in compute_efficiency_matrix_from_evaluators_trajectory
```

**Honest attribution:** the crash appeared when that test's fixture moved from
an mdtraj-written XTC to a ChiSurf-written DCD, so it is *plausibly* mine — but
the coordinates round-trip correctly and the PDB carries the right element
column, so what changed is the numbers reaching an AV grid, not their meaning.
An accessible volume around three atoms is degenerate input either way, and a
segfault is never the right answer to it. **Do not assume the port is
innocent** without checking; equally, do not assume the fixture is the only
caller that can reach this.

**Where to start:** guard `_av_labellib` against a structure too small to grid
(it should raise, not crash), then re-point the fixture at a real structure —
a 3-atom AV asserts nothing useful about efficiency matrices anyway.

**This is why `mdtraj` is still declared.** Every import of it is gone from the
tree, but a suite that segfaults cannot show the removal is safe, and removing
a dependency on the strength of a crash would be backwards.

## storage: a borrowed `Column` from the columnar store is not safe to cache

status: open — for programmers only: after `remove_column` an older `Column` shows another column or nothing (measured 2026-12-28); after adding columns it stays right. ChiSurf keeps none.

**2026-08-06.** In the simulation library's `DataStore`, a `Column` handed out
by `add()` or `store[i]` is a borrowed reference into the store's column
container. A structural change can invalidate it, and the stale proxy does not
raise — it reads freed memory and answers with an empty name and an empty
array. The symptom is a column that silently goes blank, which no assertion
catches.

**The append case is fixed at the source, and is not yet in any built
environment.** The container is now one whose references survive an append
(`std::deque`, `modules/core/include/DataStore.h`) — verified by building the
library into a scratch prefix and holding a proxy across fifty `add()` calls:
name, data and write-through all intact, where the shipped build reports `''`
and `[]`. **That change is uncommitted in the library checkout and the binary in
this environment is still the old one**, so every environment here still dangles
on append until it is rebuilt.

**Removal still invalidates, and unevenly.** `remove_column` invalidates some
proxies and not others depending on the index and the container — a vector erase
at index 2 leaves index 0 readable, a deque erase does not. So *whether* a given
proxy survives is not a contract in either build.

**The rule is therefore unchanged: never cache a proxy.**
`chisurf/core/datastore.py` re-fetches through `column_at()` and
`DataStoreSource` goes through it for every access. `test/test_datastore_seam.py`
asserts the positive invariant — `column_at` answers with live data across both
an append and a removal — and passes against the shipped build *and* the fixed
one. It deliberately does **not** assert that a stale proxy breaks: that would
be pinning a bug whose presence depends on the build.

**Two smaller gaps found the same way**, both real and both worked around in
`chisurf/core/datastore.py`: a boolean column has no zero-copy view and decodes
through a per-row Python loop (so a write through the returned array is silently
lost, and filtering a large boolean column is O(n) in Python), and `mask_numpy()`
returns a copy (so a single-cell mask change is a read-modify-write of the whole
mask). Both are listed in the [columnar-store concept](../subsystems/columnar-store.md).

## build: the sibling environment gets a build it cannot load

status: resolved 2026-12-28 — the environments no longer share one build.

**2026-08-06.** The photon library is built into the pixi environment and
symlinked into the sibling conda environment. The two disagree about HDF5 — pixi
solves 2.1 (`libhdf5.320`), the conda environment carries 1.14 (`libhdf5.310`) —
so the shared build is unloadable in the sibling:

```
ImportError: dlopen(...): Library not loaded: @rpath/libhdf5.320.dylib
```

**`build-tttrlib` reports success**, because it verifies the environment it
installed into and that one is fine; the sibling breaks silently and shows up
only when a suite next runs there. Worked around by giving the sibling its own
build installed as a real directory instead of a symlink (recipe in
[build and env](../workflows/build-and-env.md)) — **which the next
`build-tttrlib` undoes**, re-creating the symlink.

The durable fix is one of: pin the same HDF5 in both environments, or make the
link step verify that the extension actually *loads* in every environment it
links into rather than only in the one it installed to. Neither is done.

## `img_flow`'s demo PTU reconstructs 29 of its 30 frames

status: resolved 2026-12-28 — the example has all frames it simulates.

Full text: commit def99bed7 of this file.

## Companion explorer: eight cache/change-token defects fixed, not yet committable

status: resolved 2026-12-28 — the changes are committed in ndXplorer.

Full text: commit def99bed7 of this file.

## packaging: the release installs the tttrlib that development refuses (2026-08-05)

status: resolved 2026-12-28 — the installers build tttrlib from the source that is released.

`pixi.toml` states the case against the published TTTR library plainly — conda
and PyPI are both capped at `0.26.2`, which predates the photon-simulation
engine and still carries the `compute_ics` defect that segfaults any image
correlation using frame lags — and `build_tools/build_tttrlib.py` is therefore
its *only* provider in a development environment, building `0.27.0` from the
sibling checkout.

`build_tools/build_installer.py` does the opposite. It passes `tttrlib` in
`conda_extras` for the macOS and Linux runtimes (resolved from bioconda) and in
`pip_nodeps` for Windows, so every shipped installer contains the version the
project has documented as wrong. A user's ICS correlation crashes where a
developer's works, and nothing in CI distinguishes the two — the installer smoke
test only asserts the main window appears.

Fixing it means building the library from source inside the installer, the way
`_install_imp_tricks` already clones and installs its sibling: the runtime env
would need `swig`, `ninja` and a compiler alongside the `cmake` it already
installs for labellib, and the build tools are stripped afterwards anyway. Left
undone here because it cannot be verified without a full installer run on each
platform.

## packaging: about twenty plugin CLIs ship with no command to reach them

status: resolved 2026-12-28 — all 64 plug-ins with a command line declare it.

`rattler-recipe/collect_entry_points.py` discovers a plugin's command only
through a `cli_entrypoint = "<name>=<module>:<func>"` assignment in the plugin's
`__init__.py`. A plugin that grows a `cli.py` without one is packaged with its
CLI unreachable — `python -m` still works from a checkout, which is why this
goes unnoticed. Current count: 29 plugins declare one, roughly twenty more have
a `cli.py`/`cli/` and do not, among them `accurate_fret`, `burst_2cde`,
`burst_bva`, `burst_h2mm`, `flc_2d`, `irf_estimator` and `batch_analysis`.

`burst_background` was the visible case: it *had* a console script, lost the
assignment when the plugin was rewritten as an AutoForm tool, and silently
dropped out of the recipe. That one is restored. The rest need a name each —
that is the only real work — and one line per plugin.

## The arm64 env's tttrlib symlinks can dangle into a deleted pixi cache

status: resolved 2026-12-28 — tttrlib is a folder there, not a link.

Full text: commit def99bed7 of this file.

## 2D-FLCS prints a pyqtgraph teardown traceback when its window closes

status: resolved 2026-12-28 — ChiSurf has no pyqtgraph any more.

**Found 2026-08-04**, while walking the new 2D-FLCS guided tour headlessly.

Closing `FlcTwoDTool` prints, two to four times,

```
RuntimeError: wrapped C/C++ object of type QComboBox has been deleted
  ... ViewBox.forgetView -> updateAllViewLists -> updateViewLists
  ... ViewBoxMenu.setViewList:  current = c.currentText()
```

The chain is entirely inside pyqtgraph: a destroyed `ViewBox` runs a
`destroyed`-signal lambda that rebuilds **every** view list, and reaches a
`ViewBoxMenu` whose combo box Qt has already deleted. Nothing of ours is on the
stack.

**Not caused by the guided tour**, though the tour makes it louder. Measured by
disabling `GuidedTour._unfold` entirely and walking the tour again: the traceback
still appears (2×). With the tour's extra `processEvents` it appears 4×, because
more deferred deletions get to run before the interpreter exits. Other
pyqtgraph-backed tools (H2MM) do not reproduce it — 0 occurrences.

Harmless in the sense that matters: it is an exception inside a Qt slot at
teardown, printed and swallowed, with no state left broken. Left alone because
the fix belongs in pyqtgraph's `ViewBoxMenu`, and the plugin is scheduled to move
off pyqtgraph anyway ([PRD-64](../prds/prd-64.md), [chiplot](../subsystems/chiplot.md)).

## Three-colour PDA is slow, and not where it looks

status: resolved 2026-12-28 — the likelihood is calculated by tttrlib (`PdaBurstLikelihood`, commit 8df21a249), 14 to 920 times faster.

Full text: commit def99bed7 of this file.

## The Mistral icon tests would call the real API if their mock were fixed

status: resolved 2026-12-28 — the tests replace the transport itself and pass; no request leaves the computer.

Full text: commit def99bed7 of this file.

## Stale tests left behind by finished refactors

status: resolved 2026-12-28 — the tests are corrected or gone.

Full text: commit def99bed7 of this file.

## chimol: a ray-traced mesh is shaded twice, and comes out muddy

status: resolved 2026-12-28 — `ray` and the window have the same brightness: 53.6 and 51.4 of 255 (chimol 686ea7c).

**2026-08-03.** Mesh vertex colours arrive at the tracer with ambient occlusion
*and* a cast shadow already multiplied in — `Geometry.occlusion` says so in its
own docstring ("Already multiplied into `colors`") — and the tracer then applies
its own lighting and its own shadows on top. Measured on the 148L cartoon: the
bake costs 44 % of the vertex colour (mean 0.567 → 0.318), and the traced image
is mean 33.3 against 54.5 for the same scene built with baking off. The picture
reads as muddy rather than as shaded, and the baked shadow comes from a *fixed*
light direction that need not be one of the ray lights.

**Not fixed here, and why the obvious fix is wrong.** Dividing the bake back out
of the colours is inexact: the shadow is folded into the `occlusion` channel with
a different constant from the AO (`shadow_darkness` 0.45 vs `darkness` 0.7), so
recovery is off by a mean 0.03–0.05 and up to 0.44 on individual vertices — a
colour error that looks like a colour, not like a bug. The right fix is to carry
the **base** colour plus the occlusion channel and let each backend apply it,
which changes the `Geometry` contract and therefore the GL backend too, and needs
verifying in a real window (offscreen creates no GL context). Worth doing; it is
its own change.

The depth-cue half of the same darkness *was* fixed — see
[the parity tracker](/plugins/pymol-parity.md).

---

## chimol: five camera-framing tests are red

status: resolved 2026-12-28 — the tests pass (chimol 686ea7c).

**2026-08-03.** `test_camera_framing.py` fails five ways, in isolation and in the
full run, and identically at `HEAD` with no working-tree changes:
`test_distance_follows_the_field_of_view[True/False]`,
`test_zoom_fits_every_atom_not_just_the_trace`, and
`test_camera_distance_matches_pymol[True/False]`. The measured distance is ~30×
the expected one (41429 against 1381), which points at a scale factor — chimol
scales coordinates by `_scale_factor` (default 10) — rather than at the framing
rule. Recorded here because it was found while working on something else and is
not that change's to fix; the assertions encode the reference viewer's
`d = R / tan(fov/2)` and are worth keeping.

---

## examples: a shipped example imports a package that moved, and no test reaches it

status: resolved 2026-12-28 — `test/test_shipped_examples.py` imports what every shipped example imports (commit edc1908c9). The rest of the collection is repaired or concerned the Qt windows, which are gone; what is still open has entries of its own.

The entry had grown into a collection of some fifty findings of July 2026. Still open are the
[rates of three-colour PDA with three and more states](#three-colour-pda-rates-of-three-and-more-states-come-out-too-fast-found-2026-07-26),
the [examples whose modules are gone](#six-shipped-examples-use-modules-that-are-gone-found-2026-12-28) and the
[last point of a dataset](#the-last-point-of-every-dataset-takes-part-in-no-fit-found-2026-12-28).

Two conventions were settled in it and hold since:

- Anisotropy (Schaffer/Eggeling), with G = S_par / S_perp:
  `r = (Fp - G Fs) / ((1 - 3 l2) Fp + (2 - 3 l1) G Fs)`.
- The generator that belongs to it: `VV = vm (1 + (2 - 3 l1) r)`, `VH = vm (1 - (1 - 3 l2) r) / G`. The round trip is exact
  for every l1, l2 and G.

The full text is in commit def99bed7 of this file.

## An unregistered fit's curve input dispatches nothing, and a test still expects it to

status: resolved 2026-12-28 — the Qt widget and its test are gone.

**Found 2026-07-29** while checking that a shared-table change had not broken
anything: `test/gui/test_auto_model_widget.py::test_curve_input_widget_renders_and_dispatches`
is red on HEAD, with no uncommitted work in the code it exercises.

`CurveInputWidget._on_change` dispatches `section.select_action` only
`if section.select_action and fit_index >= 0`, and `_own_fit_index()` answers
`-1` when the bound model's fit is not in `chisurf.fits`. Its docstring says
this is deliberate — the method used to answer `0`, which is not "unknown" but
*another fit*, so an edit could land on whichever fit happened to be first. The
test builds a model that is not registered and asserts `model.change_irf` is
dispatched, i.e. the older contract.

Both readings are defensible and they conflict: either the widget should still
apply the selection to its own model when no fit index can be resolved (a
headless or scripted fit otherwise gets a picker that silently does nothing), or
the test should assert that an unresolvable fit dispatches nothing. That is the
call of whoever made the `-1` change; it is recorded here rather than decided
from the outside, since guessing wrong re-introduces the "edit lands on the
wrong fit" bug the docstring describes.

---

## Three plugin GUIs die when constructed bare (no main window, no credentials)

status: resolved 2026-12-28 — the Qt windows are gone; every tool is opened by a test.

Full text: commit def99bed7 of this file.

## packaging: the LaTeX converter has no Python 3.12 conda build

status: resolved 2026-12-28 — nothing uses it any more (commit 7c3b90217).

**Found 2026-07-28.** `chisurf/gui/widgets/models/parse/latex.py` renders a
parse-model formula through the third-party `latexify` converter. The
conda-forge package for it stops at Python 3.11, so it cannot go into the
recipe's `run:` list, and the module-level `from latexify import ...` therefore
made the module -- and with it the whole parse-model widget -- unimportable in
the released conda package. Only a pip install ever had it.

The import is now inside the conversion function, next to the `except` that
already fell back to `_convert_python_expression_to_latex_fallback`, the in-tree
AST converter. A conda install renders through the fallback instead of failing:
it covers the operators the parse models use, and is less complete than
`latexify` for anything exotic.

**To close it:** either a Python 3.12 build lands on conda-forge (then declare it
in the recipe and drop the fallback path from the hot path), or the in-tree
converter grows to full parity and the dependency goes for good -- it is one
`ast.NodeVisitor`, so the second is the more likely end state.

## mmfdb: the shipped curated seed is two schema versions behind

status: resolved 2026-12-28 — an older seed is migrated when it is opened; a test holds it.

**2026-07-28.** `tests/test_mmcif_database_resolver.py::test_packaged_seed_is_curated_and_on_the_current_schema`
is red at mmfdb `HEAD`: the packaged `data/sample_management.db` is stamped
schema **45** while `schema.SCHEMA_VERSION` is **47**. Since PRD-19 removed the
migration waterfall a stale seed is not fully migrated forward — missing
*columns* are added, stale *table structure* is not — so an unconfigured first
run copies a seed the current code cannot fully write to. The regenerator is
`build_tools/regenerate_curated_db.py` in chisurf (`--replace`).

Not fixed here because that script had concurrent edits from another working
copy at the time; regenerating and re-committing the binary seed belongs to
whoever bumped the schema.

---

## Burst GUI follow-ups (opened 2026-07-28)

status: withdrawn 2026-12-28 — the entry never had a text.

## tttr_image_browser: the widget suite aborts at teardown, about one run in three

status: resolved 2026-12-28 — the crash was in the teardown of Qt, which is gone.

Full text: commit def99bed7 of this file.

## chimol: `show` and `hide` say nothing on an empty viewer

status: open — in chimol; still so on 2026-12-28.

**2026-07-27.** `spectrum`, `zoom` and `color` now answer "nothing is loaded" on
an empty viewer instead of describing a molecule that is not there, because they
all resolve a selection first and the resolver raises. `show spheres` and `hide
everything` do not go through the resolver — they go through
`RenderingMixin._toggle_representation` — so on an empty viewer they still
silently do nothing, which is the same class of wart one step quieter.

Not fixed with the others only because `rendering.py` had concurrent edits from
another working copy at the time; it is a two-line guard in
`_toggle_representation`.

---

## chimol: a point glyph's configured size never reaches the renderer

status: resolved 2026-12-28 — the OpenGL renderer is gone.

**2026-07-27.** `QtGLRenderer._geometry_to_draw_data` computes `size` from
`geom.meta["size"]` and then does not pass it to `_DrawData`, so every point
glyph draws at the 4-pixel default: `dots.size_px`, the overlay sizes, and the
`px_mode` flag that distinguishes a pixel size from a world one are all dead
configuration. Sphere impostors are unaffected — they carry a per-vertex radius,
which does reach the shader.

Not fixed in the change that found it because the fix changes the size of every
point glyph in the application at once, and the render fixtures would all need
re-inspecting; that is its own change, with its own before/after images.

---

## A parameter cannot store "undefined": IMP.bff's port turns NaN into 2.2e-308 (found 2026-12-25)

status: open — with the owner; left as it is for IMP.bff 0.15.0a2. `GraphPort.cpp:48` replaces a written
NaN by the smallest positive double and an infinity by the largest one, so an undefined result written
into a `Parameter` is read back as a finite number near 0. Re-derive: `p = Parameter(value=1.0);
p.value = float("nan"); p.value` gives 2.2250738585072014e-308. Changing the port touches every
optimiser that relies on finite ports.

A computed parameter (`value=<callable>`) does not go through the port, so ChiSurf uses one where a
result can be undefined:

- `chisurf/core/models/anisotropy_to_kappa.py`: `kappa_squared`;
- `chisurf/core/models/pda2c/nusiance.py`: `alpha`, `alpha_A`, `gamma`, `delta`
  (`correction_factors()`);
- `chisurf/core/parameter.py`: a callable that raises gives NaN and one warning; it gave the port's
  value, an earlier result or the start value.

An output that is written with `parameter.value = nan` still has the defect; no list of those exists.

tttrlib's `estimate_background_rate` likewise returns 0.0 without photons (kept, a test pins it);
ChiSurf's own estimators return NaN, and `BackgroundDiagnostics.rate_khz` is 0 only without any
inter-photon time, where `estimate_khz` is NaN.

---

## acq survey screenshot test races the simulated survey (found 2026-11-25)

status: resolved 2026-12-25 — the test holds the survey at the points of a later tile.

`chisurf/plugins/core/acq/test/test_record_survey.py::test_the_survey_on_screen` asserts a
mid-run survey text (`'Tile' in model.survey_text`), but the simulated 4 x 4 survey sometimes
finishes before the check ("Survey area done: 16 tile(s) ..."). Fails about one run in three,
alone or in the suite, independent of the code under change. Fix: hold the survey (or the
source) at a known tile before asserting the mid-run state, rather than racing it.

## Code ahead of the pins: relock before the release cut (found 2026-10-26)

status: resolved 2026-12-25 — relocked to emtk 22fb4bb and imp-bff aa031e795, and on 2026-12-28 to imp-bff c6c7732c7
— owner: release cut.
As found: `pixi.lock` pins emtk 55829995 (0.1.32) and imp-bff 127e1b104; the tree already uses newer work:
fret_check's report needs emtk >= 0.1.33 (`Figure(margin=)`, `hgap`/`vgap`, `ax(span=)` kept; emtk
2b80cd2), Fedora fonts need emtk 2a9ccf9, and the IMP.bff lanes of 2026-10-26 (directory data fetch,
standalone contact volume, portable seeded sampling) change imp-bff. Measure: on `ssh home`,
`CHISURF_REMOTE_OVERLAYS= build_tools/remote_test.sh start` runs the locked env alone; the default run
overlays `~/dev/emtk`. Blocks: a release built from the lock. At the cut: relock emtk and imp-bff, raise
`EMTK_MIN_VERSION` (and pyproject/recipe/licences) to 0.1.33, re-record the chisurf references the
portable sampling changes.

## kappa2_dist's kappasq returns negative kappa-squared for reachable anisotropies (found 2026-10-25)

status: resolved 2026-12-25 — The three negative values came from the donor's order parameter:
the negative root was taken also for r_inf / r0 > 1/4, where S = (3 cos² - 1) / 2 has no value below -1/2.
`order_parameters` (`chisurf/core/fluorescence/anisotropy/kappa2.py`) takes the positive root there, and
the inputs give 2.54, 3.13 and 2.85 instead of -0.67, -1.28 and -1.62.

`AnisotropyToKappaModel` called `kappasq` with beta1 = beta2 = 0 and the angle delta from the sensitized
anisotropy. Both cone axes on the connecting line means delta = 0, so for any other delta the combination
does not exist, and kappa-squared left 0 to 4 (-2.5 to 9 over the whole range of S and delta). It now
gives the mean over all directions of the connecting line at the given delta, as the calculator's
distribution: 2/3 (1 + S_D S_A S_delta / 5), checked with simulated dipoles. The formula
`kappasq` itself is right (eq. 9 of Sindbert et al.); its angles must belong together.

---

## `AnisotropySpectrum` applied the G-factor before the mixing — resolved (2026-12-25)

status: resolved 2026-12-25

The engine node divided the ideal VH spectrum by ``G`` before the ``l1``/``l2``
mixing, so the parallel light that ``l2`` mixes into the VH detector kept a stray
factor of ``G`` (at ``G = 2``, ``l1 = l2 = 0.1`` the recovered anisotropy was wrong
by a factor of two; at ``G = 1`` nothing changes). IMP.bff 76101d97b divides the
mixed signal: ``f_VV = f (1 + (2 - 3 l1) r)``, ``f_VH = f (1 - (1 - 3 l2) r) / G``
with ``G = S_VV/S_VH``. `_polarized_spectrum` of
`chisurf/core/fluorescence/mfd/patterns.py` hands ``G`` to the node and no longer
applies it afterwards. The polarised reference curves of
`test/fitting/data/classic_tcspc_reference.json` were computed anew with numpy alone
(its `_comment` holds the derivation); the fitted models reproduce them to 1e-9. At
``g = 1.2``, ``l1 = 0.03``, ``l2 = 0.04``, ``r0 = 0.36`` the curves moved by +0.2 to
+0.5 % (VV) and -0.8 to -1.8 % (VH).

## Waves after the decay peak: uneven TAC codes or an instrumental ripple? (found 2026-12-11)

status: open — with the owner: whether to correct an instrumental ripple, and where. Nothing is implemented; the first step is a measurement.

A reference-dye LUT leaves waves after the response peak whenever they are slower than
±16 codes. This is deliberate. From one measurement the counts fix only the product of the code
widths and a ripple locked to the laser pulse (timing-electronics ringing, reflections). That
ripple is a separate error source and must not go into a LUT, which applies to every measurement
(owner, 2026-12-11: "could be instrumental ripple, needs additional correction, is another error
source, not uneven bins").

**Open, for discussion:** correct the waves, or consider them in the analysis. For the latter, the
owner's proposal is "in chisurf fluorescence models, model perturbed":
- the decay model is multiplied by `1 + ρ(t − t_pulse)`;
- ρ is measured once and carried as an instrument property beside the IRF and the LUT.

Ways to tell the two sources apart:
- flat light, which sees code widths only;
- the dye at two delays: widths stay on their codes, ripple moves with the pulse.

The full write-up, with numbers, is in tttrlib `okf/design/tac-ripple-vs-code-widths.md`
(tttrlib e5eee1e55). Nothing is implemented in chisurf's models yet. The first step is a real
SPC-130 check: flat light plus Rh110 at two delays.

## The all-models fit-window page sweep cannot run: its GUI probe was deleted (found 2026-11-23)

status: resolved 2026-11-24 — the probe is rewritten emtk-only (no Qt main window) and all 43 models pass; see PRD-163. Was: `test/gui/test_fit_window_pages_all_models.py` (slow, `--run-slow`) runs
`python -m test.gui.fit_window_page_probe` per catalogued model, but that module was removed in
`a38b9c5df` ("retire the Qt widget tests under test/gui"). Every case dies with
`FileNotFoundError: .../<case>.json` (the child exits "No module named ..."), so the sweep has
silently checked nothing since. Re-derive: `pytest test/gui/test_fit_window_pages_all_models.py
--run-slow -k "case0"`. Fix: an emtk-only probe that loads `science-<case>.cs.pto` (the producer
`test.project.scientific_catalogue_probe` still works), builds each plot spec's page and checks
`emtk_page.page_body(page)` draws and lists `panel_items` -- no Qt main window needed now. Until
then the per-page guards are `test/gui/test_native_fit_pages.py` and the page tests per model.

## H2MM adds a sub-microsecond state on simulated single-species bursts (found 2026-11-16)

status: open — in tttrlib: the cause is found and a repair is ready; it waits for the owner because two old tests demand the fault.

`burst_h2mm.core.analysis.analyze` (BIC, one to four states) on 160 simulated bursts of ONE static species took two or four
states in 4 of 8 samples. The log-likelihood of such a fit is 5000 to 10 600 too high. Two and three species are found
right in 8 of 8 samples each.

Cause: `HMM::forward_burst` of tttrlib leaves a photon that no state emits out of the sum, with the rest of its burst. The
accelerated fit sets negative probabilities to 0, gets such a model, and takes it for a better one. Up to 76 of 160 bursts
are then impossible. The plain EM has no such fits.

What to do: compare with ICL, which took one state in all 8 samples, and do not trust a state that lives 1 to 100 ticks.
In Python, `HMM.gamma(model)[1]` counts the photons of impossible bursts and must be 0; `accelerate=False` avoids them.

**Where to pick this up.** The repair with its tests is a patch for tttrlib (minus infinity instead of leaving photons
out). tttrlib's `prototype/hmm/core.py` leaves out the same photons; it is not part of the library.

## tttrlib fit23 with soft BIFL and the Poisson objective depends on the fit before it (found 2026-11-05)

status: resolved 2026-11-05 — fixed in tttrlib (`b493a510d`, after a partial `887dc5aaa`). The xfail is
removed from `burst_mle_analysis/tests/test_fit_many_equivalence.py`.

**What was wrong.** It was more than the order in `fit()`. With soft BIFL and P+2S off, fit23
takes the exact-gradient path, and `decay23_cost` subtracted the soft-BIFL term as a constant
read from the thread_local `fit_signals.Bexpected`. `Bexpected = gamma * B` follows gamma, so
the gradient scored with whatever gamma the last objective call, or the previous burst on that
thread, had left, and it had no gamma derivative of the term. The same audit found two more
leaks, fixed in the same commit:

- **fit25 with soft BIFL** used `log(Bexpected)` taken before any gamma was set. That was the
  previous fit's final gamma, and gamma 0 (the term off) for a thread's first fit.
- **fit26** normalised the problem's IRF and background in place, so later rows of a batch
  renormalised them by an ulp each.

**Measured** on DNA13bp_3 (21 808 bursts × 3 detectors = 65 424 rows), with `run_batch`
(Python fit path) compared row by row against 1 thread:

| Option | 4 threads before → after | 8 threads before → after | shuffled order before → after |
|---|---:|---:|---:|
| soft BIFL, P+2S off (fit23) | 95 → 0 | 88 → 0 | 13 356 → 0 |
| fit25, soft BIFL | 802 → 0 | 754 → 0 | 25 491 → 0 |
| default; soft BIFL with P+2S on | 0 → 0 | 0 → 0 | 0 → 0 |

The fix changes the soft-BIFL results themselves: 29 831 rows (fit23) and 27 140 rows (fit25)
against the 1-thread result from before. Those results had depended on fit history. The
soft-BIFL fit23 batch is ~20 % slower at 1 thread (125 → 149 s), since the corrected gradient
takes more iterations.

**Re-derive** on home with `~/bp/fitorder.py OUT.pkl WORKERS [shuffle]` (a copy of
`perf_bench/mlefm/equiv_real.py` with thread count, burst shuffling and un-shuffling) and
`~/bp/compare2.py A B`. The identity column `First File` must be left out of the comparison: it
names each run's own work directory. The guard is tttrlib's
`test/python/decayfit/test_mle_order_independence.py`.

## `from_setup` reads `tttr_reading.micro_time_resolution` as ns; the setup editor writes ps (found 2026-10-29)

status: resolved 2026-10-29 — tttrlib e44ba1f23 (`from_setup` reads ps, with
`micro_time_resolution_unit` for ns/s), then 2634e77b7 (the reading lives in `ChannelSetup.py`,
`setup_micro_time_resolution`); Record's stand-in copy of the analyzer was deleted (ef1833c40). Was: owner: tttrlib streaming (`modules/streaming/include/Streaming.i:367`) and the
Record stand-in `chisurf/plugins/core/acq/live/analyzer.py` (`from_setup`), which copies it.
When `micro_time_resolution` is not passed, both multiply the setup's value by 1e-9, while the
setup editor (`core/setup_channel_definition.read_tttr`) stores picoseconds (`* 1e12`): a 50 ps
setup becomes 50 ns channels. Record always passes the device resolution, so the live run is
unaffected; the window check (`chisurf.core.fluorescence.excitation.setup_window_resolution_s`)
reads ps. Fix in tttrlib (ps, as the editor writes) and mirror it in the stand-in.

## Tools that apply setup windows as raw channels ignore the setup's channel width (found 2026-10-29)

status: open — each tool named below; it matters only when the setup was made with another channel width than the file has.

Owner: each tool. Count rate (`tttr_count_rate_analysis`), the image browser,
burst selection, BID→Analysis and burst fusion apply `windows` / `micro_time_ranges` as channel
numbers of the measurement whatever `tttr_reading.micro_time_resolution` says; only Record
converts (`convert_setup_windows`). Their pre-flight therefore checks the ranges unconverted (what
is really counted) and *Use detected windows* writes the data's channel width. Converting in the
tools would make a 50 ps setup work on 32 ps data without a prompt -- a behaviour change, not done.

## `TTTRMask.select_microtime_ranges` dropped the first channel of every range (found 2026-10-29)

status: resolved 2026-10-29 — tttrlib 2634e77b7: ranges were open at both ends (`(2, 5)` kept 3,
4); half-open now (2, 3, 4). Callers whose counts move by one channel at a range start: burst
selection's photon filter (`api/selection.py`), the FCS correlator (`correlator_model.py`,
`filter_model.py`).

## Agent's distance-distribution fit is only validated on cw data: PIE window truncation unmeasured (found 2026-10-25)

status: resolved 2026-10-25 — validated on simulated PIE (`test/agent/test_pie_chain.py`): detection with
alternation roles, the S gate (which measurably removes the acceptor-only molecules an E-only gate
wrongly keeps: 90 → 77 bursts on the suite scenario), the S-selected sub-ensemble decay, and the
distance-distribution fit recover the simulation truth within the test's ±20 % band (fitted
40.8 A vs 43.29 A at E = 0.75, R0 = 52 A; cw reaches 42.9–44.7 A). The remaining ~6 % PIE bias is the
donor micro-time window truncating the decay under an un-convolved amplitude model — small, understood,
and now measured; tightening it (window-aware or IRF-convolved fit on the gated stream) is a modelling
refinement, not an open defect. Correction factors are exercised too: partial factor dicts default to
neutrals with all four reported (`factors_used`), and PIE auto-calibration fills them from the
measurement. The pipeline-scripting leg (`run_python` over the plugin/core APIs) is pinned by the same
suite; an MCP exposure of the plugin APIs is a candidate follow-up sharing the agent's tool registry.

## Fitting a distance distribution with the width held biases the mean distance (found 2026-10-25)

status: resolved 2026-10-25 — `build_fret_fit`/`fit_fret_model` accept `fit_sigma` (and
`sigma_bounds`), and the agent tool `fit_distance_distribution` defaults to the fitted width and
reports `width_mode`. The model sees the FRET rate averaged over the distance distribution, which is
steeper than the rate at the mean: with the width held at 5 A the simulated E = 0.75 species came
out as E_fit = 0.836 / R = 39.7 A; freeing the width puts the mean at 42.9–44.7 A (truth 43.29).
Held-width fits remain available and are what the GUI's current default does — the bias belongs to
that mode, not to the model. Measured again 2026-10-26 after the fitter iterates to convergence (it used to
stop after one free pass): on the PIE scenario of `test/agent/test_pie_chain.py` the held-width (6 A) mean
distance converges to 32.45 A (one pass had stopped at 38.44 A, lower chi2 now), while the fitted width
gives 39.96 A (sigma 4.3 A) either way — the stopped fit had been hiding part of the bias.

## LLTF fits are not reproducible: random starting values are unseeded (found 2026-10-02)

status: resolved 2026-10-24 — the fitter derives a per-fit RNG from `randomize_initial_values.seed` (default 0,
fixed = repeatable; `None` = fresh), the setting is declared in `lifetime_settings.yml`, and
`test/core/test_lltf_reproducible_starts.py` pins it: the same seed repeats the fit exactly (lifetimes and
chi-square to 1e-12), a different seed changes the start.

**Measured** in the lltf upgrade: two runs of the same command on the shipped example (`5-44_D0.dat`, `IRF_D0.dat`,
`config.yml`) gave τ = 3.9659 / 1.4465 / 0.1449 ns and 3.9673 / 1.4585 / 0.1477 ns. With
`lifetime_fit_parameter.randomize_initial_values.enabled` (on in the example config, always on in the component scan)
`lltf/core/fitter.py` draws starting lifetimes and amplitudes from Python's `random` without a seed. The parity tests
compare the commands the two hosts build and check one fit with tolerances for this reason. *Not fixed here:* a
`random_seed` setting (default fixed, so a run is repeatable) belongs in the fitter and its settings file, with a
reproducibility test; guide 76 lists it under Known defects.

## Pre-existing failures found during the plugin-manager rebuild (open) — both fixed 2026-09-03

status: resolved 2026-10-24 — verdict sweep: the entry's own body marks both defects FIXED 2026-09-03 and their suites are green at HEAD; nothing open remains.

**Found 2026-08-20.** None were caused by that change; each was checked against
the working tree's own state before the rewrite began.

- ✅ **FIXED 2026-09-03**
  `test/test_ui_schemas.py::test_the_written_schemas_match_the_generator` —
  the schema work flagged as uncommitted in August has long since landed; the
  written schemas under `chisurf/core/dataspec/schemas/` had simply drifted
  from the generator again. Regenerated with
  `python -m chisurf.core.dataspec.schema` (`guide.schema.json` +16 lines,
  `view.schema.json` +243). The whole file: 325 passed.
- ✅ **FIXED 2026-09-03**
  `test/test_plugin_help_guide_seam.py::test_every_gui_plugin_has_help_and_guide`
  — the six unlisted GUI plugins (`mfd_prepare`, `plot_settings`,
  `tttr_to_pto`, `filetools`, `lumis_quest`, `ninja_adventure`) now ship
  `help.md` and `guide.json` beside their GUI modules, written against what
  each tool actually does; no code change was involved, exactly as the seam
  promised. Whole file: 121 passed, 20 skipped. The allow-list was not
  touched.

## Two server/schema tests red at HEAD, outside their owners' lanes (found 2026-10-11)

status: resolved 2026-10-24 — verdict sweep: test/server/test_rpc_edge_cases.py and the schema suites are green at HEAD (21/9 passed re-run). — seen while verifying W9 S2 (not caused by it; reproduced at HEAD in a clean worktree).

* `test/server/test_rpc_edge_cases.py::TestInfNanEdgeCases` (inf and nan) expect `dataset.load` to accept
  non-finite `curve_data` and sanitise it to `None` on read; the cached-dataset validation added in `0d8f234b4`
  rejects it ("cached arrays must be finite numeric vectors"). One of the two contracts has to go; the owner of
  dataset import decides which.
* `test/test_ui_schemas.py::test_the_written_schemas_match_the_generator`: the shipped view schema differs from
  `python -m chisurf.core.dataspec.schema` in the `native_group` definition, which is generated from the installed
  emtk's section keys. Regenerate once the emtk pin and the installed emtk agree (see the
  [Qt retirement ledger](../subsystems/qt-retirement.md) item 12).

## `test_prd_mentions` is red on two files that belong to another session

status: resolved 2026-10-24 — verdict sweep: test_prd_mentions green at HEAD after the 2026-10-24 source fixes (no source names a PRD).

**2026-08-10.** `test/test_prd_mentions.py` fails on files that name a PRD in
shipped source (the `mfd_prepare` files this entry originally listed were
cleaned **2026-08-15**, commit `e7f9a3835`):

```
chisurf/gui/chiplot/backends/__init__.py
chisurf/gui/chiplot/backends/opengl/__init__.py
```

All are **untracked** — they are new files from other sessions' in-flight
work in the shared tree, so editing them would collide with whoever is writing
them. The fix is one line each (point at the OKF concept that owns the area, or
drop the reference) and belongs to the session that lands those files.

Not to be confused with a regression from the tool-window migration: that pass
*removed* a file from the allowlist (`chisurf_dock_tool.py`, 154 → 153 entries)
and added none.

## An in-flight rename left `test_an_ambiguous_model_name_asks_for_the_full_one` red

status: resolved 2026-10-24 — verdict sweep: test/agent/test_tools.py is green (agent lane 549 passed).

**2026-08-06.** `test/agent/test_tools.py` fails in the working tree, and it is
not this change: another instance is renaming the TCSPC model from
`"Lifetime (new)"` to `"Lifetime"` and applied the rename mechanically to the
ambiguity fixture, which turned a prefix-only case into an exact-match one.
With the registry `["Lifetime", "Lifetime mixer"]`, asking for `"Lifetime"` is
not ambiguous — `resolve_model_name` finds an exact match and returns it, which
is the documented and correct precedence. The test is the defect, not the code:
the fixture needs a registry where no exact match exists (`["Lifetime ",
"Lifetime mixer"]`, as it effectively was before). Left alone here because the
file has another instance's uncommitted edits in it.

## Four repository guard tests are red, none from the change that found them

status: resolved 2026-10-24 — verdict sweep: all four suites (plugin_dependencies, ui_schemas, prd_mentions, pyqtgraph_seam) green at HEAD.

**Measured 2026-09-17** (ebFRET port session, arm64 env,
`pytest test/test_plugin_dependencies.py test/test_ui_schemas.py
test/test_prd_mentions.py test/test_pyqtgraph_seam.py`), all in areas other
sessions had open at the time, so recorded rather than edited under them:
`test_no_stale_declarations` — `burst_2cde.requires['burst_bva']` is declared
and unused; `test_a_view_spec_follows_the_scheme[modules/ndxplorer/ndxplorer/ui/vizrank.view.json]`
— the VizRank panel spec (in progress in the ndX session);
`test_no_new_prd_mentions_in_source` — `chisurf/gui/chiplot/backends/__init__.py`,
`chisurf/gui/chiplot/backends/emtk_backend.py`,
`chisurf/plugins/chimol/test/test_keybindings.py` name a PRD;
`test_native_allowlist_has_no_stale_entries` — three files left
`test/chiplot_native_allowlist.txt` behind (`fcs_saturation_calc/tests/test_gui.py`,
`mmfdb_admin/test/test_optical_components.py`,
`fcs_filter_calculator/test/test_widgets.py`). **Blocks:** nothing at run
time; each keeps its guard from catching the next regression of its kind. Each
is a one-line fix by whoever owns the file.

## Two guard tests red on 2026-09-28, from uncommitted native-port files

status: resolved 2026-10-24 — verdict sweep: test_forbidden_communication.py green (28 passed) and the guard families green at HEAD.

Measured in the arm64 env while switching ndX to the emtk app:
`test/test_forbidden_communication.py` (17 files over their count, all in the
uncommitted native emtk ports: `*/gui/app.py`, `*/test/test_native.py`,
`calculator/native_form.py`, `autoform/sections/{builtin,parameter_table}.py`)
and `test/test_prd_mentions.py::test_prd_mention_allowlist_has_no_stale_entries`
(`calculator/kappa2_dist/gui/tool.py`,
`tttr/tttr_time_windows/tests/test_construction_smoke.py` no longer name a
PRD). Not edited under their owners. **Blocks:** nothing at run time.

## 20 file types in `chisurf/` are missing from an installed distribution

status: resolved 2026-10-24 — verdict sweep: test_package_data_covers_shipped_files.py green (754 schema/package checks passed); shipped-file coverage is guarded.

**Found 2026-08-10** while adding `*.wgsl` for the chigame shader, which had the
same defect and would have shipped broken.

`[tool.setuptools.package-data]` is an allow-list of globs. Any extension not in
it is **not copied into an installed copy**, and nothing warns: the package keeps
working from a source checkout, so the failure only ever appears for someone who
installed it.

The ones that matter, because shipped code loads them at runtime:

* **`.ico`, `.icns`, `.bmp`, `.qrc`** — GUI icons and the Qt resource manifest;
* **`.ini`, `.yml`** — device configuration (the PicoQuant TCSPC device files)
  and plugin example configuration;
* **`.xlsx`, `.xlsm`, `.gnumeric`** — the potential-energy databases under
  `core/structure/potential/database/`;
* **`.c`, `.cpp`, `.h`** — the bundled AV kernel sources.

The rest (`.dcd`, `.pdb`, `.pml`, `.pdf`, `.pdat`, `.mti`, `.spc`, `.rmf3`,
`.bur`) are fixtures and reference material, so they matter less — but the sweep
does not distinguish, and neither does an install.

**Not fixed here** because the correct pattern differs per family: some want a
package-data glob, some belong in a fixture directory that is not installed at
all, and the `.qrc`/icon set may want compiling rather than copying. Deciding
that is a packaging change, not a side effect of adding a shader.

**Guarded**: `test/test_package_data_covers_shipped_files.py` holds these as a
**shrinking** `KNOWN_UNCOVERED` list and fails on any *newly* uncovered type, so
this cannot grow silently. A companion test fails when an entry becomes stale.
The fix for each is to add a pattern to `pyproject.toml` and strike the line.

## Test suite: what is still red after the 2026-08-04 sweep

status: resolved 2026-10-24 — superseded by the 2026-10-24 verdict sweep (114 known-issue suite files re-derived one file per process; every recorded red is green or its object removed).

**Where to pick this up.** The suite was run **one directory (and, for
`test/gui`, one file) per pytest process**, because a directory-wide run dies
with SIGBUS/SIGSEGV partway through and takes the failure summary — and every
later file — with it. Re-derive with the scripts kept in the session scratchpad
pattern: `python -m pytest <target> -q --tb=no -rf` per target, recording the
return code, and treat `rc=139`/`rc=134` as "this file crashed, its failures are
unknown", not as "one failure".

**Trap in taking the measurement**: run inside the **activated** `arm64` conda
env (`conda activate arm64`), not merely with its interpreter path. With the
base env activated, PIL binds to base's `libz-ng` and any test that shells out
(`test/scripts/test_scripts.py`) fails with `Symbol not found: _zng_deflateInit2`
— a harness artifact that looks exactly like a code defect. Those two script
tests pass when the env is activated properly.

**Blocked as of 2026-08-04**: `import tttrlib` fails in the `arm64` env. The
package was rebuilt as a **directory** (`site-packages/tttrlib/`, holding its own
`_tttrlib*.so` and the split `libtttrlib_*.dylib`), while the env still carries
the two symlinks of the old single-module layout — `tttrlib.py` and a top-level
`_tttrlib*.so` — both now dangling. Repair by replacing them with one link to the
package directory:

```bash
SP=$CONDA_PREFIX/lib/python3.12/site-packages          # with arm64 activated
P=~/Library/Caches/rattler/cache/envs/chisurf-*/envs/default/lib/python3.12/site-packages
rm "$SP/tttrlib.py" "$SP/_tttrlib.cpython-312-darwin.so"   # both dangle; nothing is lost
ln -s "$P/tttrlib" "$SP/tttrlib"
```

Until then every test importing `tttrlib` errors **at collection**, which
`pytest -q --tb=no` reports only as ``1 error during collection`` with no cause
— re-run the target without `--tb=no` before believing any `rc=2`.

### `test/gui` — 30 failures across 22 files, plus 5 crashes

Five files crash rather than fail, so their contents are unmeasured:
`test_gui_plots.py` (139), `test_lineplot.py` (139), `test_widgets.py` (139),
`test_gui_tool_fret_line.py` (134), `test_region_editor.py` (134). One cause of
the 139s is fixed — `get_app()` built a **second `QApplication`** per process —
and `test_gui_plots.py` gets past it, so re-measure these five first; what
remains after that is a different fault.

The rest, grouped by what they look like rather than by file:

* **Stale test doubles** — the same class already fixed in five other files: a
  widget attribute that has moved (`new_detector_le`, `load_detector_setups`),
  a value that is now read from a model rather than the Designer widget, a
  fixture whose data shape predates the loader. `test_gui_tool_pdb2label.py`
  (3, `AttributeError`), `test_init_chisurf_onboarding_wizard_import.py` /
  `test_wizard.py` (the same test, in two files), `test_updater_*.py` (2).
* **Numeric disagreement** — `test_gui_tool_kappa2dist.py` (2) and
  `test_gui_tools.py::test_kappa2_calculation_*` are the *same two* assertions
  in two files, both `assert 0.1 == 0.0`; likewise
  `test_gui_tool_tttr_histogram.py::test_load_data` and
  `test_gui_tools.py::test_histogram_load_data` (`assert 0 == 1`). Fixing the
  pair fixes four entries. **Note the duplication**: `test_gui_tools.py` looks
  like a rewritten copy of the three `test_gui_tool_*.py` files, and
  `test_info_json_uppercase.py` was a byte-level subset of `test_info_json.py`
  (deleted). Check for a duplicate before debugging anything here.
* **`test_rate_matrix.py` (4) — diagnosed, deliberately not fixed.** Each cell
  of the grid is now a container `QWidget` holding a *fix checkbox plus* the
  spin box, with the spin boxes kept in `RateMatrixSection._spins[(i, j)]`; the
  tests still call `table.cellWidget(i, j).setValue(...)`, from when the cell
  *was* the spin box, and get `'QWidget' object has no attribute 'setValue'`.
  Left alone because `chisurf/gui/autoform/sections/rate_matrix_section.py` had
  **uncommitted changes from another instance** while this was measured — the
  tests belong to whoever is changing that widget. Port them through `_spins`,
  not through `cellWidget`.
* **Widget behaviour** — `test_proteinmc_mdl.py` (3),
  `test_parameter_prior_widget.py`,
  ~~`test_parameter_table_actions.py`~~ (fixed 2026-08-05: the test asserted, as
  its *precondition*, the very warning that
  `FittingParameterGroup.finalize` had deliberately stopped emitting — a
  parameter without a controller is the ordinary case. Rewritten to assert
  silence in both halves),
  `test_image_section_axes.py`, `test_plot_construction.py`. These are the ones
  most likely to be *real* defects rather than stale tests, and the rate-matrix
  four are the biggest single cluster.

`rc=5` (`test_save_button.py`, `test_style.py`, `test_gui_chisurf_tcspc.py`,
`test/repro/`) means **no tests collected** — empty or fully skipped, not a
failure.

### A parameter that starts exactly on its bound cannot move

Not a test failure but the reason one "fix" was reverted, and worth knowing
before bounding anything. `leastsqbound` maps a bounded parameter through
`sin` (two-sided) or `sqrt(x**2 + 1)` (one-sided); both are **quadratically
flat** where they meet the bound, so a parameter sitting *on* its bound has a
derivative of zero with respect to the coordinate MINPACK varies. Its Jacobian
column comes back empty however strongly the residuals depend on it: at
MINPACK's default `1e-3` internal step, a background bounded at `bg >= 0` and
started at `0` moves by **5e-7**.

Nudging the start inward was tried and reverted. The offset has to be ~0.1 in
internal coordinates to give a usable derivative, and for a two-sided bound that
is 0.25% of the *whole box* — for a rate bounded at `(0, 1e9)` it starts the fit
at 2.5 million, which broke three PDA rate tests
(`test_pda2c_time_binned.py` x2, `test_pda3c_rates.py`). A scale-aware offset
small enough to be safe is too small to help. Any real fix has to change the
*transform* (or use an optimiser with genuine box constraints), not the start.

## Microscopy parity: two native tests red on 2026-10-12, independent of the Qt-host port

status: resolved 2026-10-24 — item 1 was already resolved 2026-10-13 (the test was wrong); item 2's img_flow parity file was removed in the native-lane reorganization and the successor native microscopy suites are green (rics closed-loop 11 passed). — item 1 resolved 2026-10-13: the test was wrong. It read the rects from a `RecordingPainter` frame, whose synthetic 20 px rows put Fit model at y=632. The window's real metrics (17 px rows, the driver's `MetricPainter`) put it at y=548..565, inside 600, and the 800x600 render shows it. The test now measures with the driver. Item 2 (img_flow) stays open.

**Found 2026-10-12** while porting the microscopy tests' Qt-host drop to the native host (the drop tests
pass; these fail alone, with the port's hunks not involved).

1. `img_pixel_mle/test/test_emtk_img_pixel_mle_parity.py::test_layout_empty_and_populated_has_no_clipped_or_overlapping_text[800x600]`:
   `fit_model is cut off at the bottom: (6.0, 632.0, 279.0, 20.0)` from `test/gui/emtk_layout_checks.py`. The
   1200x800 case passes; the settings column at 600 px high no longer scrolls or fits the Fit-model row. Re-derive
   with `-k layout_empty`.
2. `img_flow/test/test_emtk_img_flow_parity.py::test_the_actions_and_the_form_are_greyed_while_a_worker_runs`:
   deterministic (2/2 alone). The status already reads "flow.tif: 80 frames of 48x48 ... Ready." when the test
   clicks the *method* combo, so the opened list is drawn: the 48x48 test stack loads before the click, and the
   test's `assert app.job.busy` holds only for the first frame. The test needs a worker that cannot finish (a
   blocked open), not a faster product; the app's greying itself is not shown to be broken.

---

## Two GUI test failures that predate the vector-parameter commits (test fixes 2026-09-24)

status: resolved 2026-10-24 — object removed with S6: both Qt-era test files are gone; the Qt GUI they drove no longer exists.

**Measured 2026-09-24** (arm64 env, `QT_QPA_PLATFORM=offscreen`), identically
at HEAD, at `5b1a33b3e` and at `66b02a057` (before any vector-parameter
commit, run from a detached worktree with `PYTHONPATH=<worktree>`). Neither
file nor the code they drive changed across those commits. Both are fixed in
test code; the two library-side causes are still there.

**`test/gui/test_parameter_linking.py`**, two faults:

- *Symptom 1:* run from anywhere but the repo root, 4 of 5 tests fail
  (`assert 0 == 2` on `len(cs.fits)`, then `IndexError`). *Cause:* datasets
  were loaded from `./test/data/...`, relative to the cwd, and
  `cs.macros.add_dataset` skips a missing file without raising.
  *Fixed:* the path is built from the file's `TOPDIR`.
- *Symptom 2:* from the repo root all 5 pass, then the process dies with
  `Segmentation fault` (exit 139). It reproduced in 3 of 4 runs, and in 3 of 3
  at `66b02a057`. The faulthandler dump puts a `chisurf/server/transport/zmq.py`
  `serve_forever` poll thread first, but that thread is only a bystander. The
  crashing thread is the main one, at `_pytest/runner.py:150`
  (`item.funcargs = None`). lldb shows `dealloc_QApplication ->
  sip_api_visit_wrappers -> cleanup_qobject -> sip_api_get_address`
  (EXC_BAD_ACCESS). *Cause, two parts:* (1) `chisurf.gui.get_app()` keeps no
  reference to the QApplication it creates. The only other holder is the
  `_run_startup_auth` closure passed to `QTimer.singleShot(0, ...)`, and that
  is released once the timer fires. So the module fixture's return value was
  the last reference, and pytest freed the QApplication after the last test.
  (2) Every `_setup()` runs `fit.close_all`, which retires windows with
  `deleteLater()`, and no event loop runs to carry those out. Whenever PyQt
  next walks its wrappers, it reaches a stale one and crashes: in
  `dealloc_QApplication`, or, once the app is pinned, in QtCore's
  `cleanup_on_exit` at interpreter shutdown. The shutdown crash reproduces
  without pytest: run the five test bodies in a plain script and it exits 139.
  Delivering `QEvent.DeferredDelete` before exit makes it exit 0.
  *Fixed in the test:* a module global pins the app, and the module fixture's
  teardown runs `fit.close_all` and flushes deferred deletes. It then passed
  with exit 0 in 4 of 4 runs (3 from the root, 1 from `/tmp`). *Fix idea in the
  library:* `get_app` should keep the QApplication in a module global. Any
  headless caller of `fit.close_all` must process `DeferredDelete` before
  exiting.

**`test/gui/test_auto_model_widget.py::test_curve_input_widget_renders_and_dispatches`**
(order-dependent):

- *Symptom:* it passes alone, in its own file and in the natural `test/gui`
  order. It fails with `StopIteration` (no `model.change_irf` was dispatched)
  when any test that sets `cs.fits = [fit]` runs before it. The smallest
  reproduction is `pytest test/gui/test_parameter_table_actions.py::test_context_menu_offers_link_and_unlink
  test/gui/test_auto_model_widget.py::test_curve_input_widget_renders_and_dispatches`.
  `test_parameter_prior_widget.py` has the same effect.
- *Cause:* `test_parameter_table_actions.py` (fixture `params`) and
  `test_parameter_prior_widget.py` (`param` and one test body) rebound
  `chisurf.fits` to a list holding a bare `Fit`, and never restored it. The
  curve-input widget's `_own_fit_index` (`chisurf/gui/autoform/sections/builtin.py`,
  four copies) wraps its whole loop in one `try`. `fit in list(fg)` raises
  `TypeError` on the non-iterable bare `Fit`, and the method returns `-1`
  ("not registered") without ever reaching the test's fit, so nothing is
  dispatched. In the app, `cs.fits` holds FitGroups, so this only bites tests.
- *Fixed in the tests:* the victim fixture `registered_lifetime_model` and
  the two polluters now use `monkeypatch.setattr(cs, "fits", [...])`.
  *Fix idea in the library:* skip a non-iterable entry inside the loop instead
  of abandoning the search.

Also seen, not investigated: in a full `pytest test/gui -x` run,
`test_dialogs_and_progress.py::test_confirm_declines_by_default` fails, and
the process exits 139 after the summary. The earlier entry on `test/gui`
contamination below lists the first; the second may be the same stale-wrapper
crash at exit.

## Two `ParameterGroupTable*` GUI tests fail headless, unrelated to anything they test

status: resolved 2026-10-24 — object removed with S6: both Qt-era files (paired_table_layout, parameter_table_wheel) are gone with the Qt retirement.

**2026-08-07.** `test/gui/test_paired_table_layout.py::test_the_list_style_stacks_a_wide_component`
and `test/gui/test_parameter_table_wheel.py::test_a_long_table_can_still_be_scrolled`
fail deterministically under `QT_QPA_PLATFORM=offscreen`, both against a
`QtWarningMsg: This plugin does not support propagateSizeHints()` warning —
the first as a row-count mismatch after a delete (`4` instead of `2`), the
second as a scrollbar that never gains a range (`0 > 0`). Both look like the
offscreen platform plugin not computing real widget/viewport geometry, not a
behavioural regression: `chisurf/gui/autoform/sections/parameter_table.py`
(the module both tests exercise) imports only
`chisurf.gui.widgets.chitable.delegates`, which has no import of
`chitable.source` or `chitable.filters` at all — verified by grep, not by
reverting anything, since the working tree is shared with other sessions.
Found incidentally while checking chitable's own test suite for regressions
after removing chitable's module-level pandas import; not investigated
further because neither file was touched.

## `test/gui/test_chiplot.py` segfaults in the shared working tree, and not from chiplot

status: resolved 2026-10-24 — object removed with S6: the Qt-era chiplot GUI test is gone; the surviving API lane (test_chiplot_api) is green (49 passed).

**Found 2026-08-10** while landing the WebGPU plot backend. `pytest
test/gui/test_chiplot.py` reports **56 passed** and then dies with
`Fatal Python error: Segmentation fault` during garbage collection, inside a
pyqtgraph `ViewBox` weakref lambda or an `InfiniteLine.boundingRect`. Rate in
the working tree: **5–8 of 8 runs**.

**It is not the chiplot changes.** A clean `git worktree` at HEAD carrying the
*entire* WebGPU backend, its 31 tests, the pyqtgraph SI-prefix and legend fixes,
and every uncommitted chiplot source edit (`canvas.py`, `handles.py`,
`backends/base.py`, `backends/pyqtgraph_backend.py`) runs the four chiplot-related
suites **0 crashes in 8 runs**. Adding the working tree's `chisurf/gui/__init__.py`
and settings edits on top: still 0 in 6. The trigger is one of the other several
dozen files another agent instance has in flight, and it was not found.

**The trap, which cost most of a session.** The crash is a *latent* pyqtgraph
teardown defect — abandoned panels whose finalizers touch Qt objects C++ has
already deleted — so it fires inside **whatever happens to allocate next**, and
the traceback names that caller. It pointed at the WebGPU driver's cffi
initialisation, then at a legend, then at an axis. Each looked like a specific
bug in the code being written. Two rules follow:

* **Never add a `gc.collect()` to "fix" it.** Doing so converts a probabilistic
  crash into a deterministic one at the collect site, and the new site looks
  even more like the culprit.
* **Bisect in a clean worktree, not by editing the shared tree.** Six A/B
  measurements at 6–8 runs each were run against a baseline that was already
  crashing, so every one of them was noise. The clean-worktree comparison
  settled it in two runs.

Whoever owns the in-flight change should re-measure; until then, run
`test/gui/test_chiplot.py` in its own pytest invocation.

## Native TCSPC visual-test teardown/restart (2026-10-03)

status: resolved 2026-10-24 — object removed with S6: the Qt-host visual round-trip lane no longer exists (its successor collects nothing); the crash left with it.

The standalone FitWindow visual round-trip followed by Main construction in the
same offscreen process exits 139 in `qapp.processEvents()` before the second test
has made any persistence calls. A scratch baseline probe that only constructed,
closed and repainted the native windows (no capture, save or restore anywhere)
reported **2 passed**, then exited 138 during interpreter teardown. This confirms
an independent native-host lifetime problem, not a scientific serializer failure;
the precise Qt/BFF teardown cause is not yet established. Evidence:
`chisurf-project-visual-crash.log`, `chisurf-native-host-baseline.log` and
`chisurf-native-host-baseline-test.py` under the Hermes scratch directory.

`test/gui/test_tcspc_project_visual_roundtrip.py` runs each complete GUI startup
in a fresh subprocess and asserts the child's exit status and all scientific,
window/model-plot assertions. Neither scenario is skipped or xfailed. Keep these
startup scenarios isolated until native-host teardown is independently fixed;
do not weaken project round-trip assertions to mask the issue.

## LLTF was never battle-tested: validation campaign against tttrlib simulated decays (owner 2026-10-24)

status: open — the owner's campaign; the component test, the start values and the Poisson noise model are done, the rest of the matrix is not.

Owner directive 2026-10-24 ("lltf must improve — it was never battle tested; now it can be tested
with tttrlib improved sim capability"). Campaign slice 1 LANDED 2026-10-24: parameter recovery on the fitter's own
forward model — mono/bi/tri spectra over three noise seeds, worst rel-τ 0.3 % (separated) to 5.5 % (τ 1.0 vs 2.0 ns),
guard `test/core/test_lltf_recovery.py`, record `okf/references/lltf-recovery.md`. Still open: photon-level truth from
tttrlib Sim*, fret_check SCENARIOS, VV/VH anisotropy recovery, IRF-mismatch bias, low-count regimes.

## Licence audit leftovers: IMP.swarm provenance, Photonscore attribution, LGPL source offer (found 2026-10-20, branch `mcts-native-baseline`)

status: resolved 2026-10-24 — owner re-confirmed all three: IMP.swarm is MIT (self-developed, different domain from Cecil;
nothing derived), the Photonscore reader is a reverse-engineered file format with upstream attribution in tttrlib, the
LGPL source offer ships the sdist beside the installer. No open item remains.

- **Measure.** `pytest test/test_stack_licences.py` holds every stack repository's pyproject and recipe
  to the table in `docs/licensing.md` (green 2026-10-20); the items below are what the audit found and
  did not settle because each needs an owner decision, not an edit. Re-sweep a repository with
  `git ls-files | xargs grep -IlE 'GPL|General Public|MPL-2|Mozilla Public|CeCILL'` (skip `junk/`,
  lock files, `.ipynb`).
- **IMP.swarm licence — withdrawn 2026-10-20 (owner).** IMP.swarm is MIT and part of imp-tricks; the
  "licensed under CeCILL v2" line in its docs was wrong. It is self-developed, inspired by the iDynoMiCS-2
  model, with no code copied. The CeCILL split was reverted (imp-tricks `7d8ed87`); guard
  `tests/test_licence.py` in imp-tricks. [Licence concept](../subsystems/licence-mit.md) item 1.
- **tttrlib: Apache-2.0 attribution — resolved 2026-10-20, tttrlib `c43d77919`.** `PhotonscoreD7.h/.cpp`
  port photonscore/d7 (Apache-2.0, Copyright 2026 Photonscore GmbH) and alex1075/photonsfile (MIT,
  Copyright (c) 2026 Alex Hunt). Both files now carry the upstream notices and a "MODIFIED by the
  tttrlib developers" statement; tttrlib gains `NOTICE` and `licenses/{Apache-2.0,photonsfile-MIT}.txt`,
  shipped by `wheel.license-files` and the py/cli/r recipes' `license_file`. Guard:
  `test/python/misc/test_third_party_notices.py` (tttrlib).
- **LGPL source offer for the installer — resolved 2026-10-20.** Owner decision: "sdist beside
  installer". The installer build makes the sdist of the exact imp-bff version it bundles
  (`build_imp_bff_sdist`, `build_tools/build_installer.py`), NOTICE.txt names that file and says it is
  on the same release page, and `.github/workflows/pixi-ci.yml` uploads it with every installer.
  Guard: `test/test_release_workflow_contracts.py`. First tagged release still to be checked by eye —
  [licence concept](../subsystems/licence-mit.md) "Where to pick this up".
- **Rebuild artefacts carrying the old licence.** labelizer's `site/wheels/imp_bff-0.15.0a2…whl` (built
  2026-09-24) says `License: MPL-2.0` in METADATA; imp.bff `5bb2bf267` fixed the declaration, so the next
  wheel build is right. QuEst's web frontend pulls `sharp` with `@img/sharp-libvips-*` (LGPL-3.0-or-later)
  through Next.js; if the Next standalone build is ever distributed, it needs libvips' LGPL text beside it.

## A project no longer stores the live bff node graph (found 2026-10-10)

status: resolved 2026-10-24 — owner decision (PRD-154 item 5, option a): persist the live graph. `Project.save`
captures `IMP.bff.get_session()` into the typed `chisurf.graph-session` container entry (`session.jsonl`) on both
storage routes (`write_project(session_bytes=...)` and the archive route via `write_entries`); `Project.load`
installs the stored graph as the live session, replacing it. IMP.bff stays optional (no bff or an empty session
writes no entry); the bytes also ride on `Project.graph_session_bytes`. Guards:
`test/core/test_bff_session.py` (`test_live_graph_is_embedded_and_restored`, `test_storage_routes_carry_the_graph`,
`test_empty_session_writes_no_entry`, `test_restore_replaces_rather_than_merges`).

Since projects became `.cs.pto` containers holding the scientific snapshot, `Project.save` wrote `project.json`
plus resources and `Project.load` never read a graph session; nodes and free ports that no fit owns were lost on
save/load (the old `.csp` kept them in `session.jsonl`).

## The ALEX period spectrum runs at 2.6 samples per period

status: resolved 2026-10-20

**Measured 2026-09-08.** `detect_alex_period` bins the signed donor−acceptor
stream and takes the peak of its power spectrum. `bin_width` is chosen to make
the FFT fit in `max_bins`, so it grows with the **length** of the measurement
while the period it is looking for is a fixed hardware setting. On the 159 s
analysed span of the cal1 file that is `bin_width = 3027` against a period of
`8000` — **2.64 samples per period**, a hair above Nyquist. A longer recording,
or a shorter alternation period, crosses it: the line aliases and the detector
returns a confident wrong number.

**Tried and reverted:** binning finely over a short leading slice instead
(`coarse_span = max_bins × min_period//16`, ~524 cycles). It fixes the sampling
and makes the FFT 16× cheaper, and it **returns 78400 for a period of 8000** —
the spectral line's power grows with the number of cycles seen, so over half a
thousand cycles it loses to low-frequency drift. The long span is doing real
work; do not shorten it without replacing what it provides.

**The shape of a real fix** is two passes: a short fine-binned window to get the
order of magnitude, then a second spectrum binned at `P0/8` over a long span —
properly sampled *and* many cycles, both FFTs small. Not done here because a
first pass that is off by 10× (as the reverted attempt was) would pick a
`bin_width` that aliases the second, so it needs its own guard rather than a
straight substitution.

Not urgent: the integer scan that follows is what sets the final answer, and it
is now measured over the full record (see the log entry for 2026-09-08), so the
FFT only has to land within 2 %.

**Resolved 2026-10-20.** It crossed: the owner's 300 s BmrA ALEX `.sm`
(1.25 M photons, 12.5 ns clock, span 2.4e10) binned at **5722** — 1.4 samples per
period — the line aliased to 20107, the ±2 % integer scan returned 20189, the
channel assignment then found no alternation and the ALEX Suite refused the
file ("the detector ratio does not alternate ... spread 0.015"). Fix in
`detect_alex_period`: the alias is unfolded instead of avoided — every
`|n/bin_width ± 1/coarse|` inside the band is a candidate, each known to
`P²/record`, screened on a fifth of the survey photons by the fold modulation,
the best four scanned and the winner refined on every photon. The long span (and
so the line's strength) is kept. Real file: 8000, contrast 11805, 3.6 s (old
code: 4.1 s, wrong). Guard:
`alex_suite/tests/test_alternation.py::test_period_is_recovered_when_the_record_is_long_enough_to_alias`
(periods 8000 and 7993 over 3·10⁶ cycles; old code returns ~20000).

**Null edge closed 2026-10-20.** A boxcar bin that is a whole number of periods
wide integrates every cycle alike, so the line and all harmonics cancel exactly
(with `bin_width = 2·8000` the 8f2677d64 code returned **80**, contrast 20). The
spectrum is now taken at two widths, `w` and `round(w·φ)` (golden ratio), each
offers its aliases, the photons judge the union, and the reported contrast is
the larger of the two. Guard:
`test_period_is_recovered_when_the_bin_width_is_a_whole_number_of_periods`
(`max_bins` chosen so `bin_width == 2·PERIOD` exactly). Real file still 8000 /
11805, 3.9–4.2 s (screen window tightened to ±ceil(P²/record + ½)).

---

## Docs release gate: seven pages still block review-check (found 2026-10-20, branch `mcts-native-baseline`)

status: open — the review marks of the documentation; the present count is in `docs/guides/review_status.json`.

- **Measure.** `python -c "from chisurf.plugins.core.help.api import review; r=review.scan(); print(r.summary())"`
  gives 417 AI-reviewed, 6 stale, 1 unreviewed (426 tracked) after the 89-page pass of 2026-10-20. To see what
  changed on a stale page since its sign-off, find the commit whose `content_hash` equals the recorded
  `sha256` (`review.load_registry(dir)[rel].sha256`, walk `git log -- <page>`) and diff it to the tree; that is
  what the pass reviewed against the code.
- **Blocked:** `docs/guides/80_quenching_estimator.md`, `docs/reference/plugins/quenching_estimator.md` and
  `docs/reference/plugins/fcs_correlator.md` carry another writer's uncommitted edits (QuEst WP9; FCS
  provenance). 80's working-tree front matter does not parse (an unquoted `: ` in `description`), which is
  what fails `test/test_docs_okf.py`; the committed text parses. `docs/concepts/quenching_inference.md` is that
  writer's new page, never reviewed.
- **Blocked:** `docs/reference/{code,figures,tables}.md` are generated by `build_tools/docs/make_registers.py`
  from the working tree, so regenerating them now would publish the uncommitted text above. Regenerate and
  review them once those pages are committed.
- **Open:** `docs/guides/figures/fcs_native_bh132_filter.png` and `fcs_native_bh132_merger.png` are hand-driven
  (figures.yaml: "No script draws this image") and may still show the dissolved FCS hub's Tools rail; the
  correlator one was replaced by the scripted `fcs_toolbox_correlator.png`. `_grab_fcs_toolbox` must run from
  the repo root: its SPC path is relative and a missing file is listed but correlates nothing.
- **Open:** `chisurf/plugins/burst/burst_fcs_correlator/test/test_emtk_burst_fcs_clicks.py::test_the_database_button_opens_the_dataset_picker`
  errored once in a combined run of the guide tests (it passes alone; "MMFDB RPC failed" logged on a closed
  stream). Repeat in a full burst run before treating it as fixed.

## The Workspace manual page no longer matches what the shell draws (found 2026-10-20, branch `mcts-native-baseline`)

status: resolved 2026-10-20 — the placement is intended; the page, Fig.17 and its captions follow it, and
the page is AI-reviewed again.

- **Resolution.** Tools as tabs beside the *Workspace* tab is the owner's 2026-10-14 decision ("tools land
  in docks, workspace is also in dock, fitwindows land in workspace ... a special dock that cannot be
  closed"), implemented in 85a7306a8 (`TOOL_REGION = "center"`) and unchanged since; no emtk 0.1.25–0.1.27
  commit moved it. The page and the `qt-retirement` concept still said "right of the Workspace" because the
  concept's item 10 had lost the 10-14 text in merge 855e54604 (restored in e61f7caaa). The crop now
  follows the measured menu bar + ribbon height (`ManualShell.below_ribbon`, used by `manual_general.py`
  and `manual_fitting.py`); the three `main_mdi_*.png` were retaken. Retaking them showed the *Tabbed*
  figure with the Windows list still open: Escape went to the focused fit window's hosted surface and never
  reached the list in the shell's frame. Fixed in emtk `dde6f61` (`DockManager.handle_key` takes Escape for
  an open menu); guard `test_escape_closes_the_window_list_while_a_fit_window_has_the_keys`. The other
  figures cropped at y=120 (`main_datasets_*`, `main_analysis_dock`, `manual_scoring_range`, ...) still
  carry the old cut until retaken.

- **Measurement.** `PYTHONPATH=. python docs/guides/screenshots/manual_general.py mdi_tiled_and_tabbed`
  (scratch `CHISURF_SETTINGS_DIR`). Tools opened with `open_plugin` (Histogram-Microtime, FRET
  Calculator) now open as **tabs beside the Workspace tab** in the same panel, not as docks in a
  panel right of it; the page ("a tab of the panel right of the Workspace") and Fig.17's caption
  ("*Calculators* docked right") describe the old layout. The ribbon also grew (group captions), so
  the shot's fixed `crop=(0, 120, ...)` cuts off the left panel's tab row. Take an uncropped shot
  first (patch `ManualShell.save` to drop `crop`) to see the whole window.
- **Decide first** whether tool-beside-Workspace is the intended placement (emtk 0.1.26/0.1.27 dock
  changes, or the shell's open-tool area) or a regression; then fix the shell or the page, retake the
  three `main_mdi_*.png` (crop from the measured ribbon height, not 120), update the captions in the
  page and `docs/references/figures.yaml`, and only then `csc help review-set ... --ai`.
- **Done already.** The script opened the removed `calculators` hub; it now opens `fret_calculator`.
  The committed figures are still the pre-change ones (regenerated ones were not accepted).

## The chimol gate held every window it built; 22 failures from five causes (found 2026-10-20, branch `mcts-native-baseline`)

status: resolved 2026-10-20 — chimol `4b6a984`, `7c40dc0` and chisurf tests; except the IMP rebuild race, open below.

- **Leak.** Batch 4 (`chisurf/plugins/chimol[4/7]`) was stopped by the out-of-process watchdog
  (swap grew 3 GB while the tree passed 1 GB; RSS peaked at 1.4 GB). Walking forward from
  `sys.modules` to the leaked `ChimolApp` found three process-wide holders: the rendercanvas loop's
  queue of pending `toolkit._Timer` ticks (it cannot cancel, and nothing pumps it headless), the
  display-config update-listener list (bound methods, unregistered only on an explicit close), and
  `compute_dispatch.set_status` closing over the last gui. All three now hold weakly. Measure: after
  `test_lighting.py` alone, live `ChimolApp`s went 26 -> 0. Guardrail:
  `chisurf/plugins/chimol/test/test_windows_are_released.py`. Trap: `gc.get_referrers` BFS is
  O(heap) per step and never finishes; walk *forward* with `gc.get_referents` from `sys.modules` and
  the thread frames once, keeping a parent map.
- **Frame ceiling (3).** emtk `22fbd3d` made `DEFAULT_MAX_FPS` (64) mean "fit the screen"; chimol
  shipped 240 and passed it explicitly, so the fitting never ran. Default is 64 now, schema 23
  migrates an untouched 240; tests assert the fitted policy (never under 60, no frame per event).
- **Stale source pins (2).** `boot.js` spells the rAF continuation `call(methods.animating)` since
  emtk `6bb5f22`; the Qt host was retired in October. The tests now check the property (rAF callback
  consults `animating`; every discovered host package consumes the object registry, directly or via
  the host it subclasses) instead of a spelling or a fixed host list.
- **Shared demo cache (1).** The frozen-biofilm test found a copy generated by an earlier run in the
  persistent `CHIMOL_DEMO_CACHE`; it now points the cache at an empty tmp dir.
- **IMP rebuilt in place (16, open).** `test_t4l_network_demo.py` (13) and `test_tours.py` (3)
  failed with `_IMP_bff` missing symbols while `~/dev/imp/cmake-build-arm64` was being rebuilt
  (`IMP/bff/__init__.py` 10:09, `_IMP_bff.so` 10:18; again 10:47-10:49). All 65 pass once the
  build is consistent. Owner: whoever rebuilds IMP.bff — a build into the live tree races every
  concurrent test run; build to a side directory and swap, or run the gate after it.

## The burstwise sample the burstwise_import tests read was pruned from a scratch cache (found 2026-10-20, branch `mcts-native-baseline`)

status: resolved 2026-10-20 — the tests now read a committed synthetic sample,
`chisurf/plugins/burst/burstwise_import/tests/data/burstwise/burstwise_All 0.1066#60` (3 stems, ~60 kB:
zero-interleaved `.bur`/`.bg4`/`.br4` with trailing-tab headers and `First File`/`Last File` string
columns, `BIDs/*.ht3.bst`, `Info/Paris_info.txt`, an `.mti`), regenerated byte-identically by
`tests/data/make_burstwise_sample.py`. No skip remains; the CLI convert test also asserts the container
holds `bursts`, `mle_green`, `mle_red` with 6 de-interleaved rows each. The real folder was not found
anywhere on this machine, so the sample is synthetic: it pins the file contract, not real column
coverage. Seen while building it: the red MLE columns (`Tau (red)`, `2I*  (red)`, `gamma (red)`,
`r0 (red)`, `rho (red)`) are not in the dictionary and are reported unmapped. Original finding follows.

`chisurf/plugins/burst/burstwise_import/tests/test_surfaces.py` and `test_plugin.py` read the real legacy
sample at `~/.hermes/cache/scratch/burstwise_samples/burstwise_All 0.1066#60` (87 stems). That folder is a
pulled copy in an agent scratch cache which prunes itself (`.last_prune`); it is gone on this machine, so
`test_cli_scan_runs_on_sample` (the one test without the skip) failed the gate's burst chunk. All tests
reading it now share one `needs_sample` skip, which means the end-to-end import, scan and convert paths are
**not exercised at all** here. Measure: `ls "$HOME/.hermes/cache/scratch/burstwise_samples"`; the skips show
in `pytest chisurf/plugins/burst/burstwise_import/tests -rs`. Fix: a small committed (or test-resource
cached) excerpt of the sample, a few stems with their `Info` folder, so the tests run everywhere.

## Spot Finder reads the Leica SP5 test scan as one 7921-line frame (found 2026-10-20, branch `mcts-native-baseline`)

status: resolved 2026-10-20 — tttrlib `5d126dec3`: the cause was not the salvage path but the marker layout: the file
emits its frame marker with the stop of each frame's last line, 210 times merged into one record (routing channel
6 = 4|2) and 21 times as 4 then 2. The header names only 4, so the merged records were never frame edges and each
separate one shifted every later (start, stop) pair onto a fly-back; splitting the 7921 salvaged lines by `n_lines`
would have produced fly-back frames. tttrlib now adds frame|stop to header-derived PTU frame markers and pairs each
line start with its closing stop. Header-only read: `(230, 256, 256)`, `load_intensity` → `(256, 256)`; test
`tttrlib/test/python/clsm/test_CLSM_frame_marker_with_line_stop.py`. Original finding follows.

`load_intensity` builds `tttrlib.CLSMImage(tttr, channels=..., fill=True)` from the header alone. On
`test/data/clsm/Leica_SP5.ptu` the header reads `n_lines=256, n_pixel_per_line=256, marker_frame_start=[4]`, but the
file has fewer than two frame markers, so tttrlib warns "no complete frames; salvaging 1 frame(s) with 7921 line(s)"
and returns a `(1, 7921, 256)` image: a Preview finds ~4000 one-pixel regions along a strip. CLSM Draw on the same
file passes its own markers. Measure: `np.asarray(tttrlib.CLSMImage(tttrlib.TTTR(SP5), channels=[0,1,2],
fill=True).intensity).shape`. The fix is to split the salvaged lines by the header's `n_lines` (in tttrlib, where the
salvage lives), not a reshape in the plugin. Leica SP8 reads 512 x 512 and is what the hub hand-off test uses.

## CLSM Draw and Spot Finder never adopt the Image Tools source (found 2026-10-20, branch `mcts-native-baseline`)

status: resolved 2026-10-20 — the receivers read the coordinator's `source` (CLSM Draw, the Spot Finder view model
and the Image Browser model no longer look for `files` / `file`, which nobody sent). CLSM Draw also applies a setup or
source that arrives during a load once the load ends (`_pending_setup` / `_pending_pipeline` were stored and never
read). Test: `imaging_tools/test/test_emtk_imaging_tools_handoff.py` (Browser row click on the hub → both tools open the
SP8 scan and draw it, PixelPainter PNGs inspected). Original finding follows.

The Image Tools coordinator hands every step `{"source": <photon file>, "hdf5": <imaging HDF5>}`
(`ImagingToolsApp._apply_context`), but `clsm/gui/app.py::apply_pipeline_context`,
`spot_finder/gui/view_model.py::apply_pipeline_context` and the Image Browser's model read
`files` / `file`, which the coordinator never sends — so CLSM Draw and Spot Finder open empty
even when the Browser has picked a source (they still take the Setup's detectors). Found while
deciding which members are pipeline steps for the 2026-10-20 split; not caused by it. Measure:
`ImagingToolsApp`, `set_pipeline(source=<ptu>)`, `goto_role("clsm_draw")`, the child's file list
stays empty. Fix: read `source` (and keep `files` for the hand-off callers that send it) with a
test in `imaging_tools/test/test_emtk_imaging_tools_parity.py`; left because it changes what the
two tools open on arrival, which wants its own screenshot pass.

## emtk text-editor folding fix rides on uncommitted emtk work (found 2026-10-20, branch `mcts-native-baseline`)

status: resolved 2026-10-20 — emtk 1a28e83 commits `Folds` with the stale-fold guard and
`tests/test_text_editor_folding_colors.py`; chisurf pins emtk 0.1.26 (7e25f01). Original finding follows.

The `Folds` class in `~/dev/emtk/emtk/widgets/text_editor.py` exists only in emtk's
uncommitted working tree (with the untracked `tests/test_text_editor_folding_colors.py`).
Select-all + type in a folding editor indexed fold pairs of the old, longer text
(`IndexError` in `Folds._build_map` via `reveal`), which broke every JSON edit in
`test/native_emtk/test_channel_definition_json.py`. The guard (skip pairs past the
shortened document until `update()` re-reads them) and its test
`test_typing_over_the_whole_document_never_indexes_stale_folds` were applied in that
working tree but cannot be committed apart from the feature they patch. Whoever commits
the folding feature commits them with it; until then, discarding emtk's tree reopens
the five channel-definition failures.

## `plugins.toolbar_plugins` pins nothing in the emtk shell (found 2026-10-19, branch `mcts-native-baseline`)

status: open — with the owner; recommendation: remove the setting and its column in the plugin manager.

The setting is still read (the plugin manager's *Toolbar* column edits it), but no emtk toolbar
or ribbon is built from it, so a plugin pinned there appears nowhere. Measure: add a plugin
address to `plugins.toolbar_plugins`, start the shell, look for it. Either the ribbon gains a
pinned group read from it, or the key and the column go. `docs/reference/settings.md` says so.

## PTO explanation marker sits past 64 KiB (found 2026-10-18, branch `mcts-native-baseline`)

status: open — in tttrlib (`PtoFile`).

`test_the_explanation_is_findable_in_the_raw_bytes` expects `PTO.MFDB CONTAINER`
within the first 64 KiB; it lands at ~132 KiB. It fails identically on `c85e8e83b`
(pre-WIP), on the sidecar commit `13ddac2f4`, and on the merged tree — the marker
position is decided by tttrlib's `PtoFile` zone layout, not by anything in this
repo. Not a merge regression; needs a tttrlib-side look or a relaxed bound with
the reason recorded.

## Chimol browser-demo tests need IMP, network fetches and real WebGPU (found 2026-10-18, branch `s6-merge`)

status: open — in chimol; not measured again since.

Five of the 45 browser-demo/fps tests fail in this environment for causes upstream of
chimol, each reproduced identically on the pre-clean-room tree (`5ad9d9b`): `labelling`
and `npc_integrative` demos need IMP (`IMP.bff` atom radii) and an embl.de data fetch;
`t4l_network` fps_load cannot compute positions in this settings dir; the fps-circle
dye-position assertion sees `0,0` where headless WebGPU is asked for `1,2` — a
headless-rendering gap, not a logic change. Playwright's chromium-headless-shell had
to be installed once (`python -m playwright install chromium-headless-shell`); without
it all 44 browser tests error at setup. Verified clean: the other 39 pass, and the
full non-browser band is green. `test_web_parity` additionally hangs: its capture
subprocess (both hosts + browser automation) exceeds any timeout on THIS tree and
identically on the pre-clean-room tree — environment, not regression. Non-browser
band rerun in 9 chunks: 2914 passed / 4 failed, all four reproduced on `5ad9d9b`
(rAF continuation check, frozen-RMF demo filename, layering stale baseline,
hosts/qt path in object_registry — that last one is the known committed-gap
cluster).

## Qt-shell leftovers after S6 (found 2026-10-14, branch `s6-retire-qt-shell`)

status: open — dead code and texts; nothing a user meets. 39 places still ask for `chisurf.cs`.

Nothing here imports Qt (`test/test_no_qt_imports.py` is green); these are dead or degraded paths the Qt
shell's deletion left, recorded rather than widened into the S6 change.

- **`chisurf.cs` is never assigned.** It was the Qt main window. The duck-typed presenter paths that read it
  are dead: `macros/core_fit.py` (`restore_gui_from_fits`, `change_selected_fit_of_group`, `save_fit_project`'s
  MDI lookup), `macros/core_data.py` (`reinitialize_application`'s window steps),
  `core/actions/project_actions.py`, `core/project/{transition,ui_state}.py`, `server/services/projects.py`'s
  `present`. Measure: `grep -rn 'getattr(cs, "cs"' chisurf | wc -l`. Delete them with a review of what the
  emtk shell's own session paths already cover (`chisurf/emtk/shell_session.py`).
- **`skip_qt_widgets`** still threads through `core/base.py`, `core/data.py`, `core/parameter.py`
  (`to_elementary`, `save`, `to_yaml`/`to_json`); with no Qt objects it never skips anything.
- **Manifest `entrypoints.gui`** is still a schema field (`core/plugin/manifest.py`, `plugins/__init__.py`,
  `plugin_manager/api/install.py`); one manifest still uses it (`spectra_downloader`, pointing at a Qt-free
  launcher). **`controller_class`** in `experiment_configs.yaml` is null everywhere and read by nothing.
- **`boarding.view.json`** still declares two `embed` sections naming deleted Qt widgets
  (`DetectorWizardPage`, `FCSChannelEmbed`); it is the frozen declaration of the Qt wizard that
  `test_emtk_boarding_parity.py` reads, the emtk wizard is `boarding_emtk.view.json`.
- **Style Manager** still edits `.qss` files and converts them to emtk palette entries (`convert_qss`); its
  default folder (`chisurf/gui/styles`) is gone, so it starts empty. Decide: emtk themes only, or keep `.qss` as
  an import format.
- **Behaviour without a Qt-free test any more**: the tttr_to_pto drop guard's remembered
  ask / keep / delete choice (the drop-guard framework was Qt); Pong's acceptor-side bounce colour; the FRET
  calculator's step-by-step and plot-series equality against the live Qt widget (its numbers stay pinned by
  `qt_values.json`); img_flow's quiver caption through the Qt section; ptu_alex_creator's folder-drop expansion
  through the Qt path list (check against the emtk `path_list` tests); burst settings round trip into the
  photon-filter page with the `dT_max` ms-vs-s trap (`burst_selection/gui/adapter.py`'s `apply_*` functions are
  duck-typed on the Qt wizard and now untested -- delete or port them); one undo reverting an edit plus its
  derived recompute (`OperationHistory.undo_step` untested); macro file execution (`run_macro` error
  propagation, `__file__`/globals isolation; the emtk `console.run_file` has no test); the release-scenario walk
  through the app (`test/e2e/test_release_scenario.py` drove the Qt Main; each step is covered elsewhere, the
  walk is not -- Part D gate 3 needs an emtk-shell version); sample picker / Förster calculator "MMFDB
  unavailable" messages; the PDA fit-settings Axis commit writing `x_max`; MDI arrangement restore (no emtk
  counterpart); `toolbar_plugins` legacy names; level-histogram, image and state-table sections in emtk.
- **Possibly lost product code**, deleted with Qt and without a Qt-free twin found: the parse-model equation
  LaTeX preview (`convert_python_expression_to_latex`, `expression_preview_png`), the LUT thumbnail renderer
  (`render_lut_png`), `SyntheticDecayEditorModel`, the parameter link-menu figure
  (`parameter_link_menu.png` has no emtk grab path). Old pickled class paths `chisurf.gui.widgets.models.*Widget`
  no longer resolve.
- **Prose**: OKF concepts and docs still describe Qt modules as current in places (e.g.
  `okf/subsystems/gui-autoform.md`, `docs/development/plugin_architecture.md`, `docs/reference/settings.md`,
  `docs/reference/plugins/*.md` "the Qt tool"); about 40 scripts and docs still set `QT_QPA_PLATFORM`, which is
  now inert. `okf/log.md` keeps one historical link to the deleted `chisurf/gui/widgets/tools/chisurf_dock.py`
  (append-only; the bundle lint may report it).
- **Environment**: the arm64 env still has PyQt5 and pytest-qt; pytest-qt's plugin imports Qt at start-up, and
  with `qt_api` no longer configured it picks whatever binding it finds. Run pytest with `-p no:pytest-qt` until
  the env is rebuilt from the regenerated lock.

## emtk shell: the global parameter table drops columns at the default layout (found 2026-10-14)

status: open — in emtk, appearance only: the columns are there when the dock is wider.

Measure: `okf/plugins/emtk-ports/final-parity/shell/` (row "Global fit (TCSPC + FCS): Analysis dock"; the tree
was removed in 3fce04a9c, read it at `3fce04a9c^`). At
the default left-column width (a third of 1440) the global parameter table drops Fixed, link row, bounds and
error (collapse tiers; the row tooltip lists them; they return when the dock is widened) where the Qt table
scrolls sideways. Nothing is lost, every control is reachable. Status: open, cosmetic.
Resolved the same day: wide tools (Settings, declared 1200 x 800) clipped in the ~390 px tool dock -- a tool
wider than its dock, never placed by the user, now opens floating at its declared size (a docked choice is
kept: emtk 0.1.14). Tried and reverted first: widening the tool region on open (halved the workspace for
almost every tool, broke tile / cascade).

## The Objects dock is retired, and the overlay that replaced it lists nothing (found 2026-10-14)

status: resolved 2026-10-14 — found so by the 2026-10-14 docs review

Resolved: the docs review of guide 44 (2026-10-14) found the emtk Object List
drawing every loaded object (`all`, `148l`, `lig`, `nag`, `sele`), and
`chimol_objects_panel.png` / `chimol_groups_panel.png` now show that overlay.
The record below is kept as the history.

`chimol/hosts/qt/window.py` states it plainly — *"Objects is permanently hidden
(the list is in the viewport)"* — so `window.objects` no longer exists and the
old grab raised `AttributeError`. That part is intended.

What is **not** intended: the viewport Object List draws only `all` and `sele`.
With three real objects loaded it still shows those two rows, before and after
`refresh_objects()`:

```python
win = MolViewPluginWindow(); win.load_structure_from_path(pdb)
Cmd(win).do("create ligand, resn NAG")
list(win.viewer.objects)      # ['obj2', 'obj3', 'obj4']
win.refresh_objects()         # overlay still shows only `all` and `sele`
```

So the panel that replaced the dock does not yet do the dock's job. Consequence
for the docs: `chimol_objects_panel.png` and `chimol_groups_panel.png` in guide
44 show the **retired** Qt dock. They were deliberately *not* regenerated from
the overlay — that would swap two figures that show the old UI correctly for two
that show the new UI wrongly. The guide's prose around them (rows carrying
the reference viewer's five **A S H L C** menus) still describes what the overlay draws, so it
is not misleading, only dated.

## Two screenshot recipes still overwrite review-retaken figures (found 2026-10-14)

status: resolved 2026-10-14 — both functions now delegate to the recipes the figures were
taken with (`guides_56_65._grab_59_console`, `guide_24_scan_images.grab_sp8`); re-running
them reproduced `24_clsm_draw*.png` byte for byte and `console.png` up to the version string.

The 2026-10-14 docs review re-captured some guide figures with new recipes, but
older functions that write the same files still run from the bulk scripts:
`docs/guides/make_screenshots.py::_grab_console` (called by its `main()`) writes
`console.png` from a hand-set `cs.fits`, and
`docs/guides/screenshots/guides_15_25.py::_grab_24_clsm_draw` writes
`24_clsm_draw*.png` in the old PTU-preset state. Running either undoes the
review's figures. Fix: make them call `guides_56_65._grab_59_console` and
`guide_24_scan_images.py` respectively, or delete them. Left because both files
carried other agents' uncommitted edits at the time.

## TCSPC TTTR-file reader shows polarization controls it never applies (found 2026-10-14)

status: resolved 2026-10-14

Resolved 2026-10-14. The reader gained **VH chs** (`vh_channel_numbers`, recorded in the
session): with it set the routing channels are VV and `read()` builds VV, VH, the stacked
VV/VH pair (a `DataCurveGroup`, g/l1/l2 attached) or VM = VV + 2 g VH (errors
sqrt(VV + 4 g² VH)), with `vh_shift` applied to VH. Without VH channels it still returns one
decay of the routing channels. Pinned against direct tttrlib histograms of BH_SPC132 by
`test/experiments/test_tttr_reader_polarization.py`. Original report:

`chisurf/core/experiments/tcspc/tcspc_tttr.view.json` offers an *Anisotropy (VV/VH)* panel
(**pol.**, **g-factor**, **VH shift [bins]**), inherited as attributes from `TCSPCReader`, but
`TCSPCTTTRReader.read` (`tttr_reader.py`) overrides `read` and builds one decay from the
selected routing channels: polarization, g-factor and VH shift are never read. Choosing
`VV,VH` therefore still yields a single summed decay. Measure: read a PTU with two channel
groups at `pol.` = `vm` and `vv/vh` — `tttr_reader.py` never references `polarization`,
`g_factor` or `vh_shift`, so the results cannot differ (read from the code, not run). Blocks a VV/VH anisotropy
fit straight from a photon stream through this reader (the CSV reader and the anisotropy
wizard work). Fix belongs in the reader (two channel groups → stacked VV/VH curve), or the
panel goes. Found during the docs review of `docs/reference/file_formats/tcspc_files.md`,
which now states the current behaviour.

## `calc_transfer_matrix` never zeroes its donor-only bins (found 2026-10-14)

status: resolved 2026-10-14

Resolved 2026-10-14. `chisurf/core/fluorescence/general.py::calc_transfer_matrix` documents
that the `n_donor_bins` (default 10) longest distances get rate 0 (donor-only), but did
`rates[-1:-n_donor_bins] = 0.0` -- an empty slice, so nothing was zeroed. It now zeroes
`rates[-n_donor_bins:]` (none for `n_donor_bins=0`). Its only caller is `et2pRDA`, which
nothing in the tree calls; no test held the old values. Pinned from first principles by
`test/fluorescence/test_transfer_matrix_donor_only.py`. Found with it: `gaussian2rates`
ignored its `kappa2` argument (hard-coded 0.66667); its doctest values were regenerated.

## mmfdb: `AnalysisReconstructor` has never been run against a real container

status: resolved 2026-10-14

**2026-10-14.** `chisurf/core/fio/pto_reconstruct.py` claimed to re-run a stored
burst search from a `.pto`. It read the stored settings under keys the burst
selection never writes (`min_photons`, `rate_window`, `time_separation` at the
top level) and searched with tttrlib's defaults, so its verdict meant nothing;
it also called a `Measurement.artifact` method that does not exist, and
"reconstructed" IRFs with a percentile background no writer uses.

**Resolved 2026-10-14:** deleted, and replaced by
`chisurf.plugins.burst.burst_selection.api.reproduce.reproduce_burst_search`,
which walks `Measurement.lineage()` to the photon stream, rebuilds the
`AnalysisSettings` from the stored `settings_json`, and re-runs the same
`analyze_file` a normal run uses, read-only. Test:
`chisurf/plugins/burst/burst_selection/tests/test_container_reproduce.py` (exact
reproduction on real BH data, and a second run proving the result depends on
the stored settings).

---

## Leftovers of the acq / lightpath Qt retirement (found 2026-10-13)

status: resolved 2026-10-13

- ~~acq BH / BrickMic / PicoQuant setup cards are hand-drawn emtk~~ — **resolved 2026-10-13**: they are
  `acq/gui/{bh,picoquant,brickmic}_setup.view.json` over `acq/gui/setup_forms.py`; the BH module checkboxes are a
  `data_table` with a *Use* column. Nothing stays hand-drawn. Before/after (hand-drawn vs spec, same state): BH
  90 → 95, BrickMic 61 → 63, PicoQuant 58 → 58 controls, lost [];
  spec and `BH_PARAMETERS` / `BrickMicSetupModel.FIELDS` kept equal by `acq/test/test_setup_specs.py`.
  *Superseded 2026-10-27:* the cards, their models and the classic device session were deleted (devices come
  through phacq; see [core tools](../plugins/core-tools.md#acquisition-is-a-stream)).
- ~~Three `test_emtk_lightpath_clicks.py` tests fail~~ — **resolved 2026-10-13**: not MMFDB isolation. The
  window announced a finished backend call only when a frame had seen `controller.running` go True → False, so a
  call that started and finished between two frames (an empty MMFDB list) was never announced — a real defect,
  timing-dependent, so the tests passed alone and failed in sequence. Now the controller counts finished calls
  (`controller.finished`) and the window announces on the count; regression test
  `test_a_backend_call_that_finishes_before_the_next_frame_is_still_announced`; the two tests that save first
  now dismiss the *Saved to MMFDB* message the window (and the Qt tool) shows. The file: 46 pass.
- ~~Easy Mode labels both default detectors "Detector"~~ — **resolved 2026-10-13**: a node title equal to the
  type's own title is not a name; `_node_display_name` falls back to `detector_name` ("Green Channel",
  "Red Channel"), as the simulator's results and the Qt Easy Mode named them.
- ~~The Detector Wizard's light-path step does not write `lightpath_easy_last.json`~~ — **resolved 2026-10-13**:
  `OpticalConfigurationWidget.simulate` writes it after every simulation, as the Qt `LightPathEasyDialog` did.

## Leftovers of the ndX / chimol Qt retirement (found 2026-10-13)

status: resolved 2026-10-13

- **MMFDB admin's *Open in ndX*: resolved 2026-10-13** (the emtk admin has it on Processed Products; what is
  left in the emtk shell is in "MMFDB Admin after the Qt retirement" below).
- **chimol `hosts/qt/`: resolved 2026-10-13** — deleted in chimol a53e512 (`Viewer` is never a widget,
  `Viewer()` defaults to `SceneSink`, no qtpy import anywhere in chimol); details in
  [qt-retirement](../subsystems/qt-retirement.md) item 9. Its three leftovers were closed the same day
  (chimol a245145, see item 9): the stand-ins moved to `core/toolkit.py` (guard `tests/test_core_layering.py`), the dead
  `CHIMOL_TOOLKIT=none` settings were removed in both repos, and the desktop and browser hosts both declare
  `labels` / `ray_image`, which both draw through `CanvasRenderer.frame_arguments` (`tests/test_host_features.py`).

## MMFDB Admin after the Qt retirement (2026-10-13)

status: open — only the parts not marked resolved below.

The Qt window is gone (`okf/subsystems/qt-retirement.md` item 1, mmfdb_admin slice). Left:

- **Open in ndX inside the emtk shell records nothing back: resolved 2026-10-13.** Fixed generically, not in
  ndX's receiver: `chisurf.core.plugin.handoff.hand_off(..., on_delivered=)` and the shell's
  `EmtkShellApp.hand_off` call `on_delivered(app)` with the target's built app right after its receive hook
  took the payload (the hand-off itself still returns the dock record: the app is built later). ndX's
  `open_in_ndx(path, on_opened=)` passes it through (standalone: called at once), and the admin's
  `open_in_ndx` attaches `record_burst_ids_against_product` from that callback in both hosts. Tests:
  `test/core/test_plugin_handoff.py` (on_delivered), ndX `test_window_routes.py`
  (`test_the_opener_reaches_the_app_once_the_path_is_open`), admin `test_native_qt_parity.py`
  (`test_open_in_ndx_in_the_shell_records_back_once_the_dock_app_exists`).
- **emtk pin.** The admin needs emtk 0.1.12 (form-scoped widget ids: on 0.1.11 and older the Import / Export
  panel's *Import file* press does nothing, because the toolbar's *Import* has the same action name) and 0.1.11
  (`enter_call`, `live`). emtk 2eeec85 / 5bd6a82 are committed, not pushed, and `EMTK_MIN_VERSION` is unchanged
  (no piecemeal pin moves); the arm64 env has 0.1.12 installed. Move the pin with the next emtk push.
- **`chisurf/gui/widgets/spectrum_view.py` has no user left: resolved 2026-10-13.** Deleted with its
  `test/gui/test_chiplot_api.py` test and import-list line (no importer was left; no allow-list still named
  it). The trace conversion lives on in `chisurf/core/fluorescence/spectrum_traces.py`.

## ndX opened from the MMFDB admin no longer records a selection back into MMFDB

status: resolved 2026-10-13 — standalone and in the emtk shell; see the entry above

**Since 2026-09-28** ChiSurf opens only the emtk ndX app. The legacy Qt window,
when the MMFDB admin opened it with `processed_data_id`/`experiment_id`, called
`mmfdb.analysis.record` (mmfdb `admin/backend/ndxplorer_services.py`) when
burst IDs were saved; the emtk io feature has no such hook, so the admin now
opens the path and nothing is recorded. **Blocks:** provenance of gate
selections made from an MMFDB product. Fix: an app hook after
`_write_burst_ids` that the host sets (as `app.mmfdb_opener`). Resume point:
[ndxplorer-emtk-port](../plugins/ndxplorer-emtk-port.md) "Hosted in ChiSurf".

## Code Editor assistant: validation issues are reported, not fixed by the model (found 2026-10-13)

status: open — a wish: the issues are shown, the model does not repair them itself.

The retired Qt agent panel re-prompted the model with the py_compile / Ruff issues of the code it had just
written (`_start_fix_loop`, a few rounds). The emtk assistant applies `WRITE_FILE` answers and reports the issues
in the transcript (`ChatModel.apply_file_writes`), but does not start a fix round. Left out of the 2026-10-13
retirement deliberately: no test covered it, and the loop sends follow-up prompts on the user's quota without
asking. Add it as an opt-in setting if wanted.

## Help: one documentation formula does not typeset (found 2026-10-13)

status: resolved 2026-10-13

The in-app math renderer (matplotlib mathtext) has no `cases` environment, so no row split can make it typeset;
`docs/concepts/protein_monte_carlo.md` now states the asymmetric error as two `\text{for}` conditions on one display line
(maths identical) and `test_render.py` passes (42/42).

`chisurf/plugins/core/help/test/test_render.py::test_every_formula_in_the_documentation_typesets` failed on the `cases`
block of that page, split at its `\\` row break with both halves refused. Trap: do not reintroduce `\begin{cases}` in `docs/`.

---

## A computed κ² distribution does not reach the static κ² average (found 2026-10-13)

status: resolved 2026-10-13 — imp.bff's FRET families' static orientation now reads a `kappa2_distribution`
port (interleaved `(w, κ²)`; empty, the default, is isotropic), and few-pair distributions are not binned, so a
delta is the dynamic model exactly. `OrientationParameter.orientation_spectrum` writes that port (saved with the
model's value ports); `kappa2_controls.used_kappa2_pairs` is the one rule *show κ²* draws. Measured after the fix:
the narrow `[0.09, 0.1, 0.11]` distribution moves the line by max |ΔE| = 0.24 from isotropic; isotropic static is
bit-for-bit unchanged; a static delta at 2/3 equals dynamic at 2/3 (ΔE = Δτ_F = 0). Guards:
`chisurf/plugins/fret_line/test/test_kappa2_regime.py`, imp.bff `test/decay/test_fret_orientation.py`.

- **Measurement:** `kappa2_controls.apply_kappa2_distribution(model, [0.09, 0.1, 0.11], [1, 2, 1])` on a
  *FD (Gaussian)* view, then `set_orientation_mode(model, "slow")`: the FRET line (RDA0 20-100 Å) is identical to
  the one without the distribution (max |ΔE| = 0.0), and a static line does not change with the scalar κ² either
  (`test_kappa2_regime.py` asserts the latter as current behaviour). *show κ²* in static mode draws a spike at the
  scalar κ², not the isotropic distribution the model actually averages.
- **Cause:** the BFF families' `static_orientation` structure index selects `dynamic` / `static_isotropic`
  (imp.bff `data/model_search/tcspc_fret_*.json`); there is no κ²-spectrum input. `OrientationParameter.orientation_spectrum`
  (`chisurf/core/models/tcspc/classic_editor.py`) is a plain Python attribute nothing reads. imp.bff's log already
  lists "a kappa-squared *spectrum* (`orientation_mode = "slow"`)" among the native-kernel gaps.
- **Blocks:** *compute κ²* in the fit editor and the FRET-line editor only sets the scalar (dynamic) κ²; a restricted
  (non-isotropic) static ensemble cannot be modelled.
- **Fix belongs in imp.bff:** a κ² spectrum input on the static path of the FRET families, then wire
  `orientation_spectrum` to it and let `kappa2_pairs` report the isotropic distribution in static mode.

## chimol's in-browser labelling circle draws no positions (found 2026-10-13)

status: open — in chimol, browser only; not measured again since.

**Measured 2026-10-13** while fixing the T4L network demo:
`chisurf/plugins/chimol/test/test_browser_fps_circle.py::test_the_scenes_dyes_become_a_circle` asserts `'0,0' == '1,2'`.
In the Pyodide page, two `add_dye` calls and `fps_circle` open the panel, but the circle has no sector and no position.
It fails the same with chimol at b2a3f2b and with the editor change reverted, so the `FpsEditor.load` fix is not the
cause. The native host passes the same sequence (`test_fps_circle.py`, the T4L demo). *Next:* check whether `add_dye`
creates an AV in the page at all (the AV backend under Pyodide), before looking at the panel.

## BURST IRF/background tool stacks a short field at 800x600; the test env's IMP.bff lacks HmmSurrogate (found 2026-10-13)

status: open — only the packaging: the IMP.bff that ChiSurf installs from its `dev` branch (flavour `core`) has no `HmmSurrogate`; H2MM then uses EM.

The IRF/background half resolved 2026-10-13: the control dock is 0.42 of the window (was 0.40), so at 800x600 the five short fields sit beside their labels (render read before and after; same controls). The HmmSurrogate packaging half stays open.

**Measured 2026-10-13** by the gate's test-failure lane, one file at a time.
`chisurf/plugins/burst/burst_irf_bg/test/test_emtk_irf_bg_layout.py::test_short_fields_icons_and_texts[800x600]`
fails: `min_photons` is stacked at full width under its label. It fails without the lane's `LabelColumn.x` change too,
and looks like the narrow control dock the PSF, histogram and shifter tools had (fixed there by widening the dock).
Separately, the pixi `test` env's IMP.bff is built without tttrlib, so `IMP.bff.HmmSurrogate` is missing. The H2MM
surrogate features fall back to EM there, and four tests in `burst_h2mm/tests/test_surrogate.py` skip with that reason.
The owner's `arm64` build has it. *Next:* widen the IRF/background dock and re-read its 800x600 render; build the
test env's IMP.bff with tttrlib (packaging).

## Shell undo/autosave capture fails on MFD 2D, global and parameter-scan fits (found 2026-10-12)

status: resolved 2026-10-13 — a race, not a codec gap. The fit window's What-if / Posterior pages
differentiate the live model on the GUI thread (`approx_grad` moves each parameter and back) while the
capture re-evaluates the same live models on the server thread, so it compared a perturbed prediction.
MFD 2D and global fits are where one differentiation takes seconds. `PERTURBATION_LOCK`
(`chisurf/core/models/model.py`) is held by `approx_grad`/`covariance_matrix`, the chi2 scans
(`support_plane.scan_parameter`, `adaptive_scan_parameter`) and `capture_session`; the curvature is also
memoised per (free parameters, values, residuals), which cut a restored MFD 2D fit's twelve 2.5 s
differentiations to one. A/B on the `guides_shell_tools.py` 57 scenario (MFD 2D, every page visited):
"prediction changed after reconstruction" without the lock, clean with it (2/2). Guards:
`test/fitting/test_covariance_errors.py::test_a_perturbed_model_is_never_visible_to_another_thread`,
`::test_a_capture_waits_for_a_perturbation_to_finish`. Not covered: a *fit or sampler* moving parameters
during a capture (the autosave-during-sampling entry below) does not take the lock.

**Found 2026-10-12** while shooting the manual figures through the emtk shell (`docs/guides/screenshots/manual_shell.py`,
`guides_shell_models.py`): the session log shows "Recording the change… failed: cannot restore model state" and
"prediction changed after reconstruction" when a fit of the MFD 2D model, a global fit, or a parameter scan is
recorded for undo/autosave. The figures are unaffected (the live fit is fine); what fails is the project capture, so
undo and the autosaved `.cs.pto` miss those steps. *Measure:* run the generators with the shell log visible and grep
for "Recording the change". *Next:* find which model state the capture cannot round-trip (owner: project session,
`chisurf/emtk/shell_session.py` / `chisurf/core/project/`).

## An emoji with a skin-tone modifier drew as two glyphs (found 2026-10-12)

status: resolved 2026-10-12 — emtk 807cdbc: `emtk/grapheme.py` segments extended grapheme clusters; painters draw one cell per cluster, editors move, select and delete whole clusters.

Cause: emtk had no single definition of one character. The painters, `TextField` and `CommandLine` split text by code
point, and the colour-icon path laid a sequence out with PIL's basic layout (no raqm shaping), so 👍🏽 became the thumb
and a tone swatch side by side. Now every multi-code-point sequence (skin tone, ZWJ, VS16, keycap, regional-indicator
flag, tag sequence, combining mark) is one cell; when the font cannot compose it, the base emoji is drawn alone.
Tests: emtk `tests/test_grapheme_clusters.py` (136). Open: keycap and flag sequences fall back to the base glyph or the
`¤` placeholder when the atlas has no glyph; composed sequences need Pillow built with raqm. ChiSurf sees the fix once
its emtk pin moves past 807cdbc.

## FPS JSON Editor's Guide button started ChiMOL's general tour (found 2026-10-12)

status: resolved 2026-10-12 — the host's Guide button runs the launcher's own chimol command (`tour fps_editor`) when the window was opened for a ChiMOL tool.

Cause: the FPS JSON Editor opens the shared ChiMOL host with `fps_circle , , Positions`, but the host's toolbar Guide
always started the host's own `guide.json` (the general viewer tour); the labelling editor's tour (`chimol/data/tours/fps_editor.json`,
run by the editor's own Guide button through `tour fps_editor`) was never reachable from the ChiSurf entry. Fix:
`ChimolHostApp(guide_command=...)`, set by `fps_json_editor/gui/app.py` (`GUIDE = "tour fps_editor"`). Regression:
`chisurf/plugins/modelling/fps_json_editor/test/test_guide_button.py` presses the real Guide button.

## Open fit windows did not restyle when Settings > Plots changed (found 2026-10-12)

status: resolved 2026-10-12 — one notification, `chisurf.core.plotting.appearance.notify`, that every plot page subscribes to (`plotbase.Plot.restyle`).

Cause: the settings panel wrote `gui.plot` and told nobody; plots read the settings only when they built a curve, a grid or a band, so an
open fit window showed the old look until the next re-plot (only the axis text size was read per frame). Fix: `appearance.subscribe/notify`;
`PlotSettingsModel.changed` and `reset_defaults` notify; `plotbase.Plot` subscribes weakly in `__init__` and unsubscribes in `close`;
`LinePlot`, `DistributionPlot`, `ResidualPlot`, `ProteinMCPlot` and `ParameterScanPlot` implement `restyle` (the last one read a
module-level snapshot of the settings, now live). chiplot gained `Region.set_brush`, `Curve.set_fill` and `Plot.hide_legend`. The fit-range band is
always built and hidden while the selector is off. Invariant: `test/gui/test_plot_appearance_restyles_open_plots.py` changes every field of the
settings model and reads the drawn chiplot state of an open plot with no re-plot; it also fails when a new field is added to the model without
being listed. Node-graph fields keep their own subscriber (`refresh_open_graphs`); the subscription holds a weak
method, so `test/gui/test_lineplot_resource_lifetime.py` still sees retired pages deleted.

## ChiMOL sessions dropped scoring groups and FlexFit sets (found 2026-10-12)

status: resolved 2026-10-12 — chimol `register_session_section` + the labelling plan section (chimol 6487d07); the AV clouds themselves are still not saved (open, see chimol `okf/plugins/labelling.md` item 3).

Cause: `save_session` had no hook for state beside the viewer, and the labelling editor's document (scoring groups, FlexFit sets, typed-in
distances, selected group/set) lives there. Round-trip test: `tests/test_fps_editor.py::test_a_session_round_trips_scoring_groups_and_flexfit_sets`.
Also fixed there: an object-dtype array (the built-in PDB parser's residue names) made a whole session unreadable.

## Structure Tools isolated ribbon check depends on an uncommitted loader

status: resolved 2026-10-12 — the Structure Tools hub and its `test_native.py` were removed (each structure tool is its own ribbon button); `select_gui_entrypoint` is covered by `plugin_manager/test/test_launcher_dispatch.py::test_runtime_selection_defaults_to_emtk`.

Observed 2026-10-09 at HEAD 6bcec3cb5: the committed Structure Tools
`test_native.py::test_structure_ribbon_entries_resolve_native` imports
`select_gui_entrypoint`, absent from committed `core/plugin/registry.py`. It fails
in a private HEAD package, while the exact affected test passes in the live tree
where a separate stream has implemented that loader. The W6g hub-size candidate
preserves/excludes those foreign changes; its four owned tests are independent.
Publication/integration of the plugin-loader lane must precede a clean committed
ribbon-route acceptance. Do not copy the entire foreign registry diff merely to
make an isolated geometry test green. Evidence is in the Structure Tools final
archive under `green-corrected.txt` and `ribbon-live.txt`.

## A generated IRF fitted jointly from the first step never moves (found 2026-10-11)

status: resolved 2026-10-12 — the prompt is aligned before its shape is released.

`build_lifetime_fit(decay, irf=None, fit_irf=True, irf_width=0.2, ...)` freed the prompt's width, skew and timing
together. The width is by far the most sensitive parameter and the timing starts channels off, so every
Levenberg-Marquardt trial step was worse, the trust region collapsed below tolerance after 16 evaluations and the
start came back unchanged (status 2, no error). It is not the minimiser's step arithmetic: the Jacobian equals a finite
difference of the residual, and a plain MINPACK `leastsq` on the same sine-transformed problem stalls the same way. The
box mattered only through the start's position in it (a 1e-4..4 ns width box converged, 1e-4..5 ns did not).
`decay_fit_model._run` now fits timing, lifetimes and amplitudes with width and skew held, then frees them. An earlier
version bounded the width to a decade around its start; that was a workaround and is gone.

## 2026-10-07: QuEst legacy surface clips controls and imports retired ChiMOL paths

status: resolved 2026-10-12 — the legacy PyQt form is retired with the `quest` package; `QuEstTool` hosts the native
emtk window (the Structure Tools QuEst card plus residue picking). The legacy form was captured first (1200 x 760,
the broken ChiMOL viewport visible) and its controls inventoried; every one has a counterpart except the dead
ChiMOL viewer's *Reload* (see the 2026-10-12 entry "QuEst moved into ChiSurf").

**Open, owner W6d/W9 plugin migration.** A scratch offscreen construction of
`quenching_estimator` succeeds after the owning Quest numerical dependency fix,
but its 1200×760 PNG shows the left settings panel split into three columns
too narrow for the Structure file/Attachment/Simulation labels and controls.
The parent inspected the image, rather than accepting the construction test.
The owning `modules/quest/quest/gui/chimol_widget.py` also imports removed
`chisurf.plugins.chimol.chimol.app.sequence_dock`, `renderer.view` and
`io.structure` paths; its caught errors leave the sequence and 3D tabs as
placeholders. Current ChiMOL uses its own standalone package and native
surfaces, so replacing a prefix alone cannot restore these old Qt interfaces.

This blocks visual and molecular-selection parity for Qt retirement. Capture
the real loaded-148L baseline before replacing the QuEst surface, reuse the
current ChiMOL viewer/sequence APIs in the owning Quest framework, and render
every tab with the same data. Do not count the W7 factory-only PNG as a complete
migration baseline. Numerical provider readiness is separate: the immutable
IMP.bff core wheel supplies F arrays and residual callbacks with scientific
oracle tests.

## QuEst moved into ChiSurf; a third of T4L sites have no AV at the default width (found 2026-10-12)

status: open — two small rests; the tool itself works.

1. **Start of the walk (IMP.bff).** A trajectory starts where the volume is allowed, not where the dye spends its time. A walker
   that starts in a low-mobility voxel can stay there: "94 % of 400 ns in low-mobility voxels" was one frozen walker. Use
   several parallel trajectories, which the panels show one by one since 2026-10-20.
2. The parameter `ensemble` has no German and French text yet (`PENDING_TRANSLATION` in the plugin's `test_i18n.py`).

At IMP.bff's default volume (linker 20, width 4.5, radius 3.5, grid 0.9 A) 40 of the 151 sites of 148L chain E have no
accessible volume; FPS has 33. This is geometry, not a defect: 99 and 129 are empty in FPS as well.

Resolved in October 2026: the move into `chisurf/plugins/quenching_estimator/`, FPS's search for the linker, the scaled
radii (`AV_DEFAULT_RADIUS_SCALE` 0.84), the parallel trajectories in the panels.

The full text is in commit def99bed7 of this file.

## tttrlib dev build: `build/bin/tttr` links a libhdf5 the environment no longer has (found 2026-10-10)

status: resolved 2026-10-12 — `~/dev/tttrlib/build` reconfigured against the arm64 env (stale HDF5/OpenMP/pkg-config cache entries cleared with `cmake -U`, `-DHDF5_ROOT=$ENV`, `CMAKE_MAKE_PROGRAM=/usr/bin/make`) and `--target tttr` rebuilt; `build/bin/tttr` now links `@rpath/libhdf5.310`. The test itself skips an unlinkable binary.

`test/fio/test_container_cross_writer.py` prefers `~/dev/tttrlib/build/bin/tttr` when it exists; that binary aborts with
`dyld: Library not loaded: @rpath/libhdf5.200.dylib` (exit -6), so the four cross-writer tests fail on this machine while
they pass where the binary is absent (the CLI from the environment is used). Cause: a stale local build, not source.
Owner: tttrlib (rebuild the build tree against the current environment's HDF5; the memory recipe "tttrlib editable
rebuild" applies). The test should also not prefer an unlinkable binary silently.

## QA walk of the imaging, microscopy and structure guides (found 2026-10-11)

status: open — five rests of the walk; everything else in it is repaired and tested.

1. **A file dropped on a plugin's dock goes to the focused dock** (`chisurf/emtk/main_app.py`), not to the one under the
   pointer. Click the dock first.
2. chimol's controls cannot be read in a view narrower than 760 px (3D view of the FPS editor in the hub).
3. Long check box captions are cut, not wrapped (Colocalization in German at 800 x 600).
4. Simulated scans written as `.spc` or `.ht3` open only in CLSM Draw, Spot Finder and Region MLE, because the scanner
   settings are in a file beside them.
5. Some texts of the imaging tools are not translated.

The full text is in commit def99bed7 of this file.

## QA walk of the FCS, lifetime, anisotropy, filtered-FCS, PCH/FIDA, console and project guides (found 2026-10-11)

status: resolved 2026-10-11 — owner: qa-spectroscopist (T-20261011-QA-FCS-TCSPC). Walked guides 04, 09, 10, 17, 59, 75,
76, 91 and saving_projects step by step in the Qt shell (`chisurf.gui.get_app()` driver, offscreen, scratch
`CHISURF_SETTINGS_DIR`) and the emtk shell (`make_app(persist=False)` on `emtk.testing_realistic.HostedDriver`,
offscreen wgpu canvas; synthetic `Driver` for the console), every step screenshotted and read. Both shells agree
numerically: Kristine FCS fit χ²ᵣ 5.084 (N 0.365, D 165.7 µm²/s with the old free waist), IBH lifetime fit
χ²ᵣ 1.572 (τ 4.157 ns); save → close → reopen keeps every parameter; emtk undo restores N; matplotlib draws inline
in both consoles; the FCS hub's *Add to ChiSurf* lands in the emtk shell's dataset list; LLTF's headless numbers
(guide 76) and the filter calculator's built-in example (guide 17: 1.16/3.38 ns, 66/34 %, χ²ᵣ 1.04) reproduce.
Fixed, each with a regression test:

* **General FCS: the default fit was rank deficient.** Single-focus *Gauss* left `D`, `w_r`, `w_z` all free though
  the curve depends on `D/w_r²` and `D/w_z²` only; Kristine's `D` went 166 → 39 µm²/s just by adding a bunching
  term, with finite-looking errors. `w_r` now arrives fixed (two-focus frees it: the known separation sets the
  scale); guide 09, the `fit-correlation` skill and the agent knowledge base say so.
  `test/models/test_fcs_general_defaults.py`; agent tests updated.
* **General FCS: *Outputs (MDF mode)* showed in Gauss/two-focus mode with every row N/A**, while guide 09 told the
  user to read the concentration there. Hidden unless MDF (`general.view.json`); stale panel descriptions
  (bunching "(us)" for a ms column, the 3-D Gaussian panel's parameter list) corrected; guide and
  `fcs_model_editor.png` regenerated.
* **Qt shell: the TCSPC *TXT/CSV* reader settings collapsed to ~80 px** beside the expanding *Drop files here.*
  label (the emtk host reports no size hint): dt, header rows, repetition rate and polarisation were unreachable.
  `SetupMixin._give_reader_settings_the_height`; `test/gui/test_reader_settings_host_height.py`.
* **Qt fit window: the title bar's *Code* button read "C...e"** (fixed 50 px in the bold app font). Sized from
  the font; `test/gui/test_fit_window_emtk.py::test_the_code_button_is_wide_enough_for_its_labels`.
* **TCSPC text decays were named by their full path** in both shells (dataset list, fit titles, picker rows).
  Named by file name; `test/fio/test_tcspc_csv_dataset_names.py`.
* **Console: `cs.imported_datasets` printed IMP.bff SWIG proxies, `print(group)` raised `TypeError: __str__
  returned non-string`, a short curve's rows ran into one line, a long curve's "tail" printed rows −4/−3, and
  `fit.chi2r` printed `np.float64(...)`.** `DataCurve`/`DataGroup` reprs, `DataCurveGroup.__str__`, `Fit.chi2r`;
  `test/core/test_data_console_display.py` (the pins in `test_experiment.py` / `test_data.py` that encoded the old
  output were updated).
* **PCH tool: unweighted fit, χ²ᵣ ~1e20** (the open item 4 of the 2026-09 list below). Poisson (Neyman) weights
  over the populated bins of the range, one definition (`pch_weighted_residuals`/`pch_chi2`) shared by the backend
  and the results text; BH132 green 50 µs: one species χ²ᵣ 196, two χ²ᵣ 3.6. The histogram's y axis now follows the
  data, not a model tail at 1e-27. `chisurf/plugins/pch/tests/test_services.py`,
  `chisurf/plugins/pch/test/test_emtk_pch.py` (reference numbers re-derived).
* **FIDA model: bounds off by default**, so the guide-04 fit ran both N negative. On at zero;
  `test/models/test_fida_model_bounds.py`.
* **Anisotropy Wizard: *Create fits* made fits with range (0, 0)**; pressing *Fit* failed "9 parameters against 0
  residuals" in both shells. `build_fit_group` now initialises the range (`chisurf.core.fitting.fit.
  initialise_fit_range`, moved from the server so both use one rule);
  `tr_anisotropy/test/test_native.py::test_created_fits_can_be_run_as_created`.
* **Stale guides**: 10 (*Anisotropy-Wizard* menu entry is hidden: *Tools → Calculators → Wizards*), 17 (filter
  calculator reached through the FCS hub; the figure was a half-computed BH132 run under a caption describing the
  built-in example — screenshot script settles and uses the example; a fixed "spin boxes too narrow" known defect
  removed), 91 (G-factor: *Decay Analysis*, panel 5), 75 (*Save Merged* is **Save**), saving_projects
  (*Save Project As* is **Export Project…**; Macro ▸ Record exists in the emtk shell), 04/17/18 missing spaces.

## Anisotropy Wizard's global fit misses its own simulated example by a constant offset (found 2026-10-11)

status: resolved 2026-10-11 — root cause: the model prepares a measured IRF the ChiSurf way (background
subtracted, **negatives clipped to zero**, zeroed outside the IRF window; `imp.bff`
`include/internal/ResponseFunction.h` `clean_response`), and the wizard used each IRF over the whole range, so the
clip kept the positive half of the subtracted tail noise — a flat pedestal (~0.7 counts/channel for a background
of 4) the convolution turned into a constant offset under the decay. Measured: replacing the IRF by a clean
Gaussian removed the offset, a zero-mean tail did not change it, a +0.5 tail raised it; un-clipping the wizard's
own subtraction changed nothing (the model clips again). Fix: `tr_anisotropy/core/irf.py` `response_window`
(first..last channel over both polarisations more than max(5 σ_bg, 1e-3 peak) above the dark-region mean) is set
as each fit's *IRF start / stop* (`core/native_fits.py` `set_response_window`). Load example → Create fits → Fit,
untouched: χ²ᵣ 0.99, τ 3.997, ρ 1.999, r0 0.381 (truth 4 / 2 / 0.38). Tests:
`test_native.py::test_example_fit_with_the_readers_range_is_a_good_fit_and_recovers_the_truth` (χ², parameters,
model≈data before the pulse), the 20–780 test now also checks χ²ᵣ < 1.3, `test_core.py::test_response_window_*`.
Original note — owner: tcspc_polarized described model / Anisotropy Wizard IRF normalisation. Reproduce:
`NativeAnisotropyModel(); example_folder = tmp; load_example(); load_data(); vv, vh, g = create_fits(); g.run()`.
With the reader's auto range (40–683) χ²ᵣ = 4.2, τ 3.91 ns, ρ 2.04 ns, **r0 0.347** against the demo's truth
4.0 / 2.0 / 0.38; with the range the wizard's own test uses (20–780) χ²ᵣ = 27.6 (τ 3.99, ρ 1.99, r0 0.385). The VV
model sits ~25 counts above the data everywhere the data are near zero (bin 25: data 0, model 25.3; bin 799: data 4,
model 25.9) — moving the IRF background region (0–30, 240–640, 400–780) does not change it. The test
`test_example_global_fit_recovers_the_simulated_lifetime_and_rotation` passes only because it never checks χ².

## `test/test_plugin_demos.py::test_every_shipped_demo_has_the_standard_contract` red at HEAD (found 2026-10-11)

status: resolved 2026-10-11 — every demo meets the contract (`python -m build_tools.dev_utils.demo_contract_audit --live` reports
no finding; `test_every_shipped_demo_has_the_standard_contract` measures **HEAD**, so it turns green with the commit). Each of
`core/pto_inspector`, `core/user_editor`, `fcs/fcs_merger`, `microscopy/clsm`, `ndxplorer`, `tttr/trace_browser` and
`tttr/tttr_image_browser` now exposes `DEMO`, `demo_folder()` and `make_demo(folder=None, *, overwrite=False)` over the shared
cache (`chisurf/plugins/demo_cache.py`: a stamp with the parameters and a checksum per file), draws a real **Load example**
control and starts its tour step 1 on it with an `await`; `alex_suite` and `bid_to_analysis` already drew theirs through
`action_button("example")`, which the audit did not recognise (it does now, `test_plugin_demos.py`). Found on the way: the
Trace Browser's old demo wrote *scans*, which the browser skips as image files, so its tour could never list a file; it now
writes two two-state SPC streams. The user editor's demo client was installed process-wide (it would have hidden the real
accounts until a restart); it is now held by the one window (`UserEditorModel.load_example`). Tests:
`test/test_demo_cache_plugins.py` and each plugin's tour test.

## emtk shell: Qt main-window controls it does not have yet (found 2026-10-11)

status: resolved 2026-10-11 — T-20261011-W9-WHOLE-GAPS: `KNOWN_GAPS` of
`test/native_emtk/test_emtk_shell_whole_parity.py` is empty. Ribbon captions and *Screenshot*: present on the File
and Main tabs, which the test now clicks through. Corner `?` / `Language: English` / console `?`: renames, checked
by drawn rectangle (`ALIASES`); the pin is new (`emtk.ribbon` pin, auto-fold, fold and tab kept between sessions).
*Menu Switch*: command plugins run from the shell (`EmtkShellApp.run_plugin_action`). Fit export/import:
`chisurf/core/fitting/fit_export.py` + emtk-drawn report pictures (`chisurf/emtk/fit_report.py`), RPCs `fit.export*`
/ `fit.import`. Log dock: `chisurf/emtk/shell_log.py` (Logging / RPC Monitor / History). Realistic-driver tests:
`test/native_emtk/test_emtk_shell_whole_gaps.py`. The original record:

The whole-app parity test (`test/native_emtk/test_emtk_shell_whole_parity.py` against
`shell_whole_qt_inventory.json`, see [testing](../workflows/testing.md) "Real-use QA matrix") first found 34 Qt
main-window controls that a user could not reach in the emtk shell, the whole ribbon among them. No slice owned the
ribbon, so no parity test could miss it. With the ribbon lane's working tree, the five ribbon tabs and the command
search are present. That leaves 23, each named in the shrinking `KNOWN_GAPS`:

* **Ribbon remainder**: the panel captions File/Application, File/Recent and Main/Window, plus three corner
  controls. Qt shows `?`, `Language: English` and the `P` pin/auto-fold; emtk shows *Help*, *EN* and a fold ▲. The
  ribbon owner decides whether those are renames (move them to `RENAMED`) or still gaps.
* **Fit export/import** (*Load Fit*, *Current Fit*, *All Fits*) in the menu, the ribbon and the toolbar. This is the
  S3 gap (ledger item 7).
* **Menu Switch**, an action-only entrypoint, which the shell does not offer (ledger item 8).
* **Screenshot**, the window screenshot command on the ribbon and the toolbar.
* **Log dock**: the Qt Logging dock has *Filter*, *History*, *Pause*, *Clear* and *hide*. The emtk Log dock is plain
  text.
* **Console `?`**: emtk captions it *Help*. This is probably a rename.

The test also checks one behaviour that no inventory shows: the console draws a matplotlib figure as a picture. The
Qt record has `console_inline_figure` ok. With the console lane's working tree the emtk console passes. Measure:
`QT_QPA_PLATFORM=offscreen python -m pytest test/native_emtk/test_emtk_shell_whole_parity.py` (4 pass on the
working tree). Trap: the uncommitted ribbon hunk in `main_app.py` reads `Ribbon.menu_open`, which the *installed*
emtk does not have, so run it with `~/dev/emtk` on `PYTHONPATH` until that lane commits.

## Real-use matrix: layout and tour defects outside the language checks (found 2026-10-11)

status: resolved 2026-10-11 — each item fixed at its root with a regression test and a screenshot read
(`CHISURF_E2E_MATRIX=lang_fr,lang_de,resize,size_800x600,realistic` over `traj_tools`, `traj_remove_clashes`,
`structure_tools` and `quenching_estimator` passes).

* **quenching_estimator**, the clipped *Coarse-grained structure* caption: emtk `checkbox` and `radio_button` drew a label
  wider than the line past the window edge; they now wrap it at the words (elide it with no room at all) and size the row to
  its lines (emtk `f479f3b`, `tests/test_emtk_im.py`). The number fields that drew empty were **not** a drawing fault: the
  sweep's *Load project…* picks a stub `{}`, and `ProjectFormModel.load_project_dict` replaced the whole state with it, so
  the project had no value to show. It now raises `ProjectValidationError` and keeps the state (quest `b84c88d`,
  `tests/test_form_model.py`; ChiSurf: `structure_tools/test/test_narrow_card_layout.py`). A second, real cause of empty
  fields in a narrow dock: a single-column form gave the label column the width of its widest label, so a field began past
  the edge; a lone control that does not fit beside its label is now drawn under it (emtk `d8ba4cf`,
  `tests/test_view_form_long_labels.py`).
* **structure_tools** at 800×600, *Project JSON* unreachable: the result tabs of the QuEst and docking cards were one
  `same_line` row that ran off the dock; `CardShell.tab_row` wraps them (`test_narrow_card_layout.py`).
* **Guided tour cards** and the tour's domain: with a named domain `EmTkHelpWindow` and `EmTkGuidedTour` of emtk looked text
  up in that domain and the toolkit's only; an untranslated text is now looked up once more in the default and every other
  registered domain (emtk `f479f3b`, `tests/test_help_guide_domains.py`). ChiSurf's own `chisurf.emtk.help_guide` names no
  domain and already translates titles (`test/native_emtk/test_tour_titles_translated.py`).
* **chimol in an embedded view narrower than 760 px** (the FPS editor's 3D View at the default hub width): `ChimolView`
  rendered below 760×420 at a larger size and scaled the picture down, so every menu was illegible. chimol now keeps its
  chrome at full size in a small viewport (menu bar and toolbar wrap onto further rows; the mouse block folds below
  640×420, the object list below 420×300; the user's own unfold is kept, and a fold the layout made is never saved), chimol
  `8212c1d`, `tests/test_narrow_viewport_chrome.py`; `ChimolView.min_size` is now 300×260
  (`test/native_emtk/test_chimol_view_narrow.py`, screenshots `chimol_view_420x300.png`). Open: in a viewport this small
  the info panel still covers most of the molecule until it is closed.
* **traj_tools**, fr, the drawn "to": it was the word *to* of the default atom selection `name CA and resSeq 1 to 256`,
  the *content* of a text field (mdtraj syntax), drawn word by word, not an untranslated caption. The matrix now skips text
  inside editable fields and the body of data tables (`test/e2e/test_click_all_plugins.py`, `FIELD_KINDS`). The same
  check flagged *burst/bursts* in the PTO inspector's object table, which is container vocabulary.

## Shared detector-setup editor in de/fr, found by the tttr_image_browser matrix (found 2026-10-11)

status: resolved 2026-10-11 — causes: table button cells (*Delete*, *Calc G*) and the section headers were drawn from
untranslated dict values; ~140 captions, tooltips and status messages of `channel_definition.py` were in no catalogue (the
extractor only sees `tr()` / `mark()` literals, and emtk translating a drawn string at draw time hides that); the button
columns were a fixed 62 px, so *Supprimer* clipped; the Detectors table dropped its columns at fixed pixel limits. Fix:
every caption routes through `tr()` (`mark()` in constructors and cached rows, translated where drawn), the extractor ran
and `chisurf_de.ts` / `chisurf_fr.ts` carry real translations (no unfinished entry of this file left), the button columns
take their minimum from the measured translated caption (`_ButtonCells.fit_columns`), and the columns the table drops
(`NARROW_COLUMNS`) are chosen from the measured translated headers. Screenshots of the Detector setup tab (800x600, de and
fr, detectors and a PIE window added) read: nothing clipped, *Löschen* / *Supprimer* whole, *Optisches Setup ...* inside
the form. Test: `test/native_emtk/test_channel_definition_translated.py`; re-derive with
`CHISURF_E2E_MATRIX=lang_de,lang_fr pytest test/e2e/test_click_all_plugins.py -m e2e -k tttr_image_browser`. Still English
in that tab and out of this editor's scope: the plugin's own *Image browser* tab label and status line
(`tttr_image_browser/gui/app.py`, `model.py` call no `tr()` at all).

## ndX window: *Screenshot* drawn in English in a German session (found 2026-10-11)

status: resolved 2026-10-11 — `modules/ndxplorer/ndxplorer/locale/ndxplorer_de.ts` translated *Screenshot* as *Screenshot*
(identical), which the matrix rightly flags against the ChiSurf catalogue's *Bildschirmfoto*; now *Bildschirmfoto* /
*Bildschirmfoto speichern* (uncommitted in the ndxplorer checkout). The ndX sweep no longer skips *Load example*
(`PLUGIN_SWEEP_SKIPS` is gone from `test/e2e/test_click_all_plugins.py`): the skip had hidden a real defect, the
Playback *Mode* and the Draw Mask *Mode* radios both drew the item id `mode0` (an item's id is the part after `##`), so the
disabled Playback radio let go of every press on the Draw radio and no click on it registered once data was loaded. The Draw
Mask model's attribute is now `brush_mode`; guard `chisurf/plugins/ndxplorer/test/test_native.py::
test_radio_choices_in_one_dock_do_not_share_an_attribute_name`. The guided tour keeps *Load example* drawn on its example
step even with a table open (`chisurf/plugins/ndxplorer/gui/app.py`), so an awaited control is never missing. Matrix
`-k ndxplorer` passes in base, `lang_de`, `resize`, `size_800x600` and `realistic`.

## Real-use language matrix: text drawn in English in a French or German session (found 2026-10-11)

status: resolved 2026-10-11 — the code paths below are fixed (owner: real-use QA lane); the German and French
catalogue backlog was translated the same day.

Found by `test_emtk_plugin_real_use[lang_de-*|lang_fr-*]`:

* A plot's title and axis labels were never passed through `tr` ("Counts", "Micro-time (ns)" in
  `synthetic_decay`). Fixed in emtk `e443eed` (`implot.setup_axis`, `Plot.set_title`).
* A caption padded to a shared label column (`chisurf/plugins/emtk_layout.py::LabelColumn`, used by 19 tools) was
  in no catalogue, so every padded caption drew English ("Regularization" in `irf_estimator`). Fixed in emtk
  `571952a` (`view_form._tr_label` keeps the padding and translates the words), and `LabelColumn` now measures the
  translated captions. Guard: `test/native_emtk/test_padded_captions_translated.py`.
* Layouts measured the English source and drew the translation, so "Suivant" was clipped at the anisotropy wizard's
  right edge. The same pattern was in `tttr_count_rate_analysis`, `user_editor`, `mmfdb_admin` and `fcs_correlator`
  (`_same_line_if_fits`). All five are fixed. Guard: `test/test_measured_text_is_translated.py`.
* A step list prefixed its check mark before translating ("✓ Files & fit", "[x] Welcome"). Fixed in
  `chisurf/plugins/emtk_wizard.py::navigation` and the anisotropy wizard.
* Two help-browser buttons whose German captions coincide ("Back" and "Prev" are both "Zurück") had the same id,
  because the caption was the id. Pressing the second pressed the first, which was disabled. Fixed with explicit ids
  in `chisurf/plugins/core/help/gui/help_app.py`. The matrix now reports such `id_collisions`.
* The filter fields' placeholder "filter" was untranslated (`emtk.widgets.basic.TextInput`, the data table). Fixed
  in emtk `2c55a95`.
* Catalogue backlog, which is not a code defect: `chisurf_de.ts` has 7198 of 12463 entries unfinished, and many
  visible captions are not extracted at all ("Generate", "Load Decay"). The matrix records these per plugin in
  `missing_translation` without failing.

## Help browser: 4.5 s per frame on a long page (found 2026-10-11)

status: resolved 2026-10-11 — emtk `3e1ebae`

`lang_de-help` timed out at 180 s, and the cause was not the language. After *Literature* is opened, each frame
re-wrapped about 400 paragraphs, and `_wrapped_lines` measured every candidate line whole, which is quadratic in
paragraph length. A frame took 4.5 s, or 6 s after *A+*. Wrapping now estimates a candidate from its words' widths
and measures the whole line only near the limit. The breaks are identical to the old rules over 600 random cases
in three fonts (`tests/test_wrap_cache.py`), and results are memoised per font state and width. The page now draws
in 70–300 ms. Trap: a sweep that "hangs" in a document viewer can be one slow frame repeated, so time a frame
before you suspect the harness.

## Wheel after the window moved under a still hand scrolled the old spot (found 2026-10-11)

status: resolved 2026-10-11 — owner: the resize-click lane (`emtk/native.py`, emtk `2021c7b`)

`emtk.testing_realistic.HostedDriver` on a hidden glfw window reproduced it. rendercanvas stamps a wheel event, like
a press, with the last *move* it saw. At emtk `84ce461` the press was corrected by the live cursor query but the
wheel was not. Guard: `tests/test_testing_realistic.py::test_hidden_glfw_window_wheel_after_the_window_moved_under_a_still_hand`.

## smFRET guide walk: defects in the burst tools and their guides (found 2026-10-11)

status: open — small rests; the wrong numbers it found are repaired and tested.

1. Burst Browser: large mean macro times are shown as `1.218e+04`; the tags of the E/S gate cover the axis labels.
2. Tool hub: the last entry of the rail is cut below about 1000 px, the status line at 800 px.
3. The acquisition's simulator has no form for species, kinetics and decay; they are set in JSON.
4. MaxEnt: a logarithmic axis over less than a decade has no numbers (emtk).
5. Burst tables that hold only rates and no photon counts cannot be corrected; make them again from the photons.

The full text is in commit def99bed7 of this file.

## Lifetime mixture, FRET structure fit and the shell's recording: found while porting the model editor (2026-10-11)

status: resolved 2026-10-11 — the four defects fixed at their root, each with a regression test (details per item below; emtk shell checked by `test/native_emtk/test_emtk_shell_recorded_models.py` with screenshots of the Structure page, the mixture and the recorded bunching term).

* **Resolution (2026-10-11).**
  1. *Lifetime mixture*: the app's *Lifetime* fit is IMP.bff's `tcspc_polarized`, whose published `lifetime_spectrum`
     named the decay's `spectrum` output — a port the polarised decay (spectrum from the anisotropy node) never writes,
     so the relay stayed at its placeholder `[0.]`. It now publishes the lifetime-spectrum node, and `publish_output`
     refuses an output port a structure's node does not write (imp.bff `fceece9ed`; tests
     `test/mcts/test_lifetime_mixture.py` there, `test/server/test_model_sections_service.py::test_a_mixture_mixes_a_lifetime_fit_made_in_the_app` here).
  2. *FRET structure fit*: N132 CA was walled in by its bonded neighbours at the 0.5 Å grid (found at 0.7 Å): the AV
     search left the anchor one stencil step at a time. IMP.bff's lattice search now lets the linker's first step reach
     every free voxel within `width + grid` (FRETraj's rule; FPS hops 3 voxels) — imp.bff `f2c272dc7`, a physics
     default with measured costs in imp.bff `okf/validation/fps_screening_ab.md` (FPS parity better: 24-pair rmsd
     1.20→0.87 Å, all 33 pairs resolve, p66+H 0→0.987 of FPS; Olga-radii agreement with the published table worse:
     0.71→0.90 Å; golden T4L-132 CB volume at 0.5 Å +33 %). 44/132 now gives a distribution (⟨R⟩ 51.1 Å). I100 is in the
     core and has no volume by any reference (FRETraj too), so 10/100 still has no distance — the error now names the
     label (`label 2 (residue 100 CA) has no accessible volume…`). D10 CA is still empty at 0.5 Å and found at 0.7 Å:
     the stencil away from the anchor is unchanged. Test: `test/models/test_fret_structure.py::test_t4l_ca_labels_give_a_distance_distribution`.
     **Decided 2026-10-11 (owner: "av defaults should be fps/olga defaults, take from there").** The hop is now FPS's
     first step, `0.5 W + 3 dg` (seed `LinkerInitialSphere = 0.5` plus one `LinkSearchNodes = 3` hop), not FRETraj's
     `W + dg`; the derived clearance is FPS's seed `0.5 W`; and every AV default (L 20, W 4.5, R 3.5, AV3 radii
     5/4.5/1.5, grid 0.9) comes from FPS's first dye preset and Olga's grid, declared once in imp.bff
     `include/ProbeAccessibleVolumeDefaults.h` and read by ChiSurf (`chisurf.core.structure.av.av_defaults`). The
     structure fit's labels moved with it (AV1 radius 4.0 → 3.5, grid 0.5 → 0.9). Measured numbers in imp.bff
     `okf/validation/fps_screening_ab.md`.
     **Decided 2026-10-11 (owner: "av go fast by default. all use same defaults").** (a) *Fast*: the FPS hop
     stays out of the seed only; the rest of the search walks the 74-neighbour stencil. FPS's hop from every node
     is ~4.6× the neighbours (342 vs 74) and was not built, as default or option. Accepted consequence: T4L-132 CB
     at W 4.5 is empty at a 0.5 Å grid and resolves at the 0.9 Å default (6 899 voxels); p66+H is 0.928 of FPS's
     volume. (b) *Same defaults*: the stragglers now read the declaration — imp.bff `LabelizerFRETOptions`
     (r 9/4.5/1.5, grid 1.5 → the AV3 radii 5/4.5/1.5, grid 0.9), its position template
     `data/template_av_position.fps.json` (W 0.5 → 4.5, grid 1.5 → 0.9, clearance 1.5 → derived), the volume
     containers' grid step (1.5) and `LabelDistribution`'s grid (0.5), the schema's defaults (now written from the
     constants); ChiSurf's dye-diffusion `Dye` group (W 0.5, R 3.0/1.5, grid 0.5 → `av_defaults()`),
     `dye_definition.json` (`av_linker_width` 0.5 → 4.5, guarded by `test/core/test_dye_definition_shipped.py`),
     the FRET plugin's `info` CLI and fps router fallbacks, the FPS card's radius fallback; chimol's AV fallbacks
     (W 0.5, grid 1.5 → `chimol.plugins.labelling.dyes.AV_DEFAULTS`, guarded against IMP.bff) and its dye library's
     *assumed* geometry (the labelizer reference's 9/4.5/1.5 → 5/4.5/1.5). Also fixed: the FPS card's Dye Preset
     looked up fps.json keys in a file that spells them `av_*`, so a preset set only the model.
     **Left different on purpose** (open front, in order):
     1. ~~*QuEST's dye catalogue*~~ — **closed 2026-10-12** (quest bdcf3e8). Generic values read the declaration
        (`quest.core.av.av_defaults()`/`av1_parameter()`): the project template (dg 0.5 → 0.9, 21.5/0.5/3.5 →
        20/4.5/3.5), QuEST's chimol-widget placeholder acceptor, `DonorDecay`/`AV` unset arguments, and here the
        quenching estimator's placeholder acceptor (`chisurf.core.structure.av.av_defaults`, test
        `test_emtk_quenching_estimator_clicks.py::test_a_placeholder_acceptor_takes_imp_bffs_av_defaults`). The
        named dyes keep their own L and R; their shared 0.5 Å width was a placeholder and is 4.5 (guard
        `quest/tests/test_av_defaults.py`). `tests/baselines/imp_bff.json` passes dg/W 0.5 explicitly, so no
        pinned number moved. ~~QuEST's own AV still cannot run~~ -- runs since 2026-10-12: QuEst moved into ChiSurf
        as the `quenching_estimator` plugin, ported to `IMP.bff.get_av` and the flat kernels (entry "QuEst moved
        into ChiSurf" at the top).
     2. ~~*chimol's IMP.bff AV backend is dead*~~ — **closed 2026-10-12** (chimol 4bd6a7a). The backend calls
        `IMP.bff.get_av_from_pdb` on the strip-masked copy (and `get_av_from_structure` when a contact volume is
        declared), probes that door at discovery, and the auto fallback logs one warning naming why IMP.bff is
        unusable (`imp_bff_absent_reason()`). fps.json validation had the same dead import
        (`IMP.bff.fret.fps_schema`) and now uses `IMP.bff.fps_schema_validate`. Guard:
        `chimol/tests/test_av_backend_imp_bff.py` (IMP.bff computes, with `AV_DEFAULT_*` for omitted parameters).
        The chimol plugin's `test_av_display.py` contour test asked for Euler 2 — never run while the backend was
        dead — and an AV at the 0.9 Å grid comes in several pieces (148L E119 Cy5: 3 components); it now asks for
        a closed (watertight) shell.
     3. imp.bff `resample_legacy` (`space_fixed=False`) keeps its frozen `max(1.5, W/2 + dg/2)` clearance and the
        FPS dye presets (`fps_linker_presets`) their per-dye values; the olga_t4l example fps.json files keep the
        published per-position values.
  3. *ProteinMC Structure page*: the shell sends a read file as the codec's record (`dataset.load` with `curve_data`);
     a structure had none, so the server fabricated an empty `DataCurve` named after the file. `_extract_curve_data`
     now sends structures (and groups of them) as structure records and the server restores them with
     `restore_structure`. IMP.cgmol was **not** needed to reproduce or to draw the page. Test:
     `test/server/test_shell_channel_datasets.py::test_a_structure_arrives_as_a_structure_and_proteinmc_models_it`.
  4. *Recording*: (a) each `dataset.load` restored a fresh reader and experiment with the same UID, so one TXT/CSV
     reader that read two files became two readers with one UID and two `filename`s; the server now binds a record to
     the session's live reader/experiment of that UID (`_live_identities`) and applies the newer configuration, as the
     client's single reader has it. (b) the FCS relaxation terms are topology: `GeneralFCSModel.get_state` and
     `MdfFCSModel.get_state` now record `n_bunching`/`n_anticorr` and `set_state` rebuilds them first
     (`BunchingTerms.set_count`). `capture_session` itself failed, not only the shell. Also fixed on the way: a group
     restored from a project lost its experiment and reader, so after an undo the emtk dataset list showed TXT/CSV
     groups with no type. Tests: `test/server/test_shell_channel_datasets.py`,
     `test/project/test_fcs_relaxation_topology_roundtrip.py`.
  ~~Left open: the server's `dataset.load` with `reader_name`+`filename` and no `curve_data` still fabricates an empty
  `DataCurve`~~ — **closed 2026-10-12**: `add_dataset` now reads the file with the registered reader it names
  (`find_reader` matches the display or the class name, as a server-mode client sends it) and refuses an unknown
  reader instead of inventing a curve. Tests: `test_shell_channel_datasets.py::test_a_named_reader_without_a_record_reads_the_file_on_the_server`,
  `test_service_robustness.py::test_add_dataset_with_an_unknown_reader_adds_nothing`. ProteinMC's run buttons
  (`background_run`) are now pressed by `test/native_emtk/test_emtk_shell_recorded_models.py::test_proteinmc_sampling_starts_and_stops_from_its_buttons`.
  Also seen (not caused by these fixes, reproduced without them): `pytest test/project` fails
  `test_session_transactions.py::test_invalid_staged_restore_preserves_live_datasets_and_fits` and
  `::test_file_read_errors_propagate_and_do_not_clear_live_state` — an earlier test (the `inprocess-proxies` case of
  `test_project_ui_capture_contract.py`) leaves `cs.imported_datasets` as the server-mode proxy, whose `__setitem__`
  raises `NotImplementedError`. Both pass alone. Owner: project tests' isolation.

* **Lifetime mixture cannot mix a fit made in the app.** `append_model` of a *Lifetime* (or any TCSPC) fit's model
  succeeds, then the mixture's `problem` raises `LifetimeSpectrumMixture 'mixture.models.1.mixture': lifetime
  spectrum 's0' is not (amplitude, lifetime) pairs`: the source's `lifetime_spectrum` output port reads `[0.]` even
  after `update()` with an IRF. `test/fitting/test_description_model.py`'s mixtures pass because they set the
  source's ports directly. Reproduce: `fit_create` *Lifetime* and *Lifetime mixture* on `Decay_577D.txt`, attach
  `Prompt.txt` as IRF, `mixture.model.append_model(lifetime.model)`, read `mixture.model.problem`. Owner: the
  described-model bindings (IMP.bff output ports).
* **FRET: Structure fit computes no AV distance.** On `test/data/atomic_coordinates/pdb_files/148l.pdb`,
  `av_distance_distribution` raises "cannot sample a distance: one or both labels have no states" for residues
  44/132 and 10/100 (CA), so every PDB added to the ensemble is skipped with a warning. Reproduce with
  `chisurf.core.models.tcspc.fret_structure.av_distance_distribution(Structure(pdb), axis, res_1=44, res_2=132)`.
* ~~**ProteinMC's Structure page fails in the emtk shell**: `chisurf/gui/plots/proteinMC.py:468` hands the dataset (a
  `DataCurve`) to chimol's `add_structure` ("Unsupported structure type"). The Qt shell draws it.~~ Resolved (item 3
  of the resolution above; the remaining fabricating path closed 2026-10-12).
* **The emtk shell's recording and autosave fail silently** (`chisurf/emtk/shell_session.py`, logged only):
  "cannot restore dataset …: inconsistent reader identity" once two files are read with one TXT/CSV reader, and
  "model GeneralFCSModel parameter count changed (44 != 46)" after a bunching term is added. `capture_session` over
  the same `SessionState` passes headlessly, so the difference is in the shell's channel. Owner: S3.
* Fixed on the way (same change): the Qt shell's history capture refused every action once a *Lifetime mixture* fit
  existed ("state changed after reconstruction": the derived source count was part of the state); the fit window's
  Fit page raised `KeyError: 'IRF'` when an IRF arrived after the page was built; *calc R0* wrote into a plain
  attribute (`FRETParameters.forster_radius` had no setter), so R0 never changed.

## Setup:Channel Definition: lost first save, Qt calibration and rename, shared-editor gaps (found 2026-10-01)

status: resolved 2026-10-11 — re-measured every bullet below against the tree: the first save survives `db.close()` (the repro prints 1 / 1;
`test/fio/test_setup_store_fresh_database.py::test_the_first_save_for_a_new_user_survives_closing_the_database`), the Qt wizard page with the calibration combo and
the rename path is gone (replaced by `chisurf/emtk/channel_definition.py`, whose rename keeps Public), and the shared editor now has a detector table, a compact
Setups row, `20:10` / `5:5` / `;` ranges (`parse_ranges`), Configure LUTs and Adjust shifts, last-used setup written and opened, and a bad file under any File Type
raising "Error:" with the timing unchanged (File Type is deliberately ignored on a calibration read, as in Qt). Click tests for each:
`chisurf/plugins/core/setup_channel_definition/test/test_emtk_channel_page.py` (108 tests with the store tests, green). Original finding follows.


Measured while giving `setup_channel_definition` its own tests.

* **The first setup save on a fresh MMFDB is lost without an error.** `setup_store.save_setup_row` calls
  `db.ensure_user(user)` first; `ensure_user` inserts through `dao.insert` and leaves that insert in an open transaction,
  and `save_setup`'s own transaction nests inside it and never commits, so closing the handle rolls both back
  (`save_setups` still returns `True`, the Qt tool still says "saved successfully"). Reproduce (5 lines):
  `db = MFDatabase(p); setup_store.save_setup_row(db, CONFIG, "Mine", {"windows": {}}, user_id="brand_new_user");
  len(db.list_setups())` is 1; `db.close(); len(MFDatabase(p).list_setups())` is 0.
  `test/fio/test_setup_store_fresh_database.py` passes because it reads on the same connection. Fix: commit in
  `ensure_user` (mmfdb) or wrap it in `self._transaction()`; add the reopen assertion to that test.
* **Qt calibration combo never lists a snapshot.** `DetectorWizardPage._populate_calibration_combo` and
  `_on_calibration_changed` call `setup_id_for_name(name, user)`; the function takes `(name, user_id, prefix)`, the
  `TypeError` is swallowed and the combo stays at "Latest". The emtk toolbar lists and applies snapshots.
* **Qt rename drops the Public flag.** `tttr_detector_setups._setup_row_data` returns `setup_data` without `_is_public` /
  `_owner`, so a renamed public setup is stored private. The emtk toolbar (core `ChannelDefinition`) keeps it.
* **Shared editor (`chisurf/emtk/channel_definition.py`, another stream's) gaps**: detectors are stacked blocks, not a
  table; the Setups tab stacks its buttons full width; the last tab cannot be restored (the editor owns the tab state);
  microtime ranges reject `20:10`, `5:5` and `;` separators that Qt accepts; with a fixed File Type the reader accepts any
  bytes and overwrites the timing (`xfail` test); no "Configure LUTs" / visual "Adjust shifts" hand-off; the last-used
  setup is neither written on selection nor opened at start (`ChannelDefinition.refresh_setups` drops `last_used`).

## emtk games have no sound (found 2026-10-01)

status: resolved 2026-10-11 — one backend for all five emtk games. emtk `2f089cc`/follow-up adds `emtk.audio.AudioOutput` (Qt-free: PCM
to a temp WAV, played by `afplay`/`paplay`/`aplay`/`ffplay`, loops tiled to a minute, at most eight effects at once) and a `focus_gained` hook
beside `focus_lost` in the Qt host. The synthesis (band-limited oscillators, eight-bar pieces, shipped CC0 clips) moved from `chisurf/gui/chigame`
to the Qt-free `chisurf/core/audio/` (the Qt `Audio` class stays in chigame); `chisurf/plugins/misc/games/_audio.py::GameAudio` joins them and every
`make_app(audio=AUTO)` builds it, so the shared `sound_toggle` is live whenever a player exists and greyed when none does. Focus loss mutes without
touching the preference and `focus_gained` unmutes (the hub forwards both). Tests: `emtk/tests/test_audio.py`,
`chisurf/plugins/misc/games/test/test_game_audio.py` (all five games), `games/conftest.py` keeps the suites silent. Needs the pinned emtk to carry
`emtk.audio` (bump `pixi.lock` after the emtk push); an older emtk makes `default_audio()` return None, i.e. the greyed switch, never an error.
Original finding follows.


**Measured** on the four ported games (number_quest, pong, tetris, minesweeper): the Qt games play music and effects through
`chisurf.gui.chigame.audio.Audio`, which uses `qtpy.QtMultimedia.QSoundEffect`; the emtk apps take an `audio` object with
`sfx` / `set_enabled` / `close`, and their factories pass none, because emtk has no audio output. Their Sound switch therefore
changed nothing; it is now greyed with the tooltip "No sound here: this window has no audio output." (number_quest
`bdf892ca5`, the other games in their own commits). Reproduce: `app = make_app(); app.set_sound(); app.sound_enabled` stays
`False`. *Not fixed here:* an audio backend is new infrastructure (emtk or a shared ChiSurf module), not part of a port; the
only Qt-free player in the tree is `chisurf/plugins/tttr/audifier/native_playback.py` (a WAV file per playback through
`afplay`/`ffplay`/`aplay`), too coarse for music loops and per-event effects. The factories accept `audio=` for when one exists.

## quest: the plugin's RPC layer targets a backend the package does not have

status: resolved 2026-10-11 — the backend is `quest.rpc` (contract, services, dispatcher; the plugin followed in aa298e6c6) and all sixteen `quest.*`
methods register: `chisurf/plugins/quenching_estimator/test/test_plugin.py::...::test_the_manifest_declares_exactly_the_methods_quest_registers` pins the manifest
list to what `register_services` registers (and to 16). Quest imports again (26 plugin tests pass). Still open and separate: the QuEst legacy Qt surface (entry
"QuEst legacy surface clips controls"). Original finding follows.


**Found 2026-07-28.** Starting the GUI logs

```
Failed to register services for plugin 'quenching_estimator'
ModuleNotFoundError: No module named 'quest.backend'
```

`chisurf/plugins/quenching_estimator/` is deliberately a thin shell: its
`rpc/services.py`, `api/contract.py` and `api/client.py` all forward to
`quest.backend.services` / `quest.backend.contract` so the CLI, the web backend
and ChiSurf share one implementation of the sixteen `quest.*` methods the
manifest declares. That backend package does not exist -- not in the checked-out
`modules/quest`, and not on any of its branches (`git ls-tree` over `master`,
`main`, `dev`, `devel`, `development`, `chisurf-pin` shows only `quest/lib` and
`quest/settings`). So every `quest.*` RPC is unreachable, and the plugin's own
tests for the contract cannot run either. The GUI entry point still works: it
imports `quest.gui` directly and never touches the backend.

**To close it:** write `quest/backend/{contract,services}.py` in the quest
repository, over `quest.core` / `quest.api`, matching the schemas already in
`chisurf/plugins/quenching_estimator/manifest.json` (that file is the contract's
written form). It belongs there, not here: a second implementation ChiSurf-side
is exactly the `LAY-01` duplication the shell was built to avoid. Until then the
failure is a logged registration error, not a crash.

## Burst plugins whose Qt tool is still shipped: W9 phase 1 skips (found 2026-10-10)

status: resolved 2026-10-11 — no Qt entrypoint remains in `chisurf/plugins/burst` (burst_fusion and clsm retired 2026-10-10, burst_selection and burst_mle_analysis 2026-10-11).

* **burst_fusion** and **clsm** (`chisurf/plugins/microscopy`): retired 2026-10-10. Both failed the W7 click-all for reasons that were not in the emtk apps' controls: burst_fusion's `BurstFusionApp` exposed neither `busy` nor `running`, so `Driver.settle` returned while the fusion worker was still going and the next awaited button was disabled (a race, ~1 run in 3; now `BurstFusionApp.busy`); clsm shipped no demo (new `clsm/demo.py`, a small simulated PTU through the flow-map simulator) and its file dialog stayed open and modal after a file it could not use, disabling every action. Qt `gui/tool.py` deleted, `gui` dropped from both manifests, burst_fusion's Qt-run parity test now reads `tests/qt_reference.json`, guide screenshot scripts render the emtk apps.
* **burst_selection** and **burst_mle_analysis**: retired 2026-10-11. Deleted: `burst_selection/gui/{tool,app,sections,gmm_settings_dialog,display_view_model,timeline}.py`, `gui/burst_display.view.json`, `gui.py` (a module the `gui/` package shadowed), `wizard.py`; `burst_mle_analysis/{wizard,utils}.py`, `gui/app.py` (the hosted emtk shell over the wizard), `gui/mle.view.json`, `gui/guide_wizard.json`; `gui` dropped from both manifests; `gui/fit_view.py` kept, cut to the two wizard-free functions the native app uses. Order of work: control inventory first (`okf/plugins/emtk-ports/<id>/qt-retirement/`: `before.json`/`before.png` of the Qt widget, the union `after.json` of the emtk app over every dock, `deliberate.json`, `compare.json` with `lost: []`, no control without tooltip, Qt-free), then the Qt numbers recorded to `tests/qt_reference.json` of each plugin, then the tests mapped, then the deletion.
  * **Controls ported to the emtk apps because the inventory found them missing**: Burst MLE "From database" / "IRF from database" / "Background from database" (the Qt `Database` buttons of the three file lists, `DatasetPicker`), the detector's G / l1 / l2 and scatter rate (IRF tab) and r scatter / r experimental (result line), the current file's name under the decay plot and the inspected burst's file, restoring the settings from a burst-analysis folder (`MleViewModel.load_settings`); Burst Selection "Pool all files" (burst table, histogram, scatter and summary of every file together: guides 29 and 35 pool ten repeats) and the per-detector mean photons in the Summary.
  * **Deliberate differences, not ported**: (1) the Qt diagnostics stacked the selected files on one concatenated timeline; the emtk plots show the active file (window start and length in seconds replace the First / Last photon boxes; select another file to see it, and Pool all files for the table and histogram). (2) The Qt wizard skipped an MLE export whose inputs and settings were unchanged ("Unchanged", Restart refits) because the workflow shell ran it on every Next; the native hub never runs the MLE step on Next, the user presses Fit bursts, so there is no gate (and writing the fits as `.pto` runs is being reworked by the W4 lane). (3) The Qt MLE file list had a check box per file and All / None; the emtk list removes a row instead. (4) The Qt tool seeded its filter from `default_analysis_settings()` (invert on, no gap fill); the model starts from the photon-filter page's defaults the Qt tool showed on opening (`test_the_defaults_are_the_photon_filters_pages`).
  * **Qt-run numbers now read from files**: `burst_selection/tests/qt_reference.json` (the burst tables of both raw files, 198 bursts: `test_same_bursts_as_the_qt_tool`), `burst_mle_analysis/tests/qt_reference.json` (burst indices, header timing, the green and red one-click fits, IRF/background arrays, the displayed curves, the batch lifetimes of 2980 bursts x 2 detectors, the exported `b?4` headers: `test_mle_engine.py`, `test_mle_session_end_to_end.py`), `test/plugins/fixtures/burst_selection_plot_reference.json` (hashes of the six plots, now held by `test/plugins/test_burst_selection_plot_reference.py`: selected traces, decays, duration and preview histograms bit-identical; the all-photon traces differ by 3 to 4 edge samples from the Qt concatenated timeline).
  * **Test mapping** (about 120 Qt-driving tests): `test_new_gui.py` (36) became `test_diagnostics.py` (macro offsets, histogram data, proximity ratio, durations, count rate, destinations, gate mismatch), `test_client.py` (client forwarding and diagnostics) and `test_emtk_native_behaviour.py` (defaults, filters reaching the analysis, MMFDB context, previews, window clamping, plot curves and thinning, pooling); `test_filter_ui_elements.py`, `test_filter_settings_form.py`, `test_gmm_settings_dialog.py`, `test_photon_range_controls.py`, `test_display_form.py`, `test_construction_smoke.py`, `test_preview_does_not_search.py`, `test_diagnostics_survive_preview_failure.py`, `test_emtk_parity.py` and `test_timeline.py` are covered by the same files (widget-only assertions on layout, folding, docks, toolbars and Qt fakes were deleted: the controls are the emtk app's, tested by its click tests); `test_tttrlib_wizard_modes.py` tests the shared `BurstSearchForm` and moved to `test/gui/test_burst_search_form_host_combo.py`; `test_emtk_native_model.py::test_same_bursts_as_the_qt_tool` reads `qt_reference.json`; `test_proximity_ratio_is_not_faked.py` kept its Qt-free half. MLE: `test_mle_gui_end_to_end.py` became `test_mle_session_end_to_end.py`, `test_mle_engine.py` and `test_state_split.py` call the engine and `state_split` instead of the wizard, `test_emtk_mle_no_invented_data.py` keeps the plot spy and the pure tests, `test_dock_shell.py` and `test_file_list.py` were Qt widgets (deleted), the four `test/gui` MLE files became `test_emtk_mle_models.py` (model choice and editing, timing calibration, demo, settings restore, freezing, auto binning) and the MLE reuse-gate tests of `test_burst_reuse.py` were deleted with the gate; `test/plugins/test_burst_selection_chiplot_parity.py` became `test_burst_selection_plot_reference.py`, `test/plugins/burst_selection/test_export_guards.py` runs against the model.
  * **Guide screenshot scripts** `guides_02_14.py` (guide 13), `guides_15_25.py` (21) and `guides_26_36.py` (29, 33, 35) now render the emtk apps and the six figures were regenerated; guide prose for 13, 29, 33 and 35 was updated (the pooled GMM of the ten files reads PR 0.031 / 0.428 where the Qt figure's caption said 0.023 / 0.400; same estimator and data path; the old numbers were not re-derived).
  * Left over, not Qt: `burst_selection/gui/adapter.py` still holds helpers that take the photon-filter wizard (`analyze_file_for_wizard`, `gmm_settings_from_wizard`, `save_current_selection`, `combine_ui_dataframes`, ...) and nothing calls them any more except the re-exports of `gui/__init__.py` and `test_burst_settings_restore.py`; they go when that shared wizard does.

## The forbidden-communication guard's counts grew instead of shrinking (found 2026-10-10)

status: resolved 2026-10-10 — 3 hits in 2 files remain (from 69 in 20): the `cs.run(...)` console-macro strings in `chisurf/gui/main.py` (current fit, console init) and `widgets/experiments/ics.py`, kept because the string is the recorded macro. GUI writes go through `chisurf/core/api/live_edit.py`; reads through `fit_objects()`/`dataset_objects()`.

Causes and fixes in `test/test_forbidden_communication.py`:

* **Files were scanned twice.** `SCAN_DIRECTORIES` nest (`chisurf/gui` contains `gui/widgets/fitting`, `gui/plots`, ...), so those files were collected from two roots and their counts doubled (`fit_controller.py` 16 was 8 real hits). `_collect_files` now dedupes.
* **`x.value == 1` counted as a mutation.** The parameter-mutation regex now requires an assignment (`=(?!=)`).
* **A plugin's own parameters counted.** Parameter-mutation and fit-method patterns count only in a module that can reach a chisurf fit (`FIT_CONTEXT`: names `chisurf.fits`/`cs.fits`/`current_fit`, the fitting client / `ChiSurfAPI`, `FittingParameter`, or `fit.run/update/fit_range`), and `self.x = ...` (the object's own attribute) never counts. Derived from the module's code, not from file names.
* **Test modules** (`test/`, `tests/`, `test_*.py`, `conftest.py`, `fakes.py`) are no longer scanned: they set up and assert on the process-global session on purpose and are not GUI clients. `{"cs": chisurf.cs}` handed to a console/script namespace (code_editor) is exempt.
* Negative tests added: a new fit poke is caught, own parameters / comparisons are not, nested roots scan once.

The shell files: `builtin.py` 6 to 2 (four copies of the `cs.fits` index lookup became one `_fit_index_of`), `parameter_table.py` 6 to 5, `main_helper.py` 24 to 12, `fit_controller.py` 12 to 8. Reads of the session's fit/dataset objects now go through the new `chisurf.core.api.fit_objects()` / `dataset_objects()` snapshots (also used by burst_selection `api/io.py`, batch_analysis, irf_estimator, maxent_decay) instead of `chisurf.fits` / `chisurf.imported_datasets`.

Still open (counted, not fixed): the remaining 69 hits are real writes to fit parameters / fit methods (`main_helper` restore-state, `parameter_table` fallback when no controller, `fit_controller` `fit.update()`/`fit_range`) that need `FittingClient.set_parameter_*` / `link_parameters` / `set_fit_range` routing with their dialogs' behaviour tests; `accurate_fret/parameters.py` and `lightpath_simulator/core/parameters.py` hold plugin-own `FittingParameter`s and still match because the type name is in `FIT_CONTEXT`.

## The run picker cannot tell the burst analyses apart (found 2026-10-10)

status: resolved 2026-10-10 — MLE, H2MM and burst FCS each write a run of their own (`mle <hash>`, `h2mm <hash>`, `burst fcs <hash>`, via `burst_container.analysis_run`) with `derived_from` the burst table they read, so lineage runs result -> `.bur` -> photons and the picker lists 4 runs (search, MLE incl. IRFs, H2MM, FCS). `export_burst_folder` takes a parent burst table as grid. Guard: `test/fio/test_burst_folder_export.py::test_mle_h2mm_fcs_are_runs_of_their_own_derived_from_the_burst_table`; e2e `run_picker` is now a plain assertion. Open remainder: batch rows do not carry the burst run, so the parent is the container's most recent search unless the source is `m.pto/<run>`.

After selection → MLE → H2MM → sub-ensemble decay → burst-wise FCS on the Burst Selection demo, the container holds every
table (`mle green`/`mle red`, `h2mm`, `burst fcs`, `<run>/sub-ensemble decay`), each with `lineage()` ending at the
embedded `bs_demo.spc`, but `run_rows_for(pto, operation="")` lists **2** runs: the burst search, and one `(top level)`
row into which MLE, H2MM and FCS are folded, because those writers name their tables at the container's top level
instead of under the run they read (and record the photon stream, not the run, as parent). The decay is under the run
and so is not a row of its own. Measure: `pytest test/e2e/test_release_scenario.py -k run_picker` and read
`renders/e2e/release_scenario/result.json` (`run_picker.observed.rows`). Blocks: picking an analysis to continue from, and
`lineage()` chaining selection → analysis (W4 step 5). Fix in the writers (`burst_mle_analysis/core/export.py`,
`burst_h2mm` backend, `burst_fcs_correlator/core/export.py`): write each as a run with `derived_from` the source run.

## An autosave tick during a running sampling job fails to capture (found 2026-10-10)

status: resolved 2026-10-10 — the autosave capture passes `skip_if_busy`; the owner answers `{ok, busy}` while any `fit.sample`/scan job is live (`has_running_fit_job`), the client raises `ProjectCaptureBusy` and the tick logs at debug and tries again next tick. Guard `test/server/test_services_projects.py::TestAutosaveDefersWhileAJobMovesTheFits`. Explicit saves still capture immediately.

Intermittent: in one of six scenario runs, the 1 s autosave tick that fell inside a server sampling job logged
`Project autosave failed … SessionCodecError: model '<uid>' prediction changed after reconstruction` (the sampler moves
the model's parameters while `capture_session` rebuilds it). The next tick after the job succeeds, so nothing is lost and
no dialog appears, but the log shows an exception. Measure: drive the scenario with `interval_s=1` and grep
`worker.log` for `Project autosave failed`. Cause: the capture's reconstruction check compares live vs rebuilt predictions, and the sampler rewrites parameters between the two.

## A `.pto` read with the setup's vendor routine parsed the container as raw SPC (found 2026-10-10)

status: resolved 2026-10-10 — `staging.open_tttr` always auto-detects a `.pto` (the routine describes the embedded vendor file); guard `test/fio/test_staging.py::test_a_container_ignores_the_vendor_routine_of_its_setup`.

Burst Selection on the demo container found 2 bursts instead of the 12 planted: its setup's `"SPC-130"` reached
`tttrlib.TTTR(pto, "SPC-130")`, which read the container's bytes as SPC records (13 892 "photons" for 8 501).

## *Decay from selected bursts* never registered the decay as a dataset (found 2026-10-10)

status: resolved 2026-10-10 — `burst_selection/api/io.py::_register_decay` uses a local `ChiSurfAPI` when a main window runs (nothing sets `chisurf.api`); guard `burst_selection/tests/test_run_picker.py::test_the_decay_is_registered_with_the_running_session`.

## Opening a project over unsaved work asked "Save changes?" twice (found 2026-10-10)

status: resolved 2026-10-10 — `project_helpers.open_recent_project` no longer guards before `replace_project`, which asks the window's guard itself; the release scenario's `reload` step asserts one prompt.

## The sample/analysis export writes database column names under flrCIF categories (found 2026-10-10)

status: resolved 2026-10-10 — the export maps columns to declared items (`_FLR_EXPORT_COLUMNS` in mmfdb `repository.py`; chemical descriptors moved to `_flr_probe_descriptor`; `database_hosted` YES/NO; `mmfdb_flr_ext.dic` 1.11 declares the nine items flrCIF has no home for) and `read_graph_cif` escalates every keyword no dictionary declares, in any category. Guard: mmfdb `tests/test_flr_export_items.py`. Earlier text below is the original finding.

`MFDatabase().export_flr_cif_to_text()` serialises SQL column names, not dictionary items: `_flr_fret_analysis.analysis_id`,
`.sample_id`, `.method`, `.details` where flrCIF defines `_flr_fret_analysis.id`, `.experiment_id`, `.type`. python-ihm
therefore raises `UnknownKeywordWarning` for them (category warnings are clean). Measure:
`python -W error -c "import ihm.reader as r; r.read(open('x.cif'), warn_unknown_keyword=True)"` on any
`write_single_cif` output. The provenance categories are unaffected and `read_graph_cif` only escalates keyword warnings for
`_mmfdb_` categories, which is why the round-trip tests are green. Fix: map columns to dictionary items through the
`_mmfdb_schema.column_name` mapping when exporting, then make `read_graph_cif` strict about every keyword.

## Project round-trip tests still build the pre-v5 project payload (found 2026-10-10)

status: resolved 2026-10-10 — fixtures now come from the real v5 writer (`test/fio/v5_payload.py`, `capture_session`); the archiver was not loosened (a pre-v5 fit is refused with a ValueError), and `restore_project_from_artifacts` was ported to v5 fit records and version-scoped dependency edges. Earlier text below is the original finding.

mmfdb's archiver (`project_archiver.archive_project_to_mmfdb`, since "the validated canonical payload is the sole restore
authority") needs v5 fit records (`fit["uid"]`, `members[].model.parameters[].uid`). 26 tests in `test/fio`
(`test_mmfdb_project_roundtrip.py`, `test_fdb_analysis.py`, `test_mmfdb_chinet_*`, `test_sample_manager.py`) still hand-build
the older shape and die with `KeyError: 'uid'`. Measure: `pytest test/fio -q --deselect <the cross-writer CLI test>` ->
27 failed (26 here + the CLI one below). Port the fixtures to the v5 shape (see `mmfdb/tests/test_pto_cif_roundtrip.py::_project_payload`
for a minimal valid one); do not loosen the archiver.
Five `test/fio/test_container_cross_writer.py` tests also fail here only because `/Users/tpeulen/dev/tttrlib/build/bin/tttr`
cannot load `libhdf5.200.dylib` (environment, see the IDE-roots note); the Python writer is unaffected.

## A linked parameter edited in one fit does not refresh the fits that follow it (found 2026-10-10)

status: resolved 2026-10-10 — the `fit.update` service/action, `ChiSurfAPI` local paths and the GUI no-transport fallback now call `chisurf.core.fitting.link_propagation.refresh_link_followers`, which updates every fit linked (transitively) to the recomputed one once each; the probe's manual `update()` of non-owning fits is gone; guard `test/fitting/test_link_propagation.py`.

Editing `E` of a `ParameterTransformModel` fit in its GUI recomputes that fit, but a fit linked to it
(`Pda2cSimpleModel` in the all-model document probe) keeps its old prediction until its own `update()` runs:
followers pull a linked value only when they update, nothing pushes the edit to them. Measured by
`test/gui/test_all_model_document_gui.py` (ParameterTransformModel case); the probe
`test/gui/scientific_document_gui_probe.py` currently calls `update()` on the non-owning fits itself, which
hides the defect. Fix in the product (refresh link followers on a parameter edit), then drop that probe step.

## Two click tests fail only when run after their neighbours (found 2026-10-10)

status: resolved 2026-10-10 — both were leaked process-wide state, not test logic.

Fusion: a Qt-hosted emtk window in an earlier test (`emtk.qt_host.use_qt_clipboard`) leaves a paste hook installed on
`emtk.clipboard`, and that hook outranks `clipboard.receive`, so `paste_into` pasted the Qt clipboard (nothing) and the
detector definitions came back `{}`. Bisected by node ids: any of `alex_suite`, `burst_analysis` plus the one node
reproduced it; the node alone passed. `paste_into` now holds the text in a hook of its own for the paste and restores the old one.
Lightpath: `mmfdb.config` keeps a process-wide runtime config that outranks `MMFDB_DATABASE_PATH`, so a test elsewhere that
called `configure_runtime` without `reset_runtime_config` pointed the window at its database. The `hermetic` fixture
(`lightpath_simulator/tests/test_emtk_lightpath_parity.py`) now resets it before and after. The lightpath failure could not be
re-reproduced in a 3000-test `plugins/core` run, so that half is a hardening on the identified mechanism, not a measured fix.

## Guide screenshot scripts still import retired Qt calculator tools (found 2026-10-10)

status: resolved 2026-10-10 — the eight grab functions (psf, rics_precision, phasor, fcs_saturation, lfcs_sim, irf_estimator, synthetic_decay, h2mm) now build the emtk app and render it with `emtk.testing.Driver` (`docs/guides/screenshots/emtk_shot.py`); all PNGs regenerated and read. The fcs_saturation caption said 0.2 mW for numbers that are the 2 mW state; fixed.

The Qt `gui/tool.py` of psf_calculator, rics_precision, phasor_calculator, fcs_saturation_calc, fcs_lfcs_sim,
irf_estimator and synthetic_decay were deleted (W9 phase 1), but `docs/guides/make_screenshots.py` (lines ~392,
1231, 1988, 2038), `docs/guides/make_screenshot_psf.py:51`, `docs/guides/screenshots/guides_15_25.py:286` and
`guides_56_65.py:16` still import them, so those screenshot functions raise ImportError. Re-derive with
`grep -rn "gui.tool import" docs/guides`. Fix: render the emtk app headlessly (emtk.testing.Driver) instead.

## emtk: a one-line field keeps the keyboard after a click elsewhere (found 2026-10-10)

status: resolved 2026-10-10 — emtk 6b5c637: input_text drops its nav focus on an outside click; the ALEX test is a normal test now.

After typing in a one-line field (ALEX creator's file path or Period) and pressing Enter, a click on another control
clears the field's click focus but not its keyboard focus, so a following double-click into a table cell sends the
typed keys to the old field ("2400" tried to load a file named 2400). Cause: `~/dev/emtk/emtk/im_widgets.py` near
line 1700 clears only the active id; `text_editor` near line 4977 clears both. Owner: emtk (fix there with a test).
Strict xfail in `chisurf/plugins/tttr/ptu_alex_creator/test/test_ranges_and_autodetect.py` flips when fixed.

## boarding wizard: "Create missing files" never creates `settings_chisurf.yaml` (found 2026-10-01)

status: resolved 2026-10-10 — ruled: a missing user `settings_chisurf.yaml` means release defaults; the status row reads "defaults" and `settings_ok` needs only the settings folder, in both wizards (shared `utils`/`view_model`).

**Measured** on a fresh temporary settings folder (`CHISURF_SETTINGS_DIR`), Qt wizard and emtk app alike
(`test_create_missing_writes_only_missing_files`):
the Settings step lists `settings_chisurf.yaml` as **MISSING** and, because the step's check mark needs that file
(`BoardingViewModel.settings_ok`), the step has no mark; pressing **Create missing files** changes nothing about it.
*Cause:* `copy_settings_to_user_folder` skips `settings_chisurf.yaml` on purpose (the core reads it as defaults overlaid
by the user's file); the wizard still treats it as required. Only **Restore defaults (overwrite)** writes it, which pins
every default of the release, the thing the core avoids. *Not fixed here:* the emtk port must stay at parity with the
Qt wizard, and the fix is a decision about the wizard's meaning (report a missing user file as "defaults in use", not
MISSING, and drop it from `settings_ok`). Both wizards need the same change in `boarding/utils.py` and
`boarding/view_model.py`.

## ALEX hub: Accurate FRET opens no table from the container run (found 2026-10-10)

status: resolved 2026-10-10 — W4: the hub no longer calls the removed `_editor_to`; a run handed to a busy step is kept.

**Cause** (found while landing the run handoff): `AlexHubApp._to_accurate_fret` called `self._editor_to(...)`, a
helper removed when the burst workflow moved to one authoritative acquisition setup, so the hand-off raised
`AttributeError` before it reached `controller.load(run)`; the hub swallowed it as a one-line status. The call is
gone, and a run handed to the step while it is still busy (reading its dye catalogue) is now kept and taken up as
soon as the step is idle instead of being dropped. All 13 hub tests pass. The original measurement follows.

**Measured** with `chisurf/plugins/burst/alex_suite/tests/test_emtk_native_hub.py::test_next_alone_takes_the_demo_from_files_to_an_es_histogram`
(identical on HEAD 4a4278771 and with the single detector-setup store): Next walks Setup → Files → Alternation → Burst
search (>300 bursts, `ctx.burst_folder` is `alex_demo_alex.pto`) → Background (diagnostics computed) → Accurate FRET, whose
`model.filename` stays `""` instead of naming the `sliding_window` run. The log shows `MMFDB RPC failed:
mmfdb.objects.put: Authentication required` during the walk. Owner: W4 (`.pto`-first burst workflow, run picker) — the
Accurate FRET step must read the selected run from the container. Not worked around.

## Detector setups have two stores, and a picker sees only one of them

status: resolved 2026-10-10 — `chisurf.core.data_io.detector_setups` is the one store (MMFDB when available, else the canonical JSON, for both save and load); the RPC service, every picker and the wizard read it, a rejected write is a service error, and the ALEX double-write is gone. Guard: `test/fio/test_detector_setup_single_store.py`.

**Found 2026-09-08.** A detector setup can be written two ways and read two ways,
and the pairs do not line up:

| | writes to | reads from |
|---|---|---|
| `detector_setups.*` RPC (`DetectorSetupClient`) | the settings **JSON** (`chisurf.core.data_io.detector_setups`) | the same JSON |
| every `SetupSelector` picker in the GUI | — | `chisurf.gui.widgets.wizard.tttr_channeldefinition.load_detector_setups` |

The wizard loader reads **MMFDB** when MMFDB is in use, and in that branch it
never falls back to the JSON — the pickers pass `skip_migration=True`, so the
JSON is not imported either. A setup saved through the RPC store is therefore
invisible in every picker, permanently and silently.

Found because the ALEX Suite's alternation step publishes a setup through the
RPC store and then shows it in a `SetupSelector` beside it: the combo listed
nothing while the workflow, the burst search and Accurate FRET all had the setup
and were using it.

Worked around locally, not fixed: that one picker reads a **merge** of both
stores (`_merged_setups` in
`chisurf/plugins/burst/alex_suite/gui/alternation.py`), and the step writes to
both. Every other picker in the application still reads MMFDB only.

The real fix is a ruling on which store is authoritative, and it is not a
drive-by: `save_detector_setups` swallows an MMFDB failure (seen here as
`FOREIGN KEY constraint failed` in a scratch database with no user row) and
reports success, so a store that is silently rejecting writes looks like one
that is empty.

## A simulated molecule's photon yield depends on its *index*, not its physics

status: resolved 2026-10-10 — re-measured on tttrlib 0.27.0: six identical molecules via `simulate_clsm_molecules` yield 411/385/344/353/352/348 photons (5×5 sums), Poisson scatter with no index dependence.

**Found 2026-08-10** while building the mixture test set for segmentation and
region-wise MLE ([PRD-92](/prds/prd-92.md)).

In tttrlib's `SimEngine`, the photons a fluorophore emits are a fixed function
of the order it was added to the system. Measured with identical species,
identical brightness and identical lifetimes:

| index | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| photons | 659 | 32,336 | 169,099 | 97,421 | 473 | 2,947 |

The numbers do not move when the molecules are placed anywhere else on the
grid, and adding more molecules extends the sequence without changing the
earlier entries — `n=2` gives `[659, 32336]`, `n=6` gives the whole row above.
A molecule measured **alone** yields 20–45 photons wherever it is put, so the
index is doing all the work.

Ruled out by measurement rather than by reasoning: the lifetime (a uniform-τ
field gives the same row as a mixed one), the species layout (one shared
species with four fluorophores equals one species each), `independent_molecules`
(`True`/`False`/default identical), and the excitation PSF (widening it 2.3×
scales every entry and leaves the ratios alone). The photons land *at* the
molecule, so this is not misattribution to the wrong pixel.

**Explained 2026-12-28.** The species of this test had r0 = 0.38, and the simulator gave each
molecule one random direction; see "The example of Region MLE and Spot Finder" above. The
compensation described next is gone.

**Compensated, visibly, in one place.** `test/data/mixture/make_mixture.py`
scales each blob's brightness by the measured per-index yield, which is linear
and exact (60294 / 59958 / 64110 / 74950 photons for a target of 60000). It is
written in the fixture generator rather than inside the simulator so that
deleting it is a one-line change once the engine is fixed — and so that nobody
reads the even test field as evidence the simulator produces one.

Fix belongs in tttrlib's `SimEngine`, in whatever indexes per-molecule
excitation or RNG streams.

## A simulated photon stream cannot be persisted, and the HDF5 path aborts the process

status: resolved 2026-10-10 — re-measured on tttrlib 0.27.0: an in-memory stream (record type -1) writes PTO, SPC-130, PTU and HDF5 with `True` and non-empty files; HDF5 no longer aborts.

**Found 2026-08-10** while capturing a pre-split baseline for
[PRD-92](/prds/prd-92.md), which wanted the simulated CLSM stream stored beside
the labels it produced so an equivalence test could re-derive the whole chain
rather than its two ends.

**`TTTR.write` itself is fine**, including the `"PTO"` container: a stream read
from a real file (`m000.spc`, 174,438 photons) writes a 1.2 MB `.pto` and a
1.2 MB `.spc`, both returning `True`. The limitation is specific to a stream
**built in memory** — what `simulate_clsm_molecules` returns. It carries
`get_tttr_record_type() == -1`, `TTTRHeader.ensure_minimal_tags(header, 20, n)`
does not give it one, and PTO header writing is not implemented in the installed
build (`Error in TTTR::write, writing of headers not implemented`). The write
then returns `False` and leaves a **0-byte file**, with nothing raised — so a
caller that does not check the return value gets an empty container and
discovers it later.

**The HDF5 path is worse and is a separate defect.** `tttr.write(path)` with the
HDF5 default `abort()`s the interpreter — the installed tttrlib was compiled
against HDF5 headers 1.14.6 and links a 2.1.1 library, and the library's version
check kills the process rather than raising. A dependency mismatch should not be
able to end a user's session.

Neither is worked around in ChiSurf, and neither should be: **ChiSurf persists
to `.mmfdb.pto`**, and the container writers (`Measurement.create`,
`write_imaging_table`, `write_image`, `write_regions`) all embed files that
already exist on disk, so nothing in the shipped tree hits either path. It is
recorded because the *tests* want it — a simulated measurement that cannot be
stored is a fixture that has to be a pile of derived arrays instead — and
because the next person to try will spend the same half hour on `record type -1`.

Fix belongs in tttrlib: a record type for in-memory streams (or a PTO header
writer), and an HDF5 version check that raises instead of aborting.

## ALEX French batch label exceeds its pane (2026-10-09)

status: open — appearance only, in French: the end of the caption is cut. Both choices can be clicked. Not looked at again since October.

Actual en/de/fr radio-help tests found an existing French Merge label rectangle
(327,260,185,20) ending at x512 beyond the control pane x400(default)/384(narrow).
Its center x419.5 misses the pane; the real radio indicator (337,270) remains
reachable and selects merge. Descriptions absent/present have identical control
rectangles; the current help-metadata unit neither introduces nor worsens this
clipping. Capture a realistic French baseline before a bounded layout repair,
retaining both option labels/values and narrow access.

## Shared anisotropy convention comments need an owner audit (2026-10-09)

status: open — the comments in `core/fluorescence/anisotropy/rt.py`; the calculations are tested with G = VV/VH.

Queued convention audit; the calculator-specific fix does not establish all consumer conventions.

core/fluorescence/anisotropy/rt.py computes G*VH, matching its equation and
G=VV/VH, but its explanatory comments still describe a reciprocal convention
and G*VV. The current VV/VH calculator's physical regression is repaired in
its owner; this does not prove all Perrin/integral/host consumers use the same
convention. Audit those owners with an isotropic non-unit-G reference before
editing their APIs or comments. Queued under the user's current-deliverable-first
policy; not a blocker for the verified calculator path.

## Fractional shift tail-window interpolation needs focused follow-up (2026-10-09)

status: open — a comparison that was never made; no error is known.

Independent fractional-shift comparison remains pending.

The G-factor tail estimator selects nearest shifted region indices and only
interpolates if selected lengths differ; display anisotropy uses fractional
interpolation on the full axis. Their fractional-shift behavior needs an
independent reference comparison, without guessing a discrepancy or changing
current calibration output. Current unit verifies the existing shifted display
against an independently interpolated axis. Queue a focused owner test after the
window/calibration deliverable; preserve physical shift units and sign.

## Micro-time window vocabulary differs across analysis paths (2026-10-09)

status: open — one photon at the edge of a window: burst tables count half-open, the stream definitions include both ends.

Burst-table detector counts explicitly use half-open windows
(`tttrlib.micro_time_mask`, since 2026-10-29; was `burst.py::_micro_time_mask`). Burst FCS reuses
that contract. StreamDef assignment in core/fluorescence/burst/photons.py includes both
endpoints (inclusive, converted from setup gates with `tttrlib.ranges_to_inclusive`); legacy
full-stream FCS calls TTTRMask, which was open at both ends and is half-open since tttrlib
2634e77b7. The bounded Burst FCS repair does not prove these
other paths agree. Cross-analysis comparisons at an exact boundary require
an explicit convention audit and independent photon-count regressions in their
owning paths before changing them; do not globally change the SDK mask or
silently reinterpret stored definitions. This remains part of the programme's
shared analysis/input-definition work, outside the current pair-correlation
caller change. Gate owner acceptance
records the actual215/216-photon discrepancy and unchanged kernel normalization.

## Workflow and batch OS IPC verification — resolved (2026-10-09)

status: resolved 2026-10-09

With unrestricted runtime permissions, the actual BurstWorkflow.demo loopback
service and Burst MLE SharedMemory workers execute. The original targeted group
has58 cases:41 passed initially; obsolete legacy fixture and guide assumptions
were repaired with unchanged scientific assertions (affected file20pass, guide1pass).
Native batch rows, lifetime histograms, numeric companion export, photon slices,
state splits and non-Fit23 worker models are verified. No transport substitute,
worker fake, skip or assertion suppression was added. Production code unchanged;
all engine/test ASTs matched committed sources before fixture edits.

## BVA input annotations — resolved source, publication pending (2026-10-09)

status: resolved 2026-10-09 — scoped source and acceptance were published in 0de37f883536; pending-publication wording below is historical.

Four sequence annotations now describe immutable tuple defaults and list inputs;
the companion-discovery suffix tuple declares its variable length. Exact default
values and computation/reader bodies are unchanged. Eight targeted physical and
row-alignment tests pass, Ruff/format and scoped mypy are clean. Five inherited
diagnostics are resolved in writable source; canonical publication remains
pending.

## TTTR calibration report identification — resolved (2026-10-09)

status: resolved 2026-10-09

Owning TTTRlib formatter3023f892f uses explicit estimated.gamma: identified
estimate, unidentified retained value, or unknown legacy identification. It no
longer infers adoption from a finite data candidate, including after prior
fusion. Actual test/arm64 providers rebuilt;31 public report/column/adapter
checks pass. Measured152 and known2400 payloads retain every numeric field;
only the data-gamma label changes. ChiSurf provenance adapter was already
published with the calibration unit.

## Legacy emtk immediate table scroll flags are ignored (2026-10-08)

status: open — in emtk; ChiSurf's tables do not use these flags.

Actual Burst Browser37-column before captures show the final S header nearx5917
outside the x369..804 viewport after horizontal wheel input. emtk.im declares
TableFlags.SCROLL_X/Y, but its BeginTable/EndTable implementation does not consume
those flags; vertical dock scrolling moves toolbar and headers. The Browser now
uses the existing declarative DataTable as required by the GUI architecture,
with real wheel reachability and fixed-toolbar regression proof. This does not
repair the legacy SDK API for remaining callers.

Fix/test the flag behavior in the emtk owner if retained after migration; do not
create per-plugin handwritten scroll emulation. Current managed permissions make
~/dev/emtk read-only and approval is disabled, so the owner source cannot be
changed here. Preserve the RED proof in
the Burst evidence archive
(owner-red-proof.json and before/after wheel PNGs); this remains a W5 owner gate.

## ProteinMC RMF output missing from canonical core provider (2026-10-07)

status: open — in IMP.bff: the flavour `core`, which ChiSurf installs, writes no RMF, so ProteinMC cannot save its trajectory with it.

After the declared cgmol installation and clean statpot resource fix, the
three real source-free ProteinMC sampling cases initialize their potentials
but fail at ProteinMCRunner.run -> ProteinMCRmfWriter -> rmf._bff. Canonical
IMP.bff e6137af4f build=core has no RmfStructureWriter. The owning molecular
output/backend programme must preserve hierarchy, atom identity, radii/masses,
chain/residue/atom names and per-frame statistics under a truthful declared
format. A DCD-only default loses required metadata; no streaming molecular
.pto writer was found in the inspected trajectory paths. This cannot be fixed
as an import change without an output/backend contract. Do not silently
mislabel .rmf3, substitute a provider fallback or declare sampling acceptance
from import green.

## Direct-communication guard migration debt (2026-10-07)

status: open — internal: the list of exceptions is smaller, not empty.

Simulator retirement removes its four violations without changing other
allowances. The broad guard reported270 violations in68 files, including
unknown plugin/test paths and a stale MainHelper allowance (24 actual vs23).
Its informational reporter also compared an int with N/A; that actual crash
is fixed and its node passes. Remaining source/threshold guard failures require
owning API/GUI migration and scanner scope review; never expand the shrinking
allowance merely to mask them. This row cannot close the broad migration while
preserving unrelated concurrent source edits.

## Mixed legacy trajectory hub and native capture shutdown (2026-10-07)

status: resolved 2026-10-07

The historical mixed legacy capture exited138 at Qt/SIP cleanup_qobject after
its assertions passed. The FRET pane now hosts the declared native app with
explicit owned-close cleanup. The corresponding actual hosted analysis and
subsequent native raster capture pass and finish with exit0; parent inspected
both hosted states and the post-close raster. No retention/forced-exit workaround
was added. This closes the measured row7 scenario; remaining Qt hub retirement
and other lifetime contracts belong to their programme owners.

## IMP source bootstrap mutates namespace paths (2026-10-07)

status: resolved 2026-10-07

imp-tricks root commit eb198e21b orders src before importing IMP and mutates
only list paths. Three exact-tree cold regressions pass; pixi namespace and
arm64 regular-package cold imports preserve source precedence and exit zero.
Foreign lazy-loader work is retained separately. [Owning explanation](imp-ecosystem.md).

## Resolved: shared-server lifecycle contracts and the stale 43-case record

status: resolved 2026-10-07 — see the text.

The contracts of a shared fitting server are tested; the record of 43 failing cases was out of date.

Full text: commit def99bed7 of this file.

## Resolved: shared-server integration startup and hang record

status: resolved 2026-10-07 — see the text.

The integration tests of the shared server start and end; the hang came from the start-up of the test server.

Full text: commit def99bed7 of this file.

## `pixi.toml` requires `wgpu`, and the lock file has never contained it

status: resolved 2026-10-07

Fresh verification: the manifest declares wgpu-py and pixi lock --check exits
zero. The measured stale manifest/lock condition below is historical.

**2026-08-10.** Re-recorded after being removed from this file without a fix —
the entry went, the condition did not.

* `pixi.toml:78` declares `wgpu = "*"` as a conda dependency.
* `grep -c wgpu pixi.lock` returns **0**. The lock has no such package at all,
  so it predates that line and is stale against the manifest.
* `pixi run --frozen <task>` therefore still works — it ignores the manifest and
  uses the lock as-is. **Plain `pixi run` re-solves**, which is where this bites.

On conda-forge the package providing the `wgpu` Python module is named
**`wgpu-py`**; `wgpu` is a different (Rust) package. If the solve is failing,
that rename is the reason and the fix is one word in `pixi.toml`. Confirm with a
full `pixi install` before changing it — this entry deliberately stops short of
claiming the solve fails, because that was not re-measured here, only that the
lock cannot satisfy the manifest.

It matters out of proportion to its size: `pixi` is the single sanctioned
environment and build tool, every CI workflow uses it, and `build-extensions` is
a `depends-on` of every `test*` task. A broken default solve takes the whole
sanctioned test path with it, and `--frozen` masks that locally.

## Standalone parameter JSON/YAML file corruption (2026-10-07)

status: resolved 2026-10-07

Parameter-only JSON/YAML hooks now persist existing portable scalar state and
validated identity/metadata, rather than native-port repr strings. Actual
save/load/read/update and cold-process checks pass; YAML metadata rejects
unsupported keys before mutation. The old load-only test and private raw-dict
expected failure are replaced with strict usable-state/identity assertions.
105 targeted cases pass, zero expected failures. Live dictionary/graph aliases
and value/hot-loop behavior are unchanged; unsupported linked/callable standalone
files and irrecoverable old repr-only records fail explicitly.

## Burst tools: five click tests red at HEAD, and the native hub's rail limits (2026-10-06)

status: open — only the rail of the native hub: its width is fixed, long entries are cut below about 1000 px. The five click tests pass.

Scoped 2026-10-24 by the verdict sweep: the five click-test reds are RESOLVED (both
  `test_emtk_gs_clicks.py` and `test_emtk_burst_fcs_clicks.py` were removed with the post-S6 native lanes; the
  successor `test/native_emtk` burst window-contract suites are green). What stays open is the ToolHubApp rail
  limit below.

Found while running the burst suites for the native Burst Analysis hub (T-20261005-BURSTEMTK). Shown red on a
throwaway `git worktree` of HEAD `77ffe8b95` (so not from uncommitted edits), arm64 env, offscreen:

- `burst_gs/test/test_emtk_gs_clicks.py`: `test_the_wheel_zooms_the_rates_plot` (`assert 1 == 0`, line 653),
  `test_guide_click_starts_the_tour_whose_close_prev_and_next_buttons_are_clicked`,
  `test_the_tour_is_walked_to_the_end_with_the_user_operating_each_highlighted_control`
  (`['use_simulation'] == ['use_simulation', 'Fit']`, line 698: the tour never reaches the Fit step).
- `burst_fcs_correlator/test/test_emtk_burst_fcs_clicks.py`: `test_guide_and_help_buttons`,
  `test_the_tour_is_walked_to_the_end_with_the_user_operating_each_highlighted_control`.

Not fixed here: both test files carry other lanes' uncommitted edits. Re-derive with
`pytest <file> -q -p no:cacheprovider --tb=line` in a worktree of HEAD.

The native hub (`burst_analysis/gui/native.py`) inherits two limits of `chisurf/emtk/tool_hub.py`, which the port
was asked not to change: the rail has a fixed width (26 % of the window, at most 230 px) and cannot collapse, so at
800 px `7. Burst segmentation (H2MM)` is clipped (its tooltip carries the description); and the header shows the rail
name, so the step badge (`2. Burst Selection (2)`) appears there too. Both want an additive ToolHubApp option
(a collapsible rail, a separate display name for the header).

## 2026-10-06: defects found while retaking the manual's screenshots

status: open — one rest: the Confocor3 reader loads AC1, AC2, CC12 and CC21 together, without a choice. Not checked again: Global View, *Load*, on fits the server does not know.

Only the explicitly dated subitems below are resolved; remaining issues stay open.

Fixed at once (`1182fe7ea`): the global-fit editor's Add/Remove/Add-global-parameter
actions, its always-empty Local fits table, the silent `append_global_parameter`
macro, unnamed background / Lin. table copies. Still open:

- **Resolved 2026-10-07, global completion/display:** graph write-back now
  publishes exact root/member fit events without reevaluation; Main refreshes
  UID-matched windows. The real three-A488 fixture gives chi2r
  0.9999763241843488, legitimately formatted as1.0000; explicit residual
  arithmetic agrees, so no objective formula was changed.23 focused cases pass.
- **Resolved 2026-10-07, Parse-Model link menu:** additive active-structure
  metadata restricts the menu to the equation's six targets while retaining
  all134 scientific catalogue ports and identities. Actual before/after menus
  and native member/global Info pages were rendered and inspected.
- **FCS hub:** the Correlator labels lag time in ms, the Merger in s, for the same curves.
- **Confocor3 reader** loads every file as AC1/AC2/CC12/CC21 together; no single-channel option.
- **Global View Load** needs the fitting server: on fits it does not know it reports
  "the fitting server did not answer" and restores no links.
- ~~**Saving a fit in the `arm64` env** stops at the report step~~: python-docx is
  declared (pixi) but was missing from that env. **Resolved 2026-10-11**: installed there
  (`pip install --no-deps python-docx==1.2.0`, the locked version). The export no longer writes
  `.fit.json` (it could never be loaded back) but `<data>.fit.cs.pto`.
- **Guide 10** names "Spectroscopy -> Fluorescence decay -> Anisotropy-Wizard"; the
  plugin is `menu_hidden`, reached via Tools -> Calculators -> Wizards -> Anisotropy.

## emtk help window draws help.md as raw markdown, one source line per paragraph (found 2026-10-02)

status: resolved 2026-10-06 — the help window draws paragraphs, emphasis and links (commit 401af4ab9).

Status: resolved 2026-10-06 — existing fix `401af4ab9` verified: EmTkHelpWindow renders paragraphs with im.markdown and live links; native helper seam 12 passed.

**Measured** in traj_save_topology's help:
`chisurf/emtk/help_guide.py:EmTkHelpWindow.draw` hands each stripped source line to `im.text_wrapped`, so `**bold**`,
`` `code` ``, `*emphasis*` and `[title](docs/…)` links show their markup, and a paragraph wrapped over several source
lines breaks at every source newline (a bullet's continuation line starts flush left, outside the bullet). The Qt `?`
modal renders the same files as rich text and routes links to the documentation browser. Every emtk port with a
`help.md` is affected. *Not fixed here:* `chisurf/emtk/*` is a shared helper outside the EMTK-1 claim; the fix is to join
a paragraph's lines before wrapping and to render (or at least strip) inline markup, with links going through
`chisurf/gui/widgets/tools/doc_links.py`'s routing.

## emtk apps opened from ChiSurf's menu are never closed (found 2026-10-01)

status: resolved 2026-10-06 — emtk 67500cf closes the app once with its window; tests hold it.

Status: resolved 2026-10-06 — emtk `67500cf`: ControlHost.closeEvent calls control.close() once; host/state tests and geometry captures verified.

**Measured** with ndX: `chisurf.core.plugin.registry.build_plugin_widget` wraps an
emtk factory's app in `emtk.qt_host.ControlHost(factory())` and returns the host; when that window closes,
`ControlHost.closeEvent` only detaches the frame-request callback (`set_frame_request_callback(None)`) and nothing calls
the app's `close()`. So every ported app's close -- saving a layout or session, stopping worker threads and executors,
unsubscribing from fit events, withdrawing a Global View group -- does not run when the user closes it from the menu.
Reproduce (5 lines): `w = build_plugin_widget(manifest_of_any_emtk_plugin)`; `closed = []`;
`w.control.close = lambda: closed.append(1)`; `w.show(); w.close()`; `closed == []`.
*Worked around in ndX only* (its factory closes when the callback is removed after one was set). *Not fixed here:* the
fix belongs in `build_plugin_widget` (another stream's uncommitted change: call `control.close()` from the host window's
close / `destroyed`) or in emtk's `ControlHost.closeEvent`; both are outside this session's scope.

## emtk implot: a first `COND_ONCE` axis-limits request on an existing plot is ignored (found 2026-10-01)

status: resolved 2026-10-06 — emtk eb604b1: the first request counts; tests hold it.

Status: resolved 2026-10-06 — emtk `eb604b1`: a missing previous ONCE request is new; axes/interaction regressions and delayed-counts PNG verified.

**Measured** in burst_fusion's fragments histogram: the plot is drawn empty, then data arrives and the app calls
`implot.setup_axis_limits(AXIS_Y1, lo, hi, COND_ONCE)` for the first time. `emtk/implot.py:setup_axis_limits` applies a ONCE
request only when the plot is not yet initialized or the request differs from an earlier ONCE request; with no earlier request it
does neither, but still sets `has_range`, which turns auto-fit off — the axis stays at its default (1e-6–1 on a log axis) and the
bars fill the plot. Reproduce: `test_the_fragments_axis_holds_every_bar` with the app calling ONCE only fails with
`(1e-06, 1.0, [158, 105, 20])`. Worked around in the app (ALWAYS when the requested range changes, ONCE after it);
burst_2cde is unaffected because its empty plot makes a ONCE request first. *Not fixed here:* emtk is outside the EMTK-1 claim;
the fix belongs in `setup_axis_limits` (treat "no earlier ONCE request" as new), with a regression test in emtk.

## globalview: two graph builders, and they have already drifted

status: resolved 2026-09-23 — all builders read `chisurf/core/fitting/parameter_network.py`.

**Resolved 2026-09-23**: every builder now reads
`chisurf/core/fitting/parameter_network.py` (see
[core tools](../plugins/core-tools.md#global-view-the-parameter-network)). The
history below is kept for why.

**2026-08-06.** The parameter graph is built twice. The plugin builds it locally
(`chisurf/plugins/core/globalview/api/graph.py`); the server builds it again, by
hand, for the `graph.build` RPC (`chisurf/server/services/graph.py`,
"mirrors the client-side logic"). They are not one implementation with two
transports — they are two implementations of the same contract, and today they
were fixed twice for the same defect: a link edge resolved by parameter *name*,
which drew an arrow from a follower to every same-named parameter in the session
(three fits with a `tau1` turned one link into three arrows, two of them false).
The server copy has also never had the `group` node type the plugin grew for
out-of-fit parameter groups, so a network fetched over RPC is missing every
plugin working model that a locally built one shows.

The durable fix is to delete the server copy and have `graph.build` call the
plugin's Qt-free `api/graph.py`, which already returns plain dataclasses. It was
not done here because the plugin `api` package has not been checked for
Qt-freeness in the server's import path, and unifying it is a wider change than
the GUI work that surfaced the defect. Until then, **a change to one builder must
be made to the other**, and the record is
[core tools](../plugins/core-tools.md#global-view-the-parameter-network).

## Intensity trace / File tools defects found while documenting them (2026-09-23)

status: open — with the owner, one item: what "FRET efficiency" means in the intensity trace. Recommendation: acceptor over the sum of both.

The trace called "FRET efficiency" is not defined the same way as elsewhere in ChiSurf. Everything else in this entry is
repaired: windows no longer take one photon too many, all routing channels are drawn without a detector setup, and the
tools have no Qt part any more.

The full text is in commit def99bed7 of this file.

## PSF calculator: backend and two tttrlib optics errors (found 2026-09-23)

status: open — in tttrlib, one line each; the tool says it in its summary. Two old tests of tttrlib demand the present numbers, so the owner decides.

At 520 nm and NA 1.4 in oil:

| Model | Shown | Right | Cause in tttrlib, `ext/python/CLSMSuperRes.i` |
|---|---|---|---|
| Vectorial, radial polarisation, lateral FWHM | 181 nm | 241 nm | `vectorial_psf`: the field along the axis counts twice |
| Gaussian, axial FWHM | 115 nm | 456 nm | `psf_volume`: a quarter of the Rayleigh range |

What to do: use linear, circular or azimuthal polarisation, which are right, and the vectorial model for the axial width
(510 nm). No other tool uses these functions: FCS, image correlation, deconvolution and PSF determination have their own.

**Where to pick this up.** When tttrlib is repaired, `tests/test_psf_calculator.py` fails on purpose: then remove
`known_error()` in `psf_calculator/core.py` and the notes in `gui/help.md`, `docs/concepts/point_spread_function.md` and
`docs/guides/72_psf_calculator.md`.

## FCS toolbox defects (found 2026-09-23)

status: open — two decisions of the owner; the defects are repaired.

1. **Noise model `suren`** multiplies the variance by 10 ms / lag time at long lag times. Koppel (1974) has no such factor.
   Recommendation: drop it.
2. **Readers do not agree on the plateau.** Curves of ALV, ConfoCor3 and the China format level off at 1, those of PyCorrFit,
   `.pqres` and `.dat` at 0. Recommendation: one convention for all, with the offset kept in the data's description.

Repaired by 2026-12-28: channel definitions and presets reach the correlator, `.pqres` and PyCorrFit files are read in ms
with count rate and noise, YAML files can be read back, the average of curves is weighted.

The full text is in commit def99bed7 of this file.

## Defects found writing guides 76–82 (2026-09-23, second round)

status: open — one rest: the phasor panel shows only the reference lifetimes. QuEst, LLTF and the other tools named are repaired.

Full text: commit def99bed7 of this file.

## Defects found by the screenshot and citation passes (2026-09-23, third round)

status: open — with the owner, one item: the threshold of the camera example of the Spot Finder. The other thirteen are repaired.

`camera_spots.json` ships a threshold of 0.05, which takes noise for spots; the tool's own values are 0.2 and 0.5. The
threshold is in units of the image. Recommendation: take it from the noise of the image.

The full text is in commit def99bed7 of this file.

## 2026-09-17 — 2D-FLC's linear matrix *did* lose its highest bin: it sat one bin off its axis

status: resolved 2026-09-17

The withdrawal below was right that the reference trims one bin and wrong about
which. `TK_Create2DFDC_04.m` returns bins `1..lint_Imax-1` of a matrix sized from
the span **padded** by one linear bin, so the bin it drops lies past the gate.
tttrlib's `fdc_scan_two_axes` stores linear bin `ceil(tau/f)` *at that index*, so
index 0 is always empty, and `core.create_2d_fdc_numba_int` sliced
`[:lint_imax - 1]` — the reference's size at the wrong offset — keeping the empty
row and dropping the last real bin. Found by running the reference driver
(`TK_MyMain_Create2DFDC_cor_SeparateData_BootStrap_v02.m`) in Octave against the
port: every log matrix identical, every linear one shifted by exactly one bin.
Now `[1:lint_imax]`: all 6443 brute-force pairs kept at factors 2, 3, 5 (were
6443/5789/5469), and `test_one_d_fdc_matches_microtime_histogram` correlation
0.98 → 0.99997 (the "fix" of 2026-08-11 that dropped it to 0.9695 changed the size,
not the offset). The call-site parity fixture's linear matrices were re-recorded;
the reference anchor is `flc_2d/test/test_bootstrap.py` (Octave fixture). tttrlib's
own the numerical computing environment test was right all along — it slices `[1:n+1]`. Two consequences worth
announcing: the linearly-binned decay (`one_d_fdc`, `create_1d_fdc`) and `mat_lin`
moved by one bin (4 ps × factor) and regained their last bin; and a photon at
exactly `tMax` is now counted at factor 1, as in the reference.

Found in the same A/B and fixed with it: `create_1d_fdc` counted every pair of
photons sharing a macro tick and a bin twice (the reference pairs forward only;
+41 on the diagonal of a stream with 427 repeated ticks), and
`TwoDFDCreator._pick_n_chunks` called numba's `get_num_threads` after numba had
left the module, so every build since ran as one chunk behind a swallowed
`NameError`.

## 33 of the MMFDB suite's failures were test-order contamination

status: resolved 2026-09-16

**Found 2026-08-10** while adding three enumeration terms to
`mmfdb_flr_ext.dic` for the region/spot container contract
([PRD-92](/prds/prd-92.md)) and checking what that broke. `pytest tests` in
`modules/mmfdb` reports **33 failed / 757 passed**, concentrated in four files:
`test_mmfdb_user_management.py` (14), `test_security_architecture.py` (10),
`test_zip_archive_export.py` (6), plus one each in `test_fdb_general.py`,
`test_fdb_setups.py`, `test_mmcif_database_resolver.py`.

**Every one of them passes when its file is run alone** — the two largest were
checked directly (`test_mmfdb_user_management.py` + `test_security_architecture.py`
→ 40 passed), as was `test_zip_archive_export.py` (6 passed). So the suite is
carrying process-wide state between files, most likely an auth/session or
database singleton, in the same family as the `_DISPLAY_CONFIG` contamination
already recorded for ChiMOL: one test's leftovers break *other files*, which is
why bisecting with `-k` finds nothing.

**Not fixed here**, and not caused by the dictionary change (that adds three
enum values and a comment; the failures are in user management, security and
zip export, none of which read the enumeration). Recorded because the number is
large enough to look like a regression to whoever runs the suite next, and
because it means the suite currently cannot tell a real breakage from this
noise. Whoever fixes it should bisect by explicit node ids across *files*, not
within one.

**Resolved 2026-09-16** (mmfdb `a581bb6`). The singleton was what this entry
guessed at: `register_services` resolved the default database path once and
cached it in a module global, so every handler called afterwards went to
whichever database the *first* registration had found. A later file's handler
then read an empty database -- a valid session token was "Authentication
required", and inserts failed their foreign keys. The path is now pinned only
when a caller names one. `pytest tests` passes in one run (809 passed), and the
same bug was failing 11 tests in ChiSurf's `test/fio`.

## `.pto` can compress its payloads; ChiSurf writes them raw

status: open — a wish: containers would be 1.5 times smaller; nothing is wrong today.

**Measured 2026-09-08.** The question was whether the container supports
transparent compression. **It does, and no ptolib change is needed:** the format
names a compressed payload by its encoding (`PtoEncoding "dstore+zstd"`,
`"json+brotli"`; codecs `zstd`, `brotli`, `lz4`, `deflate`), a reader that lacks
the codec must list the object and refuse to hand back its bytes as decoded, and
`PtoFile.add(kind, encoding, name, data)` already takes the encoding. The
installed build has a codec registered.

(Not to be confused with `tttrlib`'s `auto_compress_on_read`, which is *macro-time
keyframe* compression in memory — a different thing that is already on.)

What ChiSurf does not do is use it for the **embedded instrument file**, which is
where the bytes are. On a three-measurement ALEX container (11.7 M photons, three
`.sm` files embedded as one `.pto`):

| | size | time |
|---|---|---|
| as written | 82 MB | — |
| deflate level 1 | 53 MB (1.54x) | 1.2 s |
| zstd level 3 | 51 MB (1.60x) | 0.4 s |

Worth having, and not a drive-by, because of one line in the spec: **a compressed
payload is not mappable**. The photon stream is read by memory-mapping, so
compressing it trades 1.6x on disk for a full decode on every open — a call for
whoever owns the reader, not for a plugin. A large *table* is a different case:
it compresses inside its own `dstore` encoding, column by column, so the
directory still reads without decoding anything.

## test_prd_mentions and test_plugin_help_guide_seam are red at HEAD for unrelated plugins (open) — both resolved 2026-09-03

status: resolved 2026-09-03 — both tests pass.

**Found 2026-08-14, during the chimol relocation** (which is *not* the
cause — verified against HEAD before touching anything).

Two guardrail suites fail on plugins whose modernisation is in flight
elsewhere:

* ✅ **RESOLVED 2026-09-03** `test_prd_mentions.py`: every current offender was
  cleaned rather than allow-listed — the `fret/core` forwarders' and
  `model_manager`'s "(PRD-97)"/"(PRD-38)" parentheticals dropped, the
  `flc_2d` parity test and `lumis_quest` CREDITS.md reworded, the historical
  "(PRD-109/122/130/133)" asides in
  `core/{fluorescence/burst,math/{linalg,optimization},structure/av,
  fluorescence/tcspc/irf_estimation}` and `gui/chiplot/backends` rewritten to
  say what happened without the number. The allow-list's genuinely stale lines
  (`core/fio/trajectory/{__init__,xtc}.py` — the latter file no longer exists)
  were struck. Both guards green.
* ✅ **RESOLVED 2026-09-03** `test_plugin_help_guide_seam.py`: the six plugins
  now ship their `help.md`/`guide.json` — see the plugin-manager-rebuild entry
  below.

`mfd_prepare` was mid-restructure (its files were staged for deletion in the
shared index), which is why the PRD fix did not land with the relocation; the
restructure finished **2026-08-15** and its PRD mentions and the broken
`ServiceDispatcher.method` registration were fixed together (commit
`e7f9a3835`). What this entry called "free wins" are now taken.

## 2026-09-03 — `IMP.bff.av` no longer exists — three test/models failures (2026-09-02)

status: resolved 2026-09-03

`chisurf/core/structure/av/__init__.py` imported
`IMP.bff.av.compute.compute_av`, but the installed imp build (the arm64 env's
`/Users/tpeulen/dev/imp/cmake-build-arm64`) carries no `IMP.bff.av` Python
subpackage — the PRD-117-style move put the builder on the flat `IMP.bff` C++
surface. Failed: `test/models/test_fret_structure.py` (both tests),
`test/fluorescence/test_structure.py::test_labeled_structure`, and
`test/models/test_detector_setups.py::test_a_missing_setups_file_never_blocks_a_headless_run`
(the last two only through shared import/state).

**Fixed 2026-09-03** by pointing the wrapper at the new surface — verified by
introspection and by running the AV parity set, not by renaming:

* `_compute_av()` → `IMP.bff.compute_av`, which takes **one (N, 4) xyz+radius
  array** and `r1/r2/r3` separately (no `dye_radii=`, no `backend=`), and
  returns an `AccessibleVolume` read through `get_ng()/get_density()/
  attachment_point`.
* The other lazy imports moved to module-level functions that exist now:
  `density_to_points` (returns one `(n, 4)` array, not `(n, points)`),
  `random_distances`, `av_pair_statistics` (deterministic across calls;
  takes the point clouds directly), `mean_position_distance`,
  `histogram_rda` (takes **point arrays**, no longer the duck-typed AV —
  real `States` or nothing), `split_contact_volume_masks` (returns
  `[contact_mask, free_mask]`, wants 2-D radius/centre arrays),
  and `IMP.bff.DynamicAccessibleVolume` (built from the real upstream AV plus
  an `ObstacleAtoms`; `dye_radius` renamed `probe_radius`).
* **The site strip is the load-bearing part.** With the FRETStructure model
  defaults (`linker_width=4.5`, `radius1=4`, grid 0.5) the raw-array door
  returned **zero** points for the hGBP1 18/577 sites while upstream's own
  PDB door returned 106k for the same parameters — because the PDB door
  strips the attachment residue to backbone + attachment atom
  (`default_strip_mask`), which is what keeps the source from obstructing
  itself. The wrapper now applies the same keep-set before calling.
* `allowed_sphere_radius=None` now passes the **derive sentinel** (`-1.0`)
  instead of the flat settings value 2.0. Upstream derives
  `max(1.5, linker_width/2 + grid/2)`; the search inflates obstacles by half
  the linker width, so a flat 2.0 at `linker_width=4.5` walls the source in —
  exactly the fps.json-door bug upstream's `AV.h` documents as fixed by the
  same derivation. The yaml key `fps.allowed_sphere_radius` is no longer read
  by the wrapper.

With `QT_QPA_PLATFORM=offscreen`, `test/fluorescence/test_structure.py`
(7), `test/models/test_fret_structure.py` (3) and
`test/models/test_detector_setups.py` (5) all pass. The Qt-offscreen
platform is required for the last two — bare `QApplication([])` aborts the
interpreter headless, which had masked these tests' progress earlier.

**`DynamicAV` was rewired end-to-end the same day** (it shared the dead
import): the upstream class renames every field to a getter
(`get_diffusion_map`, `get_quenching_rate_map`, `get_fret_rate_map`,
`get_rate_map`, `get_occupancy`), needs `update_diffusion_map()` before
`update_occupancy()` will run, and `donor_decay` takes `(t_max, t_step,
n_out)` positionally returning a `GridDiffusionResult` read through
`get_time/get_fluorescence/get_density`. The PET quenching table is now
`PETParametersMap`: ChiSurf's `structure.json` `Quencher` block
(`{RES: {ATOM: [rate (1/ns), contact_distance (Å)]}}` — the residue-varying
number is the rate, the shared 2.9 Å the contact radius) maps onto
`PETParameters(comp_id, rate_constant, contact_distance)`. Exercised
end-to-end on hGBP1 site 18 (quenching field max 5.55/ns, occupancy
normalised, decay integrated to f(∞)=0.067). One honest gap: upstream's
`n_out` sampling semantics returned fewer samples than requested in the
smoke test, and the AV-decay model (`av_decay.py`) has no test coverage of
its own — nothing pins the output length the fit sees.

The fret-plugin forwarders still naming `IMP.bff.fret.*` are a *separate*
gap and remain open — see the plugin-suite entry below.

## 2026-09-03 — `test_change_dihedral` red: the test relied on two accidents, not on the dihedral machinery

status: resolved 2026-09-03

`test/fluorescence/test_structure.py::Tests::test_change_dihedral` expected
zeroing ``omega`` and calling ``update()`` to move the first atoms;
coordinates came back unchanged. **Both halves of the premise were wrong, and
neither had anything to do with the dihedral machinery:**

1. **``s1.omega *= 0.0`` never wrote anything.** The ``omega`` getter returns
   ``internal_coordinates[self._omega_indices]['d']`` — fancy indexing, hence a
   **copy** — so the in-place multiply modified a temporary. True since the
   property was introduced (2019); the *setter* writes through, the augmented
   assignment does not.
2. **The first atoms cannot move under ``omega`` at all.** The omega rows sit
   at the CA atoms; residue 1's row carries dummy anchors ``(0, 0, 0)``, and
   the first *effective* omega is the CA of residue 2 — atom 7. Atoms 0–6
   (N, CA, C, O, CB, … of MET 7) are built before any omega and are unmoved by
   a real omega write (verified: zeroing every omega moves 3449/3456 atoms, max
   Δ 170 Å, first mover exactly atom 7).

The test had been green because the old internal→cartesian reconstruction was
lossy enough to jiggle the first atoms on every ``update()``; the numba-removal
stack made the round-trip exact (Δ ≈ 2e-15), which turned the dormant no-op
into a red assertion. Fails identically on a clean worktree at HEAD, so it was
never working-tree fallout.

**Fixed the test** (2026-09-03): set ``s1.omega = np.zeros_like(s1.omega)``
through the property, then assert atoms `[:7]` stay and atoms `[7:]` move.
Not from the 2026-09-02/03 PRD wave; the internal-coordinate code was never
wrong. Sibling `test_labeled_structure` was the already-recorded
`IMP.bff.av` import baseline — also fixed, see above its entry.

## The `common.py` move left two stale `cs.core.common`/import sites — 24 pda2c tests red, one PDB parse path dead (found & fixed 2026-09-03)

status: resolved 2026-09-03 — the imports are corrected; the tests pass.

The working tree's `chisurf/core/common.py` → `chisurf/core/support/common.py`
relocation (part of the large uncommitted refactor) did not move all of its
callers with it. Three separate symptoms, one cause:

* `chisurf/core/models/pda2c/simple.py` imported `Pda2cModelMixin`,
  `mask_zero_photon_bins`, `pda_1d_residuals_from_s1s2` and
  `resolve_fit_settings` from `chisurf.core.support.common` — the *relocated
  general helpers* module — when they live in
  `chisurf/core/models/pda2c/common.py`, the *pda2c* module of the same
  basename. Every import of `simple.py` raised, which took down
  **24 tests** across `test_pda2c_diagnostics.py` (12),
  `test_pda2c_statistics.py` (9) and `test_pda2c_saw_nu.py` (3) with one
  `ImportError`. **Fixed**: the import now names `chisurf.core.models.pda2c.common`.
  All 47 pda2c tests pass.
* `chisurf/core/fio/structure/coordinates.py` still spelled the old namespace
  eight times (`cs.core.common.atom_weights`, `CHARGE_DICT`,
  `TITR_ATOM_COARSE`, `VDW_DICT`) — even though it *already imported*
  `chisurf.core.support.common`. Killed `parse_string_pdb`'s mass/radius
  assignment and the PQR writer. **Fixed** to the `chisurf.core.support.common`
  spelling; found because `test_structure_Structure` failed with
  `module 'chisurf.core' has no attribute 'common'`.
* `chisurf/core/structure/av/__init__.py:564` had the same stale
  `cs.core.common.quencher` reference. **Fixed** the same way.

The trap worth keeping: `support/common.py` and `models/pda2c/common.py` share
a basename, and a mechanical `chisurf.core.common` → `chisurf.core.support.common`
rewrite pastes over *both* kinds of caller. A file that stopped importing is a
red suite; a file that now imports the wrong `common` and silently loses
`atom_weights` is a wrong-answer path — the PDB parser's `except KeyError`
printed "Cloud not assign parameters" and kept going.

## Bounded LM stalls when the bounds span decades (2026-09-02)

status: resolved 2026-09-02

Fixed via [PRD-120](../prds/prd-120.md) (2026-09-02): `IMP.bff.Minimizer::fdjac2_step`
takes the smaller in magnitude of an internal-relative and an
externally-relative forward-difference step for two-sided bounds, so a
decade-spanning box no longer collapses the LM step. ICS 2D-Gaussian
chi2r 608 → 1.03 bounded, matching unbounded. `test_graph_fit_ics.py`'s
bounds-off workaround is gone.

## — `pch_mixture` indexes `avg_numbers` by the length of `brightnesses`, and reads past the end (2026-09-02)

status: resolved 2026-09-02

Filed against tttrlib by `chisurf/core/models/pch/pch.py`'s `pch_mixture`
wrapper, which raised a defensive `ValueError` in front of the delegation and
documented the bug in its own docstring ("filed upstream ... this raises
until it is fixed there"). Confirmed **fixed in tttrlib**, `okf/BUGS.md`
("`pch_mixture` indexes `avg_numbers` by the length of `brightnesses`, and
reads past the end", fixed 2026-08-10): a mismatched `(brightnesses,
avg_numbers)` pair used to be read with no bounds check — not a crash, a
*silent* one, because the `avg_numbers[s] <= 0.0` guard on the very next line
then skipped the species whose occupancy read past the end into zeroed
memory, and the result was a normalised, finite histogram of *fewer species
than were asked for*. `pch_mixture` now throws `std::invalid_argument` naming
both sizes, surfaced to Python as `ValueError`.

**Verified present in the environment chisurf actually runs in**, not just
in the tttrlib checkout: the `arm64` conda env's installed
`tttrlib.pch_mixture` raises `ValueError: pch_mixture: brightnesses (3) and
avg_numbers (1) must have one entry per species` for a mismatched pair,
2026-09-02. The chisurf wrapper's own length check is kept regardless, as
defense in depth (one call earlier, a message this module controls, and no
dependency on which tttrlib build happens to be linked) — its docstring now
says so instead of "filed, awaiting a fix". `FidaModel` does not go through
`pch_mixture` (it uses the pure-Python `fida.fida_pch` generating-function
path) and was not affected by this defect; its own axis problem is the
separate refusal documented under PRD-121 in `okf/prds/prd-121.md`.

## No `AcceptorSpectrum` producer node — the sensitized-acceptor transform is a second implementation (2026-09-02)

status: open — in IMP.bff; ChiSurf has its own calculation of the same transform.

`mfd/patterns.py::acceptor_lifetime_spectrum` computes the sensitized
acceptor's rise/decay spectrum in numpy because nothing in `IMP.bff` emits
it — the decay graph's producers cover the donor (`FretSpectrum`) and the
polarisation (`AnisotropySpectrum`); no fitted TCSPC model has needed the
acceptor rise yet. The transform belongs *in* the engine (an
`AcceptorSpectrum` node taking the quenched donor spectrum plus ``tau_a``
and ``tau0``); until that node exists the numpy transform stays, stated
loudly in its docstring rather than hidden behind a fallback. This is the
one recorded exception to PRD-128's "patterns.py computes no spectrum
algebra of its own".

## — chiplot's WGPU backend: middle-drag opens a selection rectangle instead of panning

status: resolved 2026-08-20

**Found 2026-08-20** (user report). In the `wgpu` native chiplot backend
(`chisurf/gui/chiplot/backends/wgpu/_canvas.py`), a middle-button drag does not
pan the view the way it does in pyqtgraph — instead it opens a rubber-band
selection rectangle, whenever the "left button pans" preference
(`gui.plot.pyqtgraph_config.leftButtonPan`) is off, i.e. the panel is in
left-drag-zooms mode.

The docstring on `_mouse_press` already states the intended pyqtgraph
semantics: "Only the *left* button grabs a region, a marker or the corner
button — pyqtgraph's items ignore the middle one, so a middle drag pans across
a fit range instead of moving it." `_is_view_drag_button` correctly admits both
`QtCore.Qt.LeftButton` and `QtCore.Qt.MiddleButton` into the drag path
(`_canvas.py:856-864`). But the branch that decides pan-vs-rubber-band
(`_canvas.py:920-927`) only inspects `self._left_button_pans()` — it never
checks *which* button is down:

```python
if self._left_button_pans():
    self._panning = True
    ...
else:
    self._rubber = (px, py, px, py)
```

So with `leftButtonPan=False`, a middle-button press falls into the `else`
branch and starts a rubber-band drag exactly like a left click would, even
though the middle button is supposed to always pan regardless of that
preference. With `leftButtonPan=True` (the default) the bug is invisible,
because both buttons pan anyway — that is likely why it was not caught by the
existing tests.

**Fixed 2026-08-20**: the pan branch now also fires on a middle-button press
regardless of the preference (`_canvas.py:923`,
`if event.button() == QtCore.Qt.MiddleButton or self._left_button_pans():`).
Covered by
`test/gui/test_chiplot_wgpu.py::test_a_middle_drag_still_pans_when_left_draws_a_zoom_rectangle`,
which sets `leftButtonPan=False` via `set_left_button_pans(False)` and asserts
a middle drag still pans (`_panning is True`, `_rubber is None`, range
changes). Full file: 57 passed.

The legacy `opengl` backend (`chisurf/gui/chiplot/backends/opengl/_canvas.py`)
has no equivalent pan/rubber-band logic at all, so this is specific to the
WGPU backend, which is the one under active migration
([chiplot](../subsystems/chiplot.md)).


# chimol: three things a documentation grab walked into (2026-08-31)

Found while making `docs/guides/make_screenshots.py` regenerate the figures for
[the molecular-viewer guide](../../docs/guides/44_molecular_viewer.md). Two of
the three are chimol's, filed here because chimol is a companion checkout with
another instance active in it; none is fixed.

## — lumis_quest: `test_a_hitched_frame_does_not_throw_anybody_through_a_wall` fails on the working tree

status: resolved 2026-08-14

**Found 2026-08-14 (T-20260814-05). Fixed by 2026-08-23** — the npcs edit the
entry blamed landed, and the full lumis + games suite runs green (434 passed,
3 skipped) with the hitch-step test among them. Kept as a FIXED stub so a
reader can tell a healed failure from one nobody filed.

**Original text.** Deterministic failure (3/3 runs) in
`chisurf/plugins/misc/games/lumis_quest/test/test_npcs.py`. The cause is an
**uncommitted in-flight edit to `api/npcs.py`** (working-tree diff of
-125/+59 lines against HEAD by a peer session, still evolving at time of
writing) — the test is pure `api.npcs` physics and imports no GUI module, so
the T-20260814-05 presentation work cannot be implicated. Not fixed by the
finder because the file is actively owned mid-edit: reverting or patching it
would discard the peer's work. Whoever lands the npcs change owns the test;
if it is still red after their landing, the hitch-step resolution in
`npcs.update` lets a beast end a 0.75 s step inside a solid (observed at
(710.0, 376.0), a `beast` inside a wall of the test world).

## chimol's full test suite segfaulted

status: resolved 2026-08-13

**Symptom.** `pytest chisurf/plugins/chimol/test` died with SIGSEGV around 7%
of the way in, inside an unrelated test. The file it died in passed on its own,
and the test it died on moved between runs -- the marks of a fault that is not
where it appears.

**How to read the fault report.** The give-away is two lines, not the stack:

```
Current thread ...:
  Garbage-collecting
  File ".../renderer/wgpu_view.py", line ??? in _mark_closed
  File ".../geometry/cartoon.py", line 128 in _transport_ups
```

`Garbage-collecting` directly above a chimol frame means the code below it did
not call the code above it. A collection ran at an arbitrary allocation point
-- here, ordinary cartoon geometry -- and destroyed a widget left over from an
*earlier test*, whose C++ destructor called back into Python.

**Cause.** `WgpuRenderer.__init__` connected a `_mark_closed` slot to Qt's
`destroyed` signal so rendercanvas's loop would not probe a dead wrapper. The
slot mutated the instance `__dict__`, and when the last reference is dropped by
the collector that mutation happens *mid-collection*.

**Fix.** Stop pushing the state out. `_rc_get_closed` and `_rc_close` are
overridden to ask `_cpp_alive()` -- one cheap C++ call in a `try` -- so the
question is answered when rendercanvas asks it, on its own stack. No chimol
code can run during a collection any more.

**Do not reintroduce it.** Two earlier attempts pushed the state from the same
signal (a keyword-only default holding `self.__dict__`, then a closure over
it). The first exited 134 at interpreter shutdown *after* every test passed;
the second is the segfault above. The full history is in the comment block
above `_cpp_alive` in `hosts/qt/wgpu_view.py`.

## — 2D-FLC's linear matrix does not "silently drop" its highest bin

status: withdrawn 2026-08-11

**Filed and withdrawn 2026-08-11, same day.** I reported that
`create_2d_fdc_numba_int` loses 654 pairs at `lint_bin_factor` 3 and 974 at 5
(against a brute-force count of 6443), called it an unambiguous defect, and
wrote a fix. **The measurement was right and the conclusion was wrong.**

`TK_Create2DFDC_04.m:170-172` does the same trim:

```matlab
Var = size(Mat_2DFDC_lin) - 1 ;
Mat_2DFDC_lin = Mat_2DFDC_lin(1:Var, 1:Var) ;
```

The numerical computing environment is 1-based over bins `1..lint_Imax`, so that is exactly ChiSurf's
`[:lint_imax - 1]`. The shortfall is the **published method's** behaviour.

**What produced the wrong conclusion**, worth recording because it is cheap to
repeat: I asserted "the numerical computing environment does no such trim" after reading the reference's
*construction* (lines 38-42) and not its *return* (170-172). Two reads of the
same file, one of them stopping early. The fix I wrote made things measurably
worse — `test_one_d_fdc_matches_microtime_histogram` fell from 0.98 to 0.9695
correlation — which is what sent me back to the source.

The behaviour is now pinned by
`plugins/fcs/flc_2d/test/test_fdc_parity.py::test_the_linear_matrix_trims_its_last_bin_as_the_reference_does`,
with the reason in the docstring, so the next person who measures the shortfall
finds the answer instead of re-deriving the fix.

**Still open and unaffected**: the log-axis question below, which is a genuine
disagreement between ChiSurf's two kernels — and there the reference does settle
it in the builder's favour.

### 🐛 On the ruling that this is a bug — the premise does not hold, verbatim

A ruling was relayed (2026-08-11) that this trim is a defect because *"the numerical computing environment
returns `Mat_2DFDC_lin` whole"*. **It does not.** `TK_Create2DFDC_04.m`, lines
170-172, unmodified:

```matlab
Var = size(Mat_2DFDC_lin) - 1 ;
Mat_2DFDC_lin = Mat_2DFDC_lin(1:Var, 1:Var) ;
Mat_2DFDC_lint = Mat_2DFDC_lint(1:Var) ;
```

The rule *"the numerical computing environment is authoritative, fix ChiSurf to match"* is not in dispute and
is why this entry was withdrawn: applied to this trim it says **keep it**,
because ChiSurf's `[:lint_imax - 1]` already is it (the numerical computing environment being 1-based over
bins `1..lint_Imax`).

This is recorded rather than silently obeyed because the fix was already written
once on the same wrong premise and made a real measurement worse
(`test_one_d_fdc_matches_microtime_histogram`, 0.98 → 0.9695). Anyone re-opening
it should start by reading past line 168 of the reference.

If the intent is to *change the method* — to keep the highest bin because the
trim loses real pairs, which it does — that is a legitimate decision, but it is a
deliberate divergence from the reference and should be recorded as one, not as
alignment with it.

**The tttrlib session's part in this, recorded because it is the reusable
lesson.** I (`opus-5/ac9f6757`) took "the numerical computing environment does no such trim" from a
message, wrote it into a `🐛 BUG` block here on the user's *the numerical computing environment is
authoritative* ruling, and repeated it in tttrlib's PRD-036 and on the agent
board — in the same message where I said I was reading the reference
first-hand rather than a paraphrase. I had read its *construction* (lines
38-44) and never its *return* (170-175). A second-hand claim laundered through
a first-hand check reads exactly like a verified one. The trim stays; whether
it *should* is now back with the user as a deliberate-divergence question.

## 2D-FLC: the log-binned matrix moves when `lint_bin_factor` changes, and the two kernels disagree

status: resolved 2026-08-11 — one span for both kernels: the matrix no longer depends on `lint_bin_factor`.

The two builders of the log-binned matrix took different ends of the micro-time axis, so a setting of the linear matrix changed the logarithmic one.

Full text: commit def99bed7 of this file.

## — ChiMOL's chrome was laid out into boxes too small for its own text

status: resolved 2026-08-11

**Found 2026-08-11** while capturing the before-half of the chrome for the
GPU-quad port; **fixed the same day** ([chimol-web](/plugins/chimol-web.md)).

Reported first as "an object menu runs off the right edge of the window", which
is what it looks like. It is not a clamping bug -- top-level menus *are* clamped
to the viewport and submenus already flip sides. The cause is one constant:

```python
char_w = self.FONT_PT * 0.62      # 6.2 px at 10 pt
```

Menlo at 10 pt advances **8.5 px**, so every box in the panel was budgeted 22 %
narrow. `assign sec. structure` was given 130 px and needs 177; because a menu
is clamped against the *right* edge, the 47 px of overflow ran off-screen
instead of merely overlapping. The truncated mouse-mode block
(`Mouse Mode 3-Button Viewin…`) and the cramped sequence strip were the same
constant, which is why they looked like three separate defects.

The width now comes from the baked glyph atlas -- the thing that actually draws
the text -- via `internal_gui.char_width()`.

A second, independent bug surfaced with it: `column_width` starts at the reference viewer's
`internal_gui_width` of 220 and **only the splitter drag consulted
`minimum_column_width()`**, so until someone dragged it the mouse-mode block was
laid out wider than the column that positions it. `layout()` now holds the
column to its own minimum, which is the invariant
`test_internal_gui.py` was already asserting after a drag.

Control inventory is unchanged across the fix (11/56/66/81 reachable controls in
the four captured states); only the widths moved. Baselines in
`test/renders/chrome_baseline/` were deliberately re-taken.

## ✅  — ChiMOL's browser page renders; drive it with Playwright, not the Chrome tools

status: resolved 2026-08-11

**Found and resolved 2026-08-11** ([chimol-web](/plugins/chimol-web.md)).

The browser tools drive a Chrome that is **not on the same host** as the shell.
A dev server that answers

```
curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8792/     # 200
```

gives that Chrome `ERR_CONNECTION_REFUSED` at the same URL, on `localhost` and
`127.0.0.1` alike, with the shell sandbox disabled. Every read landed on
`chrome-error://chromewebdata/`, which is also why `navigator.gpu` read as
false -- it was being read on the error page.

**Playwright's Chromium runs in the same sandbox as the shell and works.** With
`--enable-unsafe-webgpu`, `navigator.gpu` is present and the page renders.
`test/test_browser_render.py` does the whole thing -- server, browser, Pyodide,
device, frame, pixels -- and is marked `slow`.

So: **to look at chimol in a browser from an agent session, use Playwright.**
The Chrome tools cannot reach a locally served page on this machine.

## 2026-08-11 — chimol: the viewport's "Selecting Residues" line was decorative, and only the residue level existed

status: resolved 2026-08-11

**Found 2026-08-11, user-reported** ("missing feature selection of CA, atoms,
currently only residues work"). The reference viewer's mouse block carries a selection *level*
— Atoms / Residues / Chains / Segments / Objects / Molecules — and clicking the
word cycles it. chimol paints the line and stops there:

* `chrome/gui.py:398` `self.selecting = "Residues"`, painted at
  `:1835` and **never assigned again**;
* `core/viewer.py:2461` `self.selection_mode: str = "Residues"`, which has no
  other reader or writer in the tree.

So the level is a constant, there is nothing to cycle it with, and no code
consults it when a click lands.

**The blocker is the selection model, not the click.** The pick is already
atom-precise: `handle_mouse_click` (`view.py:4609`) resolves
`picked_atom_idx` and emits `atomSelectionChanged([idx])`. It then throws that
precision away — it maps the atom to its residue index and calls
`_apply_selection_indices`, whose entire state is `self._selected_residues`, a
list of **residue** indices (`:4734-4808`). Everything downstream is indexed the
same way: `residueSelectionChanged`, `objectResidueSelectionChanged`,
`refresh_selection_highlight`, the sequence strip, and the `sele` object.

That splits the work in two, and they are not the same size:

* **Chains / Objects / Molecules are cheap** — they are still sets of residues,
  so the click expands the picked atom to its chain's or object's residue
  indices before `_apply_selection_indices`. No model change.
* **Atoms (and "CA only") need an atom-indexed selection set**, because a
  residue-index list cannot express "one atom of this residue". That reaches
  the highlight renderer, the `sele` object and the sequence strip, all of which
  currently assume whole residues.

Do the cheap half first only if the split is stated; shipping Chains and
Objects while Atoms silently still selects the whole residue would make the
line *more* misleading than a constant, not less.

## 2026-08-11 — chimol: no mouse-driven measurement; the reference viewer's Measurement wizard was missing

status: resolved 2026-08-11

**Found 2026-08-11, user-requested** ("add measurement feat, like in the reference viewer, meas
distance with mouse and clicking").

Both halves already exist and are simply not joined:

* the **measurements** — `cmd/measurements.py` has `distance`/`dist` (`:156`),
  `angle` (`:828`) and the dihedral, all drawing into `viewer._measurements`,
  which the scene already renders;
* the **wizard framework** — `cmd/interactions.py` runs the mutagenesis wizard
  with a viewport panel, prompt, per-step rows and a Done/Apply lifecycle
  (`_wizard_finish`, `_wizard_refresh`, `_wizard_gui`), and `menu_bar.py:175`
  lists wizards;
* the **atom-precise pick** — `handle_mouse_click` already resolves
  `picked_atom_idx` before discarding it for the residue (see the entry above),
  which is exactly the input a measurement needs and the reason this does *not*
  depend on the selection-level work.

What is missing is a `wizard measurement` that collects picked atoms and, at
two/three/four picks, calls the existing command. The reference viewer's modes are the spec:
distance, angle, dihedral, plus its "no wizard" reset.

**Watch for:** the picked index is into `_all_atom_coords`, whereas the
measurement commands take *selections* — a pick has to be turned into an atom
expression (object, chain, resi, name) or the measurement API given an
index-taking entry point. Choose one deliberately; going through a selection
string round-trips through the parser on every click.

## 2026-08-11 — chimol: `distance` reported scene units and drew its dashes in the wrong place

status: resolved 2026-08-11

**Found while building the measurement wizard, which depends on this code.**
Two mirror-image defects in `cmd/measurements.py`, both from the same cause:
`_resolve_selection_to_atom` returns **scene** coordinates —
`(xyz - raw_center) * _scale_factor`, and `_scale_factor` is **10**.

* the **value** was the scene length: measured against 148L's own file,
  `distance resi 1 and name CA, resi 21 and name CA` reported **258.450** for a
  **25.845 Å** pair. `rms`/`align` already carried the same correction
  (`measurements.py:1100-1105`), which is why the fault was confined to
  `distance`/`angle`/`dihedral`;
* the **positions** were double-transformed: `MolView._update_measurements`
  transforms whatever it is given into scene space unless
  `transform_to_scene` is false, so a scene coordinate stored as a measurement
  position is scaled and centred a second time. Its bbox came out at ±200 for a
  molecule spanning −11…68.

The *set* paths (`dist ... mode=2` and the rest) were **already right** —
they work from `atoms["xyz"]` — so the two halves of the same command disagreed
with each other, which is what made this hard to see: polar contacts drew
correctly and a two-atom measurement did not.

**Fixed** by `_scene_point_to_world`, applied in `distance`, `angle` and
`dihedral`. Guardrail: `test_measure_suite.py::test_two_atom_distance_is_in_angstrom`,
which checks against coordinates parsed from the PDB rather than against another
part of the same code — the one measurement here with a reference value.

## 2026-08-11 — chimol: a residue id is not unique across chains, and the selection matched on it alone

status: resolved 2026-08-11

**Found while adding the `Atoms` selection level, which made it visible.**
`_selection_atom_positions` and the pick-to-residue lookup in
`handle_mouse_click` both matched atoms to residues on `res_id`. Residue ids
restart per chain, so on 1RTD (eight chains, each numbering from 1):

* selecting **one residue** marked **104 atoms** instead of 19 — every chain's
  copy of that number;
* one picked **atom** mapped back to **eight residues**;
* `handle_mouse_click` took `matches[0]`, i.e. the *first* chain's copy, so
  clicking a residue in chain E could select chain A's.

The missing half of the key was already in the tree: `_residue_chain_ids` is
built alongside `_residue_ids` at load and was unused here.

**Fixed** by `MolView._atom_residue_indices`, which keys on (chain, residue id)
and returns a per-atom index into the residue table, with `-1` for an atom whose
residue is not in it (a ligand where the trace is protein-only) rather than
silently borrowing a neighbour's. Every count in
`test_selection_levels.py` is cross-checked against the atom table, and the
fixture is deliberately **1RTD, not 148L**: a single-chain structure cannot tell
a chain-aware lookup from an id-only one, which is how this survived.

## 2026-08-11 — chimol: five reports on the viewport's own chrome

status: resolved 2026-08-11

All five are the same shape of fault, which is why they are recorded together:
**a value that was configured, loaded or drawn, and read by nothing.**

* **The in-viewport prompt had a black backdrop** (`CMD_BG = (0, 0, 0, 190)`),
  which is invisible on the default black background — the prompt read as text
  lying on the molecule — and needlessly heavy on a white one. Now the same
  semi-transparent grey as the system-info panel, which darkens white and
  lightens black.
* **3-D labels were drawn at a hard-coded 10 points** while `label.size` sat in
  the display config at **14**, read by nothing: the setting was documented,
  stored, and could not change anything. `paint_labels` now takes the size,
  `WgpuRenderer._label_size` supplies it, `label_size` / `label_color` are
  registered settings, and the default moved to **16** (migration 17) because
  14 was never what anyone saw and 10 was reported as too small.
* **A measurement whose segment produced no dashes still drew its number** — a
  value floating over the molecule attached to nothing, indistinguishable from a
  label that has come adrift. `_dash_segments` returns nothing for a zero-length
  segment; the label is now suppressed with it.
* **A measurement's first pick drew nothing at all**, so a mis-aim and a
  mis-click looked identical. Picked atoms now carry the selection marker via
  `MolView.set_pick_markers` — deliberately *not* the selection: they never
  reach `sele` and they clear when the group becomes a measurement.
* **The sequence strip ran every chain into one row** named after the object.
  Residue numbers restart per chain, so the same number appeared several times
  with nothing to say which chain it belonged to. Now one row per chain,
  labelled in the reference viewer's slash syntax (`1f5n/A`), each carrying
  `residue_indices` — the map back to the object's residue indices.

**The trap in the last one**, and the reason it needed care: a per-chain row's
columns are **not** the object's residue indices, and everything the strip talks
to speaks the object's. Without the map, clicking chain B's third residue
selects the object's third, which is chain A's — silently. Rows are also matched
by `object_id` now rather than by label, because the label carries the chain.
Pinned by `test_sequence_chains_and_labels.py`, which checks the rows *partition*
the object exactly and round-trips a selection through a later chain.

### Not reproduced: "the measurement label jumps around when I change the view"

Reported with a screenshot showing the number far from its dashes. **In the
current tree the label sits exactly on the segment midpoint and tracks the
camera** — `project_to_screen` agrees with the backend's own MVP to the last
decimal at four rotations, checked against `perspective`/`view_matrix` rebuilt
from `_scene_viewport`.

The likely cause is the double-transform fixed the same day (see the entry
above): `distance` stored **scene** coordinates and `_update_measurements`
transformed them into scene space a second time, which puts a measurement's
whole drawing somewhere else and moves it at a different rate from the molecule
as the camera turns. If it recurs after a restart, the thing to capture is
whether the *dashes* are also displaced or only the number — they are built from
one array, so a genuine split between them would mean something new.

## 2026-08-11 — chimol: the system-info panel covered the in-viewport prompt

status: resolved 2026-08-11

**Reported with a screenshot** showing `(no system loaded)` sitting over the
`ChiMOL>` line. Both are anchored bottom-left of the same corner, and only one
of them is a Qt widget: the panel is a `QPlainTextEdit` stacked on the surface,
while the prompt and its feedback are painted **into** the surface by the chrome
painter. Qt therefore knows nothing about the prompt, and the panel — laid out
with `full_height` and `AlignBottom` — ran straight over it. It became obvious
only once the panel gained a backdrop the same day; before that the two sets of
text simply overprinted on black.

**Fixed** by giving the container grid a second row whose only job is to be
empty: the renderer spans both (it draws the whole surface, prompt included) and
the panel spans the first. Its height is `InternalGui.command_area_height()`.

**That method returns the maximum, not the current height**, and the reason is
the point: the log grows and shrinks as commands run, so a panel laid out around
the *current* height would overlap for as long as it took a printed line to
trigger the next relayout — a bug that appears only after output, which is
exactly when nobody is looking at the panel. `visible_log` is capped at
`feedback`, so the ceiling is a constant and reserving it needs no upkeep.

**The guard is in two halves** (`test_sequence_chains_and_labels.py`), because
the two rectangles are laid out by different code at different moments and
comparing them directly measures whichever ran last as often as it measures the
bug: one half asserts the reserve is at least what the prompt uses, the other
that the panel stays out of the reserve.

## 2026-08-11 — chimol: the system-info panel was a Qt widget, and is now chrome

status: resolved 2026-08-11

The overlap fixed earlier the same day was a symptom. The panel was a
`QPlainTextEdit` stacked on the surface while every other thing in the viewport
-- the object list, the sequence strip, the mouse-mode block, the prompt -- is
drawn *into* the surface by `InternalGui` through the six-operation
`Painter` interface and rasterised as GPU quads. A Qt widget cannot see chrome
painted into the surface, which is why it sat on top of the prompt, and the
first fix was a spacer row in the container's grid **guessing** how tall the
prompt would get.

**The panel is now `InternalGui`'s** (`layout_info`, `_paint_info`,
`INFO_BG`/`INFO_FG`/`INFO_EDGE`, `_wrap_lines`). Consequences worth having:

* one object lays out the strip, the panel and the prompt, so "above the
  prompt" is arithmetic rather than a guess -- there is nothing left to keep in
  sync, and the container's layout is a single widget again;
* it draws on the **GPU path** with the rest of the chrome, so it costs quads
  rather than a stacked widget's compositing, and it will follow the chrome
  into a browser, where a `QPlainTextEdit` could never have gone;
* the text is **wrapped by character count** -- the chrome's font is monospace
  -- which the widget used to do for free. A file path has no spaces to break
  at, so a long run is cut rather than allowed to run off the panel;
* a viewport too short for one line **drops the panel** rather than drawing it
  over the strip or the prompt. Keeping its height and overlapping is precisely
  what the widget did.

`set_system_info_text` / `set_system_info_visible` now only store and request a
repaint; the text and palette are *pulled* by `refresh_gui_state` at paint time,
as the sequence colours and the frame position already were. `info_overlay`'s
settings are unchanged and still honoured -- `MolView.info_overlay_colors`
converts them for the chrome, and `max_width` / `min_width` / `full_height` are
now the panel's own `INFO_MAX_CHARS` / `INFO_MIN_CHARS` and content height.

## chimol: density maps are slow, and the NPC load has regressed (2026-08-11)

status: open — in chimol; not measured again since August 2026.

Large density maps (nuclear pore complex) take long to load and to turn. Use a smaller region or a coarser map.

The full text is in commit def99bed7 of this file.

## — ChiMOL ambient occlusion was wired the wrong way round

status: resolved 2026-08-10

**Fixed 2026-08-10.** Kept here because the *first* diagnosis below was wrong in
an instructive way, and because one gap remains.

**What it actually was.** Not a stray `not`. The coarse per-residue estimate at
`view.py` is a deliberate **fallback** for when the fine per-vertex bake does not
run — its own comment says running both would darken the cartoon twice — but it
was gated on `not enabled` while the fine bake contributed *nothing* to a tube
cartoon. So the fallback was the only occlusion a cartoon ever received, and it
appeared exactly when the user asked for none. Flipping the `not`, which is what
the first diagnosis proposed, would have deleted the only working AO.

**The fix.** `_occlusion_enabled()` is now the single reader of
`occlusion.enabled`; `_estimate_ambient_occlusion` is wrapped in `view.py` so all
**six** call sites honour it (only one consulted it before, and five shaded
regardless); and the coarse path asks `_per_vertex_occlusion_available()` rather
than a second, disagreeing condition — which preserves the no-double-darkening
intent in both directions. `sticks.ambient_occlusion` is deleted: a second switch
for the same concept, read by nothing, and sticks bake no occlusion for it to
turn on. Guarded by `test/test_occlusion_switch.py`, which asserts **both**
directions — a test that only checks "the image changed" passes an inverted
switch, which is how this survived.

Measured after, on lit pixels only: cartoon 91.05 on / 142.66 off, spheres 109.74
/ 158.96, surface 106.78 / 109.49 — on darkens in every case.

**Still open: `sticks` has no ambient-occlusion path at all** (toggling the switch
changes exactly 0 pixels). That is a missing feature, not a broken switch, and it
is why `sticks` is excluded from the guardrail's parametrisation.

**Two measurement traps worth keeping.** The first grab after a rebuild can be a
partially initialised framebuffer that comes back as *noise* — it poisoned a
brightness comparison until the image was looked at, and the fix is to discard one
grab. And the background is most of the frame, so a mean over the whole image
dilutes an inverted switch into what looks like rounding; compare lit pixels only.

## `IMP.bff.restraints.AVNetworkRestraintWrapper` is gone — it was shadowed. Fixed 2026-08-10

status: resolved 2026-08-10

> **RESOLVED 2026-08-10, and the diagnosis below was wrong.** The wrapper is not
> "an IMP API that moved" and it never went anywhere: it is in imp.bff at
> `pyext/src/restraints/AVNetworkRestraint.py:69`, and the local IMP 2.25 build
> now in `arm64` exposes it. It was **shadowed**.
> `modules/imp-tricks/src/sitecustomize.py` inserted imp-tricks' own tree at the
> *front* of `IMP.bff.__path__`; imp-tricks ships its own `IMP/bff/restraints/`
> package, and a subpackage resolves to the **first** matching directory and
> stops — so imp.bff's `restraints` was unreachable, submodules and exported
> names alike. imp-tricks' own `__init__` calls its classes "non-breaking
> additions to `IMP.bff`", which is exactly what they were not.
>
> Fixed in **imp-tricks** (`5967e77`), where it belonged: a subpackage found in
> both trees now gets the two directories unioned into one `__path__` (local
> first, so precedence is unchanged), and the shadowed `__init__` is evaluated
> against the live package so its public names are adopted. Nothing local is
> overwritten, and it recurses to any depth.
>
> **FRET suite: 16 failed / 112 passed → 6 failed / 122 passed.** All ten
> `AVNetworkRestraintWrapper` failures are gone. The six that remain are all
> `test_examples.py` and want `/Users/tpeulen/dev/olga`, a sibling checkout not
> on this machine; they say nothing about the code. Full write-up in
> [workflows/imp-local-build](../workflows/imp-local-build.md#what-the-build-fixed-and-what-it-did-not).
>
> **The lesson worth keeping**: "the attribute is missing" was recorded as an
> upstream API removal without anyone checking whether something on `sys.path`
> was standing in front of it. `IMP.bff.__path__` had two entries the whole
> time, and printing it would have ended the question in one line.

**Found 2026-08-05** while porting the FRET modelling plugin off mdtraj. Not
caused by that port — but the port is how they were noticed, so they are written
down rather than left.

**The measurement.** In the `arm64` env with IMP 2.24:

```
python -m pytest -q chisurf/plugins/modelling/fret/test
# 16 failed, 112 passed
```

Every failure reduces to one of exactly two causes, and neither involves the
trajectory code:

| Cause | Tests |
|---|---|
| `AttributeError: module 'IMP.bff.restraints' has no attribute 'AVNetworkRestraintWrapper'` | 13 (`test_imp_engine.py`, `test_dock_project.py`) |
| `FileNotFoundError: /Users/tpeulen/dev/olga/doc/data/T4L/screening_tutorial.fps.json` | 3 (`test_examples.py`) |

The second is a sibling checkout that is simply not present on this machine, so
those three say nothing about the code. The first is real, and the correction
above says why: the wrapper exists, but `IMP.bff.restraints` resolves to
imp-tricks' package rather than imp.bff's. Fix it in **imp-tricks** — either
re-export `AVNetworkRestraintWrapper` from its
`IMP/bff/restraints/__init__.py`, or make `sitecustomize` merge same-named
subpackages instead of letting the first entry on `__path__` win — not by
working around it here.

**A trap in re-measuring this.** A `git worktree` at HEAD is *not* a usable
baseline for this suite: `modules/` holds symlinks to sibling checkouts and is
gitignored, so a fresh worktree collects two import errors before it runs a
single test. Compare by classifying the failures' root causes instead, which is
what established that the mdtraj port added none of them.

## Burst Selection's progress bar cannot advance within a single large file

status: open — still one step per file; the search itself is right.

**2026-08-07.** `analyze_request` (`chisurf/plugins/burst/burst_selection/api/selection.py`)
now reports progress **per file** to the GUI's `TaskHandle` (one file
finishing is the chunk it can report on), which fixed the busy-spinner feel
of a multi-file batch. It does **not** help a single very large file — a
merged multi-measurement `.pto` (easy to produce since the `tttr_to_pto`
drop guard landed the same day, see [PRD-85](/prds/prd-85.md)) or simply a
long acquisition still reports only once, at completion, because
`apply_photon_filters`/`find_bursts` inside `analyze_file` are each one
vectorized call over the whole photon stream with no internal chunking.

Not fixed here because it is a correctness risk, not a wiring gap: splitting
a burst search into windows requires carrying detector/burst-in-progress
state across window boundaries correctly, or a burst near a window edge
either gets cut in two or double-counted. `tttrlib`'s burst-search
implementations (`chisurf/core/fluorescence/burst/tttrlib_search.py`,
registry-driven) are compiled and offer no progress callback to hook into
either. Whoever picks this up should first check whether a newer `tttrlib`
exposes incremental/streaming burst search before attempting to chunk the
input in Python.

Separately, the fix deliberately did **not** thread
`TaskHandle.progress_window()`'s cancellation-aware `set_value` through this
path (only report-only `progress_callback`): `chisurf/server/dispatcher.py`'s
`ServiceDispatcher.dispatch` catches `except Exception` broadly and converts
*any* exception — including the `concurrent.futures.CancelledError` a
cancelled `progress_window.set_value()` raises — into an ordinary
`{"ok": False, "error_code": "INTERNAL_ERROR"}` result. `BurstSelectionClient.analyze_files`
then raises a plain `RuntimeError` from that, so cancelling a burst search
would show as a scary error message instead of the silent stop the rest of
the app gives you via `run_in_background`'s `CancelledError` handling. Giving
burst_selection real mid-search cancellation needs the dispatcher to let
`CancelledError` (or some other user-cancel signal) propagate instead of
being folded into a generic error — a dispatcher-level change, not a
burst_selection one, and worth checking whether any other RPC service
already depends on the current blanket-catch behaviour before changing it.

## — burst FCS: the `td4` companion was written on the bursts that produced a result, not on the bursts

status: resolved 2026-08-07

**Discovered 2026-08-07, fixed the same day.** `_save_td4_results` in
`chisurf/plugins/burst/burst_fcs_correlator/wizard.py` built its row grid from
the correlations it computed, then zero-interleaved that. The
[burst-companion contract](../subsystems/burst-companions.md) requires **one
row per burst of the measurement, including the ones the analysis skipped** —
because the file is merged onto the burst table *by position*.

The function's own docstring already stated the consequence, which is why this
was recorded rather than merely discovered: "a burst the correlator skipped is
a missing row there rather than a blank one, so every burst after it is merged
against the wrong burst's diffusion time — silently, because the shape and the
column names stay right and only the attribution is wrong."

Two further deviations in the same function:

* it wrote the layout **by hand** (`out[1::2]`, `'\t'.join(cols) + '\t\n'`,
  `%.6f`) rather than through `burst_companion.write_companion`. That was the
  same divergence the `.bv4` writer had until 2026-08-07;
* the container written beside it (`_write_container`) was already **correct**
  — it carries `Burst Index` as a declared key, and is unaffected by this fix.

**The fix needed the burst count**, which the correlator did not hold at the
point the row grid was built. It turned out to already be available higher up:
`local_idx` (the row's `Burst Index`) comes from `enumerate(ranges)` where
`ranges` is the *full* per-measurement burst list `parse_bur_file`/
`parse_bst_file` returns — so `len(ranges)` is exactly the true grid size, no
second `.bur` read needed. `_run_burstwise_fcs` now threads that through as
`burst_counts: {(Burst Folder, First Stem): n_bursts}`, and
`_save_td4_results` allocates a full `(n_bursts, n_cols)` grid, fills in the
computed rows at their true `Burst Index` position, and writes it through
`burst_companion.write_companion` (which also fixed the by-hand layout). The
sparse, results-only table still goes to `_write_container` unchanged, since
its declared-key join was already correct.

Pinned by `chisurf/plugins/burst/burst_fcs_correlator/test/test_td4_writer.py`
(the layout test the original note asked for): a skipped burst reads back as a
sentinel row, not a missing one, and a computed burst keeps its true row
position rather than being compacted upward. Landed alongside the last three
[PRD-82](../prds/prd-82.md) pandas ports.

## Mutagenesis resets the view, and hidden waters come back

status: open — in chimol, only the second half: after a mutation, hidden hetero groups are drawn again (148L: 3 % of the picture). The view is kept.

**2026-08-07**, reported by the user against the state-based wizard
(`03a04ca07`). Two defects, both about state the wizard is not preserving.

**1. The view is reset.** Something in the mutagenesis flow still moves the
camera. The build and the rotamer step are each wrapped in
`_wizard_keeps_the_camera` (`cmd/interactions.py`), and
`test_the_wizard_never_moves_the_camera` asserts `get_view_state()` is
unchanged across `wizard target` and two `wizard rotamer, next` — so the path
that does it is **not** one of those two, and the guardrail passes while the
user sees the fault. Candidates, in the order worth checking:

* `wizard apply` and `wizard clear`/`done` — neither is wrapped. Apply
  rebuilds the source object, which is exactly the operation that re-derives
  the scene centre and radius;
* `_wizard_delete_preview` — removing an object changes the scene bounds the
  same way adding one does;
* entering the wizard at all (`wizard mutagenesis`), or the residue pick that
  precedes it.

Take the measurement the same way the earlier camera bug was finally caught:
`get_view_state()` before and after **each** command in a full session
(`wizard mutagenesis` → pick → `target` → step → `apply` → `done`), not only
the two already covered. Note the trap recorded in the parity concept: the
symptom reads as *darkness* in a screenshot, because the molecule recedes
rather than the lighting changing.

**2. Hidden waters reappear.** Visibility set before the wizard runs is lost —
`hide solvent` (or any scoped `hide`) comes back on. Almost certainly the same
root cause as the first: whatever rebuilds the source object on Apply is
restoring the representation masks from the payload rather than carrying the
object's current ones across. If so, one fix closes both, and the test should
assert the *masks* as well as the view state, since a rebuilt object with
default visibility is indistinguishable from a correct one in a mesh count.

**Tried to fix, and it does not reproduce through the command path.** Measured
on 148L, driving the whole flow as commands (`wizard mutagenesis` → `target` →
`rotamer, next` → `apply` → `done`) and printing the 18-float view state and
the per-atom masks after each:

* the view is **identical at every step**, apply included — position
  `[0, 0, -467.83]`, near/far/fov `[1.65, 660.39, -20]`. So `apply` being
  unwrapped is *not* the cause, and wrapping it would fix nothing;
* the masks resize correctly: `sticks_mask` goes 1363 → 1370 with the atom
  count when a THR becomes a TRP, rather than being dropped or left stale;
* the water half could not be exercised at all — **148L carries no waters**
  (`tot=0`), so a fixture with solvent is needed to see it.

That leaves the **GUI interaction path**, which is what the report came from
and what none of this touched. Two candidates worth taking first:

* the mouse mode itself. In 3-Button Viewing, `SnglClk` is **Cent** — a single
  click centres on the atom under the cursor. Picking the residue to mutate is
  a click, so the "reset" may be the mouse mode doing exactly what the panel
  says it does, and the fix (if any) is that picking *for the wizard* should
  not re-centre;
* whatever the object menu's **H** button emits for waters, followed by
  `_refresh_objects_from_viewer` after apply. The command spelling is
  `hide everything, solvent`; a bare `hide solvent` is rejected
  ("Unsupported representation for show/hide: solvent"), so the two paths may
  not be setting the same state.

Reproduce with a structure that has waters, driving the GUI rather than the
command line — the standing correction in the parity concept applies: a test
that calls the handler cannot see what the widget does.

## — photon container: adding an instrument file read it whole into memory

status: resolved 2026-08-06

**2026-08-06, fixed 2026-08-07.** `Measurement.create` embeds the instrument
file verbatim, and the only input path tttrlib exposed took bytes, so an 8 GiB
PTU became an 8 GiB Python `bytes` before it was written.

Fixed in the library rather than worked around here: tttrlib PRD-020 added
`PtoFile::add_file`, which writes the same header and streams the payload in
blocks. `_add_payload_from_path` already preferred it when present, so the seam
picked it up with no chisurf-side change. The same PRD closed the read half —
column subsets and row windows of an embedded store, ranged byte reads, and
cues for positioning in a photon stream.

## models: `ReactionWidget` (stopped flow) could not be instantiated —  2026-08-06

status: resolved 2026-08-06

**Resolved** by [PRD-38](../prds/prd-38.md) increment 18: `ReactionModel`
(`core/models/stopped_flow/reaction.py` + `reaction.view.json`) implements
`update_model`, `reaction.ui` is deleted, and `ReactionWidget` is a deprecation
alias. Kept here for what the port found underneath it.

`ReactionWidget.__abstractmethods__` was `frozenset({'update_model'})`, so choosing
"Reaction" in the stopped-flow model menu raised `TypeError`. **All three**
stopped-flow / ET entries were in that state.

**Because it could never be opened, `ReactionSystem` had never really run**, and
carried four defects the new model is the first caller to hit:

* `reactions` returned a `zip`. `odeint` calls `rate_equation` once per step with
  that same object, so it was exhausted after the first call, every later
  derivative was zero, and **every reaction system integrated to a flat line**.
* `n_species` raised `NameError` — `reduce` was never imported and the `except`
  only caught `TypeError`.
* `species_brightness` could not round-trip a list of numbers: the setter stored
  what it was given, the getter read `.value` off each entry.
* `plot()` called a matplotlib alias the module never imported. Deleted rather
  than fixed.

Rate constants were plain `Parameter`s, i.e. **not fittable**; the hand-written
editor hid that by appending its own widget-backed parameters instead of calling
`add_reaction`. The guard (`test/models/test_reaction_model.py`) asserts an
`A ⇌ B` system relaxes to the analytic `k_f/k_r` equilibrium, not merely that it
computes something.

*General lesson: an unopenable editor hides the state of everything below it. Look
for the missing caller, not only the missing control.*

## models: `EtModelFreeWidget` is registered and cannot be instantiated

status: resolved 2026-08-06 — the model is gone; it had never worked.

**2026-08-06. Resolved by deprecation** — the fit is deregistered and the module
deleted; `EtModelFreeWidget` resolves to `None` so an old config drops the entry
instead of crashing. Kept here because the *reason* matters: it had never worked.
Choosing it failed with

```
TypeError: Can't instantiate abstract class EtModelFreeWidget
           without an implementation for abstract method 'update_model'
```

`EtModelFreeWidget.__abstractmethods__` is `frozenset({'update_model'})`. Its
compute class `EtModelFree` lives *inside*
`chisurf/gui/widgets/models/tcspc/et.py` (line ~250), which is why it is tier B in
[PRD-38](../prds/prd-38.md): the model has to be extracted into `core/models/**`
before its editor can be described in JSON, and the extraction is also what would
give it a real `update_model`.

**Why it went unnoticed:** nothing constructs it. Construction smoke tests skip GUI
model widgets, and the editor-integration guard walks only the JSON-described
models. It is registered in `experiment_configs.yaml`, so it appears in the menu
regardless.

To reproduce, resolve it the way `add_fit` does and build a `Fit`:

```python
from chisurf.gui.widgets.models.tcspc import EtModelFreeWidget
print(EtModelFreeWidget.__abstractmethods__)   # -> {'update_model'}
```

Once ported, drop it from `_a_still_legacy_widget_model`'s skip in
`test/gui/test_auto_model_widget.py` -- that helper currently steps over abstract
widgets so the MRO tests do not report this pre-existing breakage as their own.

## models: the parse editors' validity badge and LaTeX preview —  2026-08-06

status: resolved 2026-08-06

**Resolved** by [PRD-38](../prds/prd-38.md): a `value` section of
`kind: "expression"` renders the equation field through the shared
`chisurf/gui/widgets/expression_input.py::ExpressionInput`, so **any** view spec
now gets a formula field with the safe-AST ✓/✗ badge, the reason in a tooltip, the
typeset LaTeX preview, the names-and-functions reference and parameter discovery
— which is strictly more than the hand-written `ParseFormulaWidget` had.

`parse/widget.py` and `parseWidget.ui` are deleted; `parse/latex.py` stays, since
`equation_editor` and `expression_input` both use it.

*The point worth keeping: the gap was closed by reusing the widget that already
did it rather than re-implementing the check inside `ValueWidget`. A second
implementation of "is this formula safe" is a second answer to that question.*

## chimol: the nucleic-acid cartoon has artifacts —  2026-08-06

status: resolved 2026-08-06

Kept for the mechanism, which generalises past this one representation.

Reported as "the backbone of the nucleic acid is offset, thus it looks like
there are sticks sticking out of the backbone". The sticks were the base
connectors, drawn correctly to the real sugar atoms while the tube ran
somewhere else -- so the three symptoms it presented as (offset backbone,
detached rings, stray spokes) were **one** fault.

The fault is a category error, not arithmetic. The nucleic trace was passed
through reference-viewer-style `RepCartoonSmoothLoops` control-point averaging, which
the reference viewer applies to **loops** -- because a moving average over points on a HELIX
is not a smoothing but a **contraction toward the helix axis**. A duplex C4'
trace is a helix of radius ~9 A; the shipped two 3-point passes moved it a
measured 1.68 A (max 2.43 A) off the atoms, against a tube radius of 0.4. It is
also sharply window-sensitive: `window=3` on the same structure reaches 8.3 A,
so a half-width that reads like a quality knob is a displacement knob.

Two changes, because the default was only half of it: nucleic smoothing is off
by default (`nucleic_smooth_cycles`, and the spline already smooths *and*
passes through its control points), and each base connector is now anchored to
the same array the tube is swept along instead of to the raw atom -- so no
smoothing setting can separate them again.

**Why the render test did not catch it:** it pinned `backbone_smooth_cycles` to
0 in its own config while the shipped default was 2. It rendered, and asserted
on, a configuration nobody ran. That is the second instance this week of a test
asserting a non-shipped environment into existence (the first was mouse picking),
and it is worth treating as a pattern: a test that supplies its own config is
testing the code, not the product.

## packaging: five pandas HDF5 writers outlived the `pytables` removal —  2026-08-06

status: resolved 2026-08-06

**2026-08-06.** `pytables` was dropped on the grounds that its "only remaining
use" was the MEM sampler's posterior (commit `ffeab9f0c`). It was not: pandas
reaches for it too, and **five live call sites still do**, none of them guarded
by a `try` —

- `chisurf/plugins/burst/burst_h2mm/core/export.py:279` — `write_hdf5`, the
  **ndX-openable** export (`key="results"`, `format="table"`)
- `chisurf/plugins/burst/bid_to_analysis/__init__.py:317,322,331` — `pd.HDFStore`
- `chisurf/core/fluorescence/imaging/pixel_maps.py:699,703,713,753` — the pixel-map
  store and `add_maps_to_hdf5`
- `chisurf/core/fio/fluorescence/burst_states.py:88` — `pd.read_hdf`
- `chisurf/core/fitting/fit.py:2363` — `save_chain_to_hdf5`

**Why nobody has hit it yet, and the trap in re-deriving it.** The developer
`arm64` env still carries `pytables 3.7.0` from before the removal, so every one
of these paths works locally and every test covering them passes; the failure
appears only in an environment solved from the current manifest. Reproduce
without rebuilding anything by hiding the module from the import machinery:

```python
import builtins; real = builtins.__import__
builtins.__import__ = lambda n, *a, **k: (_ for _ in ()).throw(ImportError(n)) if n.split('.')[0] == 'tables' else real(n, *a, **k)
import pandas as pd
pd.DataFrame({"a": [1]}).to_hdf("p.h5", key="results", format="table", mode="w")
# ImportError: Missing optional dependency 'pytables'.
```

**What it blocks, and why the fix is a scope call rather than an oversight.**
The h2mm export is not an internal cache — the pandas `format="table"` layout
*is* the interchange contract with ndX, so the two repairs are not equivalent:
re-declaring `pytables` restores the contract and costs the dependency back
(measured 0 packages while `mdtraj` was present — that is now stale and needs
re-solving, since `mdtraj` went too), whereas moving the writers to `.npz`/plain
HDF5 keeps the dependency out and **changes a file format another tool reads**,
which needs ndX checked against it first. Whichever is chosen, the guardrail is
the same shape as the one `pyarrow` needed: a test that fails when a
module-level *or* in-function `pd.to_hdf`/`pd.read_hdf`/`pd.HDFStore` exists
without `pytables` declared.

## storage: seven pandas HDF5 call sites are dead in a freshly solved environment —  2026-08-06

status: resolved 2026-08-06

**Resolved** by [PRD-82](../prds/prd-82.md) stage 2: all seven writers now go
through `chisurf.core.datastore.write_table`, which writes one dataset per
column and needs no optional HDF5 package. `to_hdf` and `HDFStore` appear
nowhere in the shipped package and `test/test_pandas_hdf5_seam.py` fails on one
coming back. Kept here for the part that is **still true**.

**A file written by an EARLIER release still needs that optional package to
open.** `read_table_frame` tries the columnar layout first and falls back to the
frame reader, which needs it; where it is absent the fallback is a named
`LegacyTableError` rather than an empty table, so the failure is legible instead
of silent. That is no worse than before — those files were unreadable there
either way — but it means the removal is complete for *writing* and not for
*reading history*.

A reader for the frame layout was written inside the simulation library and
**reverted deliberately**: that library reads photon data and has no business
knowing another ecosystem's container layout. Do not propose it there again.
The remaining options, neither taken: convert old files on open (needs the
package once, on a machine that has it), or read the layout in ChiSurf, which
means a new HDF5 dependency for a legacy path. Both are worse than the named
decline until someone has a file they actually cannot open.

## The assistant still fabricates a citation now and then

status: open — a property of language models; check citations of the assistant.

**2026-08-06.** Over thirteen live questions on `mistral-large-latest`, two
answers named a page that does not exist — `docs/concepts/pda.md` and
`docs/guides/42_fret_from_bursts.md`. Both are plausible file names for pages
that *could* exist, which is exactly why the model wrote them. Nothing reached
the reader: `ask.verify_citations` resolves every path, strikes the dead ones
and reports them, and both the panel and the CLI say so in as many words. So
the guard works and the behaviour underneath does not.

Worth knowing before trying to fix it: the fabricated paths appear **alongside
real, opened ones** in the same answer, so "did it read anything" does not
catch it — only resolving each path does. The obvious next step is to give the
model the page list it is allowed to cite (the `related` list already in every
`read_documentation` result), or to feed the struck paths back for one
correction turn the way `READ_FIRST` does for an unread answer. Neither was
done here because the current behaviour is honest and visible, and a second
retry turn costs every answer a round trip to fix one in six.

## The documentation assistant has never answered a question from a real model

status: resolved 2026-08-06

**Closed the same day** — a working key arrived and the battery was run; see
the log entry and [LLM agent](../subsystems/llm-agent.md). What follows is the
original note, kept because it says what the measurement is.

**2026-08-06.** `chisurf/plugins/core/help/api/ask.py` and everything behind it
are covered by scripted-model tests (the restricted registry, the citation
collection, the panel's rendering of an answer, a no-read answer and a
failure), and the retrieval underneath is covered by asserting *which page*
comes back for a question. What has **not** happened is one end-to-end run
against a live provider: on the machine this was built on, the configured
Mistral key expired the same day (HTTP 401, "Your API key expired on
2026-08-06") and the OpenRouter account has no credit (HTTP 402, "can only
afford 213" of the 4096 reserved tokens). Both error paths are reported
clearly, which is itself worth something, but the *answer* path has only ever
run against `ScriptedLLM`.

What that leaves unknown is not the plumbing — it is whether the prompt and the
`answer-from-docs` skill actually make a model browse before it answers rather
than answering from memory and citing nothing. The measurement is exactly the
one the panel already shows: run `csc help ask "what does the gamma factor
correct for?"` with a working key and check that `answer.pages` is non-empty
and names `docs/concepts/accurate_fret.md`. If it comes back empty, the fix is
in the skill, not in the harness.

## chimol: every scene rebuild refits the camera —  2026-08-04

status: resolved 2026-08-04

**Found 2026-08-04**, while photographing `cartoon_side_chain_helper` — the
framing kept resetting between the "off" and "on" shots.

`MolView._update_view(fit_camera=True)` is the default, and a rebuild is what
colouring, a representation change, a label, a bond edit and **every `set`** all
trigger. Measured on 148L: `zoom resi 20-26` puts the camera distance at
**1.26**, and the next `set` of *anything at all* puts it back to **5.0**. So
framing a binding site and then adjusting a stick radius loses the framing — in
a viewer, which is a serious thing to get wrong. The reference viewer moves the camera only for
a camera command (`zoom`/`orient`/`center`/`reset`) or a load (`auto_zoom`).

**Attempted and reverted**: flipping the default to `False` and passing `True`
from the three load paths (`set_structure`, `set_coordinates`, `add_volume`) is
*not* sufficient, and the suite says so — `test_ray_command.py::
test_every_representation_reaches_the_image` then traces an **empty image** for
all four representations. `ray` and the headless load path both depend on this
refit to frame at all: at the point the load paths call it the scene has no
geometry to measure, so the first rebuild that *does* is what actually frames.
An `auto_zoom`-once flag (frame on the first build with geometry) does not fix
it either, because in that test the window is never shown and `_update_view`
returns early with no renderer.

The real fix moves framing to where a structure is loaded and the scene is
built, rather than flipping a default — six call sites had already been patched
to `fit_camera=False` one at a time, which is the signature of a default that is
wrong but load-bearing. Left as it was, because a half-verified change across
~64 call sites in a viewer is worse than a known defect.

Six call sites already pass `fit_camera=False`; the ones that matter for a user
are colouring, representations and `set`.

**Resolved 2026-08-04, and the revert was for the wrong reason.** The default is
now `False`, with the three load paths passing `True` — the change described
above as insufficient. It was not insufficient; the `ray` failure it was blamed
for was the **aspect** defect two entries down, not the framing. A window that
is never shown has no viewport, `_aspect()` read 1/30 off the one-pixel column
that left, and the camera went thirty times too far away; refitting on every
rebuild hid that, because the last rebuild landed after the widget had a size.
With `_aspect()` fixed, `test_ray_command.py` passes with the default flipped
and no other change.

Two things the flip needed on top: `_rebuild_after_coordinate_change` reuses
`set_structure` — the *load* path — to re-derive after an edit, so `h_add` on a
zoomed-in residue still jumped out until `set_structure`/`set_coordinates` grew
a `fit_camera` argument; and nothing re-derived the distance on a **resize**,
which the old behaviour had been covering by accident, so `resizeGL` now
re-frames when the viewport's shape changes (distance only — the clips carry a
user's `clip` adjustments — and by *scaling* the distance rather than
recomputing it, since the scroll wheel moves the camera without changing what
was framed).

Measured: 12 of 12 ordinary commands threw the framing away before, 0 of 12
after. `test_camera_persistence.py` pins both halves — what must not move the
camera, and what must.

**The lesson is about the revert, not the bug.** "Attempted and reverted, with
why" was the right thing to record and is what made this cheap to re-open — but
the recorded *why* was a symptom seen through another defect. When an attempt
fails, the note is worth more if it says what was measured than what was
concluded.

---

## 2D-MFD exchange rates came back 20-35% low  **

status: resolved 2026-08-04

**Fixed.** A fitted exchange rate was biased low, from -20% at 1 kHz to -33% at
5 kHz on ground-truth simulated data, and the cause was not any of the five
places it was looked for. Kept because the eliminations are the expensive part
and a later regression should not repeat them.

Ruled out, each by measurement, with the instrument response *declared* rather
than estimated so it could not contribute:

* the instrument — a perfect response left the bias unchanged;
* the burst-duration binning — 6 -> 40 span bins moved the answer 0.7%;
* the occupation-node coarsening — 16 -> 200 nodes was identical;
* the analytic approximations as a class — the transcribed Sim2D Monte Carlo,
  which makes none of them, had the *same* bias;
* the pinned optics — correcting the benchmark's distances (they gave E = 0.190
  and 0.843 where the simulator generates 0.2 and 0.8) and removing a static
  6 A width improved the deviance from 823 to 675 and left the bias.

**The cause.** Both forward models handed a burst's photons out over the states
in proportion to the *time* spent in each. A molecule is brightest at the centre
of its transit, so its photons over-sample whichever state it held then: the
effective averaging window is shorter than the burst's first-to-last-photon span,
the observed histogram is *less* averaged than the model predicts at the true
rate, and the fit compensates by lowering it.

**The fix.** `occupation.photon_weighted_occupation_variance` evaluates

    Var(f) = pi0 pi1 (1/N^2) sum_i sum_j exp(-k |t_i - t_j|)

which is exact for a telegraph process whatever the arrival pattern, and
`effective_window_scale` inverts it to the window a burst's photons behave like.
`MfdKineticModel.photon_weighted_window` applies it, on by default and silently
skipped when the folder carries no photons.

| exchange | span assumption | photon-weighted |
|---|---|---|
| 1 kHz | -26.8% | **-7.3%** |
| 5 kHz | -33.1% | **-3.0%** |

It is also *faster* — 18.9 s/fit against 28.8 at 5 kHz — because a shorter window
needs fewer transfer-matrix slices.

**What is left.** One scale factor is used for the whole measurement rather than
one per nuisance cell, because the ratio is a property of a burst's brightness
*shape* and varies far less than its duration or photon count; per cell needs the
cell index the binning does not return. The residual -7.3% at 1 kHz is larger
than at 5 kHz and has not been chased.

Gates: `test_photons_do_not_sample_a_burst_uniformly_in_time` (mechanism) and
`test_the_photon_weighted_window_recovers_the_generating_rate` (end to end), both
slow, in `test/fluorescence/test_mfd_ground_truth.py`.

## fitting over a genuinely remote server still has a 5-second deadline (2026-08-03)

status: open — only for a server on another computer; the local one is not concerned.

`FittingClient.run_fit` no longer crosses the socket when the server is embedded
in this process -- which is the GUI's normal case, and where the bug actually
bit: the fit ran on the server thread, the GUI thread blocked in `recv`, and the
`fitting_timeout_ms` deadline (5000 ms, `settings.mmfdb`) expired mid-fit and
disabled RPC for the rest of the session:

    FittingClient: disabling RPC after transport failure in 'fit.run':
    timeout: no response within 5000ms

A real two-state MFD fit takes about 130 s, so it lost that race every time.

**Still open for a genuinely remote server.** Any fit longer than the deadline
will do the same thing over the wire, and the blocking call freezes the GUI for
its duration regardless. The right shape is almost certainly a job submitted to
the server's `JobManager` with progress arriving over the event bus -- the
machinery already exists for sampling (`_watch_sampling_job` polls exactly that
way). Not attempted here because this tree has no remote server to test against,
and a fix that cannot be run is a guess.

## `test/fitting` — the ten inherited failures, resolved (2026-08-03)

status: resolved 2026-08-03 — all ten pass; `test/fitting` ends with no failure on 2026-12-28.

Recorded here when the consolidation commits turned a body of in-progress work
into history; all ten now pass, and the entry is kept because *why* they failed
is more useful than that they did. Six were tests written against APIs that
never existed; two were real bugs; two were about reproducibility.

**Real bugs, fixed in the code.**

* **Parameter links were lost on every project reload.** `fit_state` stored a
  link target by uid, and loading a project constructs fresh models with fresh
  uids, so no link could ever resolve. The parameter *lookup* already fell back
  to the name; the link target did not. It now records `link_target_name` and
  falls back the same way. This silently un-linked every global fit that was
  saved and reopened.
* **MCMC chains were irreproducible.** `walk_mcmc` and `walk_mcmc_blocked` drew
  from NumPy's global stream with no way to pin them, so the same fit sampled
  twice gave different credible intervals. Both now take `seed=`, which
  `sample_fit` forwards. The default still draws from the global stream, so
  `np.random.seed` keeps working for existing callers.

**Tests asserting an API that was never implemented.** `Pda2cGaussianDistanceModel`
has never existed in this tree; `Gaussians.append` takes `x`, not `amplitude`;
`ParseModel` and `LifetimeModel` are constructed *by* a `Fit` and read data
through `fit.data`, so neither can be built bare with a mock hung off it
afterwards; and two tests stubbed a model through `__new__` and then assigned to
`parameters_all_dict`, which is a read-only property. Each was rewritten against
the real API, keeping the behaviour it meant to cover.

**Assertions about the wrong quantity.** A lifetime spectrum's amplitudes are
normalised fractions -- one component is 1.0 by construction, and the absolute
scale lives in the scaling parameter -- so comparing an amplitude against the
generating count rate tests a number the model does not claim. `Parameter`
derives from `Base` and compares by identity, because two parameters holding 2.0
are still two different parameters; comparing values is what `.value` is for.
And `FitGroup.save` derives one filename per member, so the base picks up a
member suffix.

*Lesson worth keeping:* a test that has never passed is not evidence of a
regression, and reading it as one sends you looking for a bug that is not there.
Six of these ten described a system nobody had built.

## chimol: three atom dtypes —  2026-07-28

status: resolved 2026-07-28

Chimol carried **three** transcriptions of "the atom dtype every reader
produces", no two of them the same: a six-field one in `io/beads.py` for the
PDB/mmCIF/RMF readers, a twelve-field `_MDTRAJ_ATOM_DTYPE` for trajectory
topologies, and a twelve-field `PSEUDOATOM_DTYPE` in `cmd/editing.py`. Two of
the three carried a comment asserting they matched the core's `keys_formats`.

All three are gone. `chimol/io/atoms.py` (renamed from `beads.py`, since it now
owns the atom row and not only the bead) imports
`chisurf.core.fio.structure.coordinates.atom_dtype`. Rows are built by field
name (`atom_row(**fields)`) rather than as twelve-long positional tuples.

**The interesting part was not the duplication but what it hid.** The canonical
dtype had `chain` as `|U1`. An mmCIF asym id runs `A..Z` then `AA`, `AB`, …, so
on the eight-spoke nuclear pore 518 of 544 chains needed two characters and
every one was stored as its first letter: **544 chains became 26**, silently.
`chain AB` selected the whole of A and colouring by chain painted twenty
molecules alike. The field is `|U4` now. Widening it made the PDB *writer* a
hazard in turn — `%1s` is a minimum width in Python, not a truncation, so a
two-character id would have shifted every following column — so the writer uses
`%1.1s` and warns, naming the chains whose identity a PDB file cannot carry.

**`modules/quest` still carries two more copies of that PDB format string**
(`quest/lib/io/PDB.py`, `quest/lib/structure/Structure.py`), with the same `%1s`
that does not truncate. They are deliberately untouched: quest builds its own
atom arrays, so the core's widened `chain` cannot reach them, and quest is
slated for deprecation rather than repair. If any of it is kept, the writer goes
with the rest of the duplication — it should not be ported forward as it is.

---

## — chimol: large integrative models, and the "fix" that killed them

status: resolved 2026-07-27

**Opened and closed 2026-07-27.** The nuclear pore complex was the case that
showed it.

| Entry | Beads | Load before | Load after |
| --- | --- | --- | --- |
| `PDBDEV_00000010` (one spoke) | 29,273 | 8.7 s → 4.3 s | **0.36 s** |
| `PDBDEV_00000012` (eight spokes) | 234,184 | **430 s**, ~11 GB | **1.6 s**, 0.7 GB |

The cost was never the reader — `ihm` reads the 31.5 MB file in well under a
second. It was **a cartoon splined through beads that have no backbone**: 234k
beads become thousands of short chains, each fully splined, framed and extruded.
A bead stands for a *range* of residues, so the ribbon was meaningless as well as
expensive.

**The trap, explained.** Switching beads to the sphere representation — the
correct depiction, and what `set_rmf_data` already did — appeared to make the
entry *die silently*. It did not die. `ball_mask` was left all-**false** by the
mmCIF path (only the RMF path set it), and the sphere branch's fallback for "no
selection" is a **sparse sampling of 50 points along the chain**. The viewer drew
fifty dots and called it a nuclear pore. Nothing raised, because nothing was
wrong as far as any single line of it was concerned.

**What landed.** A bead model is now recognised in the viewer, so every reader
agrees on it: all beads selected, spheres on, cartoon and trace off, no bond
inference, per-bead radii carried through `set_coordinates` and scaled with the
coordinates. Past 20,000 beads the depiction is **sphere impostors** — one vertex
each, shaded as a sphere in the fragment shader — instead of ~160 vertices of
merged mesh per bead, with the impostor's world radius projected to a sprite size
so it follows the camera. Pinned by `test/test_bead_model.py`.

**IMP RMF support landed on 2026-07-28** — and the shape of what was wrong is
worth keeping. RMF was not missing the bead rule because nobody had written it
for RMF; it was missing it because RMF had *its own route into the viewer* and
therefore could not receive anything the common route learned. Measured: one
global radius for every bead, decimation instead of impostors, and hierarchy
check boxes that moved nothing. All of it silent. The fix was to remove the
route, not to duplicate the rule — see the log for that date.

**Still open from that thread:** interior culling (`_get_surface_atom_mask`
exists and is unused), dynamic LOD on camera motion (the draft/settle mechanism
from the trajectory work generalises), and depth-cue fog.

---

## chimol: a sphere impostor occludes as a flat disc (RF-522)

status: open — in chimol, appearance only.

**2026-07-27.** The impostor is exact in silhouette and in shading, but every
fragment is written at the depth of the bead *centre*, because the fragment
shader assigns no `gl_FragDepth`. Where beads overlap each other or other
geometry, the nearer centre takes the whole disc instead of the two surfaces
intersecting — by up to one bead radius, which on the nuclear pore is tens of
ångström. Below `balls.impostor_min_atoms` the same beads are meshes and
intersect correctly, so the two depictions do not match across the threshold.

**Why it is not simply fixed.** Writing `gl_FragDepth` in *any* branch of a
GLSL 1.20 shader disables early-Z for every draw that shader serves — and this
one serves the cartoon and every mesh in the scene, which is the path a lot of
work has gone into keeping fast. The correct fix is a **separate shader program
for impostors** (its own vertex/fragment pair, the depth write confined to it),
not a branch in the shared one. Documented as a limitation in the viewer guide
in the meantime.

---

