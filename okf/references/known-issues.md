---
type: Reference
title: Known issues
description: Open, resolved and withdrawn defects with their measurement, owner and status, newest first.
---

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

status: open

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

## Uncommitted work held back after the 2026-11-24 targeted commits (found 2026-11-24)

status: open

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

## VV/VH G-factor batch test expects no "add" button on the batch list (found 2026-11-23)

status: open — predates the G-estimator change (red on a clean HEAD worktree).
`vv_vh_g_factor/test/test_emtk_vv_vh_g_factor.py::test_batch_input_queues_and_selected_remove_and_clear_are_real_actions`
asserts `batch_files.add` is absent ("the batch comes from the workspace"), but the GUI draws
it. Either the `path_list` section now always shows add, or the view spec gained it; left to the
owner of the batch-input design.

## H2MM adds a sub-microsecond state on simulated single-species bursts (found 2026-11-16)

status: open — `burst_h2mm.core.analysis.analyze` (engine `em`, BIC, 1-4 states, 2 restarts) on
160 simulated bursts of ONE static species selects an extra state with a dwell of 1-100 ticks
(rates 5e5-4e7/s, tiny population, E 0 or nan) in about half of the seeds -- also on PIE-like
streams with no alternation at all (seeds 2, 6 of 1, 2, 6, 7), so it is not the alternation fold.
Two static species are clean (7/7). Re-derive: `test/core/test_alternation_fold.py::simulate`
with `efficiencies=(0.5,)`, seeds 1-8. Suspect: EM converging to a degenerate state that BIC
does not penalise enough at ~20 k photons; check ICL and more restarts before trusting a single
fast state.

## Burst FCS detector-setup click test red: "Add" is now "Add detector ..." (found 2026-11-16)

status: open — `burst_fcs_correlator/test/test_emtk_burst_fcs_clicks.py::
test_the_detector_setup_tab_embeds_the_shared_editor_and_adds_detectors` clicks a button
`Add` that the shared detector editor now labels `Add detector ...` (committed 4 days ago in
`chisurf/emtk/channel_definition.py`). Unrelated to the alternation fold; left to the owner of
the editor change.

## µs-ALEX containers converted before 2026-11-16 carry micro-time resolution 1 s (found 2026-11-16)

status: open — (mitigated). The ALEX conversion (`ptu_alex_creator.core.apply_alex`) folded the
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

status: open — red on a clean worktree of `d2fd02d52`: `test_emtk_histogram_clicks.py::
test_picked_streams_and_their_setup_row_are_used` (detectors `['B|B']`, expected `['blue']`)
and, when the clicks module runs first, the three `test_emtk_histogram_layout.py` layout
tests (`detector_setup.json` overlaps the Input hint: workspace rows left by the clicks
tests). Alone, the layout module passes. Also red there:
`chisurf/plugins/ndxplorer/tests/test_calibration_options.py::test_the_options_map_onto_the_bridge`
(the bridge passes `run`, which `accurate_fret` does not accept yet).

## Light-path priors count the dye quantum yields twice when they are passed (found 2026-11-16)

status: open

The light-path simulator's emission matrix (dye × detector) already contains the dye quantum yields of the
sample node (Cordes µs-ALEX path, Alexa555 QY 0.10 / Alexa647 0.33: donor channel 0.0464 = 0.10 × 0.46,
acceptor channel 0.163 = 0.33 × 0.49). `lightpath_correction_factors(..., qy_d, qy_a)` and
`accurate_fret.core.lightpath_prior(..., quantum_yields=...)` multiply by the yields again, so passing them
gives γ = 11.6 instead of 3.5 (a factor (QY_A/QY_D)). Measured in ~/projects/BmrA/pipeline/cordes_beampath.py.
Workaround: leave the yields at 1 (the defaults). Fix: decide one place for the yields (the matrix or the
algebra) and guard it with a test; not changed here because both call sites have users.

## PDA 1-D axis "S1/(S0+S1)" plots the green fraction, its comment says red (found 2026-11-16)

status: open

Measured on a real burst-wise S1S2 (rows green, columns red, the orientation
`tttrlib.Pda.get_S1S2_matrix` uses): the data's mean red fraction is 0.39, the
`S1/(S0+S1)` axis of `get_pda_distribution` averages 0.61 for the same data, and a model
at E ≈ 0.88 averages 0.13. Data and model use the same convention, so fits are right;
the comment in `chisurf/core/models/pda2c/common.py` (`_PDA_HISTOGRAM_AXES`, "S0=green,
S1=red") and the label a user reads are not. Not changed: renaming the axis changes what
every saved PDA session plots — decide the convention first (tttrlib's `get_1dhistogram`
passes `(ch1, ch2)`; find which is green there).

## Three Burst Background tests red at e89a1efd7 (found 2026-11-05)

status: open — red on a clean worktree of `e89a1efd7` (before the native strict background
`40295d72a`), so not caused by it: `test/core/test_burst_background_provenance.py`
`test_worker_publication_uses_frozen_reader_and_result_context[False|True]` (the worker opens
`m000.pto` in the test's tmp dir and it is not there: `PtoMfdbError ... No such file or
directory`) and `test/native_emtk/test_burst_background_window_contract.py`
`test_resize_preserves_real_background_worker_physics`. Re-derive: `git worktree add --detach
<dir> e89a1efd7`, run both files in the arm64 env. Owner: the lane of the per-run background
record (`7daf4210c`); the container the worker publishes into is likely created later than the
test expects.

## Six Burst MLE model-selection tests red before the fit_many change (found 2026-11-05)

status: open — red on the tree before it (a `ssh home` copy of HEAD's plugin):
`test/native_emtk/test_burst_mle_model_selection.py` `test_physical_preview_and_worker_match_actual_facade[fit24]`
(the row's Tau is NaN, the direct fit -1.0: the rejected-fit rule writes NaN for tau <= 0 and the
test still compares raw values), `test_fit23_matches_frozen_physical_preview_and_finite_exports`
(frozen hashes of x/curve, taken before rho was fitted by default), and
`test_registered_vectors_and_per_model_edits_survive_settings[fit23|fit24|fit25]` /
`test_actual_native_choice_pointer_commits_and_notifies_used` (the parameter table now lists the
three shift rows `IRF shift VV`, `IRF shift VH`, `Shift VV/VH` after the model's own). Owner: the
lane of the rho / shift-parameter changes; re-pin with the rejected rule and the shift rows.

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

## tttrlib fit24's soft-BIFL term is never applied (found 2026-11-05)

status: open — tttrlib's to fix.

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

status: open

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

status: open — red on the commits the sweep started from (chisurf 06a445974, ndX 4490dcd) or on HEAD without its changes:
ChiSurf `test/fio/test_batch_run_lineage.py::test_mle_batch_rows_carry_the_run_and_two_searches_keep_two_fits`
(no fits derived per search), `test/native_emtk/test_emtk_shell_datasets_stretch.py::test_the_tables_take_the_dock_and_the_status_one_line[size0-0.7]`
(tables 185 of 274 px, red on HEAD 1585c3c9c without the sweep's working tree), about 20 further `test/native_emtk` shell tests
red on both trees (MMFDB RPC timeouts in the run); ndX `tests/test_project_burst_runs.py::test_the_runs_of_an_embedded_container_are_stores_of_the_project`
(`p.cs.pto/m000.pto: Not a directory`) and `tests/test_works_without_chisurf.py::test_overlay_curves_and_the_curve_fit`
(the curve fit imports `chisurf.core` with ChiSurf blocked). tttrlib's
`test_a_range_written_lo_colon_hi_is_a_gated_stream` is red until the arm64 tttrlib is built from f2f21e89e.
ndX `test_cal1_keeps_its_numbers_in_every_mode` was red since the rate x duration background (re-pinned in ndX 5e67463: γ 0.7952).

## ndX and mmfdb tests red before the Bg_<detector> change (found 2026-11-04)

status: open — not caused by it (red on ndX HEAD bd109c7 run from a `git archive` copy):
ndX `tests/test_app/test_overlays.py::test_a_static_line_is_drawn_over_the_map_and_follows_its_parameters`,
`::test_save_csv_writes_the_visible_curves`, `tests/test_fret_population_options.py::test_cal1_keeps_its_numbers_in_every_mode`
(off/auto/on), `tests/test_project_burst_runs.py::test_the_runs_of_an_embedded_container_are_stores_of_the_project`,
`tests/test_works_without_chisurf.py::test_overlay_curves_and_the_curve_fit` (the child process
finds a `chisurf` that "is not a package"); mmfdb
`tests/test_rpc_surface_manifest.py::test_manifest_declares_exactly_the_registered_surface`
(12 `project_browser.*` handlers missing from the manifest). Measure: run each on HEAD with
`PYTHONPATH=<archive>`; link `tests/` into the archive or the app tests error for want of data.

## Order-dependent and SDK-drift test failures in the burst / core suites (2026-11-02)

status: open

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

status: open — owner: each tool. Count rate (`tttr_count_rate_analysis`), the image browser,
burst selection, BID→Analysis and burst fusion apply `windows` / `micro_time_ranges` as channel
numbers of the measurement whatever `tttr_reading.micro_time_resolution` says; only Record
converts (`convert_setup_windows`). Their pre-flight therefore checks the ranges unconverted (what
is really counted) and *Use detected windows* writes the data's channel width. Converting in the
tools would make a 50 ps setup work on 32 ps data without a prompt -- a behaviour change, not done.

## Test noise seen while wiring the window pre-flight (found 2026-10-29)

status: open — not caused by it: `bid_to_analysis/test/test_native.py::test_native_conversion_outputs_and_original_provenance`
failed once in a long combined run and passes alone; `test/native_emtk/test_burst_fusion_window_contract.py::test_real_fragment_demo_worker_maps_and_curves_survive_views`
is stopped by resource_guard at ~4.2 GB (also with the check disabled); `test_i18n_extraction`
lacks de/fr catalogue sources for the new view.json/help strings (the `.ts` files were out of this
lane's scope); `test_package_data_covers_shipped_files::test_the_known_uncovered_list_does_not_rot`
(`.icns`/`.ico`/`.ini` no longer gaps).

## `TTTRMask.select_microtime_ranges` dropped the first channel of every range (found 2026-10-29)

status: resolved 2026-10-29 — tttrlib 2634e77b7: ranges were open at both ends (`(2, 5)` kept 3,
4); half-open now (2, 3, 4). Callers whose counts move by one channel at a range start: burst
selection's photon filter (`api/selection.py`), the FCS correlator (`correlator_model.py`,
`filter_model.py`).

## Two burst-run naming tests red with the uncommitted burst_container change in the tree (found 2026-10-29)

status: open — not this lane's: `burst_selection/tests/test_run_picker.py` (3) and
`alex_suite/tests/test_step_apps.py::test_titration_takes_burst_runs_from_the_workspace` expect run
names `countrate_All 0.1000#60` / `runBursts#1` and get `sliding_window_All 0.1500#60`, with
another session's uncommitted edits to `core/fio/fluorescence/burst_container.py`,
`core/fio/analysis_path.py` and `burst_selection/api/io.py` in the working tree.

## tttrlib `auto_calibrate` returns zero leakage on PIE data with donor-only molecules (found 2026-10-26)

status: open — owner tttrlib (calibration); found while fixing fret_check's background subtraction.
On the PIE scenario of `test/agent/test_pie_chain.py` (simulated leakage α = 0.06, 15 % donor-only
molecules) `tttrlib.auto_calibrate` returns α = 0.0 while β (0.80) comes out plausible. Corrected E is then
biased by the uncorrected leakage. Measure: run the scenario with `auto_calibrate=True` through
`chisurf.plugins.burst.fret_check.jobs.analyse` and print `factors_used`; compare with the simulator's
`Scenario` leakage. Blocks: trusting auto-calibrated α on PIE; explicit factors are unaffected.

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

## `test/plugins/burst_selection/test_export_guards.py` fails on this branch, before the agent changes (found 2026-10-25)

status: open — `test_export_bur_writes_non_empty_frame`,
`test_export_without_data_reports_instead_of_writing[export_bur-none]` and `[export_bur-empty-store]`
fail at the agent base and at `ef50a477f` with the agent work stashed, so they are pre-existing and
unrelated to the burst tool group; 3 failed / 28 passed alongside it. Diagnose the guard's
expectation (empty-frame reporting) against the current export code before the release cut.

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

## Burst tools: five click tests red at HEAD, and the native hub's rail limits (2026-10-06)

status: open — scoped 2026-10-24 by the verdict sweep: the five click-test reds are RESOLVED (both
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

## LLTF was never battle-tested: validation campaign against tttrlib simulated decays (owner 2026-10-24)

status: open — owner directive 2026-10-24 ("lltf must improve — it was never battle tested; now it can be tested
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

## ndX ranking panel: "Islands" header has no catalogue entry (found 2026-10-20)

status: open — owner: the queued i18n catalogue job. The clean-room view ranking (ndxplorer a78db6d) marks the
population table's "Islands" header for translation, as the spec's clarification 10 requires. The de/fr
catalogues (`modules/ndxplorer/ndxplorer/locale/ndxplorer_{de,fr}.ts`) lack it, so
`ndxplorer/tests/test_i18n.py::test_every_string_is_translated[de|fr]` names exactly that one string until the
entries land: **de "Inseln", fr "Îlots"**. Until then the header falls back to English. No other string is missing.

---

## Docs release gate: seven pages still block review-check (found 2026-10-20, branch `mcts-native-baseline`)

status: open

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

status: open

The setting is still read (the plugin manager's *Toolbar* column edits it), but no emtk toolbar
or ribbon is built from it, so a plugin pinned there appears nowhere. Measure: add a plugin
address to `plugins.toolbar_plugins`, start the shell, look for it. Either the ribbon gains a
pinned group read from it, or the key and the column go. `docs/reference/settings.md` says so.

## PTO explanation marker sits past 64 KiB (found 2026-10-18, branch `mcts-native-baseline`)

status: open

`test_the_explanation_is_findable_in_the_raw_bytes` expects `PTO.MFDB CONTAINER`
within the first 64 KiB; it lands at ~132 KiB. It fails identically on `c85e8e83b`
(pre-WIP), on the sidecar commit `13ddac2f4`, and on the merged tree — the marker
position is decided by tttrlib's `PtoFile` zone layout, not by anything in this
repo. Not a merge regression; needs a tttrlib-side look or a relaxed bound with
the reason recorded.

## Chimol browser-demo tests need IMP, network fetches and real WebGPU (found 2026-10-18, branch `s6-merge`)

status: open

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

status: open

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

status: open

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

status: open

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

status: open

The retired Qt agent panel re-prompted the model with the py_compile / Ruff issues of the code it had just
written (`_start_fix_loop`, a few rounds). The emtk assistant applies `WRITE_FILE` answers and reports the issues
in the transcript (`ChatModel.apply_file_writes`), but does not start a fix round. Left out of the 2026-10-13
retirement deliberately: no test covered it, and the loop sends follow-up prompts on the user's quota without
asking. Add it as an opt-in setting if wanted.

## chimol silhouette / depth cue in the viewport (found 2026-10-13)

status: open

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

status: open

**Measured 2026-10-13** while fixing the T4L network demo:
`chisurf/plugins/chimol/test/test_browser_fps_circle.py::test_the_scenes_dyes_become_a_circle` asserts `'0,0' == '1,2'`.
In the Pyodide page, two `add_dye` calls and `fps_circle` open the panel, but the circle has no sector and no position.
It fails the same with chimol at b2a3f2b and with the editor change reverted, so the `FpsEditor.load` fix is not the
cause. The native host passes the same sequence (`test_fps_circle.py`, the T4L demo). *Next:* check whether `add_dye`
creates an AV in the page at all (the AV backend under Pyodide), before looking at the panel.

## BURST IRF/background tool stacks a short field at 800x600; the test env's IMP.bff lacks HmmSurrogate (found 2026-10-13)

status: open — the IRF/background half resolved 2026-10-13: the control dock is 0.42 of the window (was 0.40), so at 800x600 the five short fields sit beside their labels (render read before and after; same controls). The HmmSurrogate packaging half stays open.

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

## The pixi test environment builds IMP.bff without RMF and without IMP (found 2026-10-12)

status: open — owner: the IMP.bff build in the pixi environment.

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

status: open — 2026-10-12 (latest): the empty sites of Open 1 are now the radii scaled to FPS's (one factor on IMP's
radii, `AV_DEFAULT_RADIUS_SCALE` 0.84, imp.bff 3b1751b7e, pinned in pixi.lock): 148L 48 -> 40 empty against FPS's 33,
the rest decided (nearest-grid-point start) or HETATM; Open 2 remains (below). Earlier the same day: the port is done;
Open 1 and Open 3 resolved (FPS's link search, imp.bff e4a3e2b9d; attachment atom excluded and allowed sphere on,
imp.bff 8ce0dcc28). The release-gate leftovers
(Qt file dialogs in the form model, the demo contract, de/fr catalogue sources, the deleted
`quest_native_failure.png` reference) are fixed 2026-10-12.

**What changed.** Owner: "make quest a plugin and update against the imp.bff -- the current one". The Qt-free part
of the former `quest` package (engine, project model, scan, runs, tasks, i18n, settings, facade, RPC contract and
services, CLI, form model, view-spec generator and its en/de/fr specs) is now
`chisurf/plugins/quenching_estimator/` (`core/`, `settings/`, `api/local.py`, `rpc/`, `cli/`, `gui/`), and ChiSurf
neither imports nor builds `quest` (`build-quest` gone from pixi.toml, `modules/quest` symlink and CI checkouts
removed, `csg_quest` launches the plugin; guard: `quest` in `test/test_no_retired_dependency_imports.py`). Every
retired IMP.bff import maps onto the flat surface: `IMP.bff.av.compute.compute_av` -> `get_av` (one (N, 4) xyzr
array; `ng`, C-ordered `get_density()`, `get_grid_origin()`), `av._kernels.density2points` -> `density_to_points`,
`av._kernels.random_distances` -> `random_distances`, `distance_metrics.av_pair_statistics` ->
`distance_sample_statistics` (R_E is index **1** now, not 2), `distance_metrics.mean_position_distance` ->
`mean_position_distance` (flat arrays), and `IMP.bff.quenching.{grid_center_index, slow_factor_grid,
quenching_rate_grid, av_contact_mask, sphere_points, solvent_accessible_surface, fret_rate_trace,
fret_rate_pair_trace, simulate_photon_trace, simulate_quenched_decay}` -> the same names on `IMP.bff` (flat in,
flat out: the `(ng, ng, ng)` reshape is the caller's; `kappa2` has no default, pass 2/3), `simulate_dye_diffusion`
-> `simulate_probe_diffusion`. Nothing was lost; one binding was broken: `center_grid_indices` took its four
`std::vector<int>&` outputs as *inputs* and was uncallable from Python -- fixed in IMP.bff 2e7f56c32 (argout
typemap, `test/quenching/test_center_grid_indices.py`), pinned in pixi.lock. Two engine defects fixed on the way:
trajectory seeds are `uint32` and half overflowed the C `int` seed (now folded into 31 bits, `core.av.cxx_seed`),
and auto-attach left the acceptor on 148L's ligand chain A (every FRET run after **Load PDB...** failed). The PyQt
form, web UI, ZMQ server and `quest.hosts` did not move; the Qt tool now hosts the emtk window (before-PNG of the
legacy form taken first, inventory: every legacy control has a counterpart -- renames *Run Simulation*/*▶ Simulate* ->
*Simulate*, *?* -> *Help*, the Advanced fold's six fields present when opened -- except *Reload* of the ChiMOL
viewer, which never loaded in ChiSurf (its import path was retired; the 3D tab draws the backbone instead), and
*Open Web UI* in the emtk window, dropped with the web UI). Suite: QuEst at bdcf3e8 had 96 failed + 6 errors (of 689, 53 AV tests silently skipped); the moved suite
is 585 passed, 1 skipped (opt-in network test), 0 failed. Baselines re-pinned with the old values kept under
`_previous` in `test/baselines/imp_bff.json`: every move is IMP.bff's AV (E96 30 126 -> 94 641 points at
21.5/0.5/3.5, E129 716 -> 39 811), not the port; quenched fixture sites re-scanned (57 of 151 quench) -> 36, 89, 139.

**Open 1 -- at IMP.bff's default AV (L 20, W 4.5, R 3.5, grid 0.9) 51 of the 151 Cβ sites of 148L chain E are
empty** (3, 6, 7, 10, 11, 24-27, 29, 31, 33, 42, 46, 54, 58, 63, 66, 67, 74, 78, 84, 88, 91, 95-106, 111, 114, 117,
120, 121, 129, 132, 133, 138, 139, 146, 149, 152, 153, 161), including T4L-132, a standard FRET site; at W 0.5 none
is. Re-derive: `IMP.bff.get_av(xyzr, cb, 20, 4.5, 3.5, 0, 0, 0.9, 2.1).n_points` over every chain-E CB (clearance
-1 gives the same set). It is IMP.bff's linker search hopping out of the seed only (FPS hops from every node), a
decision recorded in imp.bff `okf/validation/fps_screening_ab.md` -- so QuEst's defaults (owner: "all use same
defaults") cannot label a third of the protein, and the run stops with "Accessible Volume is empty". It blocks
using QuEst's defaults for site scans; the demo (E36) and the plumbing fixtures were moved to labelable sites. Not
changed here: the default and the hop rule are IMP.bff's to decide.
**Resolved 2026-10-12 -- the search is FPS's now; the empty sites were mostly the radii, not the search.** IMP.bff
e4a3e2b9d makes FPS's every-node hop the default (`link_search = "fps"`, stencil 342; `"fast"` keeps the seed-only
search), checked against FPS's own routing (identical reached set) at 1.05-1.12x the seed-only search's cost. Re-measured
over the 151 chain-E CB sites (L 20, W 4.5, R 3.5, grid 0.9, clearance derived): **QuEst's radii (IMP united-atom,
C up to 2.275 A, HETATM included) 50 empty seed-only -> 48 with FPS's search** (10 and 161 open); ATOM records only
44 -> 41; **FPS's own Bondi radii over ATOM records, as FPS reads the file, 33 empty under either search -- exactly FPS's
own routine's 33** (`prototypes/fps_oracle`, 31 shared). So "FPS labels them" holds for FPS's radii: 96, 117 and 132
open with Bondi radii and stay empty with IMP's; 99 and 129 are empty in FPS too. FPS's search does bring the volumes
to FPS's (median 0.99 of FPS's against 0.93 seed-only). QuEst's default radii are IMP's on purpose (docking
consistency), so a third of the sites stay unlabelable at W 4.5 under them; record and numbers in imp.bff
`okf/validation/fps_screening_ab.md` ("Where to pick this up" 1-2, also the off-node anchor that keeps T4L-132 empty
at 0.5 A).
**Resolved further 2026-10-12 (latest) -- one obstacle-radius scale, and the anchor decided.** Owner: "i do not want
a separate set of atom radii, if fps is slightly smaller, use a single scale factor to match fps radii". IMP.bff
3b1751b7e declares `AV_DEFAULT_RADIUS_SCALE = 0.84` (position field `radius_scale`, schema 1.9); QuEst applies it to the
radii it hands the array door (`core/av.py` `DEFAULT_RADIUS_SCALE`, held to IMP.bff by `test_av_defaults.py`) and shows
it as *Obstacle radius scale* in the Dye panel; chimol's labelling AV passes it to the structure door (chimol 5ba1c3b).
Fitted, not inferred: median FPS/IMP radius ratio 0.838 over 20 434 heavy atoms of 148L/3GUN/1RTD; over the 151
chain-E CB sites (L 20, W 4.5, R 3.5, grid 0.9) the median volume against FPS's own routine goes 0.906 -> **0.990**
and the empty sites **48 -> 40** (32 shared with FPS's 33; ATOM records only 42 -> 36). The 8 still empty here and
not in FPS (3, 97, 104, 105, 106, 114, 117, 138) stay empty down to x0.78, so they are not the radii: 3/97/104/106 open
without HETATM and waters (FPS reads ATOM records only; QuEst keeps them), 105/114/117/138 are the nearest-grid-point
start, which the owner decided to keep ("of course the nearest grid point") -- so T4L-132 CB at a 0.5 A grid staying
empty is a documented consequence, not an open item (the scale does not open it: 0 voxels; 9 142 at 0.9 A, FPS
9 237). Classic sites at W 4.5: 99 and 129 empty as in FPS, 96 and 132 now open. Table and choice in imp.bff
`okf/validation/fps_screening_ab.md` ("AV obstacle-radius scale"). QuEst re-pinned (`test/baselines/imp_bff.json`
with `_previous`; volumes E96 104 379 -> 117 747, E129 57 393 -> 121 576 points; E129 now quenches, QY 0.701;
`QUENCHED_SITES` 99/89/132 -> **99/129/132**, 89 stopped quenching; residue-specific test sites E155 -> E9 (TRP) and
E99 -> E158 (near quenchers), E96 stays the exposed one). Two leads, not fixed: (a) the baseline's FRET run
(E55->E124, W 0.5) moves from E 0.473 to 0.726 while R_DA moves only 64.80 -> 64.07 A -- reproduced exactly at
`radius_scale` 1.0, so it is the scale, but the simulated E and the AV distance disagree at either scale (E 0.47 at
64.8 A with R0 52 is not a static average); (b) the other AV doors still read an element-keyed Bondi table rather than
IMP's radii x the scale -- IMP.bff's file door `get_av_from_pdb` (standalone builder, chimol's default AV path) and
ChiSurf's FRET plugin `chisurf/plugins/modelling/fret/core/av.py` `load_structure_with_vdw` (`VDW_RADII`), which is why
`test/fitting/data/fret_structure_reference.json` did not move. Those are a second radii set the owner does not want;
retiring them needs IMP's radii on a path without IMP (PRD-137), so it is a decision, not a patch.
**Lead (a) resolved 2026-10-12 -- not a FRET bug; the walkers are trapped by compounded stickiness.** Static AV
average for E55->E124 at R0 52 A (400 000 random AV point pairs): <R> 64.1 A, **<E> 0.263**, E(<R>) 0.222 (so
0.47 at 64.8 A was never expected). The rate kernels are right (`fret_rate_trace` equals the hand mean of
(R0/r)^6/tau0 per frame to the 5% of r_min clamping; `simulate_photon_trace` at constant k gives 1/(1+k tau0)). With
stickiness off (`slow_factor` 1, kQ 0) the simulated E is 0.238/0.263/0.279/0.280 over seeds 1-4 (mean 0.265): theory
holds, at D 7 and 40 and in both acceptor dynamics (the `averaged` fast-acceptor limit sits slightly higher, 0.28-0.36,
as Jensen requires). With the default `slow_factor` 0.1 it is 0.57/0.85/0.46/0.43. Cause: `slow_factor_grid`
**multiplies** 0.1 per residue sphere overlapping a voxel (8.5 A radius), reaching 1e-8; 3.3 % of the AV volume has
mobility < 0.01 yet the donor spends **94 %** of its 400 ns there (walk steps scale sqrt(m) at the *current* voxel, so
the occupancy is not the uniform AV), and the pair is frozen at wherever it got stuck: R_DA 43-45 A for the whole run
(rms step 0.02 A against 0.9 A free). The 0.473 -> 0.726 move is that frozen position changing with the AV, not
R0/units/averaging. Consequence: with default stickiness QuEst's FRET efficiency is single-trajectory-dominated and
must not be compared with the static AV <E>. Pinned by `test_fret_static_limit.py` (unsticky matches <E> within 0.05;
sticky differs by > 0.1). Still open as a design question (not changed): whether compounded stickiness should saturate
(e.g. floor the product or use max/mean instead of the product) so a dye cannot freeze for the whole run.

**Resolved 2026-10-20 (WP9) -- Open 2, the dye-trajectory and ACF panels concatenated the parallel trajectories**:
the walk is now ~1000 walkers back to back, and both panels read walker 0 only (`simulate_project`,
`SimulateDiffusion.frames_per_walker`).

**Resolved 2026-10-20 (WP9) -- the walk did not equilibrate at slow factor <= 0.1** (inherited from quest): the walk
started on a uniform voxel and stayed there (MalE APO 95, AF488: tau_x 2.18 ns against the equilibrium 0.90 ns at
slow 0.1). Walkers now start from the equilibrium occupancy `1/m` (`core/av.py: simulate_walkers`), and the
`ensemble` choice adds the equilibrium and PDE ensembles (`core/ensembles.py`). It also explains lead (a) above: the
"94 % of 400 ns in low-mobility voxels" was one walker frozen where it started. **Open, upstream:** IMP.bff's
`simulate_probe_diffusion` / `quenched_donor_photons` take no start distribution (`internal/RandomWalk.h` draws a
uniform voxel), so the p(x)-started walk is numpy in the plugin; it moves to C++ once the walk takes a start weight
(needs an IMP.bff rebuild). **Open, i18n batch:** the `ensemble` parameter has no de/fr text yet
(`test/test_i18n.py: PENDING_TRANSLATION`), and the de/fr `t_max`/`t_step`/`parallel_trajectories` descriptions still
describe the single-trajectory walk.

**Open 3 -- the AV moved again (2026-10-12 08:03), and the suite follows it**: the imp.bff working tree makes
FPS's every-node link search the default (`include/ProbeAccessibleVolumeDefaults.h`, owner 2026-10-12, reversing
2026-10-11's "av go fast by default"; uncommitted there at the time of writing) and `_IMP_bff.so` in `arm64` is
built from it. Against that build 12 of 591 QuEst tests were red: `test_baselines.py` (AV grid/cloud, scalar and
distance metrics at 96, 129, 139), `test_aa_specific_quenching.py::test_quenching_is_site_dependent` and
`test_simulation_performance.py::TestSeededReproducibility[139]`; a parallel lane is re-pinning them (baselines with
`_previous` kept, the site pair re-scanned to E99/E96). The demo moved with it: E36 at seed 7 gives QY 0.864 /
⟨τ⟩ 4.05 ns (was 0.913 / 4.11), which the guide, its figure and `test_demo_and_guide.py` now carry. Re-derive:
`git -C ~/dev/imp/modules/bff status` and `pytest chisurf/plugins/quenching_estimator/test/test_baselines.py -q`.
Blocks: QuEst's suite until the IMP.bff change is committed and pinned; then re-check Open 1 (FPS's hop should label
most of the 51 empty sites) and re-run `docs/guides/screenshots/quest.py` if the demo number moves.
**Resolved 2026-10-12**: committed as imp.bff e4a3e2b9d (pushed), `pixi update imp-bff` pins it; the suite is 590 passed,
1 skipped against it. Baselines re-generated with the replaced record under `_previous` (the earlier one nested under
`_previous._previous`): E96 94 641 -> 103 288 points, E129 39 811 -> 57 374, E139 104 199 -> 112 875; E139 no longer
quenches (collisions 0.974 -> 0.0). Sites re-scanned over all 151 (57 quench): `QUENCHED_SITES` (36, 89, 139) ->
(99, 89, 132) -- 139 stopped, 36 barely quenches (0.970), the classic 99 is back (0.320; 96 0.986 and 129 1.000 are
not), 132 the standard FRET site (0.459); `test_quenching_is_site_dependent` E155/E10 (inverted, 0.896/0.721) ->
E99/E96 (0.242/1.000). Re-check Open 1: done above -- FPS's hop labels 2 of the 51, the rest is the radii.
**Resolved 2026-10-12 (later) -- the attachment atom and the allowed sphere were not the cause either.** Owner: "the
attachment site must be excluded, also allowed sphere radius must be enabled by default". FPS excludes the attachment
atom alone (not its side chain); every IMP.bff lattice door already did, now held exact by imp.bff
`test_av_attachment_exclusion.py`. The allowed sphere was already on (a -1 that derived FPS's `0.5 W`) and is now a
number everywhere: `IMP.bff.AV_DEFAULT_ALLOWED_SPHERE` = 2.25 A (imp.bff 8ce0dcc28, chimol b250441); a position without
one takes `0.5 W` for its own width. QuEst's own 2.1 A became 2.25 A and its Dye panel shows *Allowed sphere (A)*; the
FPS card shows the row's value. 148L chain E at W 4.5: **48 of 151 still empty** with QuEst's radii (49 at 2.1 A; 161
opens), 34 of 153 CB records with FPS's Bondi radii (FPS 33). Baselines re-pinned (`_previous` kept): E96 103 288 ->
104 379 points, E129 57 374 -> 57 393, E139 112 875 -> 113 389, R_DA 64.8467 -> 64.8028 A; no QY moved.
`QUENCHED_SITES` stays (99, 89, 132): 99 0.320 -> 0.360; 96 (0.986) and 129 (1.000) still do not quench.
Remaining levers are the radii and the off-node seed (imp.bff `okf/validation/fps_screening_ab.md` item 0-2).

## Red in the 2026-10-12 click matrix, not from the table-fill / stretch change (found 2026-10-12)

status: open — owners: the plugins named.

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

## tttrlib dev build: `build/bin/tttr` links a libhdf5 the environment no longer has (found 2026-10-10)

status: resolved 2026-10-12 — `~/dev/tttrlib/build` reconfigured against the arm64 env (stale HDF5/OpenMP/pkg-config cache entries cleared with `cmake -U`, `-DHDF5_ROOT=$ENV`, `CMAKE_MAKE_PROGRAM=/usr/bin/make`) and `--target tttr` rebuilt; `build/bin/tttr` now links `@rpath/libhdf5.310`. The test itself skips an unlinkable binary.

`test/fio/test_container_cross_writer.py` prefers `~/dev/tttrlib/build/bin/tttr` when it exists; that binary aborts with
`dyld: Library not loaded: @rpath/libhdf5.200.dylib` (exit -6), so the four cross-writer tests fail on this machine while
they pass where the binary is absent (the CLI from the environment is used). Cause: a stale local build, not source.
Owner: tttrlib (rebuild the build tree against the current environment's HDF5; the memory recipe "tttrlib editable
rebuild" applies). The test should also not prefer an unlinkable binary silently.

## QA walk of the imaging, microscopy and structure guides (found 2026-10-11)

status: open — owner: imaging/microscopy and modelling plugins; fixed items name their regression test, open items their owner.

Walked headlessly (`emtk.testing.Driver`, scratch `CHISURF_SETTINGS_DIR`, en/de/fr, 800×600 and 1400×900/1920×1080),
in the plugin apps, the emtk shell (`EmtkShellApp`) and hosted in Qt (`open_native_plugin`), with the CLSM Generator's
own output (64×64, two detectors, τ = 2 and 3 ns), the Spot Finder / Region MLE, Colocalization, N&B, Flow, PSF,
HydroPro and chimol demos, and the shipped HIV-RT fps.json. Guides walked step by step: 98 (Imaging Tools), 98 (CLSM
Generator), 84, 38, 67, 93, 44 (load, rotate, zoom, de/fr), 88, 23, 104, 51 (headless); the rest opened and checked
for layout only (resume list in [imaging plugins](../plugins/imaging.md)).

* **Fixed — the CLSM Generator's photon stream could not be read back by any imaging step.** Saved as PTU/PTO it
  carried no `ImgHdr_*` tags, so `CLSMImage` auto-detection gave `0x0` ("sim.ptu: 0x0 px. Expected a non-empty image
  or stack.") in Intensity, N&B, Micro-time, Phasor and Pixel MLE. Repro: Generate → Save photon stream (.ptu) → drop it
  on *1. Intensity*. Fix: `simulate.declare_scan_header` writes the raster geometry and marker channels into every
  simulated scan; the generator also writes the `<stem>.json` scanner sidecar (the only route for SPC/HT3). Tests:
  `test/core/test_simulated_raster_timing.py::test_a_written_scan_reconstructs_and_phasors_without_being_told_the_scanner`,
  `clsm_generator/test/test_widgets.py::test_a_saved_scan_opens_in_the_imaging_steps_as_it_is`.
* **Fixed — every simulated scan declared a 100 Hz laser.** The macro clock was the simulator's 10 ms integration
  window (header macro resolution 0.01 s), so the automatic phasor frequency gave g = 1, s = 0 in every pixel of a
  generated scan. Macro times are now laser-period ticks and the macro resolution is `n_micro · dt`; images and decays
  are pixel-identical. After the fix: green g 0.177 / s 0.527, red g 0.049 / s 0.395 (analytic, rotated by the 0.32 ns
  IRF delay). Tests: same file (contract changed from `window_dt` to the period), `clsm/test/test_native_metadata.py`.
* **Fixed — a file dropped on Image Tools never reached a pixel step.** The hub overrode the calculator hub's drop
  forwarding with one that tried only `on_files_dropped`; Intensity, N&B, Micro-time, Phasor, Pixel MLE, Drift,
  Resolution, Tracking and Colocalization answer `files_dropped`. The override is gone. The hub test used a fake child
  with the other name. Test: `test_emtk_imaging_tools_clicks.py::test_a_file_dropped_on_the_hub_reaches_a_real_step_that_answers_files_dropped`.
* **Fixed — the background precompute ran every step on a `ch0` window instead of the detector setup.** A step first
  built by the precompute got no setup, and a hub without a saved setup had `{}` while its Setup page showed the three
  default detectors. Repro: fresh settings, drop a scan on *1. Intensity*, *Next*, open *5. Phasor-FLIM*: "Windows: ch0."
  Tests: `test_emtk_imaging_tools_precompute.py::test_a_step_the_background_builds_computes_with_the_shared_setup_not_the_ch0_fallback`,
  `::test_without_a_saved_setup_the_tools_use_the_setup_the_setup_page_shows`.
* **Fixed — after the Spot Finder's Load example or Detect the hub waited for ever.** `_poll_children` set
  `model.busy = True` while a child's job ran and never cleared it when the open tool's own frame delivered the result:
  the background precompute never started again and Run all stalled. Test:
  `test_emtk_imaging_tools_precompute.py::test_a_job_the_open_tool_finished_itself_does_not_leave_the_hub_waiting_on_it`.
* **Fixed — translated button rows ran past the dock edge.** `emtk_layout.button_width` measured the English source
  while `im.button` draws `tr(label)` ("Enregistrer les réglages" cut at the Spot Finder's edge; every `button_row` /
  `same_line_or_wrap` user). Test: `test/native_emtk/test_button_row_hidden_identity.py::test_a_row_of_translated_buttons_wraps_on_the_width_it_draws`.
  Also: Spot Finder "Région sélectionnée" overprinted its combo (fixed 110 px caption column; now sized to the text).
* **Fixed — chimol in a window narrower than 760 px picked and rotated at the wrong place.** The host renders at the
  clamped size and scales the blit, but forwarded unscaled pointer coordinates. Test:
  `chisurf/plugins/chimol/test/test_emtk_host.py::test_a_pointer_in_a_narrow_window_reaches_chimol_at_the_frame_position`.
* **Fixed — the shipped HIV-RT fps.json named no structure**, so *Compute AVs* on it reported "Not computed (no PDB
  path/ID)"; the guide figures were made from a patched copy. Each site now names `protein_1R0A.pdb` / `dna.pdb` and a
  relative `pdb_path` resolves against the file's folder (`FpsJsonModel.load_file`). The screenshot script loads the
  shipped file; guide 23's AV numbers were stale (now 21 171.4 Å³, 6273 points for p_19bp), figures 23_* and
  88_fps_positions regenerated. Test: `structure_tools/test/test_cards.py::test_the_shipped_hiv_rt_example_names_structures_that_open_from_its_own_folder`.
* **Fixed — the PSF demo promised five beads and Detect found four** (default Px/frame 20 is spent by four beads);
  the demo sets 60, the guide explains Px/frame, figure regenerated; the parity tests had encoded four. The racy
  `test_buttons_are_greyed_while_a_job_runs` (failed about every second suite run) now holds the worker. Test:
  `psf_determination/test/test_emtk_psf_determination_parity.py::test_detect_on_the_demo_finds_every_bead_it_promises`.
* **Fixed — the native Colocalization had lost the Qt tool's Setup combo** (the parity test exempted it). A Setup
  choice lists the saved setups (read off the UI thread), shows "— Image Tools setup —" for windows the hub handed
  over. Test: `img_coloc/test/test_emtk_img_coloc_parity.py::test_the_setup_choice_offers_the_saved_setups_and_their_windows_become_the_channels`.
* **Fixed — guides showed commands no shell has.** Plugin CLIs are `csc <name>`; guides 17, 38, 43, 45, 48
  (`sm-image-mle` → `csc region-mle`), 49, 50, 51, 55, 58 (`csc fusion` → `csc burst-fusion`), 63, 67, 86, 104, h2mm
  and the guide index wrote bare names. Guard: `test/test_guide_shell_commands.py` (both the executable and the `csc`
  subcommand must exist).
* **Fixed — stale button names**: guide 67 and the N&B, Flow and Region MLE tours said *Demo* / *Load demo* for the
  *Load example* button (`test/native_emtk/test_tour_hint_captions.py`); guide 38's Setup paragraph.
* **Open — hand-back (emtk shell, `chisurf/emtk/main_app.py`): a file dropped on a plugin dock goes to the dock with
  keyboard focus, not the one under the pointer.** Repro: `EmtkShellApp()`, `open_plugin("imaging_tools")`, select
  *1. Intensity*, hover the dock, drop a `.ptu` without clicking first → the shell reads it as a dataset
  (`on_files_dropped` returns False, the step stays empty); after a click into the dock it loads. Owner: emtk shell lane.
* **Open — chimol's chrome is illegible in an embedded view narrower than 760 px** (FPS editor 3D View at the hub's
  default 1100–1400 px width: menus, object list and the mouse block are downscaled to ~0.75). Rendering is clamped
  because chimol's layout overprints below 760×420. Owner: chimol (a narrow layout), `~/dev/chimol`.
* **Open — AutoForm checkbox captions are not elided or wrapped**: Colocalization at 800×600 in German cuts
  "Costes-Schwellenwerte" at the dock edge. Owner: emtk `view_form`.
* **Open — SPC/HT3 written by the generator open only in CLSM Draw, Spot Finder and Region MLE** (scanner sidecar);
  the pixel steps auto-detect from the header alone. Owner: imaging (`pixel_maps.build_clsm`).
* **Open — the imaging tools are largely untranslated in German and French** (hub "Search…", "Back", "Run all",
  Browser "Include subfolders", Spot Finder "Workflow", "Detection name", Region MLE tables, Colocalization coefficient
  names). Owner: the queued i18n catalogue job.
* Seen, not mine: `chisurf/emtk/help_guide.py` (another lane) imported `emtk.type_scale` before it was installed in
  the env; `clsm_generator/test/test_emtk_clsm_generator_clicks.py::test_help_guide_and_the_tour_is_walked` uses
  `action_caption` without importing it (uncommitted edit of another lane).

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

## emtk: two golden-image tests red at emtk HEAD (found 2026-10-11)

status: open — owner: emtk (whoever changed the type scale / font metrics). `tests/test_autoport.py::
test_the_autoported_knob_draws_the_same_picture_every_time` (479 px differ) and `tests/test_docs.py::
test_the_readme_quick_start_draws_the_screenshot_beside_it` (1702 px) fail on a clean checkout of emtk `77036d1`
(re-derive: `git worktree add /tmp/e HEAD` in `~/dev/emtk`, run those two). Golden drift, not a crash: the goldens
need regenerating by someone who judges the new pictures; not done in the W9 whole-gaps lane.

## Qt main-window tests leave a GUI-thread owner behind (found 2026-10-11)

status: open — owner: test isolation. Run `test/gui/test_menu_switch_main_window.py` before
`test/native_emtk/test_emtk_shell_session.py` in one pytest and two session tests fail ("Project replacement
requires its owning GUI thread", "Scientific history publication was not acknowledged"); each file alone passes.
The Qt main window registers itself as the project owner process-wide and nothing unregisters it.

## emtk shell / Qt gaps seen in the 2026-10-11 QA walk, outside the walker's lanes (found 2026-10-11)

status: open — owners as named. Resolved 2026-10-11 (T-20261011-QA-FCS-HANDOVER): output rows, `list_fits` χ²ᵣ,
the residual axis label, the G-factor demo, the Qt IRF path and the right-click test — each bullet says how.
Still open: the installed-emtk/`type_scale` bullet and the Qt shell in German (i18n job).

* **Installed emtk vs the working tree** — owner: whoever edits `chisurf/emtk/help_guide.py` (uncommitted, imports
  `emtk.type_scale`). `emtk.type_scale` is untracked in `~/dev/emtk` (`48c17dd` took the qt_host hunks back), so
  with the installed emtk every help/guide user — the emtk shell's *Console* dock among them — fails to draw
  ("window 'console' failed to draw: No module named 'emtk.type_scale'"). Commit both together.
* ~~**emtk shell model editor: derived output rows**~~ (`s`, `ε`, the MDF outputs) showed a ticked *Fixed* check box and a
  *Bounds* box; the Qt editor shows none for outputs. **Resolved 2026-10-11**: `chisurf/emtk/model_editor.py` `_row`
  gives an output `None` for fixed/lo/hi/bounds_on (an empty cell, not a check box), one-per-row and paired tables
  alike. Test `test/native_emtk/test_model_editor_output_rows.py` (incl. a real shell Lifetime fit: `#Ph_B`, `#Ph_F`).
* ~~**emtk shell console: `api.list_fits()` rows carry no χ²ᵣ**~~ (`f.get('chi2r')` is `None`). Cause: a row's
  `chi2r` is what the last run reached (deliberately nothing is evaluated by a listing), so an unrun or edited fit
  had none. **Resolved 2026-10-11**: `api.list_fits(statistics=True)` (server `fit.list` `statistics`, local mode
  alike) adds `chi2r_current`, the window's number; local rows now equal the server's (`chi2`/`chi2r` recorded,
  `n_points`, `n_free`). Guide 59 shows the one-liner; verified over the real RPC session (5166.894 = the window).
  Test `test/server/test_list_fits_statistics.py`.
* **Qt shell in German**: menu/ribbon (*File, Main, Reset Layout, Screenshot, About ChiSurf, Documentation, Window,
  Help*), fit-window tabs (*Data table, Info, Parameter scan*) and the status *Ready* stay English; the docks' tab
  bar elides to "Daten ei… Daten… An…" at the default width — owner: i18n job (deferred) / Qt legacy shell.
* ~~**Filter calculator: the *Weighted residuals* y label overflows its short panel**~~. **Resolved 2026-10-11**:
  emtk `implot.py` elides a y label longer than the plot frame and keeps it inside the frame (it was centred on the
  plot area and ran off both ends; emtk test `tests/test_implot_axis_label_fit.py`); the calculator's axis says
  `Residual / σ` under its *Weighted residuals* dock title, drawn whole (screenshot checked at 1100×720).
* ~~**VV/VH G-factor tool ships no demo**~~. **Resolved 2026-10-11**: `vv_vh_g_factor/demo.py` (`make_demo`,
  known G 1.2, l = 0; polarised decays convolved properly, so the slow reference's mixing estimate is 0.014),
  **Load example** button (model `load_example`), tour step 2 awaits it; demo audit clean. Gives G 1.239 ± 0.132.
  Tests `test_native.py::test_load_example_*`, `::test_the_tour_waits_for_load_example_*`, parity tour test.
* ~~**Qt IRF field shows the full path**~~. **Resolved 2026-10-11**: `ExperimentalDataSelector.curve_name` is the
  dataset's display name; `CurveInputWidget._on_change` shows the name of the curve the model holds (the emtk
  shell's rule, `resolve_curve_input`); `macros.model.change_irf` writes the attached curve's name to the legacy
  line edit. Test `test/gui/test_auto_model_widget.py::test_the_irf_field_shows_the_datasets_name_not_its_path`.
* ~~**`test/gui/test_fit_window_emtk.py::test_a_right_click_offers_that_panels_menu`**~~ failed (labels
  `['Export data as CSV…', 'Export image…', None]`). **Resolved 2026-10-11**: the test was the wrong side — emtk
  `separator()` inside a menu now records a `None` row of the menu (it used to draw onto the window that opened
  the popup), and the fit plot's menu has the rule where the Qt canvas `addSeparator`s; the test expects it.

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

## Guide screenshot scripts still import the Qt burst tools retired in W9 phase 1 (found 2026-10-10)

status: open — partly ported 2026-10-11 (2CDE, BVA, accurate FRET ×3, H2MM ×3, ALEX alternation/titration); the rest is tracked by `test/test_guide_screenshot_imports.py` and its allow-list. Original note: `docs/guides/make_screenshots.py` (burst_browser ~286, burst_gs ~435, accurate_fret ~599, burst_ebfret ~1150, alex_suite ~1510/1544), `docs/guides/screenshots/guides_02_14.py` (accurate_fret ~335, burst_bva ~154), `guides_15_25.py` (burst_background ~182, accurate_fret ~556), `guides_26_36.py` (burst_analysis ~165), `guides_39_53.py` (burst_analysis ~154) and `spectra_mfd.py:51` (mfd_prepare) still import the deleted `gui/tool.py` / `gui/sections.py` of accurate_fret, burst_analysis, alex_suite, burst_background, burst_browser, burst_bva, burst_2cde, burst_ebfret, burst_fcs_correlator, burst_gs, burst_irf_bg and mfd_prepare, so those grab functions raise ImportError. Re-derive with `grep -rn "gui.tool import\|burst_background import\|burst_browser import" docs/guides`. Fix: build the emtk app with `emtk_shot.app_from(<plugin id>)` and render it with `emtk.testing.Driver` (see `guides_56_65.py`).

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

## emtk tests red at HEAD, seen while building the matrix (found 2026-10-11)

status: open — owner: emtk (font/atlas lane for the first two); the third is fixed

* `tests/test_autoport.py::test_the_autoported_knob_draws_the_same_picture_every_time` fails with 479 differing
  pixels against its golden image. This is pre-existing at `84ce461`, probably the glyph rasterisation change
  `aceb942`.
* `tests/test_imgui_demo_remaining.py::test_configuration_style_fonts` and
  `tests/test_i18n_seam.py::test_emtk_catalogues_cover_every_builtin_string` are pre-existing at HEAD.
* `tests/test_i18n_render.py` followed by `tests/test_i18n_seam.py` failed four tests, depending on order:
  `emtk.i18n.testing.isolated` dropped a built-in catalogue first loaded inside the block but kept its "registered"
  flag. Fixed in emtk `2c55a95`.

## smFRET guide walk: defects in the burst tools and their guides (found 2026-10-11)

status: open — owner: smFRET QA walk (T-20261011-QA-SMFRET) for the fixed items; the open items name their owner.
Walked: guides 01, 02, 08, 13, 19, 21, 30, 31, 32, 41, 66 (steps, numbers, figures) in the native apps
(`emtk.testing.Driver`, scratch `CHISURF_SETTINGS_DIR`), inside the emtk shell (`EmtkShellApp.open_plugin`) and
hosted in the Qt shell (`chisurf.gui.plugin_window.open_native_plugin`); 800×600, 1920×1080 and German renders.
Scratch scripts were in `/tmp/qa_smfret/` (not kept); every repro below is self-contained.

**Fixed (each with a regression test):**

* **`csc accurate-fret --simulate demo.csv` crashed** ("no numeric columns found"): the simulation writes its
  declared truth as a `#` preamble and the burst-table reader declined any preamble. `core/fluorescence/burst/table.py`
  skips leading `#` lines (`read_csv_table(comment=)`); test `accurate_fret/test/test_simulate_cli_round_trip.py`.
* **Accurate FRET: Calibrate pressed while a read runs was dropped without a word** (the window reads the dye catalogue
  and optical priors on open; a dropped table is read off-thread). It now runs when the read lands
  (`gui/controller.py` `_calibrate_next`); the *Report* tab printed "… Press Calibrate." twice. Test
  `accurate_fret/test/test_calibrate_during_read.py`.
* **`load_bur_dataframe` handed the `.bur` trailing tab on as a column named `""`** (so `BurstWorkflow.select_bursts`
  → `Bursts.table` carried it). Dropped there (`core/fluorescence/burst/photons.py`); the interleave stays. Test
  `test/fluorescence/test_bur_table_has_no_blank_column.py`.
* **H2MM *Dwell FRET*: S_i→S_j and S_j→S_i arrows drawn on top of each other** — the sideways offset was a fraction of
  the E span applied on the count axis (`gui/result_view.py` `transition_arrows`). Test
  `burst_h2mm/tests/test_transition_arrows.py`.
* **H2MM *Per-state decay*: every state of one colour was the same solid line** (guide 19 promised a line style per
  state). `gui/plots.py` `STATE_DASHES`; test `burst_h2mm/tests/test_state_decay_line_styles.py`.
* **The Burst Analysis and ALEX Suite hubs never drew `>>`** (fast-forward) that their help and guides 27/66 tell the
  user to press: `BurstAnalysisHubApp` did not pass `steps=True`. Test
  `burst_analysis/tests/test_pipeline_fast_forward.py`.
* **ALEX Suite: the tour, step description and status said "Demo"; the button reads *Load example*** (guide 66 said
  "Load demo data"). Test `alex_suite/tests/test_emtk_native_hub.py::test_the_tour_names_the_example_button_by_its_caption`.
* **ALEX Suite titration *Result* printed its markdown table as raw `| 0 | 0.218 |` / `|---|` rows**; drawn as a
  table now (`gui/app.py` `_draw_summary`); the *Fix peak positions* tooltip said positions were otherwise free per
  concentration (they are shared). Test `alex_suite/tests/test_titration_summary_table.py`.
* **ALEX alternation plot: an x tag at half the period read "period 8000"** at x = 4000; it says `period/2 = 4000`.
  Test `alex_suite/tests/test_alternation_clicks.py::test_the_phase_tag_names_the_position_it_marks`.
* **Stale guides**: 01 (garbled caption "138 of152 … a50µs", Qt-era tool figure, "step 4" is step 5), 02/08/13/19/21
  (menu entries *Spectroscopy:Single-Molecule:BVA / Burst Selection / H2MM / Burst MLE / Burst Fusion* do not exist:
  those manifests are `menu_hidden`, reachable as Burst Analysis steps or `python -m chisurf.emtk --plugin <id>`),
  08 (Bins 31→51, setup pickers are on *Channel Definitions*, dynamic fraction 0.416→0.423, Qt figure), 13 (the
  "fresh settings dir stops the panel" known defect no longer reproduces), 19/30 (figures fitted with donor 0/1 and
  acceptor 8/9 — wrong channels, E 0.48/0.54; regenerated with green 0/8, red 1/9: E 0.029/0.422/0.866 and
  0.029/0.218/0.612/0.879), 32 (state boxes are above the plot), 41 (emoji button names, "report at the bottom
  left", a calibration report the tool no longer prints), 66 (titration "fixed x0/sigma made the default" is wrong:
  it is off by default). Figures regenerated natively: `burst_2cde_tool`, `08_bva_tool`, `14_accurate_fret`,
  `accurate_fret_{tool,es,etau}`, `25_accurate_fret{,_factors}`, `19_h2mm_tool`, `30_h2mm_results`,
  `31_h2mm_simulated`, `32_h2mm_state_decays`, `alex_suite_{alternation,titration}`.
* **Guide grabbers importing deleted Qt tools now fail a test**: `test/test_guide_screenshot_imports.py` against the
  shrinking `test/guide_screenshot_dead_import_allowlist.txt` (15 left, was 24).

**Open, handed over:**

* **81 de and 81 fr translations start with three spaces their source does not have** (`chisurf_de.ts`/`_fr.ts`,
  e.g. `Analysis folder:` → `   Analyseordner:`), so German labels sit indented (2CDE window, `burst_2cde de`).
  Committed in `bed3b9e4c`. Repro: parse the `.ts` and compare leading whitespace of source/translation. Owner: the
  queued i18n job (catalogue work is deferred there). This walk also added/changed a few source strings (ALEX
  descriptions, tooltips): they need catalogue entries.
* **Adding any file to a burst workflow logged `ERROR MMFDB RPC failed: mmfdb.objects.put: Authentication required`**
  when no MMFDB session exists (fresh profile, ALEX *Load example*). status: resolved 2026-10-11 — MMFDB stores
  objects only for a signed-in user, so `burst_analysis/gui/data_selection_app.py` no longer sends the upload without
  a session token (`signed_in`): the file is recorded as *not signed in* (used from disk, *Import now* offered), one
  INFO notice per selection and the status line say so, and nothing is listed as an import error. A signed-in client
  still registers every file. Prompting for a login on every add was rejected: the workflow does not need MMFDB.
  Test `burst_analysis/tests/test_data_selection_without_login.py`.
* **The arm64 env's installed emtk lags `~/dev/emtk` HEAD**: `chisurf/emtk/help_guide.py` imports
  `emtk.type_scale`, which the installed copy lacks, so every native plugin import fails in that env (walked here with
  `PYTHONPATH=~/dev/emtk`). Owner: the lane that changed `help_guide.py` (reinstall emtk into the envs).
* **emtk `view_form` `info` sections with `is_markdown` flatten markdown tables** to raw `| … |` rows, and emtk's
  markdown widget (`im.markdown`) draws in a small proportional face that drops `.`, `,` and `=` in both
  `PixelPainter` and `PilPainter` renders. Owner: emtk.
* **H2MM floor rates** (1e-12 per tick) were listed as `0.0` with a 1.35e7 ms waiting time and still got an arrow.
  status: resolved 2026-10-11 — a rate below one event in the time spent inside bursts is a bound, not a
  measurement (the floor alone was too narrow: the three-state fit's S2→S0 = 2.8e-4 1/s is 3.8× the floor and just as
  unmeasured). `H2mmAnalysis.observed_time_s` (`BurstPhotons.total_time`, first to last photon of each burst);
  `gui/result_view.py` `rate_bound` = max(1/T, 2× `MIN_TRANS / base_time_s`), `rates_unresolved`; the floor is one
  constant (`core/h2mm.py` `MIN_TRANS`, both engines). *Rates* lists them as `< 0.25` / `> 3.96e+03` ms on the
  sm-DNA sample (T = 3.96 s), the kinetic scheme draws no arrow, measured rates below 10 1/s keep three digits.
  Guide 30 (figure regenerated), `docs/concepts/h2mm.md`, plugin help updated. Test
  `burst_h2mm/tests/test_floor_rates.py`.
* **15 guide grabbers** imported deleted Qt tools. status: resolved 2026-10-11 — all ported to the native apps
  (detector setups set explicitly), `test/guide_screenshot_dead_import_allowlist.txt` is empty; the Lumis Quest
  grabber, guide 71 and its figures were removed (the game left ChiSurf in 088efed79).

**Walk continued (2026-10-11, part 2):** guides 11, 14, 15, 20, 27, 28, 29, 33, 34, 35, 46, 49, 52, 53, 54, 58, 62, 65
(native apps via `emtk.testing.Driver`; 27 also in a real hidden glfw window at scale 2 with a mid-workflow resize,
the emtk shell and Qt-hosted; 14/46 hosted in both shells; PDA through the emtk shell's reader to a fit; German
800×600 for 14, 27, 30 and the ported tools). Scratch in `/tmp/qa_smfret2/` (not kept).

*Fixed (each with a regression test):*

* `BurstWorkflow.select_bursts` dropped the setup's detectors, so `Bursts.recurrence()` always raised (guide 27's
  known defect): `api/workflow.py` `Setup.summary_detectors`; `burst_analysis/tests/test_select_bursts_detectors.py`.
* Burst Selection: photon indices printed `1.25e+04`; the *Burst duration* count drawn off-panel; the GMM legend
  covered the donor-only peak. `burst_selection/tests/test_burst_table_cells.py`.
* Burst Browser read the `-1` "no photons in this stream" sentinel as a count (S up to 1.106, E −0.096 on sm-DNA);
  `read_bur_file` kept the trailing-tab column `""`. `burst_browser/test/test_stream_sentinels.py`.
* BVA refused the bundled 10-file sm-DNA folder ("float64 here and str there": blank rate cells), which the old
  grabber hid by deleting six files: `burst_bva/core/computation.py` `_read_strided`; `test_blank_rate_cells.py`.
* GS: transition-time scan on a linear axis; the report's "bounds it below ~1.00 us" was the first scan point
  (`GsAnalysis.transit_upper_bound`, 8.53 µs). `burst_gs/test/test_transition_scan_axis.py`.
* ndX → FCS default pair was `ch1/ch2` (no curves, no error) and ndX → PDA defaulted to `PTU` (empty success on
  SPC). `test/server/test_burst_services.py`, `test/server/test_pda_service.py`.
* Fusion summary column truncated "Selected"/"0.04159"; ebFRET and fusion tours/help said "Load demo"/"Run (the green
  ▶)". `test_emtk_fusion_clicks.py`, `burst_ebfret/tests/test_tour_captions.py`.
* Accurate FRET: every pick in *Dyes (database)* raised `TypeError` (guide 14's known defect); β showed "source not
  reported" because tttrlib `auto_calibrate` never reported β — fixed in tttrlib (uncommitted there; arm64 rebuilt,
  **pixi env not**). `accurate_fret/test/test_dye_selection_commit.py`, `test_beta_origin.py`, tttrlib
  `test_auto_calibrate_reports_whether_the_data_identified_beta`.
* PDA inputs: the `.bur` zero separator rows became a one-photon burst (0, 1). `test/core/test_pda2c_bur_separator_rows.py`.
* HMM plots listed every series twice and had unit-less time axes; MaxEnt never showed χ² or the L-curve corner and
  printed raw progress dicts; Settings → Acquisition never reached the Acquisition tool (Pulsed mode, brightness, seed
  ignored); a red-at-HEAD acq test clicked a removed "×". Tests under `core/hmm/test`, `maxent_decay/test`,
  `core/acq/test/test_settings_reach_the_tool.py` (deleted 2026-10-27 with the classic acquisition window it
  tested).
* Stale guides corrected: 11, 12, 14, 15, 20, 27, 28, 29, 33, 34, 35, 46, 49, 52, 53, 54, 58, 62, 65, 85 (menu paths,
  button captions, numbers, removed known-defect boxes for fixed items); figures regenerated natively and read.

*Open:*

* ~~**Rate-only PIE burst tables mis-ratio E/S**~~ — fixed 2026-10-11: tttrlib `tttr sm` writes `S <window> <detector> (photons) | r0-r1`
  (0 when empty) and `(ms)` (the span) beside every `(kHz)` column (`test_window_streams_carry_photon_counts_not_only_rates`);
  chisurf's own writer already did (`burst_features.yaml`); the bundled sm-DNA `bi4_bur` folder was brought to that layout from its
  own photons (each of the six rate columns reproduced to 1e-6 first), so the Browser keeps 2980 / 2980 with E/S as count ratios
  (`burst_browser/test/test_rate_only_tables.py`). Legacy tables that carry only rates still cannot be corrected: the counts are not
  recoverable from them. `burst_analysis_handoff/bi4_bur` (a second bundled table) is still rate-only. The arm64 env was rebuilt;
  **the pixi env's tttrlib still needs `pixi run build-tttrlib`** to pick up the CLI change.
* ~~**Native Burst MLE has no reuse fingerprint and no Restart**~~ — fixed 2026-10-11: `MleSession.batch_fingerprint`,
  `MleViewModel.run_batch(force)`, a **Restart** button (highlighted after a skipped run); `burst_mle_analysis/tests/test_container_input.py`.
* ~~**ndX send**~~ — fixed 2026-10-11 in `modules/ndxplorer` (`DataSource.source_paths`, `resolve_source_file`, `show_result`;
  `app.send_result_opener` is the host hook). Open: ChiSurf's ndX window sets no `send_result_opener`, so the result is shown in a message
  box rather than opened as a ChiSurf dataset.
* ~~**emtk shell PDA reader form is clipped and does not scroll**~~ — fixed 2026-10-11: an emtk window does not scroll
  itself, so `ReaderSettingsApp` drew its form in a window that clipped it. The form now sits in a scrolling child, and the
  Read data dock gives it at least `MIN_READER_FORM_H` (260 px) and scrolls itself when that does not fit
  (`test/native_emtk/test_emtk_shell_pda_reader_scroll.py` at 1920×1080, 1300×900 and 800×600; the reader tests no longer
  need a 1300×1800 window). Follow-up 2026-10-12: at 800×600 the Read data dock's view is ~209 px, so the 260 px floor
  overhung it, the form's lower half lay under the Analysis dock, and a wheel there went to that dock (the 800×600 case
  went red). The floor is now never taller than the dock's view (`fit_docks._draw_read`), and the test helper
  `reveal_in_reader` judges *on screen* by the dock's view, not the window.
* ~~**PDA models' `n_points` reads a residual cache**~~ — fixed 2026-10-11: `n_points` of the five two-colour models (one
  property on `Pda2cModelMixin`) is the bin count of the 1D histogram computed from the data and the settings
  (`pda_1d_residual_size`), 81 before and after the first fit, and it follows a change of `n_bins` at once
  (`test/gui/test_pda2c_model_editor.py::test_pda_n_points_is_the_histogram_bin_count_before_and_after_a_fit`).
* Burst Browser: Mean Macro Time cells in `.4g` (`1.218e+04`), E/S gate tags cover the tick labels, gate drag
  clamps to [0, 1] (guide 28 says limits may go below 0).
* ~~`pto_inspector` *Export legacy* refuses its own `demo.pto`~~ — fixed 2026-10-11: the demo's lifetime table is `lifetimes green` (the detector is how the export picks `bg4`); `pto_inspector/test/test_demo.py`.
* `burst_mle_analysis/gui/mle_native.view.json` *Load example* description lost spaces ("lifetime2ns and32ps").
* `chisurf/emtk/tool_hub.py`: rail label "7. Burst segmentation (H2MM) •" clipped below ~1000 px; status line cut by
  Back/Next at 800 px.
* Acquisition simulator species/kinetics/decay have no native form (JSON only, not written back to
  `gui.acquisition`) — a control lost with the Qt tool. emtk log axes spanning < 1 decade draw no tick labels
  (MaxEnt L-curve). MaxEnt solver's `converged` stays False on a converged result.
* German: hub step names/descriptions/status, Accurate FRET buttons/docks, HMM, ndX status, tttr_to_pto/acq/maxent
  status lines untranslated (queued i18n job). The existing hub / Burst Selection tests still use green 0/1, red 8/9
  (the setup trap; counts coincide).
* Not done in this pass: `testing_realistic` and German for 52/58/14/46/11; guide 11 in the Qt main window.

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

status: resolved 2026-10-10 — MLE, H2MM and burst FCS each write a run of their own (`mle <hash>`, `h2mm <hash>`, `burst fcs <hash>`, via `burst_container.analysis_run`) with `derived_from` the burst table they read, so lineage runs result -> `.bur` -> photons and the picker lists 4 runs (search, MLE incl. IRFs, H2MM, FCS). `export_legacy` takes a parent burst table as grid. Guard: `test/fio/test_legacy_export.py::test_mle_h2mm_fcs_are_runs_of_their_own_derived_from_the_burst_table`; e2e `run_picker` is now a plain assertion. Open remainder: batch rows do not carry the burst run, so the parent is the container's most recent search unless the source is `m.pto/<run>`.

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

## Pre-existing red plugin tests seen during the W6 UI-debt sweep (found 2026-10-10)

status: open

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

status: open

Actual en/de/fr radio-help tests found an existing French Merge label rectangle
(327,260,185,20) ending at x512 beyond the control pane x400(default)/384(narrow).
Its center x419.5 misses the pane; the real radio indicator (337,270) remains
reachable and selects merge. Descriptions absent/present have identical control
rectangles; the current help-metadata unit neither introduces nor worsens this
clipping. Capture a realistic French baseline before a bounded layout repair,
retaining both option labels/values and narrow access.

## Shared anisotropy convention comments need an owner audit (2026-10-09)

status: open — queued convention audit; the calculator-specific fix does not establish all consumer conventions.

core/fluorescence/anisotropy/rt.py computes G*VH, matching its equation and
G=VV/VH, but its explanatory comments still describe a reciprocal convention
and G*VV. The current VV/VH calculator's physical regression is repaired in
its owner; this does not prove all Perrin/integral/host consumers use the same
convention. Audit those owners with an isotropic non-unit-G reference before
editing their APIs or comments. Queued under the user's current-deliverable-first
policy; not a blocker for the verified calculator path.

## Fractional shift tail-window interpolation needs focused follow-up (2026-10-09)

status: open — independent fractional-shift comparison remains pending.

The G-factor tail estimator selects nearest shifted region indices and only
interpolates if selected lengths differ; display anisotropy uses fractional
interpolation on the full axis. Their fractional-shift behavior needs an
independent reference comparison, without guessing a discrepancy or changing
current calibration output. Current unit verifies the existing shifted display
against an independently interpolated axis. Queue a focused owner test after the
window/calibration deliverable; preserve physical shift units and sign.

## Micro-time window vocabulary differs across analysis paths (2026-10-09)

status: open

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

## Background view loader strict typing — inherited, 2026-10-09

status: open — the recorded strict typing failure is not a claimed runtime failure.

With `--check-untyped-defs`, BackgroundViewModel.view_spec accesses sections on
an emtk Section union without narrowing to its declared dock_area type. Two
errors reproduce unchanged on frozen HEAD and the provenance candidate;
standard scoped mypy passes. No runtime or calculation failure is evidenced.
Retained while repairing exact parent identities and frozen result metadata;
source and strict baseline outputs are in
`/private/tmp/prd154-background-provenance-owner-fix/receipt.json`. Narrow the
actual declared section type in its owner when this method is changed; do not
widen Any or suppress errors.

## TTTR calibration report identification — resolved (2026-10-09)

status: resolved 2026-10-09

Owning TTTRlib formatter3023f892f uses explicit estimated.gamma: identified
estimate, unidentified retained value, or unknown legacy identification. It no
longer infers adoption from a finite data candidate, including after prior
fusion. Actual test/arm64 providers rebuilt;31 public report/column/adapter
checks pass. Measured152 and known2400 payloads retain every numeric field;
only the data-gamma label changes. ChiSurf provenance adapter was already
published with the calibration unit.

## MEM solver strict typing retains two duplicate-name diagnostics (2026-10-09)

status: open

The sampler objective/prior/step-count repair passes66targeted tests and scoped
sampling typing. The solver has two duplicate-name mypy diagnostics at its
model-construction helpers; both reproduce against committedHEAD, and no new
errors are introduced by the owned prior-export hunk. Resolve the owning
annotations in the programme static gate without reverting scientific contract
repairs or hiding diagnostics.

## LLTF scientific-owner strict typing remains incomplete (2026-10-09)

status: open

The verified nested-selection repair reduces strict mypy diagnostics in the
fitter from74to66 with zero new errors. Existing broad annotations/config
inference still fail; this is not a clean static-analysis claim. Resolve those
owner declarations during the programme static-cleanup gate while preserving
the actual physical regressions and cold-fit reference.

## H2MM settings JSON omits the detector definition promised by toolbar help

status: open — the recorded custom detector setup round-trip is not covered by geometry acceptance.

Observed2026-10-09 during the native host unit at HEAD6bcec3cb5.
`burst_h2mm/gui/model.py::settings_dict` exports only SETTING_FIELDS, which do
not include setup; save_settings serializes that dict and load_settings restores
only those fields. The native Save settings tooltip promises detector definitions.
Custom detector routing/micro-time windows therefore need separate retention.
The host-size candidate preserves this pre-existing behavior, documents it and
queues a bounded settings-file contract repair with custom-setup round-trip tests.
Do not claim the current geometry-only native persistence restores a computed
fit or a custom detector setup. Owner: W6g/W3 settings integration.

## Legacy emtk immediate table scroll flags are ignored (2026-10-08)

status: open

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

## Three generated parameter-context pages need shared-edit reconciliation (2026-10-08)

status: open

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

status: open

The active demo unit's link checks pass. Its source-attribution guard sees1,617
scalar entries in four unrelated foreign working-tree pages: factor_graphs,
frap, us_alex and fundamentals/instrumentation. The corresponding committed
HEAD has zero malformed entries; none is introduced by these21doccandidates.
Do not absorb or overwrite those foreign edits to obtain a green local test.
Re-derive with targeted test/test_docs_sources.py.
Resolve with those pages' owner during W0/W14 integration.

## ndX inherited frame/launcher static diagnostics (2026-10-08)

status: open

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

status: open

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

status: open

FLCSgui/model.py retains16exactbefore/finalmypy identities; corelifetime-FCS
simulate.py retains its dataclass total_decay ndarray=None annotation. No new
runtimefailure orsuppression is inferred.
ActualNNLS/MEM/correlation anduniformbackground/zero-signalphysics tests pass;
this is not cleanstaticanalysis. Rootowns a separate boundedtypingcleanup with
existingbehavior locked; do not alter numericalalgorithms orregolden spectra
to silence these diagnostics.

## Native detector caller and mixin static declarations incomplete (2026-10-07)

status: open

The shared reference source and real-control tests introduce no new diagnostics after optional-child invariants and explicit numerical oracle arrays were corrected. Exact shadow comparison retains74 inherited native caller/mixin typing messages; no messages were removed or suppressed. Resolve their existing model/host/painter contracts in the owning modules during W0 review, with their real factory/control regressions. A broad declaration rewrite cannot be treated as mechanical cleanup of a host_app wiring change; do not add per-caller casts or blanket ignores.

## MMFDB result-registration static declarations incomplete (2026-10-07)

status: open

The focused archival session fix exposes12 inherited MMFDB registry/base/payload typing diagnostics under exact before/after shadow comparison with the test Python and separate cold caches. The initial shared-cache13-count contained one environment/cache artifact; it was not a source fix. The new session forwarding, archival service and tests add no diagnostics, and all four touched files pass Ruff. Finish the owning repository/codec type contracts with their payload regressions during W0 review; per-caller casts or blanket ignores would hide that boundary. Those broader contracts cannot be rewritten safely as mechanical annotation cleanup in this narrow actor handoff.

## Native form static type declarations incomplete (2026-10-07)

status: open

SDK0.1.7 view_form.py retains15 inherited diagnostics unchanged under exact
pre-edit shadow comparison:5 dynamically installed InputTextFlags members,
2 numeric local int/float assignments,1 optional item rectangle,1 packing-list
annotation,1 dynamically installed tab-bar layout stack and5 TextEditor
binding attributes. Runtime APIs exist and261 installed owner checks pass.
Complete typing in the classes/functions that own these contracts; avoid
source ignores or per-application casts. This is broader declaration work
than the one-line code-editor tooltip root and remains a programme gate.

## ProteinMC RMF output missing from canonical core provider (2026-10-07)

status: open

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

status: open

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

status: open

**Resolved measurement, 2026-10-07:** the complete targeted lifecycle file now
passes 75 cases in 9.93s under isolated settings/MMFDB/object/cache paths and
owned ephemeral server ports. The watchdog was inactive and the process
exited 0; no shared-state failure, startup timeout or hang reproduced. Current
committed tests already use Lifetime, real 64-point decays, RemoteError and
scientific .cs.pto persistence contracts (`a67d359b2`, `4c21a578b`,
`d577d93c1`). No new fixture change is justified by this stale baseline.
The following paragraphs are retained history, not an outstanding failure.

**The RPC server could not build a fit at all.** ``fit_create`` resolves a model
by walking ``Model.__subclasses__()``, which only sees *imported* classes, and
the server imports none of them: measured in a fresh server process, exactly
**one** model class was reachable ("Global fit", pulled in by the fitting
machinery). Every ``fit.create`` naming a real model answered ``model 'X' not
found``. It now runs the same headless bootstrap the agent layer uses
(``ensure_experiments_registered``), which brings the count to 43, and the error
lists what *is* available.

Two more, each hidden behind the first:

* ``FitGroup`` **iterates** its data to build one member fit per dataset, and a
  bare ``DataCurve`` iterates into ``(x, y)`` tuples — so the single-dataset
  path built member fits whose ``data`` was a tuple and the first read of
  ``data.x`` failed. It takes a ``DataGroup``, one dataset or several.
* A server-created fit had the range ``(0, 0)`` and could be created but never
  run (``Improper input: N=4 must not exceed M=(0,)``). ``fit_create`` now
  initialises it from the reader's ``autofitrange``, falling back to the whole
  curve for a dataset that arrived as raw ``curve_data`` and has no reader.

Also fixed: ``fit_set_dataset`` did not accept ``fit_uid`` while the dispatcher
passes it, and ``fit_set_result_idx`` made ``fit_index`` a required positional —
so addressing either by uid, the documented way, raised ``TypeError`` inside the
dispatcher. And ``Fit.set_result_idx`` documented "clipped to the valid range"
while ``np.clip(idx, 0, len(results) - 1)`` returns **-1** for an empty deque and
then indexes it: "this fit has not been run yet" reached the caller as
``IndexError: deque index out of range``.

### What is left, and the trap in measuring it

43 failures across 12 classes in ``test_integration_lifecycle.py``. **They do not
reproduce class by class**: ``TestErrorBoundary`` passes **12/12 alone** and
fails 3 in the full file, and ``TestProxyRpcErrorHandling`` passes 6/6 alone and
fails 6 in it. The file shares one module-scoped server and client
(``_client()``) and resets only datasets and fits between tests
(``reset_state`` → ``fit__clear`` / ``dataset__clear``), so anything else a test
leaves behind is inherited by the next one. **Fix the isolation before chasing
any individual assertion** — a per-test failure here may be a previous test's
residue, and a fix verified on one class is not verified.

Three classes have been ported and pass in isolation (``TestErrorBoundary``,
``TestProxyRpcErrorHandling``, ``TestChisurfRunPattern``); the pattern for the
rest is the same. A failing call **raises** ``RemoteError`` — service errors are
carried in the JSON-RPC ``error`` member (SV-04) — and these tests still assert
``not result.get("ok")``, which never described the contract: it also passes on
success, because a result payload has no ``"ok"`` key either. Port to
``pytest.raises(RemoteError)``, and where the test only means "the server must
survive this", assert that with a following ``meta__ping``.

The whole file takes **13.5 minutes**; run one class at a time while working.

## Resolved: shared-server integration startup and hang record

status: open

**Resolved measurement, 2026-10-07:** the complete targeted lifecycle file now
passes 75 cases in 9.93s under isolated settings/MMFDB/object/cache paths and
owned ephemeral server ports. The watchdog was inactive and the process
exited 0; no shared-state failure, startup timeout or hang reproduced. Current
committed tests already use Lifetime, real 64-point decays, RemoteError and
scientific .cs.pto persistence contracts (`a67d359b2`, `4c21a578b`,
`d577d93c1`). No new fixture change is justified by this stale baseline.
The following paragraphs are retained history, not an outstanding failure.

**Found 2026-07-28**, while test-gating an unrelated proxy fix (RF-722).
`pytest test/server` never finishes: `test_integration_lifecycle.py` runs its
module-scoped `ChiSurfServer` in-process, and most of its tests error in
*setup* with

```
chisurf.startup.services.AppStartupError: service 'mmfdb' did not become ready
within 5.0s
```

after which the run stalls indefinitely at
`TestParameterLifecycle::test_linked_info` (>180 s, no output). The 5 s
`ready_timeout` in `chisurf/startup/services.py` is the visible trigger and it
is load-dependent — the same tests pass when the machine is idle, so a machine
running several suites (or several agent instances) turns it red. Which of the
two symptoms causes the other is not yet established: a server whose startup
raised may leave the ZMQ socket half-alive, which would explain a later call
that never returns.

Not fixed in the change that found it: the failure is in the shared server
fixture, not in anything that change touched (nothing in the file calls the
insertion routes it altered), and diagnosing a startup-timeout-plus-hang is its
own change. The proxy behaviour itself is covered by `test_proxy.py` and
`test_proxy_integration.py`, which are green.

**Update 2026-07-28 — the startup half is fixed; two other faults were behind
it.** The `mmfdb` stage now declares `"ready_timeout": 30` in
`chisurf/startup/services.d/10_mmfdb.json`. Measured, the stage costs **3.8 s**
on an *idle* machine for its first import, so the 5 s default was never a budget
— it was a hang-detector consuming 76 % of itself on a good day. Raising it
costs nothing in failure latency: `_run_service` records the exception and sets
`ready_event` on the way out, so a service that *fails* still surfaces at once
and only a service that truly *hangs* waits out the budget
(`test_app_startup_manager_reports_background_failure_without_waiting` pins
that, and `test_config_background_services_budget_a_cold_import` stops a new
background stage from silently inheriting the bare default). The server now
constructs, and `TestProxyLifecycle`/`TestLargePayload` run to completion in 8 s.

What that uncovered, both still open:

1. **The fit tests ask for a model that does not exist.** Every
   `client.fit__create(..., model_name="TCSPC")` returns `model 'TCSPC' not
   found`. `fit_create` (`chisurf/server/services/fits.py:410`) resolves a model
   by walking `Model.__subclasses__()` for one whose `name` matches; after
   importing `chisurf.core.models` the only reachable names are `Global fit` and
   `Model name not available`, so no spelling of that call can succeed. Two
   faults stacked: the name is stale, *and* the subclass walk only sees models
   some other import happened to pull in.
2. **The intended skip guard is dead.** `TestParameterLifecycle._setup` writes
   `if not ft.get("ok"): pytest.skip(...)`, but since [SV-04](../specs/assessment.md#sv-04)
   moved service errors into the JSON-RPC `error` member, `fit__create` *raises*
   `RemoteError` instead of returning `{"ok": False}`. So the guard never runs
   and 7 tests fail where the author meant them to skip. Do **not** patch the
   guard to swallow `RemoteError` — that would hide finding 1 rather than fix it.

**The hang is still unexplained**, and it is not specific to `test_linked_info`:
with the timeout raised the run now stalls in the same class at
`TestParameterLifecycle::test_set_bounds` (>5 min, no output), while
`test_set_value` and `test_set_fixed` — which reach the identical `_setup` —
fail fast a moment earlier.

**To close it:** give `fit.create` a model lookup that does not depend on what
happens to have been imported (an explicit registry, as the model/UI split
already needs), fix the test's model name, then give the client a receive
timeout so the remaining stall is a failure with a traceback instead of silence.

**Update 2026-08-03 — the model name is not the only blocker.** Driving the
server directly, with `chisurf.core.models.tcspc.lifetime` imported first so
the subclass walk can see it, both real names (`"Lifetime "` — note the
trailing space — and `"Lifetime (new)"`) get past the lookup and then fail in
`fit.create` itself with

```
'tuple' object has no attribute 'x'
```

so a dataset loaded over `dataset.load` with a `curve_data` payload does not
arrive as something `FitGroup` can build a fit on. Fixing the test's model name
alone would therefore turn a wrong error into a different wrong error. The
whole-suite symptom is unchanged: `pytest test/ --ignore=test/gui` still stalls
at `TestParameterLifecycle::test_set_bounds` (main thread blocked in
`zmq_ctx_destroy` → `ctx_t::terminate` → `mailbox_t::recv`, i.e. a context
being torn down while a socket still holds queued data), and run on its own the
class fails fast instead. So the hang needs state from the tests that precede
it.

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

## Mixed targeted Qt/pyqtgraph process teardown (2026-10-07)

status: open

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

status: open

Found while building the native ALEX Suite (T-20261006-ALEXHUB, `alex_suite/gui/native.py`):

- **Retire the legacy ALEX shells with the typed-field lane**: `alex_suite/gui/tool.py` and its Qt panels, and the
  three-tab `AlexSuiteApp` in `alex_suite/gui/app.py` (superseded by the hub; `tests/test_emtk_typed_fields.py`,
  untracked, still drives it, and `app.py` carries that lane's uncommitted edits).

## 2026-10-06: defects found while retaking the manual's screenshots

status: open — only the explicitly dated subitems below are resolved; remaining issues stay open.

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

## Burst Selection Qt tool records wrong values beside a correct search (2026-10-05)

status: open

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

status: open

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

status: open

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

status: open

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

status: open

The global documentation-register guards report **9 passed, 2 failed**: 132
unregistered image origins and stale figure/table/code indexes. A scratch replay
with the pre-edit ndX guide, concept, provenance, and original register snapshot
reports the same 132 origins and the same three stale indexes. Do not attribute
these shared documentation-migration failures to the recovered ndX functionality.
The new measured-data screenshot and Python example have scoped inventory entries;
all 14 ndX guide code checks pass. Regenerate the global indexes and assign real
origins in the documentation lane rather than sweeping its concurrent edits here.

## emtk help window draws help.md as raw markdown, one source line per paragraph (found 2026-10-02)

status: open

Status: resolved 2026-10-06 — existing fix `401af4ab9` verified: EmTkHelpWindow renders paragraphs with im.markdown and live links; native helper seam 12 passed.

**Measured** in traj_save_topology's help:
`chisurf/emtk/help_guide.py:EmTkHelpWindow.draw` hands each stripped source line to `im.text_wrapped`, so `**bold**`,
`` `code` ``, `*emphasis*` and `[title](docs/…)` links show their markup, and a paragraph wrapped over several source
lines breaks at every source newline (a bullet's continuation line starts flush left, outside the bullet). The Qt `?`
modal renders the same files as rich text and routes links to the documentation browser. Every emtk port with a
`help.md` is affected. *Not fixed here:* `chisurf/emtk/*` is a shared helper outside the EMTK-1 claim; the fix is to join
a paragraph's lines before wrapping and to render (or at least strip) inline markup, with links going through
`chisurf/gui/widgets/tools/doc_links.py`'s routing.

## Importing a tttr plugin moves `modules/ndxplorer` to the front of `sys.path`; its `test` package shadows the repo's (found 2026-10-02)

status: open

**Measured**: with the repo root at `sys.path[0]`, `import chisurf.plugins.tttr.tttr_microtime_shifter.tests.demo_data` leaves
`sys.path[0] == ".../modules/ndxplorer"`, and a following `import test` resolves to `modules/ndxplorer/test/__init__.py` —
so `from test.gui.emtk_port_parity import …` fails with `No module named 'test.gui'` in a script (pytest is unaffected when
the repo's `test` is imported first). The move is not a `list.insert` on `sys.path` (a profile hook on it saw nothing), so
probably a slice assignment or an import hook; the guarded insert in `chisurf/plugins/ndxplorer/__init__.py` only runs as a
plugin. Workaround: import `test.gui` before any plugin. *Not fixed here:* find the mover, and rename ndxplorer's top-level
`test` package (or stop putting the module root on the path) so the two cannot collide.

## `trajectory_data.load` reads a multi-model PDB as its first model (found 2026-10-02)

status: open

**Measured** in the traj_convert upgrade: Convert writes frames 0, 10, 20 of hgbp1 to one `.pdb` with three `MODEL`
blocks (correct), but `chisurf.core.structure.trajectory_data.load` returns one frame for it — by its docstring a
structure file is "read as a single frame" (`Topology.from_file` reads the first model). So a multi-frame PDB ChiSurf
writes cannot be read back by ChiSurf as a trajectory; the converter's parity test reads the models from the PDB columns
instead. *Not fixed here:* reading every `MODEL` block into the frame axis belongs in core (`trajectory_data.load` /
`chisurf/core/fio/structure`), with a round-trip test; guide 81 lists it under Known defects.

## Ported burst apps draw invented data (found 2026-10-01)

status: open

`chisurf/plugins/burst/burst_mle_analysis/gui/app.py` (around lines 280-340) and
`chisurf/plugins/burst/burst_h2mm/gui/app.py` (around lines 395-505) fill their plots and tables with
synthetic values -- a model IRF and decay built with `np.exp`, a lifetime histogram from `tau1`/`tau2`, a hard-coded
rate table, a seeded `np.random.normal` FRET scatter -- instead of the analysis result, so the window looks like an
analysis of the user's data and is not. In the burst-analysis MLE step the real wizard is created and hidden and the
mock is what is shown. Reproduce: open either app with no data and read the plot calls. Fix: draw only model results
(an empty-state message when there are none); a demo is allowed only behind an explicit, labelled Demo action.
PRD-153 now forbids invented data in a port.

## chimol: the toolkit-free host loads a PDB through a different route than the Qt window (found 2026-10-01)

status: open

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

## emtk apps opened from ChiSurf's menu are never closed (found 2026-10-01)

status: open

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

status: open

Status: resolved 2026-10-06 — emtk `eb604b1`: a missing previous ONCE request is new; axes/interaction regressions and delayed-counts PNG verified.

**Measured** in burst_fusion's fragments histogram: the plot is drawn empty, then data arrives and the app calls
`implot.setup_axis_limits(AXIS_Y1, lo, hi, COND_ONCE)` for the first time. `emtk/implot.py:setup_axis_limits` applies a ONCE
request only when the plot is not yet initialized or the request differs from an earlier ONCE request; with no earlier request it
does neither, but still sets `has_range`, which turns auto-fit off — the axis stays at its default (1e-6–1 on a log axis) and the
bars fill the plot. Reproduce: `test_the_fragments_axis_holds_every_bar` with the app calling ONCE only fails with
`(1e-06, 1.0, [158, 105, 20])`. Worked around in the app (ALWAYS when the requested range changes, ONCE after it);
burst_2cde is unaffected because its empty plot makes a ONCE request first. *Not fixed here:* emtk is outside the EMTK-1 claim;
the fix belongs in `setup_axis_limits` (treat "no earlier ONCE request" as new), with a regression test in emtk.

## region_mle: the simulated demo reads as an empty image (found 2026-09-30)

status: open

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

status: open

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

## globalview: two graph builders, and they have already drifted

status: open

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

status: open

Found while writing `docs/guides/74_intensity_traces_and_file_tools.md`; not
fixed in that change because `chisurf/plugins/tttr/intensity_trace/__init__.py`
is a 1700-line legacy Qt + direct-pyqtgraph widget (on
`test/pyqtgraph_import_allowlist.txt`), and touching it obliges the chiplot
port. Whoever takes that port should fix these with it:

* ~~**Off-by-one in every `.bst` these tools write.**~~ **Fixed 2026-09-23**:
  both writers now emit `stop - 1` and drop empty windows
  (`tttr_time_windows/api/io.py::save_bst`, `intensity_trace.save_burst_ids`;
  guard `tttr_time_windows/tests/test_bst_inclusive.py`). Original report:
  `intensity_trace.save_burst_ids`
  and `tttr_time_windows/api/selection.py::compute_bids_from_tttr` write the
  second column as `searchsorted(..., end)` — the first photon *after* the
  run/window (half-open). `core/fio/fluorescence/burst.py::generate_burst_dataframe`
  (used by BID → Analysis) documents the stop as the **last photon, inclusive**.
  Each run/window therefore gains one photon when read back. Verify on
  `BH_SPC132.spc` with 1000 ms windows: row 0 is `0 2788`, row 1 `2788 5620`.
* **Fallback routing mode bins one channel.** With no detector setup,
  `process_ptu` passes only `selected_detectors[0]` to
  `_process_routing_channels`; the default (all eight "Routing Channel" boxes
  ticked) therefore shows only channel 0, and nothing if channel 0 is absent.
* **"FRET efficiency" is `ch0 / sum`** of whatever detector is first; with the
  donor first it is 1 − E_PR. The bottom trace plot is x-labelled "FRET
  Efficiency" though its x axis is time.
* **Layout:** the Processing/HMM tab widget and the plot widget share stretch
  equally, so ~40 % of the window is empty control area and the stacked plots'
  y-labels overlap; the histogram axis says "Counts (log)" on a linear axis.
* **No `help.md` / `guide.json`** for the intensity-trace tool (CLAUDE.md
  requires both); README.md names `chisurf.core.math.hmm` while the code uses
  `chisurf.plugins.core.hmm`.
* **TTTR Split / Convert:** the "µ-time binning" choice is never applied —
  `SplitterViewModel.micro_time_binning` is not used by `do_split`.
* **BID → Analysis GUI:** `process_all` has its `try/except` commented out, so
  one failing file aborts the batch; `README.md` says BUR is the default output
  while `convert_bid_file` defaults to `{"pto"}`.
* **tttrlib:** `TTTR.get_intensity_trace` docstring says the window is in
  milliseconds; it is in seconds (0.005 → 12466 bins over 62.3 s). Belongs
  upstream in tttrlib.
* **Time Windows preview** draws one `vline` per window over the whole file
  (6000+ lines at 10 ms on a 1-min file) and the `style="dash"` pen renders
  solid.

## TTTR: Generate Decay / TTTR: Correlate compute wrong axes and error bars (found 2026-09-23)

status: open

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

## PSF calculator: backend and two tttrlib optics errors (found 2026-09-23)

status: open

Found while writing `docs/guides/72_psf_calculator.md` and
`docs/concepts/point_spread_function.md`; measurement scripts were an
independent Debye pupil integral (NA 1.4, n 1.518, 520 nm, full quadrature).

1. **The tool does not open on the default plot backend.** `gui/tool.py`
   builds `cp.VolumeView()`, and emtk has no volume renderer
   (`NotImplementedError`). Opening it from the Calculators hub fails unless
   `CHISURF_PLOT_BACKEND=pyqtgraph`. Blocks: every user on defaults. Fix
   belongs in emtk (a volume/iso-surface widget), not a Qt fallback.
2. **tttrlib radial polarization over-weights the longitudinal field 2×.**
   `ext/python/CLSMSuperRes.i::vectorial_psf` uses `e_z = 2j*j0`; Youngworth &
   Brown 2000 give `E_r ∝ sin2θ`, `E_z ∝ 2i sin²θ`, i.e. `e_z = 1j*j0` with
   this code's `e_r`. Measured: tttrlib radial 181 nm vs circular 210 nm; the
   independent integral gives radial 241 nm vs circular 209 nm (same integral
   reproduces tttrlib's linear-x 250 × 179 exactly). Dorn 2003: over the full
   aperture radial is *wider*. File + fix upstream in tttrlib; the docs carry a
   warning until then.
3. **tttrlib Gaussian axial envelope 4× too short.** `z_r = π σ² n/λ` where the
   beam waist is `w0 = 2σ`, so `z_r = π w0² n/λ`. Axial FWHM 117 nm measured vs
   ~456 nm expected. Upstream in tttrlib.
4. pyqtgraph `_PgVolumeView.set_vectors` skips the translation `set_volume`
   applies, so polarization strokes draw off-centre. The Result line
   "(1.12 x lateral)" is lateral ÷ scalar and reads backwards.

## FCS toolbox defects (found 2026-09-23)

status: open

Found while writing `docs/guides/75_fcs_toolbox.md` ("Known issue" boxes).

1. **Channel Definitions no longer reaches the correlator.** After the
   AutoForm port `FCSChannelWidget` has no `setup_combo` / `_detector_setups` /
   `_channels_for_setup`, but `fcs_correlator/tool.py` `_channel_def_context`
   and `_bind_channel_def_panel` still read them, so the context is always
   empty: FCS Preset list and A/B selectors stay empty and the LUT setup is
   never forwarded. Fix: read `widget.model`, observe `setup_changed`. (A docs
   agent's attempt at this edit was refused by the permission system and
   reverted; left for the owner.) Related: `apply_preset` looks for
   bins/cascades under `pair["correlator"]`; the editor saves them top-level.
2. **Default `suren` noise differs from Koppel 1974.** `core/fluorescence/fcs/__init__.py::noise`
   scales the variance by 10 ms/τ above `time_upper` without reason. (Its
   middle term, `2*G0/ns**2*(1+B)`, is Koppel's `2*G0*(1+B)/(ns*na)` since 2026-12-25.)
3. `fcs_yaml.read_yaml` is a stub: YAML conversion is write-only (TypeError).
4. Readers disagree on the plateau (ALV +1 → 1; PyCorrFit/.pqres/.dat → 0);
   the converter preserves the source's convention.
5. `.pqres`: missing σ → unit weights (skips the promised noise fallback); lag
   units possibly seconds on an ms axis (max lag 0.092, unverified); no count
   rate → 1 kHz written to `.cor`.
6. `merge.py::compute_average_correlations` says "weighted" but is an
   unweighted mean, drops the first lag, and counts unticked curves in its label.
7. Filter panel: `invert` also inverts channel/dMT cuts; inter-photon plot
   fails on the emtk backend ("horizontal region not drawn yet"); clipped
   y-label. Merger dock does not stretch; status stays "Computing…".
8. Fixed in the same change: `fcs-convert -v/--verbose` was a click on/off
   pair (`--verbose` turned it *off*); guide 16 imported a non-existent
   `fcs.correlate.correlate`.

## Defects found writing guides 76–82 (2026-09-23, second round)

status: open

Measured while documenting; each guide carries a "Known defects" note. Fixed
in the same change: LLTF `dof` precedence (fixed=None gave dof 0);
synthetic-decay IRF loader flattened two-column files (peak at channel 1238
instead of 624); batch `restore_parameters` ignored `{"ok": False}` (now
raises) and headless `run_batch` crashed on `cs.core.actions`;
`open_maybe_zipped` had no append mode, so every multi-frame PDB write raised,
and `write_pdb` fused `MODEL`/`ENDMDL` into ATOM lines with no serial; the
AutoForm wizard's selected step was invisible; the `?`/Guide buttons were
missing on phasor calculator, F-test, batch analysis, HydroPro, QuEst, LLTF,
trajectory tools and FRET lines (help files existed, nothing drew them).

Open:

1. **QuEst does not import (blocker) -- resolved 2026-10-11, imports and 26 plugin tests pass.** `modules/quest` imports
   `IMP.bff.quenching`, `IMP.bff.av.compute`, `IMP.bff.av._kernels`,
   `IMP.bff.distance_metrics` (`quest/core/dye_diffusion.py:47`, `photon.py:43,69`,
   `av.py:52…477`); imp.bff 294e63fa moved them to top-level C++ `IMP.bff`.
   Tool, `csc quest` and the Structure Tools panel all fail; 3/14 plugin tests.
   Port in the quest repo. Two more tests fail because
   `modules/imp-tricks/src/sitecustomize.py` imports IMP at start-up.
2. **LLTF component-count test is mis-specified** (`lltf/core/fitter.py:661-672`):
   `f.cdf(chi2r[n-1]/chi2r[n], 2, df2)` ≈ 1−e^(−R) whatever the photon count —
   0.68 needs a 14 % χ²r drop. On 3.0+4.5 ns (seed 2) it picks n=1 at p=0.667
   where extra-sum-of-squares gives p=6e-78. And nested fits start from
   `linspace`, hit `maxfev` and end *worse* than n−1, so selection counts
   optimizer failures (warm-start n+1 from n). Three differing default sets
   (YAML + two in `fit_lifetime`); CLI `-f` overwrites `selection_mode`; the
   `$TMPDIR/lltf_config.yml` copy is never refreshed; `plot_decay_curve` calls
   `plt.show()` unconditionally.
   **Resolved 2026-10-14.** The scan uses the extra-sum-of-squares F test and
   warm-starts n+1 from n. `fit_lifetime` and the CLI take their defaults from
   the packaged `lifetime_settings.yml` only (`selection_mode: lower`); `-m`,
   `-pt`, `-sm` override the file only when given
   (`lltf/test/test_settings_source.py`). The panel writes a fresh per-run
   config and no path calls `plt.show()`. The remaining 3.0+4.5 ns error (2.4 + 4.1 ns
   on every seed) was the Neyman objective's low-count bias, not the test:
   `lifetime_fit_parameter.noise_model: poisson` (CLI `--noise-model`) fits the
   deviance and returns 2.8–3.0 + 4.4–4.5 ns at 2e6 photons
   (`lltf/test/test_noise_model.py`).
3. **F-test tool reports the variance-ratio form** (`core/math/statistics.py`
   `f_test_confidence`), conservative for two fits of the same data: 0.59 vs
   extra-sum-of-squares p=0.003 on ibh donor 2→3 exp. Add the ESS F as a second
   readout.
4. **Batch analysis:** mixed experiment types never rejected
   (`datasets_have_mixed_types` has no caller); Results panel prints
   full-precision floats in a short scroll box; CSV rows include placeholder
   parameters (unused `a2`/`t2`). `python-docx` missing from the local arm64 env.
5. **Phasor calculator:** Results panel lists only reference τ/g/s despite its
   description; controls split each (g, s) pair across rows.
6. **HydroPro:** an executable name without "hydropro" is treated as HYDRO++
   and gets a hard-coded input (20 °C, 0.01 P, 1e5 Da); only D_t parsed; job
   folders overwritten; `_DOWNLOAD_URL` is the HYDRO++ page; the startup
   dialog's "don't show" is never saved. No macOS HYDROPRO binary exists.
7. **Trajectory tools:** ~~Convert split mode ignores stride and crashes with a
   frame range (`chunk=None`); folder mode loads the folder itself; "Last
   frame" exclusive~~ — fixed 2026-10-02 in the traj_convert upgrade (one frame
   selection for every mode, inclusive, folder PDBs joined in name order). ~~Join interleaves chunks A,B,A… and truncates to the
   shorter trajectory~~ — fixed 2026-10-02 in the traj_join upgrade (whole
   trajectories appended, whole-trajectory reversal, a mismatch raises). ~~FRET tab
   has no topology row, so a DCD cannot be opened;
   its dipole selectors overlap~~ — fixed 2026-10-02 in the traj_fret upgrade (a
   topology row on both hosts, DCD filter, cascading pickers in the emtk app). 6/9 energy potentials fail on a plain
   `Structure` (no `l_res`/`dist_ca`), Ramachandran returns 0, H-Bond is the
   default. `trajectory_data` docstrings say nm but data are Å, and
   `plugins/modelling/fret/core/trajectory.py:158` multiplies by 10
   (E ≈ 2e-5 where 0.97 is right; `rmsd_matrix` too). traj2fret `__main__` is
   Python 2.
8. **FRET lines:** CLI docstring's "R(G,1)" names error (use
   `distance.mean.0`); FD-Gaussian at σ=0 gives NaN; the plot's grey background
   leaves axis labels low-contrast.
9. **Synthetic Decay Generator:** unreachable from the GUI (`menu_hidden`, no
   hub); a Mode change re-creates the promoted Generate/Save/Fit row.
10. **Help-render guard:** `{src}` role cannot link a directory — link a file in it.

## Defects found by the screenshot and citation passes (2026-09-23, third round)

status: open

Each guide carries its own "Known defects" note. Fixed in the same round:
emtk error-bar updates (blank BVA plot) and markers-only curves joined by
black lines; Burst Selection file offsets past the second file; H2MM
accepting resolution −1; MFD Prepare RPC result unserializable; Spectra
Downloader menu entry opening nothing; acquisition SIMULATION/Simulation
mismatch; MFD reader `update_widgets`; seven tools not drawing shipped help
(new guard `test_shipped_help_is_drawn`).

Open, highest value first:

1. ~~**tttrlib ALEX-2CDE sign**~~ **Fixed 2026-09-24 in tttrlib `04d83cd29`**
   (eq. 12 verified against the paper; clean-burst median now ~1.5). ChiSurf
   sees it after the next tttrlib rebuild of the arm64/pixi env; ALEX-2CDE
   columns written before that are on the old ~100 scale.
2. **`Bursts.recurrence()` always raises** — `burst_analysis/api/workflow.py`
   ~1313 `select_bursts` builds its `AnalysisRequest` without the setup's
   detectors/windows, so the table has no per-detector counts (hit by two passes).
3. ~~**Burst Selection won't open on a fresh profile**~~ **Fixed:** the setup
   store creates the user row before the first save (`setup_store.save_setup_row`,
   `test/fio/test_setup_store_fresh_database.py`). Verified 2026-10-14 by opening
   the tool in a clean process on an empty `CHISURF_SETTINGS_DIR` holding a legacy
   `detector_setups.json` (`burst_selection/tests/test_fresh_profile_opens.py`);
   that run also found `load_setups` leaving the imported JSON behind, now removed.
4. ~~**PCH plugin fit unusable**~~ **Fixed 2026-10-11** (Poisson-weighted fit, one χ²
   definition; FIDA bounds on by default — see the 2026-10-11 QA entry at the top).
   `fida_pch` ignoring `profile`/`oversample` fixed 2026-10-14: both are passed to
   `tttrlib.fida_pch` (`test/models/test_fida.py`, mean ∝ ∫x w dx and tail aliasing).
5. ~~**Flow demo draws no arrows**~~ **No longer reproduces (2026-10-14 docs
   review):** the demo maps 25 of 25 tiles and `flow_tool.png` (guide 55) was
   re-captured from it.
6. **Acquisition**: routing-channel spinboxes never added to the dock (stay
   0–3) while the decay controller defaults to 8/9/10 → no decay at defaults;
   standalone window plot controllers overlap title bars.
7. **Trace Browser lists nothing for point measurements** —
   `_is_clsm_compatible` (trace_browser/__init__.py:1432) accepts
   intensity shape (1,0,0).
8. **Burst-selection tables**: Bursts/Histogram tabs and Fit GMM use only the
   visible window (8 of 1130 bursts); dT trace joins across gaps.
9. **Accurate FRET dye choice ignored** — `apply_dye_selection(self)` receives
   a value from the bound control and fails every commit.
10. **ndX bridges**: send menu discards the result (`send_menu.py:106`); FCS
    defaults use `ch1/ch2` where the correlator reads `chs_a/chs_b`
    (`server/burst_consumers.json:35`); PDA reads non-PTU files as PTU and
    reports success (`server/services/pda.py:42,122`); bare file names not
    resolved against the analysis folder (`burst_bridge.py:200`).
11. **BVA**: `concat_stores` fails on mixed float/empty rate columns; a
    second Run raises (`compute_bva` appends in place); static line not drawn
    on emtk.
12. **Spot Finder threshold is in image units** though three docstrings say
    otherwise; `camera_spots.json` ships 0.05 (every noise maximum).
13. **Förster calculator** offers only acceptors with an "absorption"
    spectrum (164/543 Chroma dyes carry excitation only); a cached R0
    silently overrides user Q_D/ε/n. Staging DB: ATTO-550 carries ATTO 565's
    data; the ATTO-TEC ATTO488 record is soft-deleted.
14. **Smaller**: MFD Prepare unreachable from any menu/hub; (`csc mfd-prepare
    fit` AttributeError and partial `streams=` IndexError fixed 2026-10-14);
    burst fusion writes an
    empty folder before validating; burst-FCS progress bar never closes; H2MM
    floor rates printed as measured; `fcs-convert` etc. HDF5 "compressed ~4×"
    wording (measured 2.8×); CLSM-Draw "&" mnemonic; ndX
    `DataSource(columns, frame)` gone, breaking make_screenshots'
    `_grab_ndx_gaussian_panel`.

## Two fitting tests red on 2026-09-17, in files other sessions changed that day

status: open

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

status: open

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

## `_flr_fret_calibration_parameters.phi_donor` is uncommitted

status: open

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

status: open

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

## `.pto` can compress its payloads; ChiSurf writes them raw

status: open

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

## A burst table's per-stream count *rates* are not proportional to its counts

status: open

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

status: open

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

## test_prd_mentions and test_plugin_help_guide_seam are red at HEAD for unrelated plugins (open) — both resolved 2026-09-03

status: open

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

## Six plugin-suite failures that predate the dependency work (open) — 4 of 6 fixed 2026-09-03

status: open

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

status: open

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

## `.native` calls outlive the backend they were written against

status: open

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

status: open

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

## The ray tracer draws a mesh contour as streaks (found 2026-08-31)

status: open

`isomesh` renders as a clean wireframe cage through the WebGPU path and as long
crossing bars through `ray`. Same scene, same commands:

```
molmap all, 6
isomesh m, molmap_6     # NO level -- see below
orient all
zoom all
ray out.png, 900, 650
```

This blocks regenerating `chimol_molmap.png` and `chimol_map_isomesh.png`, which
are chrome-free ray renders; the existing files are correct and were left alone.
(2026-10-14: `chimol_map_isomesh.png` is now made through the WebGPU path instead
— `png` on the offscreen `ChimolApp`, `docs/guides/screenshots/chimol_map_shot.py`
— which sidesteps this; `chimol_molmap.png` is still the old ray render.)

**Worth knowing whichever path you use:** give `isomesh` **no level**. A map
opens already contoured, and a level argument *appends* a second contour rather
than restyling the first — the solid surface the map opened with then hides the
mesh, and the figure looks like `isomesh` silently did nothing.

## `orient` with no target resolves nothing on a bare viewer

status: open

`Viewer.add_structure(..., name="148l")` does not take the name; the object is
auto-named (`obj2`). A bare `orient` / `zoom` then fails with *"orient: nothing
to orient"* and leaves the camera wherever it was — which reads as a badly
framed render rather than as an error, because the message goes to the error
callback a script usually discards. Name `all` explicitly.

# ~~H2MM's fallback engine is correct but 300x slower than the reference~~ — RESOLVED (2026-08-31)

Found immediately after fixing the `NameError` that stopped `_estep` running at
all (see `okf/log.md`, same date). With the fix, `test_ab_vs_h2mm_c.py` gets
*past* the correctness assertion —

```
assert mine.loglik == pytest.approx(ref.loglik, rel=1e-4, abs=1.0)   # passes
```

— and fails the one after it:

```
numba H2MM 307.55x the H2MM_C time/iter - performance regression
assert 307.54749331660156 < 1.5
```

**This is not a regression from that fix.** It is what retiring numba left
behind: `core/h2mm.py` is now interpreted Python running an `O(N·n²)` loop
photon by photon, and the guard was written when a JIT stood behind it. Before
the fix the same test failed earlier and louder, with a `NameError`.

**It does not affect normal use.** `core/engines.py` prefers the tttrlib C++
backend (`_use_tttrlib()`) and only falls back to this module, so the GUI, the
wizard and the export all take the compiled path. The slow path is what you get
when tttrlib is missing, when a caller reaches into `h2mm.fit_states` directly
(which is what the benchmark does), or when the tttrlib call raises and the
fallback catches it — and that last one is silent apart from a log line.

Two things are therefore stale rather than broken, and neither is fixed:

* the guard asserts a `< 1.5x` ratio that the architecture no longer promises
  for this module. Either it should compare the *tttrlib* path against the
  reference — which is the path users get — or it should be marked as measuring
  the fallback and given a realistic bound;
* the fallback is still called "the numba engine" in `engines.py`
  (`backend()` returns the string `'numba'`, and the fallback warning names it),
  which will mislead the next reader: there is no numba left in it.

**Resolved the same day, by deleting the fallback** (`T-20260831-02`). Neither
follow-up was needed in the end:

* the perf guard now benchmarks the engine users actually get, and **passes** —
  1.04× the reference on the 2-state case and **0.48×** on the 3-state one, so
  ChiSurf is *faster* than `H2MM_C` there. Both parametrisations had been red;
  they are green.
* nothing is called "the numba engine" any more because there is no second
  engine. `active_backend()` returns `'tttrlib'` or raises.

`core/h2mm.py` went 1210 → 376 lines, keeping only the data types
(`H2mmModel`, `BurstPhotons`, `prepare_bursts`, `factory_model`,
`simulate_bursts`). The whole H2MM + burst_gs suite went from 535 s to 138 s,
which is the same slow EM leaving the tests.

# Further tttrlib delegation — the five candidates, settled (2026-08-31)

The table below was published earlier the same day as **candidates, not
findings**: five unused tttrlib entry points sitting next to an in-tree module
that *might* implement the same thing. All five have now been settled by
importing and A/B-ing on real data. Three were false candidates — the symbol
name matched a subsystem and computed something else — which is exactly the
failure mode the original note warned about.

| tttrlib symbol | what it actually computes | verdict |
|---|---|---|
| `BurstML`, `BurstMLFitResult` | FRET_burstML (burstML; Gopich, Kim & Chung, *J. Chem. Phys.* 159(2), 2023): a **joint diffusion + kinetics + photon-counting** likelihood over burst photon sequences, 5·n parameters (`n0`, `tau_diff`, `k`, `f`, `E`, `bkg`), radial coordinate discretised and eigendecomposed per parameter set. | **false candidate.** `core/fluorescence/mle/` is a typed facade over `fit2x` (`DecayFit2`/`DecayFitProblem`) and carries no algorithm of its own; the nearest in-tree relative of `BurstML` is `burst/gopich_szabo.py`, which has no diffusion term. Nothing to delete — this is a *missing feature*, not a duplicate. |
| `BurstFeatureExtractor`, `BurstFeature` | Per burst `[start, stop, size, duration (s), rate (Hz)]`, per-channel photon counts, and uncorrected `E = A/(D+A)`. | **false candidate, but verified numerically.** On 293 bursts of `BH_SPC132.spc` it reproduces ChiSurf's `.bur` arithmetic exactly (size max\|Δ\| = 0, duration 1.8e-15 ms after the s→ms conversion). It is a strict *subset* — no per-detector first/last photon, no per-detector duration or mean macro/micro time, no per-window count rates, no corrected E/S (γ/α/β/δ) — and it only reads a `tttrlib.BurstFilter`, which ChiSurf never has: its boundaries come from eight searches, several of them in-tree (BOCPD, CUSUM, Kalman). Delegating five of ~40 columns would add a conversion path without removing an algorithm. |
| `DecayPhasor`, `StreamingPhasor` | Sine/cosine moments of a decay, normalised by its integral, with IRF calibration. | **duplicate — deleted.** The imaging phasor already delegated (`CLSMImage.get_phasor`) and `StreamingPhasor` was already live in the acquisition pipeline; the duplicate was the unreachable `core/fluorescence/tcspc/phasor.py`. See [FLIM and the phasor approach](imaging-flim-phasor-theory.md) for the measurement. |
| `maxent_invert` | Skilling–Bryan MEM: minimise `‖Ax − b‖² − ν²·S(x)` by an active-set bound-constrained QP inside a Newton outer iteration. | **duplicate — deleted.** `core/math/optimization/mem.py::maxent` had the same signature, no callers, and the **wrong sign** on the entropy gradient: it returned `chi2` as the objective but `grad_chi2 − ν²(1 + ln x)`, which minimises entropy instead of maximising it. On a 3-peak/30-node inversion its objective is worse at every ν, and at ν = 30 it drives S to 5.5e-6 (every component on the 1e-8 floor) where the compiled solve holds S = −87. tttrlib's own registry entry had already recorded `mem.py` as "not equivalent … which is why that was rejected as a reference". |
| `OptsCluster`, `ResultsCluster` | **Single-molecule localisation**: 2-D Gaussian PSF fitting (`fit2DGauss`, `maxNPeaks`, `elliptical_circular`), whose results carry `peak_x/y`, `sigma_x/y`, `background`, `chi2`, `imageID`, `pixelID`. | **false candidate**, as the earlier tracker already suspected. Nothing to do with `core/ml/cluster/`. |

Also settled while surveying, and *not* from the table:
`plugins/core/acq/tcspc_devices/simulation/core/algorithms.py` picked the
excitation focus with `elif <name> and hasattr(tttrlib.SimGrid, <ctor>)` ending
in `else: # gaussian3d (default / fallback)`, so a library missing
`gaussian_lorentzian` or `numeric_from_file` silently simulated a different
optical model. It now raises. And `core/ml/cluster/_hdbscan.py`
carried an in-tree `O(n²·d)` brute-force core distance and an `O(n²)` Prim MST
behind a `hasattr` probe on `tttrlib.mutual_reachability_mst`. They agreed
**bit for bit** (max\|Δ\| = 0 in core distance, in every MST edge weight and in the
edge set) on 500 and 2000 real photons from `BH_SPC132.spc` at `min_samples`
3/5/10, and were 700–3000× slower. Deleted; a missing kernel now raises.

Already delegating, listed so nobody re-checks: `DecayFitNExp` (tcspc models),
`StreamingCorrelator` (fcs), `GopichSzabo`, `HMM`, `TwoCDE`, `BVA`,
`tcspc_run_mem`, `HmmSurrogate`, `sim_occupation_fractions`, `SimEngine`,
`richardson_lucy_2d`, `PdaBurstLikelihood`.

**What is left from this survey.** Nothing to delete. One genuine *gap*:
`BurstML` implements a method ChiSurf does not have at all — freely-diffusing
burst analysis where diffusion through the focus, conformational kinetics and
photon counting are fitted jointly, without binning. `burst_gs` fits kinetics on
photon sequences but assumes the burst is the observation window and carries no
diffusion term, so the two are complementary rather than competing. The entry
point is `tttrlib.BurstML` (`set_burst_data(times_ms, colours, offsets)`, then
`fit(init, lower, upper, n_states, n_colours, jmax, qmax, t_th, n_th)`);
`examples/single_molecule/plot_burstml_two_state.py` upstream documents the
5·n parameter layout and simulates data the likelihood's own forward model
generated, which is the fixture a plugin would be built against.

**The method that worked**, and the traps it caught, are worth reusing:

- Run the A/B on a **real** file, not synthetic data (synthetic photons put 2CDE
  into its sentinel branch and proved nothing).
- Call it **the way callers call it** (passing `[]` for BVA's micro-time ranges
  made a correct path look like it returned only zeros).
- **Match the unit and index conventions before concluding anything.**
  `DecayPhasor` takes frequency in *cycles per micro-time channel*, not per
  nanosecond; passing the physical frequency makes it return `(≈0, ≈0)` and look
  like a different quantity entirely. `BurstFeatureExtractor` reports duration in
  seconds and rate in Hz where the `.bur` contract is ms and kHz. Both looked
  like disagreements at first and were unit mismatches.
- Report `max|Δ|`, never "they agree" — and when they differ, settle it against
  an **independent third** calculation rather than against either side. The
  MaxEnt verdict came from SciPy L-BFGS-B on the documented objective; the
  phasor verdict from writing the definition out as a weighted sum; the MST
  verdict from SciPy's `minimum_spanning_tree` over an explicit
  mutual-reachability matrix.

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

## Clicking empty space does not clear the selection (open)

status: open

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

status: open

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

status: open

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

## test_keyboard_layout's browser-host case fails on T-20260814-01's in-flight rewire (open)

status: open

**Found 2026-08-14, during the relocation's full-suite run.** The test builds
`object.__new__(Viewer)` and stubs `viewer.gui`; the half-finished
`hosts/web/page.py` on disk routes `key()` through `self.sink.on_key_press`
instead. Fails identically on the pre-move disk state — carried verbatim to
`~/dev/chimol` — so it is that ticket's to finish, not relocation fallout.
Full-suite tally after the relocation: 3625 passed, 41 skipped, and this one
failure.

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

## The whole chimol suite segfaults in one process; the files do not

status: open

**Found 2026-08-12.** `pytest chisurf/plugins/chimol/test` (3,496 tests) dies
around 16-17% with `Fatal Python error: Segmentation fault`. The dump says
**`Garbage-collecting`**, then `_mark_closed` in `hosts/qt/wgpu_view.py`, then
whatever was allocating when the collection ran -- twice in a row it was
`geometry/guide_frames.py:_flip_sweep` calling `.tolist()`, once under
`create`, once under `spectrum`, i.e. two different tests.

That is the same shape as the pyqtgraph teardown crash above and should be read
the same way: **the named caller is not the culprit.** `_mark_closed` is two
dict writes; it cannot fault. What faults is the C++ teardown that emitted
`destroyed` -- a `WgpuMolView` widget abandoned by an earlier test, collected at
an arbitrary later allocation, with a wgpu poller thread still running.

**It does not reproduce per file.** `test_demos.py` alone -- which contains the
test that was running -- is clean, so bisecting by the file named in the
traceback finds nothing. It needs a process that has already built and dropped
many viewers.

Not fixed. The fix is deterministic viewer teardown rather than leaving the
canvas to the collector; the `destroyed` connection in `wgpu_view.py` (whose
comment records two *earlier* shutdown crashes at the same seam) is where to
start. Until then, run chimol tests **per file or per directory**, which is what
the project asks for anyway on cost grounds.


### Open 2026-08-13 — chimol: `orthoscopic` is a setting nothing reads

Found while giving `reinitialize` a single push path for the display config.
`camera.orthoscopic` is a registered setting with a default, it appears in the
settings panel, `set orthoscopic, on` reports success and writes it — and
**nothing in the renderer ever reads it**. `CameraState._orthoscopic` is set
only from a restored view tuple, and no projection consults either. So the
control is fully wired at the settings end and connected to nothing at the
other.

It is deliberately **not** in `chimol/apply.py`'s `PUSHED_PATHS`: adding it
there would make a setting that does nothing look wired up, which is the
failure mode that module exists to end.

Closing it is a feature, not a fix — an orthographic projection matrix, plus
the two places that derive a distance from the field of view. Until then the
setting is honest only in that it changes nothing.

### Open 2026-08-13 — chimol: two chrome baseline PNGs are stale after the eye change

`test_chrome_painter::test_the_chrome_is_unchanged_by_the_painter_interface`
fails for the `panel` and `panel_and_sequence` states, and **only** those two —
the two that contain the object list. The object list's eye stopped being the
letter `o` and a hyphen and became a drawn pictogram, so those pixels legitimately
moved; the other three states (`command_line`, `menu_open`, `movie_transport`)
still match byte-for-byte, which is what says the change is the eye and nothing
else.

The fix is one command:

    QT_QPA_PLATFORM=offscreen python -m chisurf.plugins.chimol.test.chrome_baseline

It was **not** run here because every file in
`chimol/test/renders/chrome_baseline/` is already modified and staged in the
working tree by another agent instance's in-flight work. Re-capturing would
write my change into their staged files, and a PNG cannot be split into "my
hunks" the way a source file can. Whoever owns those staged captures should
re-run it; the images will then carry both changes, which is correct.

## flc_2d cannot delegate to tttrlib yet: importing it segfaults the widget tests

status: open

**Found 2026-08-11.** A delegation of `plugins/fcs/flc_2d/core.py` to
`fdc_scan_axis` / `fdc_scan_two_axes` is **numerically exact** — all 13 recorded
fixture cases reproduce bit-for-bit — and still cannot land, because merely
bringing `tttrlib` into that plugin's process segfaults its Qt widget tests.

Measured on `pytest chisurf/plugins/fcs/flc_2d/test/`, 8 runs each arm:

| `core.py` | crashes |
|---|---:|
| HEAD (numba, no tttrlib import) | **0 / 8** |
| delegated, `import tttrlib` *inside* the functions | **3 / 8** |
| delegated, `import tttrlib` at module level | **8 / 8** |

The ladder is the finding: the more certainly `tttrlib` is loaded before the Qt
widgets are built, the more certainly the process dies. With
`test_widgets.py` excluded, the delegated version is **5 / 5 clean**, so nothing
is wrong with the numbers or the kernels.

The fault is `SIGSEGV` inside **pytest-qt's `_process_events`**, after the test's
assertions have passed — i.e. at Qt event processing, not in any computation.

**The likely culprit is the environment, not either library.** The process
carries 121 extension modules including PyQt5 *and* IMP, and IMP is loaded from
`/Users/tpeulen/dev/imp/cmake-build-arm64/lib` (via `imp-local-build.pth`) — a
local build made against the **`arm64-imp`** environment while the tests run in
`arm64`. One crash trace showed `pytestqt` itself resolving from
`arm64-imp/lib/python3.12/site-packages`. Two Python/Qt stacks in one process is
a known way to get exactly this. A minimal `import tttrlib` → `QApplication` →
import the plugin does **not** crash (3/3), so it needs the full session.

**What to try next**, in order: rebuild IMP against `arm64` so a single stack is
loaded; then re-run the ladder above — if the delegated arm reaches 0/8, land the
delegation unchanged.

**The delegation is kept** at `scratchpad/core_delegated.py`. It is finished
work, not a sketch.

### On how this entry got written three times

It was first filed blaming the delegation (4 crashes vs 3 clean runs), then
**withdrawn** as pre-existing noise when the same tree at HEAD gave 139/138/0,
then re-established with 8-run arms showing 0/8 against 3/8. The withdrawal was
the wrong call and the first instinct was right.

The lesson is not "trust the first instinct" — it is that **a three-run and a
four-run arm cannot separate a 0% failure rate from a 40% one**, and both of the
first two conclusions were drawn from arms that small. The 139/138/0 that
triggered the withdrawal was a *different command* (it included two other test
files), so it was never evidence about this one. Match the arms before comparing
them.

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

status: open

**Found 2026-08-11**, from an observation by the tttrlib session porting these
kernels, then confirmed against the original the numerical computing environment.

`flc_2d` has two entry points that both produce a log-binned 2D-FDC matrix, and
they build the log axis from **different** `t_imax`:

- `create_2d_fdc_numba_int` (the single-lag builder) uses
  `t_imax = lint_imax * lint_bin_factor` — the micro-time span rounded *up* to a
  whole number of **linear** bins.
- `_fdc_scan_log_kernel` (the multi-lag scan) uses `t_imax = span + 1`.

Measured on the same stream, gate `[1, 40]`, 12 log bins: the two log matrices
are **identical at `lint_bin_factor = 1` and different at 2, 3 and 5**. The total
count is the same (6443 in every case) — the pairs are redistributed across
different log bins, not lost.

**Two consequences, both user-visible:**

1. **A linear-binning knob silently changes the log-binned result.**
   `api.two_d_fdc` derives `lint_bin_factor` from `max_bins`, so a user adjusting
   what looks like a display/resolution setting for the *linear* matrix moves the
   axis of the *log* matrix — which is the one the 2D-FLC lifetime inversion runs
   on. Recovered lifetimes shift and nothing warns.
2. **The scan deviates from the published method.**
   `junk/2D-FLC-code/MatlabCodes/TK_Create2DFDC_04.m` computes
   `t_Imax = lint_Imax * lint_BinFactor` and uses that same `t_Imax` for
   `Mat_2DFDC_logt`. So the *builder* is faithful to the reference and the *scan*
   is not. tttrlib's `fdc_scan_log` (PRD-036) followed the scan, so the C++
   inherits the deviation.

**Settled 2026-08-11 (user: "the numerical computing environment is the authoritative code, if
discrepancy the numerical computing environment wins, override chisurf, fix chisurf, stay close to the numerical computing environment").**
The scan kernel now takes `lint_bin_factor` (default 1, where the rule collapses
to `span + 1`, so no existing caller's numbers move) and derives `t_imax` the
reference's way, so the two entry points agree at every factor. Pinned by
`test_both_kernels_put_the_log_matrix_on_the_same_axis`.

Kept here rather than deleted because the *original* reasoning was that:
either the scan adopts the reference's coupling, or the builder drops it and the
reference's coupling is declared an artifact of its linear/log matrices sharing
one variable. Whoever decides should say which, in the tracker, before either
kernel is delegated — `fdc_scan_axis` (tttrlib, 2026-08-11) now takes a
caller-supplied tick array, so ChiSurf can pass whichever axis is chosen rather
than inheriting one.

**How to re-derive**: call both entry points on the same stream with
`lint_bin_factor` in `{1, 2, 3, 5}` and compare the log matrices. Equal at 1,
different above it.

### 🐛 BUG — the open question is closed; the scan is wrong, ruled 2026-08-11

Not "whoever decides should say which" any more. The user has ruled that the
**The numerical computing environment is authoritative**, so the coupling is the method and the *scan* is the
deviation: `_fdc_scan_log_kernel`'s unconditional `t_imax = span + 1` matches the
reference only at `lint_bin_factor = 1`. `TK_Create2DFDC_04.m:38-40`:

```matlab
t_Imax    = ceil((tMax-tMin)/tStep) + lint_BinFactor ;
lint_Imax = ceil(t_Imax / lint_BinFactor) ;
t_Imax    = lint_Imax * lint_BinFactor ;
Mat_2DFDC_logt = t_Imax .^ ([0:logt_Imax-1]'/(logt_Imax-1)) * tStep - tStep ;
```

**Fix the scan to derive the span this way.** tttrlib already does
(2026-08-11): `fdc_scan_log`/`fdc_log` take `lint_bin_factor`, defaulting to 1
where the rule collapses to `span + 1`, and `fdc_t_imax(span, factor)` exposes
the formula so a caller can build the identical axis for `fdc_scan_axis`.

**Fixed 2026-08-11** (`d9ef9bc32`): `_fdc_scan_log_kernel` takes
`lint_bin_factor` and derives `t_imax` the reference's way; the two entry points
now agree at every factor, pinned by
`test_both_kernels_put_the_log_matrix_on_the_same_axis`. **The simulation
evidence is still owed** — that requirement is right and is not met by the fix.

Moving the log axis moves the axis the lifetime inversion runs on, so "the
matrices now agree" is not sufficient — show that recovered lifetimes and the recovered relaxation rate
still match a simulation with a known answer, at `lint_bin_factor > 1` where the
axis actually moved. A fixture regenerated against the new axis will agree with
itself by construction and prove nothing about that.

One trap for the fixture work: the numerical computing environment keeps its log edges in floating point
and compares `(tauI*tStep) <= Mat_2DFDC_logt(T)`, while both ports round edges
to integer ticks. A single-pair disagreement at a bin boundary is that, not a
port error.

Recorded by the tttrlib session (`opus-5/ac9f6757`) on the user's ruling; the
code is owned by the ChiSurf session and has not been touched from here.

## The acquisition plot controllers paint over the window title with no host

status: open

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

status: open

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

status: open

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

## ChiMOL's WGSL backend silently ignores `px_mode`, and selection markers look wrong

status: open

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

status: open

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

status: open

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

status: open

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

status: open

Two performance reports, filed rather than fixed at the user's direction —
*"just note as issues and continue with migration"*. Neither is measured yet;
what follows is the starting point so the next session does not begin at zero.

### Density maps are slow

The instruction is explicit: **learn from the reference volume viewer how it does this.** That is
the right reference — the reference volume viewer's volume viewer is interactive on maps chimol
struggles with, and the techniques are documented rather than folklore. What to
look for, in the order they usually matter:

* **Multi-resolution / step.** the reference volume viewer draws a map at a *step* (2, 4, …) and
  re-contours at full resolution only when asked. chimol has
  `stride_for_limit()` for the point cloud but the **isosurface contours the
  full grid every time** — a 180³ map is 5.8 M cells per level per rebuild.
* **Region cropping.** the reference volume viewer contours a sub-box, not the whole map.
* **Caching the surface per (level, step)** so re-showing a level is free —
  chimol re-runs marching cubes.
* Its `Volume`/`GridData` split is worth reading directly: the data source, the
  region, and the rendering settings are three separate objects, which is what
  makes "re-contour at a different step" cheap to express.

The contour **drag** is already fixed (0 rebuilds while dragging, 1 on release,
see PRD-101 req. 2); this is about the rebuilds themselves.

### The NPC takes forever to load — a regression

Reported as a regression, so the suspects are recent work, and the most likely
are **mine, from 2026-08-11**:

1. **Per-chain sequence rows.** `_sequence_rows_for_object` splits the strip by
   chain in Python, walking every residue and building per-row lists. The NPC
   is an integrative model with a very large number of chains, so this went
   from one row to hundreds, each with its own list comprehension over residues
   — and it runs inside `sync_internal_gui`, which is called often.
2. **`MolView._atom_residue_indices`.** Added for the cross-chain fix. It is
   O(n log n) over *every atom* and is recomputed on **every call** —
   selection markers, every pick, every highlight refresh. On a bead model with
   hundreds of thousands of particles that is a per-click cost that did not
   exist before. It should be cached per object and invalidated on structure
   change; the state fields are already the place for it.
3. Less likely but cheap to rule out: the measurement rows now walk
   `viewer._measurements` on every `sync_internal_gui`.

**Measure before changing anything** — time a load of the `npc_integrative`
demo against the commit before 2026-08-11, and profile `sync_internal_gui`
separately from the structure read. The demo exists precisely so this is one
command.

### Resolved 2026-08-12 — and none of the three suspects above was the cause

Measured, as the entry above insisted. The `npc_integrative` demo took
**113.2 s** end to end on an Apple M1 Pro (offscreen WebGPU/Metal, 234,184
beads). It now takes **9.3 s** — **12.1x** — and the three suspects listed above
were not involved. They may still be worth fixing on their own merits; they were
not what made the demo slow. This is the entry's own advice paying off, and the
reason to leave the wrong guesses in place above rather than quietly deleting
them.

What it actually was, in order of size:

1. **`MolView.get_atom_sphere_data` was quadratic** — 88.7 s of self time across
   three calls. For each atom it ran `np.where(self._residue_ids == rid)` over
   the *whole* residue array to find its colour: 234,184 x 234,184 comparisons,
   5.5e10 of them. Replaced by a stable `argsort` plus `searchsorted`, which is
   the same answer — the stable sort is what makes the leftmost slot of a run of
   equal ids the *first* match the loop took — in N log N. Verified identical
   over 380 randomised trials covering duplicate ids, gaps, unmatched ids,
   unsorted input and string ids.
2. **Ambient occlusion recomputed on a colour change** — 4.7 s. Occlusion is a
   function of geometry alone, and `spectrum molecule` changes only colours, but
   the neighbour search ran again with the same points and the same radius.
   Memoised on a hash of the coordinates in the one place occlusion is already
   gated. Results are handed out read-only: a caller shading one in place would
   poison every later hit, and that is a bug found days later in a colour.
3. **Beads built one row at a time** — 2.7 s of `atom_row`, once per bead, each
   allocating its own one-element structured array. The vectorised builder
   already existed (`make_bead_rows`, written for the RMF reader); the mmCIF
   reader simply was not using it. Verified identical on all twelve fields of
   `ATOM_DTYPE` over 200 randomised trials.

The pattern in all three is the same and worth naming: **none was an algorithm
anyone chose**. Each was a per-item Python loop that was correct and
unremarkable at a few thousand atoms and became the whole runtime at a few
hundred thousand. The remaining 9.3 s is dominated by one genuine neighbour
search (~3.0 s) that now runs once.

Reproduce with the profile harness described in
[chimol-viewport-ui](../plugins/chimol-viewport-ui.md).

### Open, in imp-tricks — the in-tree Martini table is not Martini 3

Found 2026-08-12 while assessing imp-tricks' Martini support for
[PRD-102](../prds/prd-102.md). Not fixed here because it lives in imp-tricks and
that work is scoped as research; recorded so it is not rediscovered.

* `MartiniParticle._size_nm` returns one sigma per size-class prefix. The shipped
  Apache-2.0 `martini_v3.0.0.itp` has several per class — regular beads take
  0.47 **and 0.50** (divalent ions), and tiny beads take **fourteen** distinct
  values from 0.34 to 0.438. Read the matrix; do not assume one sigma per class.
* `_well_depth` is a five-value lookup on a bead's first letter, collapsing all
  of P1…P6 to 4.0 kJ/mol. The real matrix has thousands of distinct epsilon
  values. As written this is a different force field wearing Martini's name.
* Synthesised missing-residue beads hardcode mass 72.0 regardless of bead size;
  the real masses are 72 / 54 / 36 for regular / small / tiny.
* A vendored `Martini3-IDP-parameters` directory carries **no license**. It is
  Martini3-IDP ([10.1038/s41467-025-58199-2](https://doi.org/10.1038/s41467-025-58199-2));
  resolve the license before anything ships with it.

Consequence for users: a Martini-shaped model here is a candidate for simulation
only through an exported GROMACS topology, never through the in-tree scoring.

### Open 2026-08-12 — chimol: the frame is 94 % chrome, not molecule

Measured on the same M1 Pro, same NPC, offscreen WebGPU/Metal, once the load
costs above were fixed. Frame time went **45.7 ms -> 36.9 ms** (22 -> 27 fps)
by caching the sequence gradient, and the profile then says plainly where the
rest is:

* `_chrome_quads` is **37.8 ms of a 41 ms frame**. It rebuilds **~2,800 quads
  and ~330 text runs from scratch every frame**, in Python.
* The molecule itself barely appears in the profile. It is built once and drawn
  by the GPU; drawing 234,184 beads is not what costs.

So "chimol's UI is slow" and "the NPC demo is slow to interact with" are the
same defect, and it is **not** a rendering-scale problem. The chrome is
immediate-mode — every panel, row and glyph re-emitted per frame — and the
sequence strip of an integrative model with hundreds of chains is thousands of
cells wide.

The fix is a dirty-flag cache on the chrome quad buffer: the chrome changes on
hover, focus and state, not on camera motion, and camera motion is when frames
matter. **Not done here** because `internal_gui.py` and `emtk/*` are
being actively edited by another agent (+2,496 uncommitted lines, and the chrome
baseline PNGs themselves are modified), so it would collide.

Note for whoever picks it up: `test_chrome_painter.py`'s five baseline
comparisons are **currently failing in the working tree** for that same
in-flight reason, so they cannot be used as a regression check until that work
lands. Confirmed not caused by the colour caching above —
`_build_sequence_gradient_colors` is called **zero** times during those tests.

One caching trap, already paid for once: the gradient cache first handed out its
array **read-only**, to stop a caller recolouring the shared copy. That is the
right instinct and it immediately found two real in-place writers (`spectrum`,
and the per-atom sort path) — but as a shipped behaviour it turns aliasing into
`assignment destination is read-only` raised from inside a command that did
nothing wrong. It now returns a copy, which is one memcpy against rebuilding the
ramp. The separate defensive copy added in `_recompute_colors_per_ca` is worth
keeping regardless: it wrote overrides in place into whatever array the colour
mode returned.

### Corrected and advanced 2026-08-12 — the chrome numbers, measured without a profiler

The entry above put `_chrome_quads` at 37.8 ms of a 41 ms frame. Those figures
came from `cProfile`, which inflates Python-heavy code badly — 33,876 `_quad`
calls a frame is exactly the shape it mis-measures. **The conclusion survived;
the numbers did not.** Timed directly, with no profiler:

| | before | after |
|---|---|---|
| `_draw` (no readback) | 26.0 ms | **17.0 ms** |
| `_chrome_quads` | 25.2 ms | 16.4 ms |
| `refresh_gui_state` | 10.6 ms | **3.1 ms** |
| `draw_frame` (offscreen) | 36.1 ms | 31.1 ms |

So the chrome really is ~97 % of the render, and the molecule really is about
1 ms — an independent measurement of 234,184 impostors on this M1 puts them at
0.94 ms, which agrees.

**Two measurement traps here, both of which cost time and both of which look
like a result:**

1. **`draw_frame` on the offscreen canvas includes a GPU-to-CPU readback** —
   about 10 ms of the 36. That is an artifact of measuring headlessly and is
   not paid by a real window. Time `_draw` for the render.
2. **Hiding the chrome to see what it costs does not work.** Setting
   `gui.visible = False` and `gui.sequence_visible = False` changed the frame
   time by nothing, which reads as "the chrome is free" and is wrong:
   `refresh_gui_state` re-asserts both flags from the viewer **every frame**.
   That is the same per-frame clobber that has bitten `info_visible`,
   `info_text` and `selecting`. Measure the function, not the flag.

**Fixed:** `refresh_gui_state` was hashing the per-residue colour array with
**blake2b, on every frame** -- 234,184 x 4 float64 is 7.5 MB, and it measured
**9.9 ms**, more than building every quad in the chrome and ten times the cost
of drawing the beads the colours describe. The cost is the algorithm, not the
size: a cryptographic hash runs near 1 GB/s where a NumPy reduction runs at
memory bandwidth. Nothing there needs collision resistance against an
adversary — it needs to notice that a colour command changed the colours. It is
now a handful of reductions (total, three strided totals, one position-weighted
total over a subsample) at **0.29 ms, a 34x saving**, verified to detect
**400/400** single- and triple-residue recolours and to detect a reordering.
The honest limit is written at the function: an array permuted so that all five
reductions are preserved would be reported unchanged. No colour command does
that.

**Still open, and now the whole of it:** the remaining 16.4 ms is building
~2,800 quads and ~330 text runs from scratch every frame. It wants a dirty-flag
cache on the chrome vertex buffer — the chrome changes on hover, focus and
state, not on camera motion, and camera motion is when frames matter. Not done
here because `internal_gui.py` and `emtk/*` are under active edit by
another agent.

### 2026-08-12 — the chimol suite's exit code lies, and four tests are stale

A full run: **3360 passed, 25 failed, 1 error, exit 134**. Every part of that
sentence needs qualifying, which is the point of this entry.

**The exit code was a teardown crash, not a test failure.** `WgpuRenderer`
captured its instance dict as a **keyword-only default**
(`def _mark_closed(*_args, _d=self.__dict__)`) on a `destroyed` slot. That works
until interpreter shutdown, when `__kwdefaults__` may already be torn down; the
slot then raises *"missing 1 required keyword-only argument: `_d`"* from inside
Qt's signal, which becomes **SIGABRT after every test has already passed**.
Fixed here by capturing in a closure cell, which cannot be stripped and keeps
the property that motivated the default — it captures the `__dict__`, not
`self`.

**A second teardown crash remains: SIGSEGV (exit 139)** when several
wgpu-using test files run in one process. It also happens after the tests
themselves have finished, and it truncates pytest's summary, so a run can look
like it ended mid-test when it did not. Not diagnosed. **Read the summary line
from the log rather than trusting the exit code**, and re-run a suspicious file
on its own.

**Two of the 25 failures were pollution, not failures.** `test_create_extract`
and `test_config_and_ss` fail in a full run and **pass in isolation** — this
suite has known global-state leakage. Always confirm a failure alone before
believing it.

**Seventeen belong to another agent's in-flight work**, not to any change:
`test_display_config_prompt` (12) — `settings_window.py` is staged as *deleted*
while still present in the tree, mid-refactor; and `test_chrome_painter` (5) —
the chrome baseline PNGs are themselves modified in the working tree.

**Four are genuinely stale tests** describing behaviour that has deliberately
changed, and each should be updated by whoever owns the change:

* `test_camera_framing::test_a_widget_that_was_never_laid_out_frames_square`
  asserts a degenerate viewport by sizing the window to the *panel column* width
  and expecting almost no scene. The object list is a **floating window now, not
  a docked column**, so `scene_width` correctly returns the full width (221, not
  &lt;16). The guard it protects is still worth testing; the way it builds the
  degenerate case is not.
* `test_demos` (2) — the demo menu comes back empty. `demo_catalog.py` is
  untracked in-flight work.
* `test_surface_splat` — expects `splat` and gets `fast`; the default in the
  untracked `surface_quality.py` changed.

### Resolved 2026-09-03 — the SQLite databases named `<sqlite3.Connection object at 0x…>`

The call site stayed unconfirmed, but the mechanism is now pinned and guarded
in mmfdb itself. `MFDatabase.__init__` forwards `db_path` to
`parse_database_target`, whose old `raw = str(location)` accepted anything — a
`Connection` passed positionally became the string
`"<sqlite3.Connection object at 0x…>"`, matched "no `://`", and was treated as
a SQLite *path*. `connect()` then created that file and `_initialize_schema()`
bootstrapped the full mmfdb schema into it — which is why the strays were
~1 MB of fresh-schema databases (77 tables, the 226-row vocabulary) rather
than empty files. The one zero-byte stray is the other shape: a bare
`sqlite3.connect(<repr>)` read, of the kind `local_admin_status` in the
mmfdb-admin GUI does — a SELECT over `sqlite_master` creates the file and
leaves it empty.

Fix (mmfdb `repository.py` + `store/sql_backend.py`): both entry points now
raise `TypeError` for a non-str/non-PathLike location, with a message that
says to pass an open connection as `connection=` instead.
`local_admin_status` validates its argument too. A regression test
(`tests/test_sql_backends.py::test_a_connection_as_path_is_rejected_and_never_creates_a_file`)
asserts the raise *and* that no file appears in the working directory. The
strays themselves, with their `-wal`/`-shm` sidecars, are deleted; the
`.gitignore` carries a `<sqlite3.Connection object at 0x*` pattern so any
regression is visible rather than silent.

Found 2026-08-12 while clearing the repository root for a full commit. Five
untracked files sit there with names like
``<sqlite3.Connection object at 0x157baf790>``, and `xxd` says each really is a
database: they begin `SQLite format 3`.

So the cause is unambiguous even though the call site is not: **something passes
a `Connection` where `sqlite3.connect()` expects a path**. `connect()` stringifies
its argument, and the repr of a Connection is a valid filename, so instead of
raising it silently creates a *new, empty* database named after the object's
memory address. Nothing fails, nothing is logged, and the real database is never
touched -- which is why five of them accumulated without anyone noticing.

The shape to look for is a helper that accepts "a path **or** a connection" and
forwards it to `connect()` on the path branch without checking which it got.
`chisurf/plugins/spectra_downloader/download/` has two functions taking a bare
`db` argument and two that call `sqlite3.connect(<arg>)` directly, which is the
most likely neighbourhood, but this was **not** confirmed -- do not treat that as
the answer.

Worth fixing rather than deleting the files: a `connect()` that quietly makes an
empty database is a data-loss shape. Any write that went to one of these went
nowhere.

**Also left in the repository root, deliberately uncommitted:** `MARK.txt` (a
DataCurve debug dump), `_smoke_nb_tmp.py`, a **zero-byte** `elements.py`,
`chisurf_project.csp`, `simulation_output_20260811_051840/`, `demo/` (2.8 MB of
`.ptu`), and about 2.8 MB of loose PNGs from surface and GUI work -- including
`200.png`, which is the artefact of the `ray 200, 150` filename bug fixed today.
None of it is source; all of it is safe to delete, and that is the user's call
rather than an agent's.

### Resolved 2026-08-12 — the chrome is cached between frames

The entry above left "the remaining 16.4 ms is building ~2,800 quads and ~330
text runs from scratch every frame" as the whole of the problem, and named the
fix: a dirty-flag cache, because the chrome changes on hover, focus and state
and **not** on camera motion, which is the only time anyone watches the frame
rate. Done.

Measured on the same M1 Pro, same 234,184-bead nuclear pore:

| | before | after |
|---|---|---|
| `_draw` | 14.97 ms | **4.50 ms** |
| `_chrome_quads` | 13.71 ms | **2.62 ms** |
| `refresh_gui_state` (inside it) | 2.40 ms | 2.50 ms |

**3.3x**, and the remaining chrome cost is almost entirely `refresh_gui_state`,
which is now the next thing worth attacking: it re-derives the per-residue
colours every frame through `get_residue_colors`, which is 2.2 ms of the 2.5.

Two smaller wins landed with it: `QuadPainter.vertices` uses `np.fromiter` with
an exact count rather than `np.asarray` (4.1 ms to 2.9 ms on a chrome frame, for
identical output), and an `array("f")` accumulator was **tried and rejected** --
it is 1.7x *slower* than a list, because per-element conversion on every
`extend` costs more than one batch conversion at the end. Worth recording so
nobody tries it twice.

**The cache's one failure mode is silent**, so it is guarded by
`test_chrome_cache.py`, which compares the cached path against a freshly emitted
build after each of twenty-two real interactions. Written first, it immediately
caught two genuine omissions from the fingerprint:

* `SequenceRow.selected` -- the strip highlights the selection, and the set is
  mutated **in place** in three separate places, so neither the row's identity
  nor the list's length notices a change;
* the **command-line feedback log** -- every command appends a line that is
  drawn as text. `select everything` moved exactly nine quads while the rows,
  the sequences and the windows were all unchanged, which is what pointed at it.

Method worth reusing: when the differential test failed, the control was to run
the same sweep with the cache *disabled*. That showed 52/54 rather than 42/54,
and the two remaining mismatches were the progress overlay, which animates and
counts seconds and so differs between any two paints. Without that control the
animation would have looked like a cache bug.

A selection larger than `InternalGui.SELECTION_HASH_MAX` (4096) deliberately
never compares equal, so the frame rebuilds -- hashing 234,184 selected residues
would cost more than the paint it saves, and rebuilding is exactly the behaviour
that was there before.

### Rejected twice — sharing the sequence gradient read-only

The next 1.3 ms after the chrome cache is a single `ndarray.copy()`:
`_build_sequence_gradient_colors` hands out a copy of its cached ramp, which on
an integrative model is 234,184 x 4 float64 -- 7.5 MB -- copied on every frame,
because the sequence strip re-reads the colours every frame.

Sharing it read-only instead has now been tried **twice**, and the second
attempt is the one worth recording. By then the one known mutator had been
fixed: `_recompute_colors_per_ca` takes an explicit writable copy before
applying per-residue overrides in place. It still failed, and not narrowly --
**50 failures in the object-menu suite alone**, plus `spectrum`, the per-atom
sort, colour-by-element and camera persistence.

The conclusion is not "add another copy at the next mutator". It is that
`_colors_per_ca` is written in place from *many* places, and the copy is not
defensive against a hypothetical caller — it is a copy the code needs. Anyone
tempted a third time: the saving is 1.3 ms, and the failure mode is a command
raising *"assignment destination is read-only"* from a call site that has done
nothing wrong.

The real fix, if this 2.5 ms is ever worth attacking, is upstream of the copy:
`refresh_gui_state` calls `get_residue_colors` on every frame purely to notice
that the colours changed, and the colours change only when a command changes
them. A change signal on the viewer would remove the call, the copy and the
signature together. That is a larger change than it sounds, because there is no
one place a colour changes -- which is exactly why the per-frame re-read exists.

### Rejected — memoising `_recompute_colors_per_ca`

The second attempt on the same 2 ms, and it failed the same way as the first.

`get_residue_colors` is called on **every frame** by the sequence strip -- that
is how a `spectrum` or a `color` reaches the strip, there being no signal to
listen to -- and it recomputes the whole per-residue colour array each time. The
obvious fix is to skip the recomputation when nothing it reads has changed, with
a key over the colour mode, the residue names, the chains, the atoms, the base
colour, the per-residue override and the per-atom projection (`_ca_rgba`, hoisted
above the key precisely so it would be covered).

Result: **152 failures in the object-menu suite**, plus spectrum, the per-atom
sort, colour-by-element and the appearance suite. Reverted; `view.py` is
byte-identical to before and all 272 object-menu tests pass again.

The lesson is now well evidenced from two directions -- the read-only attempt
and this one. **The colour pipeline is mutated in place from many places that a
key over its declared inputs does not see.** Any further attempt at this level
is likely to fail the same way.

If the 2 ms is ever worth having, the change is structural rather than another
cache: give the viewer an explicit **colour revision** bumped by the commands
that change colours, and have `refresh_gui_state` consult that instead of
re-deriving the array to notice. That is a real refactor -- there is no one
place a colour changes today, which is exactly why the per-frame re-read exists
-- and it should be done deliberately, not smuggled in behind a memo.

For scale: after the chrome cache and the frame-rate fix, `_draw` on the
234,184-bead nuclear pore is **6.7 ms** with the developer instruments on. This
2 ms is the last large CPU item, and it is guarded by a suite that catches every
attempt at it -- which is the system working.

## The OpenGL point glyph renders at half the size it is asked for

status: open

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

status: open

**2026-08-10.** `pytest test/gui` dies with `Bus error: 10` (exit 138) at around
44 %, just after `test_language_selector`, and reports ~22 failures before it
does. Almost none of that is real:

- **The failures are mostly cross-test contamination.** Two of three sampled
  failures (`test_dialogs_and_progress::test_confirm_declines_by_default`,
  `settings/test_log_filter::test_log_list_widget_uses_multiple_columns`) **pass
  when run on their own**. Judge a `test/gui` failure by re-running that test
  alone before believing it.
- **The one real failure sampled** is `ParseFCSModel object has no attribute
  'get_plot_reference_modes'` (raised from `chisurf/core/base.py`), i.e. an FCS
  model/plot-reference API mismatch — not a GUI defect.
- **A second, separate crash** appears when several plugin suites are combined in
  one process: `chisurf/plugins/{tttr,pch,core/project_browser,burst/...}` plus
  the dock suites run to ~89 % **with zero failures** and then take
  `Segmentation fault: 11` in teardown. Split into two invocations, the same
  tests are 146 + 254 passed. Same shape as the `fret_trajectory` entry below.

So a red `test/gui` is not evidence that a change broke something. Until the
contamination and the two crashes are fixed, verify a GUI change by running the
suites that cover it, individually, and say which ones.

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

## Superseded first diagnosis, and the other two settings

status: open

**2026-08-10.** Found while capturing the OpenGL render baselines before the
WebGPU port ([chimol-web](/plugins/chimol-web.md)). All three were measured with
matched A/B pairs that differ by one setting, not read off the source.

**1. `occlusion.enabled` is inverted.** The only gate is
`chimol/renderer/view.py:5441`:

```python
if not bool((_DISPLAY_CONFIG.get("occlusion") or {}).get("enabled", True)):
    occ_ca = _estimate_ambient_occlusion(...)
```

so ambient occlusion is computed when occlusion is switched **off**. Measured on
148L cartoon against a plain control: `enabled=on` is **0.00 %** different from
no-AO-at-all, `enabled=off` is **9.35 %** different with a max channel delta of
188. Turning the feature on turns it off.

The same line is the only gate in the file: the other three
`_estimate_ambient_occlusion` call sites (`view.py:5785, 6265, 7817`) are
**ungated entirely**, so sticks/surface/bead AO ignores the setting in both
directions. Fixing the `not` alone would therefore change cartoon only and leave
the setting still lying about the other three.

**Not fixed in the same change deliberately**: the fix changes what the renderer
draws, and it would invalidate the GL baselines being captured in that very
change — the baselines have to record what ships today, or the WebGPU port has
nothing to be compared against. It wants its own before/after pair.

**2. `sticks.ambient_occlusion` gates nothing.** It is registered, reachable via
`set sticks.ambient_occlusion, on`, and stores a value that no code reads — the
real key is `occlusion.enabled`. Measured: **0 pixels** change. Another instance
of "the setting is registered" and "the setting works" being different claims.

**3. `balls.impostor_min_atoms` does not apply to atomic spheres.** Not a defect —
`view.py:6026` reads it from `balls_cfg` and the docstring says *beads* — but it
means `show spheres` on a PDB never takes the point-sprite impostor path, so a
baseline for that path needs a bead/integrative model. Recorded because two
sphere scenes captured with `balls.impostor_min_atoms` at 100000 and at 10 came
out **bit-identical**, which looks like a broken setting until you find the
docstring.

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

## structure: `ProteinCentroid` cannot coarse-grain nucleic acids

status: open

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

status: open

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

status: open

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

## Burst Selection's progress bar cannot advance within a single large file

status: open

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

## img_flow: the demo PTU is one frame short of what it simulates

status: open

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

status: open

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

## acquisition: the SPC-130 record decoder exists twice, because the library exposes its own only behind a file reader

status: open

**2026-08-06.** `_process_bh_spc_records_numba` in
`chisurf/plugins/core/acq/gui/tool.py` is a hand-maintained numba copy of the
simulation library's `RecordProcessor<BH_RECORD_TYPE_SPC130>`, and its own
docstring says so. Asked "why is this here at all, it should be the library":
because the acquisition path decodes records arriving **from the card, in
memory**, and the library's Python surface offers no "decode this buffer" entry
point — only `TTTR(filename)`, plus `append_events`, which takes events that are
already decoded. The duplication is forced by that gap, not chosen.

**It has not drifted.** Measured against `m000.spc` (SPC-130, 174 438 events):
same event count, and macro times, micro times and routing channels identical
over the whole file. Pinned now by
`chisurf/plugins/core/acq/test/test_spc_record_decoder.py`, which reads a real
`.spc` both ways — a copy of a decoder with nothing holding it to the original
is how the two come to disagree about an overflow run or a gap flag on
somebody's data months later, with no error anywhere.

**The fix is an in-memory record decoder in the library's Python surface**, and
it is now specified there as the library's PRD-021 — "decode this buffer" with
the decoder state carried across chunks, ranged and streaming reads for all
fourteen container types, and the whole `.set` sidecar in every binding. **Two
deletions here are that PRD's definition of done**, and neither can happen
before it lands or acquisition stops working:

* `_process_bh_spc_records_numba` and its pinning test;
* `bh_spc/reader.py`, once the sidecar parser is in the library.

**The sidecar is the second half, and it is the same story.** `bh_spc/reader.py`
parses the `#PR`/`#SP` hardware-parameter blocks of a `.set` file for the
card-setup dialog. The library reads `.set` sidecars too (`read_bh_set_file`),
but only the five imaging tags a photon reader needs — `SP_IMG_X`, `SP_IMG_Y`,
`SP_PIX_CLK`, `SP_TAC_R`, `SP_ADC_RE` — and that function is **not exposed in
any binding**. Measured on two real sidecars, that is **5 of 115** parameters
and **5 of 121**: the same file is parsed twice by two implementations, each
ignoring what the other wants. Neither is wrong; the split is.

**The copy is not a performance workaround, which is the thing most likely to be
assumed.** Reading and decoding 299 999 records from a file through the library
costs 1.50 ms (200 M records/s); the numba copy decodes the same records,
already in memory, in 0.66 ms (457 M records/s). Different work — one includes
the file read — and both far faster than anything downstream needs. The copy
exists because there is no entry point.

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

## imaging: a 30-frame acquisition reconstructs as 29, and the flags that would fix it do not reach the reconstruction

status: open

**2026-08-06.** Found by rebuilding the simulation library from source (the
environment carried a build predating its 2026-08-05 CLSM fix, so this is
invisible until someone rebuilds). `chisurf/plugins/microscopy/img_flow/test/
test_img_flow.py::test_the_demo_is_a_readable_ptu_whose_flow_comes_back` fails
on `assert stack.data.shape[0] == 30` with **29** — one full frame of a
30-frame scan is gone.

**The file is not at fault, and the edge arithmetic is right.** The demo writes
30 frame markers and the last one is followed by a complete frame: 64 line-start
and 64 line-stop markers. Called directly, the edge finder answers correctly —

```
get_frame_edges(tttr, 0, -1, [4], 1, 0, skip_before, skip_after, 1, -1)
  skip_before=True  skip_after=False -> 31 edges = 30 frames   <- correct
  skip_before=True  skip_after=True  -> 30 edges = 29 frames
  skip_before=False skip_after=False -> 32 edges = 31 frames   (leading stub)
```

and `create_frames` makes `len(edges) - 1` frames, which is the right rule.

**What is wrong is one layer up.** Constructing `CLSMImage` with those flags
gives **29 frames for both values of `skip_before_first_frame_marker`** and 28
for both values of `skip_after_last_frame_marker` — i.e. the count moves with one
flag and not the other, and is one lower than the edge list implies in every
combination. The flags are not reaching the reconstruction the edge finder sees.
Reproduce with:

```python
from chisurf.plugins.microscopy.img_flow.demo import create_demo
create_demo(path, n_frames=30)
tttrlib.CLSMImage(tttrlib.TTTR(str(path)), marker_frame_start=[4],
                  marker_line_start=1, marker_line_stop=2, marker_event_type=1,
                  skip_before_first_frame_marker=..., channels=[0], fill=True)
```

**Trap in re-deriving it**: the demo's frame marker is routing channel **4**, not
3 — PTU writes markers as bit positions, so the value in the file and the value
in the docs differ. Passing `[3]` finds no frame markers at all and
`get_frame_edges` returns an empty list, which looks like a different bug.

Not fixed here because it belongs in the imaging module of the companion library
and has nothing to do with the table work that surfaced it. The test is left
**red rather than xfailed**: this is silent data loss — the frame simply is not
there, and the array shape is the only thing that says so.

## PDA: the dynamic two-state fit lands just past its convergence threshold

status: open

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

status: open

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

status: open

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

## ndX: the mask event filter reads a deleted check box during start-up (2026-08-06)

status: open

`MaskDrawingIntegration.eventFilter` (`utils/mask_drawing_integration.py:427`)
asks `plot_control.mask_widget.is_drawing_enabled()` on every event it sees,
including one `Enter` on the plot canvas raised while the window is still being
built. At that moment `MaskDrawingWidget.enable_drawing_checkbox` holds a wrapped
object that has been deleted, and the `except (RuntimeError, AttributeError)`
around it logs

```
WARNING - Error checking drawing enabled state:
          wrapped C/C++ object of type QCheckBox has been deleted
```

and returns `False`. By the time construction finishes the reference is valid
again and points at the live check box, so the visible effect is limited to that
one event being treated as "drawing off" — which it is anyway, since drawing
starts disabled. What is *not* known is which object is deleted: only one
`SurfacePlotWidget` is ever constructed, and the check box the control holds at
the end is alive and is the same object the mask widget references.

**Measured, not assumed: this is not from the AutoForm panel work.** It
reproduces on a pristine `HEAD` checkout of the module — copy the tree, restore
every modified file with `git show HEAD:<path>`, put the copy first on
`PYTHONPATH` and build an `NDXplorer`; the warning appears exactly once there
too. It also appears with both AutoForm panel builders monkey-patched to no-ops,
which is what rules out the panels rather than the check box that replaced the
checkable group box.

The fix is to look the check box up by `objectName` at call time rather than
hold a reference across construction, or to install the event filter after the
window is built. Both are changes to the mask subsystem, which is why neither
was made while wrapping the panels.

## okf: the update log is ~40 % duplicated entries (2026-08-06)

status: open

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

status: open

**2026-08-06.** `pytest chisurf/plugins/traj/fret_trajectory/` reports
`11 passed  [100%]` and then dies with `Fatal Python error: Bus error` (sometimes
`Segmentation fault`) during interpreter shutdown. Every test passes; the process
exit code does not, so CI reads it as a failure.

**Pre-existing, and measured as such.** It is tempting to blame the DCD port,
because the port is what made the four previously-`ValueError`-ing tests run at
all. It is not the cause: a detached worktree at the pre-port commit crashes the
same way. To re-derive it —

```bash
git worktree add --detach /tmp/wt <pre-port-sha>
cd /tmp/wt && export PYTHONPATH="$PWD:$REPO/modules/mmfdb/src:$REPO/modules/chinet:$REPO/modules/imp-tricks/src"
QT_QPA_PLATFORM=offscreen python -m pytest -q chisurf/plugins/traj/fret_trajectory/
```

**The traps in measuring it.** Both nearly sent me after the wrong thing:

- **`grep`ing for `failed` finds nothing.** The crash prints no pytest summary
  at all — the process is gone before one is written. Match on `Bus error` /
  `Segmentation fault`, or a green-looking run will read as a clean one.
- **It does not reproduce from a plain script.** A QApplication, four
  `Structure2Transfer` widgets and three model loads exit 0. It needs the
  pytest-qt fixtures, so it is a *harness* shutdown-order problem, not something
  the product does to a user.
- **No single test causes it.** `test_gui.py` minus `test_gui_interaction_process`
  is clean 5/5; that test alone is clean 5/5; the four together crash ~1/3; the
  whole directory crashes 8/8. It accumulates with how much Qt was built, which
  is why bisecting to one test id finds nothing.
- **Order matters.** `test_view_model.py` then `test_gui.py` passes; the
  alphabetical order pytest actually uses is the crashing one.
- **2026-10-06: `test/gui/test_fit_presentation_contract.py` shows it too.**
  12 passed, then `Fatal Python error: Bus error`/`Segmentation fault` with
  `<no Python frame>`, 2/2 for the whole file, 0/3 for every subset tried
  (halves, and each 5-test combination by `-k`), and the same on a clean
  worktree at `3b4f8b6db`. Same class: it accumulates, it does not bisect.

**Tried and reverted.** The Qt-free view model and the Qt atom-pair section hold
each other (`section._model` / `model.atom_pair_section`), a strong QWidget↔object
cycle collected by the GC — possibly after `QApplication` is gone. Making the
back-reference weak is defensible on its own, but it does **not** fix this: 5/5
still crash. Reverted rather than kept under a rationale that had been
disproven. Whatever holds the Qt objects past shutdown is something else; the
shared session-scoped `qapp` in `chisurf/plugins/conftest.py`, which overrides
pytest-qt's own and never tears the application down, is the next thing to look at.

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

## `import tttrlib` is broken in the `arm64` env — a half-finished rebuild

status: open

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

status: open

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

status: open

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

status: open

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

status: open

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

## `img_flow`'s demo PTU reconstructs 29 of its 30 frames

status: open

**Found 2026-08-05** while running the microscopy plugin suites during the
`tifffile`/`imageio` removal. Unrelated to that change — nothing on this path
touches image files — but worth writing down, because the default suite cannot
see it: `test_the_demo_is_a_readable_ptu_whose_flow_comes_back` is marked
`slow`, and the `test` task runs `-m 'not slow'`.

**The measurement.** Deterministic, not flaky (three runs, same number):

```
python -m pytest -q chisurf/plugins/microscopy/img_flow/test/test_img_flow.py \
    ::test_the_demo_is_a_readable_ptu_whose_flow_comes_back
# assert 29 == 30
```

The written stream is not short of markers — that is the first thing to check
and it rules out the obvious explanation. `create_demo(..., n_frames=30)`
produces 423 058 events carrying **30 frame markers** (routing channel 4) and
1920 line-start / 1920 line-stop markers, i.e. exactly 64 lines for each of the
30 frames. `tttrlib.CLSMImage(t, fill=False)` then reports `29 x 64 x 64`.

**Where the frame goes.** `CLSMImage::get_frame_edges` turns N frame markers
into N−1 intervals; the last frame is closed only by the `n_events` edge that
`skip_after_last_frame_marker == false` appends. Thirty markers giving
twenty-nine frames means both skip flags are effectively true for this file, so
the final frame — which has no *following* frame marker, only the end of the
stream — is discarded with its photons. Establish which code path sets those
flags for a PQ PTU before changing anything: the defaults in `CLSMImage.h` are
`false` for both, so they are being set somewhere along the PQ header route.

**Not the recent CLSM commit.** The suspicion falls naturally on tttrlib
`37dedfc4` ("reconstruct images from a line clock that has no stop marker"),
which reworked frame edges the same day. It is not the cause: its only
default-routine change is `walk_back_over_simultaneous_markers`, which moves an
edge earlier within one macro-time tick and cannot change how many edges there
are. Do not spend the rebuild on that A/B.

## Companion explorer: eight cache/change-token defects fixed, not yet committable

status: open

**Where to pick this up.** The fixes and their tests are **in the ndXplorer
working tree and green** (861 passed, 6 skipped, from a 572-test baseline), but
they could not land as their own commit and are waiting on the peer refactor
underneath them.

**Why they cannot land alone.** Every fix edits code that exists only in the
working tree. `git show HEAD:ndxplorer/core/data_source.py | grep -c "def gate_key"`
returns **0**, and the same for `_frame_column` in `axis_helpers.py` — so a
commit of "just my hunks" against HEAD would target functions HEAD does not
have. The peer refactor in flight (arrow backend removed, gates evaluated in the
store, masks as TIFF) spans 46 paths and has 9 staged deletions in the shared
index. These fixes go in **with** it; extracting them first is not a smaller
change, it is an incoherent one.

**What was fixed** — all eight are the same failure mode, a change token that
does not change, so the plot silently keeps the previous population and the
counts under it agree because they came from the same skipped update:

1. `histogram_helpers` keyed bin edges on `(count, first, last)`. A log axis is
   `logspace(log10(lo), log10(hi), n+1)` and a linear one `linspace(lo, hi, n+1)`
   — identical on all three. Switching an axis to log left `should_recompute`
   seeing nothing and the plot kept its linearly binned histogram. Now
   `bins_token`, which adds the **middle** edge; that separates any two monotone
   spacings over the same endpoints, which is the general form.
2. `MaskDataSelection.gate_key` had the same collision, and there the gate
   demonstrably selects different points either side of it.
3. `_compute_selection_hash` dispatched on the class *name* and mis-spelled
   `Gaussian2DSelection` as `Gauss2DSelection`, so every ellipse fell through to
   `str(sel)` — the object **address**, which does not move when the table edits
   the gate in place. Reshaping, resizing or inverting an ellipse changed
   nothing. The bitmap branch used the construction-time uuid while the brush
   paints into `sel.mask` in place. Now delegates to `mask_state.gate_key`, the
   routine the mask cache already keys on, so the two caches cannot disagree.
4. All three selection classes had a `selection_id` fast path in `__eq__`. The
   id is frozen at `__init__` and never mentioned `cov` or the log flags, so a
   round ellipse compared **equal** to an elongated one and a dragged interval
   equal to its pre-drag self. Removed; `selection_id` is for matching a table
   row to its object, not for describing the gate.
5. `cache_manager.HistogramCache` keyed on three sampled data values and on
   `np.sum(mask)`, and handed one dataset's histogram to another. Its 2-D key
   built an **object array** of the two edge arrays, whose `tobytes()` is a list
   of pointers. Now hashes contents.
6. `histogram_export.copy_2d_hist_csv` indexed `H[i, j]`, x first, while `H` is
   stored `(n_y, n_x)`: the square default binning exported the **transpose**,
   and an image histogram raised an uncaught `IndexError` so the copy silently
   did not happen.
7. `vectorized_ops.digitize_parallel` carried `fastmath=True`, which folds away
   its own `isfinite` guard: a NaN came out as bin **0**, a real bin at the left
   edge, while the NumPy fallback put it past the top edge. Which answer a column
   of NaNs got depended on whether numba was installed. Dropping the flag gives
   exact `np.digitize` parity and costs nothing (2M points into 512 bins: 10.9 ms
   with, 9.1 ms without, against 122 ms for `np.digitize`).
8. `fast_percentile_range` read `valid_data[index]` out of the **unsorted** array
   when both percentiles rounded to one rank — not a percentile of anything, and
   it moved when the rows were reordered. Also `save_mask_as_bitmap` crashed
   inside libtiff on an empty mask and silently wrapped a label past its dtype.

**Trap in re-deriving any of this**: the ndXplorer suite needs `chisurf` on
`PYTHONPATH` or 16 region-gate tests fail with `ModuleNotFoundError` and read as
a code defect.

The dependency is **intended** (user, 2026-08-05) and is now declared in
`modules/ndxplorer/pyproject.toml`. It is not an optional integration: region
and lasso gates are `chisurf.core.roi` shapes, the parameter and constants
tables are `chisurf.core.fitting.parameter` groups, and the data-frame editor,
curve-fit dialog and glyphs come from `chisurf.gui`. It had been used in all of
those and declared in none, so a clean install imported fine and then raised the
first time somebody drew a lasso.

It is deliberately **absent from `conda-recipe/meta.yaml`**, with a comment
saying so, because there is no chisurf conda package on any channel that recipe
builds against — listing it fails the build rather than documenting anything.
The recipe installs with `--no-deps` and its `test:` block only imports
`ndxplorer` and launches the GUI, so the package still builds. Add it there once
chisurf is published; do not "fix" the omission before that.

**Trap in the fixtures**: a square histogram cannot show a transpose, a mask
with all labels under 256 cannot show the 16-bit path, and a selection test that
builds a second object cannot show any of defects 3 and 4 — the table edits gates
**in place**, so the tests have to as well.

## packaging: the release installs the tttrlib that development refuses (2026-08-05)

status: open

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

status: open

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

status: open

**Found 2026-08-04**, mid-session: every GUI tool stopped constructing with
`ModuleNotFoundError: No module named 'tttrlib'`, having worked minutes earlier.

The cause is not a missing install. In the `arm64` conda env,

```
site-packages/tttrlib.py          -> ~/Library/Caches/rattler/cache/envs/chisurf-<hash>/…/tttrlib.py
site-packages/_tttrlib.cpython-312-darwin.so -> …/_tttrlib.cpython-312-darwin.so
```

are **symlinks into a pixi/rattler cache environment**, and that cache directory
had been emptied — `ls <target dir> | grep -c tttr` returns 0 — while the links
remain. A dangling symlink imports as "no module", so nothing in the error says
the file is there-but-pointing-nowhere.

Diagnose with `ls -la $CONDA_PREFIX/lib/python3.12/site-packages/tttrlib.py` and
then look at the target. Stale `.bak_*` and randomly-suffixed copies
(`_tttrlib.cpython-312-darwin.so6uhgcN`) beside them are the fingerprint of an
install that was interrupted or replaced.

**Not repaired here**: another agent instance was running pixi at the time, and
re-linking or reinstalling underneath an in-flight environment solve is how one
instance breaks another's. The repair is to re-run the tttrlib editable install
for this env once nothing else is building.

**What it blocked**: the `irf_estimator` guided tour could not be walked with
`build_tools/dev_utils/check_plugin_guide.py`, so its `help.md` / `guide.json`
are written and **deliberately left uncommitted** — a GUI change is unfinished
until its render has been looked at, and this one has not been.

**Resolved by the third repair**: [PRD-82](/prds/prd-82.md) stage 2 moved every
one of these onto the columnar writer — one dataset per column, no optional HDF5
package, and with a text column *smaller* on disk than the frame file it
replaces (60.0 MB against 72.6 MB) rather than larger. It did **not** wait for a
reader for the legacy layout: that reader was written in the simulation library
and reverted as out of scope there, so files from earlier releases still need
the optional package, now behind a named `LegacyTableError`. See the storage
entry below and [PRD-82](/prds/prd-82.md).

## 2D-FLCS prints a pyqtgraph teardown traceback when its window closes

status: open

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

## Three-colour PDA is slow, and not where it looks

status: open

**Open, now profiled.** `chisurf/core/models/pda2c/` drives `tttrlib.Pda` — the
C++ two-colour engine. `pda3c/likelihood.py` computes the three-colour equivalent
in Python, and it is slow: ~17 s for 4 000 bursts × 120 model points.

**Where the time goes**, measured with `cProfile`:

| | share |
|---|---|
| `_background_factors` | **64%** (28.9 s of 45.5 s over three calls) |
| `burst_log_likelihood` itself | 34% |
| `log_multinomial_pmf` | **0.07%** |

So the multinomial is free and the background correction is everything.

**What does not work, and was tried.** Inside `_background_factors` the obvious
tttrlib reuse is `Pda.poisson_0toN` for the per-channel background series — it
agrees with `scipy` to 6e-17 and is about 4× faster on the series alone. Caching
it, together with the `meshgrid` exponent bookkeeping, against the background
rates and box shape produced **no measurable gain** (16 929 ms against 16 942 ms,
bit-identical output). Two reasons, both worth knowing before trying again:

* `boxes` comes from `_channel_boxes(counts, ...)`, so it depends on the burst
  chunk and a cache keyed on it misses;
* the cost is the `gammaln` broadcast over `(n_bursts × K × width)` — the falling
  factorials — not the Poisson series, which is one small array per channel.

**What would.** Either a C++ kernel for the falling-factorial box (the thing
`Pda` does for two channels, generalised), or a smaller box: `_tail_cutoff` and
`_MAX_CUTOFF` decide `width`, and the array is linear in it. Measure the cutoff's
effect on the answer before making it a knob.

Unrelated and unexplained: `burst_log_likelihood` and
`burst_log_likelihood_reference` disagree by up to 28 log units on a
naive comparison. That is **pre-existing** — identical at HEAD before any of the
above — and may be a misuse of the reference's contract rather than a defect, but
nobody has checked.

## The Mistral icon tests would call the real API if their mock were fixed

status: open

**Open.** `test/plugins/test_plugin_manager_mistral_icon.py` fails with

    TypeError: _manager.<locals>.<lambda>() missing 1 required positional argument: 'path'

because `_post_mistral_json_with_retries` dropped its `requests_module`
parameter — it reaches the transport through `chisurf.core.http` itself now —
and the test's stand-in still threads one through.

**Do not just fix the signature.** Doing that makes the six tests *pass the
mock* and then issue **live HTTP requests**: `api.mistral.ai` returns 401, and
the OpenAI-compatible cases fail DNS on `api.example.test`. The mock was the only
thing holding the transport, so correcting its shape removes the seam without
replacing it.

The fix is to intercept at the new seam — patch `chisurf.core.http` (or inject a
transport) rather than hand a module in — which is a change to how these tests
are built, not a one-line signature edit. Until then the `TypeError` is the safer
failure: it is loud, fast, and offline.

## Stale tests left behind by finished refactors

status: open

**Found 2026-08-03**, while running the guard suites for the PSF calculator's
guide/help and export work. Six failures in `test/gui` and `test/server` that
have nothing to do with that change, and are not flaky — they fail on an idle
machine, on paths with no uncommitted edits, so they are committed breakage
rather than another instance's work in flight.

* `test/gui/project/test_info_json.py::test_info_json_uppercase` and its
  duplicate `test_info_json_uppercase.py` monkeypatch
  `filter_widget.load_detector_setups`. That method moved off the widget and
  became the module-level `chisurf.core.data_io.detector_setups.load_detector_setups`
  in the SV-01 Qt-free split; the tests still patch the bound method, so they
  raise `AttributeError` before asserting anything.
* `test/gui/settings/test_acquisition_simulation_autoform.py` references an
  undefined `TestWidget` (`NameError`) in three tests.
* `test/gui/test_mmfdb_picker.py::test_shared_client_adopts_chisurf_login_session`
  expects the shared client's token to be `None` and finds one.

Not fixed in the change that found them: each is a test that a *completed*
refactor left pointing at the old shape, and repairing one means deciding what
the refactor intended it to assert — which belongs with whoever owns that
refactor, not with a change to a calculator plugin. Recorded rather than
silently skipped, because a red suite that everyone steps over is how the next
real regression gets missed.

Fixed in passing, since they were unambiguous and one line each: the
`node_editor` package promising names in `__all__` it never bound, the
`ReentrancyGuard` that never guarded, `to_elementary` keeping the keys it was
asked to skip, a missing `Path` import, and three stale
`serialize_reader_state` mocks.

## fitting over a genuinely remote server still has a 5-second deadline (2026-08-03)

status: open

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

## chimol: a ray-traced mesh is shaded twice, and comes out muddy

status: open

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

status: open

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

## `test/fitting` — the ten inherited failures, resolved (2026-08-03)

status: open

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

## examples: a shipped example imports a package that moved, and no test reaches it

status: open

**2026-07-29.** `examples/fdb_burst_selection_roundtrip.py` opens with
`from chisurf.core.mmfdb import FluorescenceDatabase, BurstPipeline`. That
package no longer exists — MMFDB lives in `modules/mmfdb/src/mmfdb/` — so the
example fails on its second import line. It has failed silently ever since the
move because [PRD-46](/prds/prd-46.md)'s script runner
(`test/scripts/test_scripts.py`) discovers `examples/scripts/*.py` only:
anything in the `examples/` root is outside the glob and is never run.

Two separate repairs, which is why neither landed with the flrCIF alignment fix
that found it: the example needs porting to the current `mmfdb` API and a
verifying run against the `bh_spc132_sm_dna` SPC file it references, and the
runner's discovery needs widening (or the example needs moving into
`examples/scripts/`) so the next one cannot rot unnoticed. The other five root
examples at least resolve every top-level import; whether they still *run* is
exactly what nothing checks.

---
type: Reference
title: Known issues & recurring gotchas
description: Curated open functional bugs and cross-cutting engineering pitfalls distilled from working bug logs.
resource: chisurf/
tags: [bugs, gotchas, pitfalls, gui, qt]
timestamp: '2026-07-06T00:00:00Z'
---

# Purpose

This concept distills durable content out of ad-hoc working bug logs (formerly in
a top-level `notes/` folder) so the knowledge survives without keeping a raw log
in the tree. Two things are worth preserving from those logs: **functional bugs
that were still open** when the log was last touched, and **recurring root-cause
patterns** that keep re-biting across subsystems.

This is not a live issue tracker. Architecture-divergence items (spec violations,
review-found correctness bugs, schema/manifest drift) live in the
[cleanup backlog](/specs/assessment.md); this page is for runtime/functional
behaviour. The open list below was captured around **June 2026** — re-verify each
against the current tree before acting, as some may already be fixed.

# Recurring gotchas (durable — verify before you re-break them)

These are the patterns; each caused more than one bug.

- **pyqtgraph draws a 2-D array transposed.** `ImageItem`'s default axis order
  is column-major: axis 0 becomes *x*. Everything else in ChiSurf — numpy, the
  ROI subsystem, the AutoForm `image` section's own markers, click picks and
  rectangle gate, and its 3-D path — treats `(x, y)` as `(column, row)`. The
  mismatch is invisible on square or symmetric data and puts every marker and
  every drawn region on the transposed pixel otherwise. Set
  `axisOrder="row-major"` on any new `ImageItem`/`ImageView`; the array handed
  around is unchanged either way, so masks keep their `(row, col)` meaning.
- **Several pyqtgraph views destroyed together abort the process.** `ViewBox`
  registers itself in a process-global `NamedViews` dict and, when destroyed,
  walks every other registered view to rebuild its menu — reaching one whose
  `QComboBox` is already gone. At interpreter exit this aborts *after* the last
  test passed: a green run with a non-zero exit code, and no pytest summary to
  explain it. Keep at most one long-lived view per test module (module-scoped
  fixture) and build the rest under `qtbot`, which deletes them while Qt is
  still alive.

- **Collecting a TCSPC model widget between tests is a bus error.** Same
  signature as the entry above — every test prints a dot and then
  `Fatal Python error: Bus error` — but a different subject and a different
  trigger: `Fit(model_class=GaussianModelWidget, …)`. Building *five in one
  test* is stable; building one per test across five tests aborts on roughly
  four runs in five, so it is the per-test garbage collection of the fit and its
  Qt children (with the session `QApplication` still up), not the count. Not
  root-caused. Until it is, hold every such fit in a module-level list and never
  release it — see `test/gui/models/test_distance_widget_append.py`.

- **Qt Python-wrapper vs C++ lifetime.** `RuntimeError: wrapped C/C++ object …
  has been deleted` on window close. The Python wrapper outlives the destroyed
  C++ widget; a shared `_new_closeEvent` in `chisurf/gui/misc_helpers.py` calls
  through to a dead object. Any close-event / save-window-state handler must
  guard against an already-deleted widget (`sip.isdeleted`). Recurs across
  plugins (microtime histogram, MLE lifetime wizard).
- **`@property`-backed reader settings silently drop on serialize.**
  `serialize_reader_state()` / `_reader_settings_dict()` iterate
  `reader.__dict__` and skip `_`-prefixed keys. A `@property` (e.g. `is_vv_vh`)
  is not in `__dict__`; only its private backing field is, and that is filtered
  out — so the setting fails to persist across restart with no error. Any new
  `@property` on an `ExperimentReader` needs the serializer to look for the
  public property. PRD-40 aims to make AutoForm/`.view.json` own persistence and
  remove this class of bug.
- **`DataCurve[key]` returns 5 items, not 4** (since masks were added). Every
  consumer (`calculate_weighted_residuals`, `DataCurve.save`) must unpack 5. A
  `Curve.__getitem__` regression that returned `y` where `x` was expected
  produced huge residuals / wrong χ² rather than a crash — easy to miss.
- **Refresh derived outputs explicitly.** Updating input parameters and plots
  does *not* refresh derived/output parameters. After any fit switch or parameter
  edit, call `model.finalize()` and refresh the output-parameter controllers.
- **Propagate anisotropy calibration as a unit.** `g_factor`, `l1`, `l2` must
  travel together reader → dataset/group metadata → model kwargs → parameters;
  propagating `g_factor` alone was a repeated bug. Values may be scalar floats or
  parameter objects — handle both (no `.value` on a float). Coerce NaN/inf to
  finite before constructing parameters (non-finite calibration caused Windows
  access-violation crashes on project load). Steady-state anisotropy uses
  `r = (VV - VH)/(g*VV + 2*VH)` and should prefer dual-channel VV/VH.
- **pyqtgraph text overlays + threading.** Before `setHtml`/`updateTextPos` on a
  `TextItem`, verify both it and its backing `QGraphicsTextItem` are alive
  (`sip.isdeleted`); dangling items crash on Windows. Prefer plain `setText`.
  Qt-owning objects (MCP server, GUI executor) must be created/owned/destroyed on
  the main thread.
- **macOS ARM64 text rendering.** Emojis/special symbols in UI strings can hit
  CoreText paths that SIGBUS (`EXC_ARM_DA_ALIGN`); keep UI strings ASCII-safe on
  that platform. (Note this tension with the general emoji-toolbutton preference.)
- **Keep hot-path logging at DEBUG.** Logging a full DataFrame repr / per-redraw
  traces at INFO on every recompute was itself a major interactive slowdown.
  `resizeEvent` should rescale cached data (debounced), never re-bin/recompute.
- **A GUI log handler must batch, be bounded, and never touch the widget per
  record.** `QTextEditLogger` sits on the root logger, so *any* subsystem's
  logging pays its cost. Writing to the widget from the logging thread is
  undefined behaviour (`QBasicTimer` warnings, crashes); inserting one row per
  record pays a relayout plus `scrollToBottom` each; and running the O(rows)
  console filter per record makes a burst O(rows^2) — a data load logging a few
  hundred records took seconds. Records are queued and applied in batches on the
  GUI thread (one wake-up per batch, ~50 ms rate limit, newest-only for the
  status bar), the console is capped at `LogListWidget.max_rows`, and the filter
  pass is debounced and skipped entirely while no filter is active.
- **File-save dialogs seed from the data location.** Default the save dir to the
  loaded data file's folder / `cs.working_path` (not Qt's last-used dir) and
  update `cs.working_path` after save. `chisurf/gui/main.py` "Save Fit" is the
  reference.
- **Plugin menu-callback contract.** The menu system `exec`s a plugin file with
  `__name__ == "plugin"`; without an explicit `if __name__ == "plugin": load()`
  guard the plugin silently does nothing.
- **Plugin resource paths must be plugin-relative and existence-checked**; stale
  relative paths break silently after folder moves. (The `.ui` path contract
  tests went with the `.ui` forms, 2026-10-19; `test/test_no_ui_files.py`
  keeps any Designer file or loader from coming back.)
- **Batch/action dispatch must not swallow per-item exceptions.** A batch
  `fit.add` that swallowed callback errors reported success while creating no
  fits. Route default actions to `cs.current_fit`, not fit index 0.
- **macOS QComboBox popups render translucent.** Node/embedded combos need an
  explicit opaque palette + `setAutoFillBackground(True)` and cleared
  `WA_TranslucentBackground` on the view; QSS `QComboBox QAbstractItemView`
  alone does not fix the popup window. (Seen in the light-path node editor — see
  [Light Path Simulator](/plugins/profiles/lightpath-simulator.md).)

# Open functional issues (re-verify against current tree)

Grouped by area; captured June 2026.

**The generated manual still names the retired emcee dependency at its source
(2026-07-28).** `docs/manual/*.rst` are generated from
`docs/_old_manual/manual.docx` by `pixi run -e docs docs-manual`. The three
places that said ChiSurf "uses emcee" (and showed `method: emcee` in the settings
listing) were corrected **in the generated RST**, because the sampler is now
in-tree; the `.docx` still says it, so a regeneration reintroduces the wrong
statement. Fixing it properly means editing the binary source or retiring that
manual page in favour of `docs/concepts/parameter_uncertainty.md`, which now
covers the same ground.

**Anisotropy now follows Schaffer/Eggeling throughout (settled 2026-07-27).**
`r = (Fp - G Fs) / ((1 - 3 l2) Fp + (2 - 3 l1) G Fs)` with **G = S_par/S_perp**,
the ratio a paper quotes and the one tttrlib's estimators already took. Four
sites moved together — `compute_g_factor_perrin` (was returning the reciprocal),
`anisotropy_from_integrals`, `LifetimeModel._tcspc_rt_curves`, and the
`vm_rt_to_vv_vh` generator (now divides the perpendicular channel by G). The
chain closes: the generator round-trips exactly at every G, the calibration's
output feeds its own consumer, tttrlib's formula and the VM combination
`vv + 2 G vh` and all three return the truth. That also retires the two splits
recorded here earlier — the cross-repo one and the VM one — without touching
tttrlib or the five VM call sites.

**The l1/l2 parameterisation is settled too (2026-07-27).** It was the
generator that was out of step, not the correction. `vm_rt_to_vv_vh` built an
ideal pair and mixed it with a 2x2 matrix (Koshioka 1995), which is a different
meaning for l1/l2 and does not invert the Schaffer correction. tttrlib states
the right one in its own forward model (`DecayFit23.cpp`:
`x_vv[2] = r0 (2 - 3 l1)`, `x_vh[0] = 1/g`, `x_vh[2] = r0 (-1 + 3 l2)/g`):

    VV = vm (1 + (2 - 3 l1) r),    VH = vm (1 - (1 - 3 l2) r) / G

Substituting that into `(sp - G ss) / ((1 - 3 l2) sp + (2 - 3 l1) G ss)` makes
numerator and denominator collapse to `3 vm (1 - l1 - l2) r` and
`3 vm (1 - l1 - l2)`, so the round trip is exact for any l1, l2 and G. The
generator now uses it, and the round-trip test covers a non-unit G and non-zero
mixing together — the combination that exposed the old one (0.274 and 0.318
against 0.300).



**Found 2026-07-27, not fixed: the PCH settings panel is clipped at its right
edge.** `chisurf/plugins/pch/gui/tool.py` puts the settings form in a
`QScrollArea` with `setHorizontalScrollBarPolicy(ScrollBarAlwaysOff)`, and the
form is wider than the splitter gives it, so the File / Channels / Bin Time /
Micro Time editors run past the window edge and their right-hand ends are
unreachable — visible in any screenshot of the tool at its default 1000×650. The
fix is a layout one (let the form shrink, or give the splitter a sensible initial
size, or stop suppressing the scroll bar), not a one-liner, so it was left out of
the message-groups change that surfaced it.

**Reported 2026-07-27. Plugin names and menu categories are never translated,
in any locale.** Everything a plugin's `manifest.json` shows *except* its name
is translated: `chisurf/core/plugin/manifest.py` runs `description`, `summary`,
`experimental_message` and `deprecation_message` (plugin-level and per RPC
method) through `tr()` at load time, and the extractor collects them. The two
fields the user actually reads in the menu — `display_name` and `categories` —
are excluded on purpose at *both* ends: `extract_strings.py` leaves them out of
`TEXT_KEYS` and `manifest.py` keeps them canonical, each with a comment saying
they double as menu-path / identity keys and are "localized at the nav seam".

**That nav seam does not exist.** The plugin-menu builder in
`chisurf/gui/__init__.py` (`parse_hierarchical_plugin_name`) splits
`display_name` on `:` into hierarchy parts plus a leaf and uses both verbatim —
there is no `tr()` call anywhere in that path — and the ribbon does the same via
`ribbon_categories.py::_parse_hierarchical_plugin_name`. So a manifest naming
`Spectroscopy:Single-Molecule:PCH` renders as those exact English words under
`de` and `fr`. Verified: "Burst Analysis", "Microtime Shifter" and
"Spectroscopy" have zero entries in `chisurf_en.ts` *and* `chisurf_de.ts` — the
strings are not merely untranslated, they were never offered to a translator.

This compounds with the ribbon entry below: the ribbon's plugin categories are
built from these same paths, so wrapping the ribbon's own literals in `i18n.tr`
would still leave every plugin-derived entry English until this seam is built.

The reason it cannot be fixed by wrapping the field is worth stating, because it
is the whole design problem: `display_name` **is** the identity key. It is the
menu path, it keys `plugin_order` in the ribbon, and it feeds
`get_plugin_settings_path(plugin_name)`. Translating it in place would move a
plugin's settings directory and lose its ordering when the user switches
language. A fix has to separate identity from display — keep the canonical path
as the key, translate each path segment and the leaf only at render time, and
teach the extractor to emit those segments (they are a small closed vocabulary:
Spectroscopy, Single-Molecule, FRET, Tools, Structure, Simulation, …). The same
anchoring rule as everywhere else then applies: any code re-deriving a key from
display text must repeat the identical `i18n.tr(...)` call.

**Reported 2026-07-27. The ribbon is not translated, and the mechanism that
looks like it covers it does not.** Switch the language and the whole top
navigation stays English. `chisurf/gui/widgets/ribbon/` contains **no**
`i18n.tr` call and no `.ui` file, so none of its text is translatable, and none
of it is even *extracted*: `build_tools/i18n/extract_strings.py` collects from
`.view.json`, `manifest.json`, `.ui` files and AST `i18n.tr(...)` calls, and the
ribbon matches none of those. Verified — "Other Tools", "Utilities" and
"Clipboard" have zero entries in `chisurf_en.ts`. ("Fitting" and "Analysis" do
appear, but from `fittingWidget.ui`; the ribbon's own literals are never looked
up, so those entries are a coincidence, not coverage.)

Two groups of strings are affected:

- **Category and panel titles**, hard-coded in `ribbon_categories.py`: Main,
  Edit, Analysis, Tools, Setup, View, Help, Documentation, Basic, Clipboard,
  Fitting, Utilities, Other Tools.
- **The ribbon's own chrome**, hard-coded across `titlewidget.py`,
  `ribbonbar.py`, `panel.py`, `toolbutton.py`, `ribbon_auto_fold.py`: "Collapse
  Ribbon" / "Expand Ribbon", "Panel options", "Remove from Quick Access
  Toolbar", "Show All Hidden Items", "Pin ribbon" / "Unpin ribbon", "Open Help
  Plugin", and the "ChiSurf" title and its tooltip.

Why it went unnoticed: `main.py::_retranslate_interface` tears the ribbon down
and rebuilds it on every language change, and its docstring says that rebuild
"re-reads every string through the freshly installed translator". That holds for
ribbon buttons derived from **QActions** — those come from `gui.ui` and are
retranslated in the step before — but a hard-coded literal re-read is the same
English literal. The rebuild is therefore not the fix, and the docstring
overstates what it achieves.

Fixing it is the ordinary in-place path already used for rich non-form tools
(wrap each static string in `i18n.tr`, see `tttr_time_windows` /
`tttr_microtime_shifter`), after which the extractor picks them up. Note the
ribbon is a **vendored** widget family: `ribbonbar.py`, `panel.py`,
`toolbutton.py`, `titlewidget.py` etc. carry upstream chrome strings, so decide
per file whether to localize in place or to keep the vendored copy pristine and
translate only ChiSurf's own layer (`ribbon_categories.py`,
`ribbon_auto_fold.py`, `ribbon_file.py`). Also mind the anchoring gotcha in
[/subsystems/i18n.md](/subsystems/i18n.md): the ribbon styles buttons by object
names derived from action text, so any `i18n.tr` added there must be mirrored
wherever a key is re-derived from display text.

**Found 2026-07-26 while unifying the progress bars. `PDBFolderLoad` cannot be
constructed at all.** `chisurf/gui/widgets/pdb/pdb.py` has rotted against a
refactored `TrajectoryFile`, in two places: `__init__` calls `TrajectoryFile()`
and `onLoadStructure` calls `TrajectoryFile(use_objects=…, calc_internal=…,
verbose=…)`, but the current constructor requires a positional `p_object` and
takes none of those keywords. The widget is reachable — the modelling
experiment page builds one (`gui/widgets/experiments/modelling/modelling.py`) —
so that page is broken too.

Half of it is fixed: `LoadThread`'s `procDone`/`partDone` signals had been
commented out during the PyQt-to-qtpy move (their `pyqtSignal` spelling did not
survive), so construction raised `AttributeError` one line earlier still; they
are restored as `QtCore.Signal`. The remaining `TrajectoryFile` calls need a
real port, and what `use_objects` / `calc_internal` were meant to select is no
longer expressed anywhere in that class — so the intent has to be recovered
before the call sites can be rewritten, which is why this is logged rather than
guessed at.

**Found and fixed 2026-07-26 — and the first diagnosis was wrong.**
`test_consistency_check_rejects_the_wrong_kinetic_scheme` was accepting a
deliberately wrong scheme at p = 0.297. It was filed here as "not the rename,
bisect the concurrent fitting-layer edits". That attribution was wrong: the
cause was the earlier change that made `k_ex` an **absolute rate in Hz**
(time-binned PDA) while this test still set it as the dimensionless
`K = (k1 + k2) T`. At 2 Hz over a 2 ms window that is K = 0.004 — the
"dynamic" data the test generated was *static*, so the static scheme it exists
to reject fitted it perfectly. The sibling test in
`test_pda2c_model_editor.py` had already been converted; this one was missed.

Fixed by converting through the dataset's observation time, as the sibling
does. With real dynamics the model recovers K = 2.04 against a truth of 2.0 and
the static scheme is crushed (chi2r 176 against 1.38), so the rejection is now
emphatic.

Worth keeping from the episode: **a unit change in a shared parameter needs a
sweep of every test that sets it**, because a test that silently generates the
wrong physics still passes — it just stops testing anything. And the acceptance
branch of that pair is now pinned to a typical realisation: at K = 2 the default
seed gives chi2r = 1.55 at the *true* parameters where seeds 2-8 give 0.80-1.18,
and the bootstrap correctly rejects that draw. Asserting on it would test the
noise, not the model.

**Found 2026-07-26 while making the PDA3c rate matrix fittable; repaired 2026-12-28 for two states.**
Rates fitted by the three-colour dynamic model came out **systematically fast, by some tens of
percent** (285 and 380 per second for 200 and 300), whatever the number of sampled trajectories. Two
causes, both in the average over the distances:

1. Each state was collapsed to its mean per-photon probability before the occupation times mixed
   them, so the width of the distances was missing in the bursts.
   `Pda3cModel._two_state_log_likelihood` now averages over the distances of both states. Two
   earlier attempts failed: exact static molecules with collapsed switching ones (rate 65 for 200),
   and distances drawn per *sampled* occupancy, where neighbouring evaluations saw unrelated
   conformations (rate 52). What works is a fixed set of points, each with its own distances and its
   own *quantile* of the exact occupation law: a change of the rates moves the occupancies along.
2. Five quadrature nodes per distance (`n_nodes`) lie 1.4 widths apart, further than a burst of 60
   photons resolves. Static molecules between two nodes looked like switching ones. The default is
   11; with 5 the log-likelihood of 3000 bursts was 119 units short, with 11 it is 10 units short.

`test_two_states_that_do_not_exchange_are_the_static_model` and
`test_a_rate_is_recovered_from_a_wrong_start` (slow) hold it.

**Open: three states and more.** They still take the collapsed probabilities and sampled occupation
times, so their rates are fast by some tens of percent, and they do not nest the static model. The
same points need quantiles of a law in two or more dimensions.

**Open, found 2026-12-28: the last data point is in no fit.** The range is `[xmin, xmax)` everywhere,
and the setter `Fit.xmax` clamps to `len - 1`, so the point with the last index is never used. The
texts at *Last* say so since then. A change moves nearly every reference value a little (nine
autoscale curves in `test/fitting` by 0.01 to 0.26 %), so it was left for the next round. Places:
`chisurf/core/fitting/fit.py`, the setter and `initialise_fit_range`; the ranges the FCS reader
proposes; `chisurf/server/services/fits.py`.

**Found 2026-07-26 while adding typeset labels.** `pytest test/fitting` used to
**abort the interpreter** part-way through (~47 %), so everything after it never
ran. `chisurf/macros/core_data.py::add_dataset` popped a `MyMessageBox` on its
two "nothing was read" paths; a modal dialog needs a GUI to close it, and with no
`QApplication` at all Qt aborts the process outright. The exception path a few
lines below already guarded on `gui is None` with exactly that reasoning — the
two earlier sites had been missed. Fixed by applying the same guard (head-lessly
the log is the report), which is what makes the suite run to completion.

That uncovered **14 pre-existing failures and 1 collection error** that the abort
had been hiding. All confirmed identical on an unmodified tree with only the
guard applied, so none belongs to the change that found them; recorded rather
than fixed because they span five unrelated subsystems:

- `test_fit_state.py` (5) — model `get_state`/`set_state` round-trips, including
  the FRET-Gaussian and PDA length-preservation contracts.
- ~~`test_grouping.py` (3) + `test_grouped_default_linking_contract.py` (1)~~ —
  fixed 2026-07-26; they read *source text* from paths that no longer exist and
  are now behavioural.
- ~~`test_experiment.py::test_FCS_Reader`~~ — fixed 2026-07-26. Remaining:
  `test_models_regression.py::test_parse_model_evaluation`,
  `test_parameter.py::test_equality`,
  `test_fit.py::test_fit_save_full_length_curves_have_nan_padding`,
  `test_reference_models.py::test_lifetime_model_convergence`.
- `test_derived_quantities.py::test_a_well_determined_ratio_is_where_the_delta_method_is_right`
  (noted 2026-07-28) — the skew diagnostic fires on a ratio it is meant to pass
  (`0.771 +0.0207 -0.0236`), so the asymmetry threshold is tripped by ordinary
  Monte-Carlo noise rather than by real skew. It samples with `method='de'`,
  which the ensemble-sampler change did not touch; recorded rather than fixed
  because the fix is a re-derivation of the threshold in `derived.py`.
- `test_sampling_diagnostics_report.py::test_posterior_summary_prefers_a_converged_chain`
  (noted 2026-07-28) — **flaky, roughly one failure in four** on an unchanged
  tree. It asserts that every posterior entry reports `method == 'mcmc'` after
  sampling; on a failing run they report `'laplace'`, i.e. the MCMC result was
  not adopted and the Laplace approximation stood. Measured by running the test
  alone five times: 2 failed, 3 passed, no edits in between.

  Worth knowing *how* this was established, because a single controlled run said
  the opposite. It first appeared while checking whether the atom-dtype change
  had caused it: reverted, the test passed; restored, it failed — a clean-looking
  A/B that was pure coincidence. Only repetition showed it flips on its own.
  A one-shot before/after cannot tell causation from flakiness, and a flaky test
  will happily frame whatever change is in flight.
- ~~`test_group_polarization_any_size.py` errors at collection.~~ — fixed
  2026-07-26.

**`test/gui` cannot currently run to completion (noted 2026-07-28).** It
**segfaults** (exit 139) about 19% in, at `test_channel_definition_lut_box.py`
— a file whose 8 tests all pass when it is run *alone*, so the crash is
cross-test state and not that file's doing. 17 failures precede it. Everything
after the crash is simply unrun, which is the worse part: the suite reports
nothing about roughly four fifths of itself.

Established as independent of the atom-dtype change by running the whole area
with the old `|U1` field and the new `|U4` one: **byte-identical** progress,
the same 17 failures, the same crash at the same point. The TTTR
channel-definition wizard and LUT tools had several files under concurrent edit
at the time, which is the first place to look.

**Update 2026-07-29 — there is also a hang, before the segfault.**
`test/gui/test_gui_plots.py::test_plot_updates_when_parameter_changes` did not
finish in **10 minutes** when run entirely on its own; it errors in the
`chisurf_app` fixture (`chisurf.gui.get_app()`, which boots the whole main
window) and then stalls. Seen while checking that a chiplot fix had not broken
plot consumers. A second instance's `pytest test/gui -q` was 87 minutes in at
the same moment, so a shared-resource conflict (server ports, the settings
directory) cannot be excluded and *neither run is a clean measurement of the
other* — but the solo run had the whole boot to itself and still did not
progress, which the concurrency explanation does not cover. Whoever picks this
up should time the fixture alone on an idle machine first.

**Found 2026-07-26 while closing [RF-182](/reviews/findings.md#rf-182).**
`test/core/test_curve.py::Tests::test_reading` passes when `test/core` runs on
its own and fails when `test/fitting` has run first in the same process: the
yaml round-trip comes back with a different `unique_identifier`. It is an
ordering artifact over process-wide registry state, not a defect in the curve
I/O, and it is identical with and without the `DataCurve` change that surfaced
it. Not fixed here because the poisoning module is somewhere in `test/fitting`
as a whole (no single file reproduces it) and chasing it is a separate job.
Two order-dependent failures in the *same* run **were** fixed:
`test_fit.py::test_fit_parse` and `::test_fit_data_setter` used
`chisurf.core.models.parse` / `chisurf.core.fitting.fit` while importing only
the package roots, so they passed only when another test module had imported
those submodules first; the test module now imports them itself.

**Found 2026-07-26 while closing [RF-168](/reviews/findings.md#rf-168) in the
BVA layer.** `test/plugins/burst/test_background_gui.py` has two failures that
are stale against the AutoForm conversion of the Burst Background tool
(`61a2803ae`, then `993577745`), unrelated to the BVA change that surfaced them.

- **`test_diagnostics_plots_build_and_render`** asserts
  `hasattr(w, "iht_plot")` on `BurstBackgroundEstimator`; the AutoForm rebuild
  no longer exposes named plot attributes on the tool, so the assertion fails at
  the first line and the render path is never exercised.
- **`test_semantic_detector_colors`** does
  `from chisurf.plugins.burst.burst_background import _det_color`, which no
  longer exists — the detector-colour mapping moved with the conversion.

  Both need re-pointing at the AutoForm section handles rather than a code fix;
  left open here because doing that properly means driving the tool headlessly
  and inspecting the render (the screenshot rule), which does not belong in an
  unrelated docstring/dedup change. The colour test in particular should assert
  through a public seam, not a private helper name.

**Found 2026-07-26 while routing the fit jobs through the job manager
([INC-08](/specs/assessment.md#inc-08)).** Two failures in the server suite,
both confirmed identical on the unmodified tree, both about the RPC *transport*
rather than the services under change — left open because fixing them means
re-deciding the client's error contract, which is [SV-04](/specs/assessment.md#sv-04)
territory and does not belong in an unrelated change.

- **Eight `test/server/test_rpc_edge_cases.py` tests are stale against the
  SV-04 error contract.** `ChisurfClient.call()` now raises `RemoteError` for
  application-level errors (that *was* the SV-04 fix), but these tests still
  expect an error **dict** back — e.g. `test_very_long_method_name` calls an
  unknown method and asserts on the returned payload, and gets
  `RemoteError: method '…' not found`. The tests need updating to
  `pytest.raises(RemoteError)`, not the code.
- **`pytest test/server` never terminates; the wedge is in
  `test_integration_lifecycle.py`.** Localised on 2026-07-26 by an A/B against a
  clean `HEAD` worktree: `pytest test/server --ignore=test/server/test_integration_lifecycle.py`
  finishes in **86 s** with **21 failed, 501 passed**, while the same run *with*
  that file idles indefinitely (0 % CPU) inside `TestParameterLifecycle` —
  stack in `zmq_ctx_destroy` → `zmq::mailbox_t::recv` → `poll`, i.e. a context
  termination waiting on a socket an earlier test left open. Run in isolation
  (`-k TestParameterLifecycle`) the class completes, so it is leaked state from
  earlier tests in the file, not the class itself. Until a socket is closed (or
  `LINGER` set) somewhere upstream, exclude that one file to run the suite.
  The 21 remaining failures are pre-existing at `HEAD` — the eight stale
  `test_rpc_edge_cases.py` expectations above plus fit-endpoint tests
  (`test_fit_save_endpoint`, `test_fit_list_includes_chi2r`,
  `test_model_finalize_endpoint`, …).

**Found 2026-07-25 while migrating the imaging tools onto the ROI subsystem.**
Three red tests, each pointing at real behaviour rather than a stale test alone.
Left open because each needs a decision from the owner of code being actively
worked in this tree; the fourth found alongside them (a `np.float` in
`test_fluorescence`, removed in NumPy 1.24) and three stale imports of the
retired `_dev/fluorophore_db` plugin were fixed on the spot. Two of the three —
the `calculcate_spectrum` term count and the binary `.pqres` read — were
resolved on 2026-07-25 and 2026-07-26 and are recorded below.

- **`test_structure.py::test_labeled_structure` fails on the labelled-structure
  path.** Molecular modelling has moved out of chisurf into the external
  framework, so this may be a test that outlived its subject rather than a
  live defect; confirm before either fixing or removing it.

**Found 2026-07-25 while closing [BUG-09](/specs/assessment.md#bug-09).** Both sit
in the anisotropy area; neither is reachable from a production call path today.

- ~~**`vm_rt_to_vv_vh` puts the g-factor in the one place that is not
  invertible.**~~ Fixed 2026-07-26 in its own change, as
  [RF-231](/reviews/findings.md#rf-231). It computed `vh = vm · (1 − g·r)`, while
  its sibling `calculcate_spectrum` — the one the fitting models actually call —
  computes `g · vm · (1 − r)`; only the latter satisfies
  `r = (I_VV − I_VH/g) / (I_VV + 2 I_VH/g)`, because a detection sensitivity scales
  the whole perpendicular channel, not just its depolarization term. The helper now
  uses that placement, the two doc pages that repeated the wrong formula were
  corrected with it, and `test_vm_rt_to_vv_vh_recovers_anisotropy` pins the round
  trip *and* term-for-term agreement with the spectrum path at `g ∈ {0.8, 1, 1.5}`.

**Fixed 2026-07-25/26 — kept here because the *patterns* keep recurring**

- **Five test files about one behaviour, and none of them could fail.**
  `test_group_polarization_any_size.py`, `test_polarization_fix.py`,
  `test_unified_polarization.py`, `test_group_reference.py` and
  `test_polarization_group_update.py` were written during a single bug hunt and
  between them contained *zero* assertions about polarization: each
  `logger.error(...)`d on a wrong value instead of asserting; one took a
  `num_datasets` argument with no fixture and no `parametrize`, so pytest errored
  at collection and the sizes were only passed from a `__main__` block; one ended
  `return True`. Consolidated into one parametrized file that asserts the
  contract stated in `Anisotropy.set_polarization_by_group_position`. The open
  question this was filed under — does a 3-fit group really alternate
  vv/vh/vv? — was not an owner call after all: the code answers it in so many
  words, and it does. The rewrite also found the expectation that had been
  logged-and-ignored for years: two fits *added separately* are two groups of
  one, so both are `vm`, not the `vv`/`vh` the old test wanted. **Pattern: a
  test that logs instead of asserting is worse than no test — it occupies the
  slot where a real one would go.**
- **Four "contract" tests grepped source text out of files they could not
  open.** `test_grouping.py` and `test_grouped_default_linking_contract.py`
  asserted that `"def _is_global_fit_dataset(" in Path("cs/macros/core_data.py")
  .read_text()`. The package was renamed `cs/` → `chisurf/` and one path was
  relative to the working directory, so all four raised `FileNotFoundError` —
  a test that asserts a substring appears in a file it cannot open tells you
  nothing twice over. Replaced with tests of what the functions do: which
  parameters count as nuisance, that grouping links the physics and leaves the
  instrument parameters local, that the global-fit dataset survives
  `remove_datasets`. **Pattern: asserting on source text pins the spelling, not
  the behaviour, and rots at the first rename.**
- **Every unnamed data group called itself `ExperimentDataCurveGroup`.**
  `DataGroup.name` documented a fallback to the current dataset's name, in a
  `except KeyError` branch that could never run: `Base.__init__` stamps
  `self.__class__.__name__` into `__dict__['name']` whenever no name is passed,
  so the key was always present. After loading an FCS file the dataset list
  showed the class name instead of the file. A stamped class name is now treated
  as absent. **Pattern: a fallback guarded by a condition its own constructor
  makes impossible is dead code that reads as a feature.**

- **A binary `.pqres` file was read with `np.loadtxt`, and three layers had to
  break for that to happen.** `FCS.read()` accepted a `reader_name` argument,
  documented it, and then dropped it on the floor — every call used the reader's
  configured default (`kristine`), so asking for `'pqres'` sent a binary file to
  a text parser and it died on byte 0xff. Behind that, `read_pqres_fcs` returned
  a `DataCurveGroup` where the dispatcher expects `list[dict]`, so the format had
  never worked through `read_fcs` at all. Behind *that*, every `<base>X`/`<base>Y`
  tag pair was promoted to a curve — the standard deviations, the weights and a
  25 025-point TCSPC decay included — yielding 10 curves where the file holds 3.
  **Pattern: a keyword argument that is accepted and ignored is worse than one
  that raises; and a test that `print`s and `return`s reports green over all of
  it.** (`test/fluorescence/test_pqres.py` now asserts the three named
  correlations, their 54 lag times and finite non-zero weights.)
- **The anisotropy spectrum test pinned a VH model that cannot be inverted.**
  The test asserted `−2·r` in the perpendicular channel where the code produces
  `−1·r`, and the "16 terms vs 8" term-count mismatch it was filed under was the
  union/concatenate mixing form, not a defect. The definition of `r` settles it:
  only `g · f_VM · (1 − r)` round-trips back to the `r(t)` that generated the
  pair. The test now compares the *decays* the spectra stand for against the
  analytic definitions, so it is immune to the term count. **Pattern: a test
  whose expectation was recorded from the implementation pins the bug as
  hard as it pins the behaviour — derive references from the definitions.**
- **A test loaded its subject from a hand-built file path and rotted silently.**
  `test/fitting/test_anisotropy_integrals.py` built
  `parents[1] / "chisurf" / "fluorescence" / ...` and `exec_module`d it; when the
  module moved under `chisurf.core` the path pointed at `test/chisurf/...` and the
  file errored at collection instead of failing loudly at a rename. Replaced with
  a normal import (the module pulls in nothing but numpy). **Pattern: importing by
  path defeats every tool that would have caught the move.**
- **A GUI modal reported an error from the macro layer, so head-less loading
  hung forever.** `core_data.add_dataset` caught every read failure and built
  `MyMessageBox`, whose `__init__` calls `exec_()`. With a `QApplication` but
  no user — CLI, script, test, the assistant — that blocks indefinitely; with
  no `QApplication` at all Qt *aborts the process*. A file that could not be
  read therefore looked like "loading is very slow". Errors are now re-raised
  when there is no GUI. **Pattern: never report from core/macro code with a
  modal; the caller cannot always click.**
- **`np.float` and `np.float_` were still used in 7 modules**, and NumPy
  removed them (1.24 and 2.0). Three FCS readers — ConfoCor3, ALV `.ASC` and
  PyCorrFit — raised `AttributeError` on the first data line they parsed, so
  those formats simply did not load. Fixed to `float`/`np.float64`, with a
  guardrail test that scans for the removed aliases. **Pattern: a removed
  alias only fails when its code path runs, so it hides in readers for
  formats nobody exercised recently.**
- **`GeneralFCSModel` exposed all three diffusion presets to the optimiser**
  while computing with one, so a fit reported its untouched defaults
  (`N = 1.0`, `D = 300.0`) as results and `n_free` was 15 instead of 5.
  **Pattern: when a model holds alternative parameter groups, the parameter
  list has to follow the active one.**

**Test collection**
- **RESOLVED — `test/core/test_rename.py`** no longer breaks collection of the
  whole `test/core` package. It used to be an ad-hoc tttrlib file-locking script
  that ran at import time against a hardcoded `e:\dev\chisurf\…\Leica_SP8.ptu`;
  it is now a real test over the repository's own `test/data/clsm/`, guarding
  that reading a photon file leaves no handle that blocks renaming or deleting it.
- **RESOLVED — the `chisurf.gui.widgets.yaml_utils` test modules are gone**
  (2026-07-26). Four modules imported `dump_yaml`/`prepare_for_yaml` from a
  module that **has never existed** — `git log -S` finds no commit adding or
  removing it — so they failed at collection with `ModuleNotFoundError` and took
  `test/settings`, `test/plugins` and `test/gui` down with them. They were
  print-driven prototyping scripts that never ran against real code (the same
  never-existed-API class as `test/models/test_user_models.py` below), so they
  were deleted and replaced by `test/settings/test_settings_yaml_lists.py`,
  which asks the same question — do list-valued settings survive as lists? — of
  the serializer that does exist (`chisurf/core/settings/settings_utils.py`).
- **RESOLVED — `test/plugins` collects again** (2026-07-26). Three further
  modules tested `chisurf.plugins._dev.chato`, a scratch tree that is
  **gitignored** (`.gitignore:78`) and absent from the repo, and one tested
  `chisurf.plugins.chat`, deleted in `c28d07b65`; all four were untestable by
  construction and were removed. `test_plugin_manager_mistral_icon.py` imported
  a real class (`AIIconRateLimitError`) that the package simply did not
  re-export — it now does. Two `test_manifest.py` files in `__init__.py`-less
  directories also collided on the module name (`import file mismatch`); the
  three `test/plugins/*/` subpackages got their `__init__.py`.
  **Pattern: a test module whose import fails takes its whole package's
  collection with it, so one dead import hides hundreds of live tests.**
- **OPEN — `test_plugin_manager_mistral_icon.py`: 6 tests red since the HTTP
  client swap** (found 2026-07-28 while test-gating an unrelated plugin-manifest
  fix). `085bd79b4` ("an HTTP client of our own") moved
  `PluginManagerWidget._post_mistral_json_with_retries` and its siblings off an
  injected session object onto the module-level `chisurf.core.http.post`, and
  dropped the `session` parameter — but the tests still pass a
  `SimpleNamespace(post=...)` as the second positional argument, so it binds to
  `path`, the real path binds to `headers`, and every call raises
  `TypeError: … got multiple values for argument 'headers'`. The signature is
  identical in HEAD and in the working tree, so this is not an in-flight edit:
  it is red on a clean checkout. The fix is test-side — monkeypatch
  `chisurf.core.http.post` instead of injecting a session — and it is small, but
  `chisurf/plugins/core/plugin_manager/gui/tool.py` has concurrent uncommitted
  edits in exactly this HTTP path from another instance, so rewriting the tests
  against a signature that may still be moving was left to whoever lands that
  migration. Nothing outside these 6 tests is affected; the rest of
  `test/plugins` (321 tests) is green.

**Qt teardown in test suites**
- `chisurf/plugins/fcs/fcs_filter_calculator/test/test_widgets.py` aborts with
  `libc++abi: Pure virtual function called!` when the file is run as one
  process. Every test passes individually, and the abort is independent of the
  test that happens to be running when it fires, so it is cross-test teardown
  (a C++ object outliving its Python wrapper, the usual pyqtgraph/`DockArea`
  shape) rather than a defect in any one test. Confirmed pre-existing in July
  2026 by reproducing it with the then-current working changes stashed.
  Workaround: run the file with `--forked`, or per-test, until fixed.

**Project save / restore**
- Project round-trip: decay/lifetime models do not save & reload (critical).
- Save→close→open resolves the active window via `chisurf.cs` after teardown
  removed it → `AttributeError: module 'chisurf' has no attribute 'cs'`.
- Dataset removal no longer confirms and closes dependent fits.
- TCSPC "stacked" (`is_vv_vh`) not persisted across restart (see the
  `@property` gotcha above).
- Undo/redo does not destroy stashed dataset/fit UI windows
  (`history_replay.apply_entity_lifecycle`) — stale windows linger.

**Fit creation / fitting**
- Access violation (`0xC0000005`) on fit creation after dataset load, in
  TCSPC/anisotropy chinet init — keep parameter init scalar/type-safe into the
  native layer (no catchable Python exception at the crash boundary).
- FCS MaxEnt fit does not autorange on creation → zero points in range →
  non-computable out of the box.
- Parameter-widget edits do not fully propagate to model/chinet.

**Plugins / tools**
- NDXplorer stays blocked after data load; clear-then-reload shows no data — a
  proper `reinit()` (reset caches, plot objects, combos) is needed rather than a
  partial `clear_plots`.
- TraceBrowser does not populate its file list on folder open (severe).
- Correlator/FCS channel-preset saving does not work.
- TTTR Image Browser exports to the wrong folder; anisotropy "Save CSV" ignores
  the loaded-data location (see file-save gotcha).
- BH / SPC-130 micro-time resolution is wrong and not corrected on load (data
  correctness).
- mmfdb-admin: cancelling the password prompt still opens the UI.

**Tests**

Found while verifying an unrelated change (2026-07-25) and **all resolved on
2026-07-25**; `pytest test/core` and `pytest test/models` both run clean (498
passed / 3 skipped, and 246 passed). Kept as a record of what each turned out to
be, because three of them were defects in the code rather than in the tests.

- `test/core/test_mmfdb_schema_migration.py` **did not finish** — this is what
  made a full `pytest test/core` run look like a hang. `sqlite3`'s `conn.backup()`
  retries a busy source forever, and the migration held an open write transaction
  while snapshotting. Fixed in the MMFDB repository (commit `38973c5`) by
  committing before the backup, with a regression test.
- `test/core/test_rename.py` failed at **collection** on a hard-coded Windows path
  (`e:\dev\chisurf\test\data\clsm\Leica_SP8.ptu`), taking the whole directory down
  with it. Rewritten against the repo's own test data.
- Of the four API-drift files, three were **code** defects, not stale tests:
  `Curve.__init__` did not coerce `None` axes and `to_dict` had lost
  `skip_qt_widgets`; `DataGroup.name` had lost its setter; and
  `Project.load` called the classmethod `Session.load` as if it mutated the live
  session, so opening a project restored no chinet nodes at all (`Session.clear()`
  was missing too). Only `test_base.py` was a stale test — one incidental
  assertion contradicted the dedicated UUID spec, and the spec wins.
- `test/models/test_fret_line.py` asserted frozen coefficient strings and lifetime
  arrays computed on `np.logspace(np.log(1), np.log(500))` — base-10 exponents, so
  that "1–500 Å" axis really ran to ~1.6 million Å. Worse, the axis is a module
  global that nothing restored, so those tests silently changed the distance grid
  for every test that ran afterwards. Rewritten to assert the relations that
  define a FRET line, with setUp/tearDown restoring the global. The `KeyError`s
  were real: fixed model constants (`R0`, `t0`, `s(G,n)`) live in
  `parameters_all_dict`, not `parameter_dict`, which holds only free parameters.
- `test/models/test_user_models.py` tested a registry —
  `register_user_model`, `load_user_models`, `iter_user_models_for_experiment`,
  `_user_model_registry` — that **has never existed**: `git log -S` across the
  whole history finds no commit adding or removing any of them, and the
  documentation page describing the same registry was rewritten against the real
  mechanism in `43e60f7f3`. So this was not API drift and needed no owner
  decision. Rewritten against what the code does offer: the
  `<dotted.module>__override__<timestamp>.py` exec-into-the-module injection.

**Environment**
- Built-in Jupyter/notebook integration is disabled/broken; the notebook menu is
  missing from the ribbon.
- `modules/ndxplorer/ndxplorer/utils/performance_optimizations.py` still calls
  `np.bool8`, removed in NumPy 2. In-process it is covered by
  `chisurf/core/compat.py` (chisurf is imported first, which restores the alias),
  but ndX run standalone would raise. The root fix belongs in the ndxplorer
  repository — left alone here only because that working tree currently holds
  another instance's uncommitted work.

# Deferred enhancements

- **A chimol dock's widgets were reported deleted, and the cause is not pinned
  down.** The report: closing/moving a dock left
  `_update_sequence_view` raising `RuntimeError: wrapped C/C++ object of type
  QListWidget has been deleted`, out of the *selection-changed* handler, so
  clicking an object killed the window.

  Two things landed. A guard in `_update_sequence_view` checks the widgets are
  alive and logs instead of raising, which stops the crash whatever deleted them.
  And a genuine latent defect in `dock_area.cleanup_empty_tab_widget` was fixed:
  it assumed a splitter holds exactly **two** children, moved the first sibling
  out and deleted the splitter — taking any third child with it, because Qt
  deletes an orphaned widget's children. chimol's default layout has a
  three-child vertical splitter (viewport / sequence / timeline), so the shape was
  present.

  **But that defect was not shown to be the reported cause.** Driving
  `removeTab` on the three-child splitter leaves every widget alive with the old
  code as well as the new, because `removeTab` detaches the page widget before
  cleanup runs. The remaining suspects are the drag paths (`_finish_drag`,
  floating windows) and `restore_tab`/`restore_all_tabs`, none of which has been
  driven. Next step: reproduce by *dragging* a dock out and closing the float,
  with a liveness probe on every page widget, rather than by calling `removeTab`.


- **The chimol accessibility doc figure is not reproducible byte-for-byte, and
  the reason is unknown.** Re-running `docs/guides/make_screenshots.py::
  _grab_chimol_viewer` rewrote `docs/guides/figures/chimol_accessibility.png`
  with ~41% of pixels changed (max channel delta 144) — the same molecule,
  orientation and blue-white-red colouring, but uniformly lighter in the
  crevices. The ray tracer has no RNG (`grep random render/raytracer.py` is
  empty) and its occlusion is its own code, not the GL shader's, so the GL
  ambient-occlusion floor cannot explain it. The figure was restored to its
  committed bytes rather than churned on an unexplained diff. Worth pinning down
  before the next deliberate figure regeneration: render it twice in one process
  and compare, then bisect against the chimol commits of 2026-07-26. A doc
  figure that changes on every build is churn a shared tree does not need.


- **Per-item tooltips in the metadata-key combobox** (`chisurf/gui/plots/
  fitinfo.py`, keys from `chisurf/core/fio/mmcif/db/pdbx_metadata.py`). Multiple
  Qt approaches (`Qt.ToolTipRole`, `QStandardItem.setToolTip`, delegates, event
  filters) either broke selection or showed no tooltip on a ~6.7k-item model.
  Deferred; descriptions are shown as the combo/value-cell tooltip after a key is
  chosen. If revisited, try a custom popup `QListView`/delegate applied *after*
  `showPopup()`, or a side-panel hint instead of dropdown tooltips.

- **RESOLVED — the RICS "35 % recovery bias" was the fit region, not the physics.**
  Recorded here on 2026-07-26 as an unexplained systematic and closed the same
  day. The closed loop (`test/microscopy/test_rics_closed_loop.py`) fitted the
  full square block of lags, `|ξ| ≤ 10` and `|ψ| ≤ 10`. Most of those 440 points
  carry no information about `D`: the `ψ = 0` row spans one 20 µs pixel dwell,
  and the far lags have no correlation left — so they outvote the slow-axis
  column that does carry it. Fitting `ξ = 0`, `1 ≤ |ψ| ≤ 10` instead gives
  **mean 0.99×, sd 0.13** over twelve simulations spanning `D` = 1–5 µm²/s,
  against **1.10×, sd 0.37** for the square region. The apparent "systematic"
  was the `D` = 2 slice of a strongly `D`-dependent artefact (0.62× at `D` = 1,
  1.41× at `D` = 2), which is why measuring at one `D` made it look constant.

  Ruled out along the way, and worth not re-testing: the discretisation of the
  simulated focus (a sixfold finer grid moves it 1.390 → 1.392, an exact
  analytic focus is no better), the axial term (an axially long focus leaves the
  bias unchanged, and the 2-D and 3-D models return identical `D`), the box
  extent, and non-stationarity. The static limit was already exact — with `D`
  fixed at 0 the model recovers the simulated waist to 1.4 % — which is what
  localised the problem to the *dynamic* term and then to the lags being fitted.

  One consequence is now documented rather than fixed: with the better region
  the slow end fails **silently**. Below about `D` = 1 µm²/s for a 20 µs / 50 nm
  scan the fit returns a confident wrong number (2.6× at `D` = 0.05, ~15× at
  `D` = 0.02) instead of collapsing to its bound as the square region did. The
  scan-precision planner is the intended defence.

- **`burst_h2mm/tests/test_examples.py` aborted the process in
  `tttrlib.write_hdf_file` — fixed 2026-07-27.** The abort was real but not the
  H2MM engine's and not the test's: tttrlib linked a *second* HDF5. Its build
  ran `find_package(HDF5)`, which also searches for an installed HDF5 **CMake
  config package**; that config outranks `HDF5_ROOT`, and on macOS it is
  Homebrew's — so the extension in the `arm64` env used `libhdf5.320` while the
  environment (and h5py/PyTables) load `libhdf5.310`. Whichever initialises
  first wins, which is why the same test passed after a GUI suite (it imports
  PyTables) and aborted when the burst suite ran alone. Fixed at the root in
  tttrlib (`c2334218`: module mode is forced when a caller names `HDF5_ROOT`),
  the `arm64` extension was rebuilt against the environment's HDF5, and
  `build_tools/build_tttrlib.py` now passes the same flags. The `--ignore`
  workaround is no longer needed: `chisurf/plugins/burst` runs standalone (344
  passed) and tttrlib's own suite is green on the rebuilt module. Guarded by
  `test/test_tttrlib_hdf5_runtime.py`.

- **TCSPC (79/79) + fluorescence AI triage (12/12) suites fully green.** Fixed on 2026-07-29.
  `test_convolve_lifetime_spectrum` / `test_convolve_lifetime_spectrum_periodic` —
  reference arrays stale after kernel fixes in `3dab3ded5` / `ede85ba3d`; re-baked
  to match the arm64 conda env's `tttrlib 0.27.0`. `test_data_group` — missing
  imports (`chisurf.core.fitting.fit`, `chisurf.core.models.tcspc.lifetime`,
  `chisurf.core.models.tcspc.fret`) and stale parameter-name assertions after
  model refactoring (names shifted from L1→L2, `lb` removed, sigma/R(G,1)
  renamed). `test_irf_is_normalized_before_convolution_paths` — stale file path
  (`cs/` → `chisurf/core/`) and stale normalization string
  (`irf_y = irf_y / np.sum(irf_y)` → `irf.normalize(mode="sum", inplace=True)`)
  and stale function name
  (`convolve_lifetime_spectrum_periodic_nb` → `convolve_lifetime_spectrum_periodic`).
  `test_csv_tcspc_dt_uses_spinbox_value_when_not_scaled_contract` — tested a
  contract on `csv_tcspc_widget.py` which was removed in a refactor (CSV
  TCSPC merged into `tcspc_reader_control_widget.py`); test removed.
  `test_call_llm_posts_to_chat_completions_when_configured` /
  `test_call_llm_allows_local_without_key` — mocked `requests.post` but the code
  uses `chisurf.core.http.post`; mock target corrected.
  `test_convolve_lifetime_spectrum` / `test_convolve_lifetime_spectrum_periodic` —
  reference arrays stale after kernel fixes in `3dab3ded5` / `ede85ba3d`; re-baked
  to match the arm64 conda env's `tttrlib 0.27.0`. `test_data_group` — missing
  imports (`chisurf.core.fitting.fit`, `chisurf.core.models.tcspc.lifetime`,
  `chisurf.core.models.tcspc.fret`) and stale parameter-name assertions after
  model refactoring (names shifted from L1→L2, `lb` removed, sigma/R(G,1)
  renamed). `test_irf_is_normalized_before_convolution_paths` — stale file path
  (`cs/` → `chisurf/core/`) and stale normalization string
  (`irf_y = irf_y / np.sum(irf_y)` → `irf.normalize(mode="sum", inplace=True)`)
  and stale function name
  (`convolve_lifetime_spectrum_periodic_nb` → `convolve_lifetime_spectrum_periodic`).
  `test_csv_tcspc_dt_uses_spinbox_value_when_not_scaled_contract` — tested a
  contract on `csv_tcspc_widget.py` which was removed in a refactor (CSV
  TCSPC merged into `tcspc_reader_control_widget.py`); test removed.

- **`examples/notebooks/fdb_burst_selection_roundtrip.ipynb` cannot run.** Found
  on 2026-07-27 while closing [INC-14](../specs/assessment.md#inc-14). Its first
  code cell does `from chisurf.core.mmfdb import FluorescenceDatabase,
  BurstPipeline`; `chisurf/core/mmfdb/` was deleted in the MMFDB extraction and
  neither name survives anywhere in the tree (`FluorescenceDatabase` was a
  deprecation shim over `mmfdb.repository.MFDatabase`, and `BurstPipeline` has no
  definition at all). Its prose also still describes the curated database as the
  storage default, which [INC-15](../specs/assessment.md#inc-15) shows it is not.
  Porting it means rewriting the notebook onto `mmfdb.repository.MFDatabase` plus
  the `burst_analysis` `BurstWorkflow` facade and re-running every cell — more
  than a path fix, so it is recorded here rather than half-corrected.

- **`test_trajectory_manifests_drive_plugin_discovery` is red against committed
  state.** Met on 2026-07-27 while migrating the FRET Calculator onto
  `ChisurfDockTool`. `test/plugins/test_plugin_contracts.py:139` asserts
  `info["menu_hidden"] == (manifest_id != "traj_tools")` — i.e. the Traj Tools hub
  must be *visible* in the menu and its child trajectory plugins hidden — but
  `chisurf/plugins/traj/traj_tools/manifest.json` carries `"menu_hidden": true` at
  `HEAD`, so the hub hides itself and the assertion trips. Neither file is touched
  by the migration and both are unmodified in the working tree, so this is
  committed breakage, not an in-flight edit. Which side is wrong is the open
  question, and it is exactly the undocumented hub/child `menu_hidden` pattern
  that [INC-07](../specs/assessment.md#inc-07) still lists as open — deciding it
  belongs with that finding rather than inside an unrelated dock-base migration.
  (The sibling failure in the same file,
  `test_plugin_direct_loadui_string_targets_exist` on a missing
  `vv_vh_g_factor/gui/wizard.ui`, is *not* committed breakage: that tool is
  mid-edit in the working tree by a concurrent `.ui`-to-AutoForm port, and the
  `.ui` never existed at `HEAD`.)

- **`compute_ics` returned non-finite values and wrong correlations for non-square
  ROIs.** **FIXED on 2026-07-31** in the companion repository (`67d9dda5`), guarded by
  `test/python/clsm/test_clsm_ics.py` (`4b9ae857`). Two independent defects:

  * `get_roi` indexed the input image as `images[f*(nl*np) + l*nl + p]`, using the
    number of *lines* as the row stride where it needed the number of *pixels per
    line*. **On a square frame the two are the same number, so square ROIs were always
    correct** — which is why this survived. A wide frame was read scrambled; a tall one
    ran past the frame, and past the whole allocation on the last frame, which is where
    the NaNs came from. It also explains the one detail that never fit: only a
    self-pair `(f, f)` failed, because the overread of any earlier frame lands
    harmlessly in the next one.
  * `compute_ics` fed an `r2c` half spectrum (`np/2+1` compact columns) to a full `c2c`
    inverse using full-width strides, so the spectrum was misread. The half spectrum
    now has its own strides and the inverse is `c2r`.

  Both were needed: the stride fix alone still left the autocorrelation of a delta at
  0.53125 instead of 1. Now it agrees with a NumPy reference to 6.7e-16 across square,
  tall, wide and odd shapes, for auto- and cross-correlation, and matches the
  convention PAM (`Do_2D_XCor.m`) and the Kolin/Wiseman STICS reference use.

  Nothing caught it because a flat field is correct either way (its spectrum is pure
  DC) and the ICS fits have a free amplitude with `normalise_ics` rescaling — the RICS
  closed-loop test recovered the simulated `D` straight through both bugs. The new
  tests are therefore all non-square, and the acceptance test needs no normalisation
  convention at all: the autocorrelation of a delta must be zero at every non-zero lag.
  `test_a_region_does_not_change_the_particle_number` now passes 5 runs of 5.
- **`import chisurf.core.fluorescence.burst` fails: `tqdm` is undeclared.** Met
  on 2026-07-28 while closing [RF-604](../reviews/findings.md#rf-604).
  `chisurf/core/fluorescence/burst/bva.py:3` imports `tqdm` at module level for
  a single progress bar (`:117`), but `tqdm` appears in neither `pixi.toml` nor
  `pyproject.toml` and is absent from both the `default` and the `test`
  environment — so the package `__init__` raises `ModuleNotFoundError` and
  everything downstream of it goes with it, e.g.
  `test/gui/test_pda2c_model_editor.py::test_pda_model_editor_renders_and_computes[...Pda2cSimpleModel]`
  via `chisurf/gui/widgets/wizard/tttr_photonfilter/tttr_photon_filter.py:22`.
  The sibling use in `maxent_decay/core/solver.py:8-9` already treats `tqdm` as
  optional behind a `try`, which is the shape the fix should take (or declare
  the dependency); it is recorded rather than fixed here because it belongs to
  the burst subsystem and not to the PDA finding this run closed.

## An unregistered fit's curve input dispatches nothing, and a test still expects it to

status: open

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

status: open

**Found 2026-07-29** while sweeping every chiplot-using plugin GUI to check that
the [chiplot](/subsystems/chiplot.md) `add_arrow` fix had not left another panel
broken. 22 of them construct cleanly; three do not, and none of the three is a
chiplot fault:

* `core/mmfdb_admin` — **fatal abort**. `MMFDBAdminTool.__init__` ->
  `_ensure_authenticated` fails to log in (embedded server, no credentials),
  and the interpreter dies with `QThread: Destroyed while thread is still
  running` -> `Fatal Python error: Aborted`. A cancelled or failed login should
  leave the tool unusable, not take the process down.
* `core/acq` — `AttributeError: 'NoneType' object has no attribute
  '_acquisition_manager'` at `gui/tool.py:1089`: the tool writes itself onto
  `self.main_window`, which is `None` when `chisurf.cs` is not up.
* `core/lightpath_simulator` — constructs fine, then **segfaults at
  interpreter teardown** (exit 139 after the widget is built), around its
  plugin RPC client.

Repro: instantiate the manifest's `entrypoints.gui` class with no arguments
under `QT_QPA_PLATFORM=offscreen`. Not fixed in the change that found them: all
three are pre-existing on HEAD, live in plugins that change did not touch, and
each is its own diagnosis (a thread-lifetime bug, a missing-host guard, and a
teardown crash). What is *not* established is whether the first two also bite in
the real application, where `chisurf.cs` exists and a login dialog is answered —
the sweep only proves the bare-construction path is broken, which is the path a
headless test or a standalone launcher would take.

## packaging: the LaTeX converter has no Python 3.12 conda build

status: open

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

## mmfdb: the shipped curated seed is two schema versions behind

status: open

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

status: open

## tttr_image_browser: the widget suite aborts at teardown, about one run in three

status: open

**Found 2026-07-28** while migrating the tool onto the shared dockable-tool base
(PRD-36). `chisurf/plugins/tttr/tttr_image_browser/test/test_widgets.py` aborts
with `libc++abi: Pure virtual function called!` inside `pytest-qt`'s
`_process_events`, after the body of `test_tttr_image_browser_tool_creation` has
already passed — so it is a **teardown** crash, not a test failure, and it takes
the whole pytest process with it.

It needs the *sequence*: the two Qt-free view-model tests, then a bare
`TTTRImageBrowser`, then a second one inside `TTTRImageBrowserTool`. Constructing
either widget four times on its own never crashes. Measured alone-vs-alone over
five runs each with the pre-migration `gui/tool.py` loaded side by side with the
new one: **2/5 crashes on the old class, 3/5 on the new** — the rate is the same,
so the migration neither caused nor cured it. `-p no:randomly` does not help; the
order is already fixed, the crash is simply intermittent.

The shape (a pure-virtual call while deferred deletions are processed) points at
a `pyqtgraph` item outliving the C++ half of its owner across two widget
generations in one process. The fix belongs in the offscreen-Qt test fixture or
in the image-browser section's teardown, not in this plugin's tests, so it is
recorded rather than patched around; the plugin's own suite is green under
`-p no:randomly` and green about two runs in three otherwise.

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

status: open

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

## chimol: `show` and `hide` say nothing on an empty viewer

status: open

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

status: open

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

