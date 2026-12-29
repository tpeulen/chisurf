---
type: Guide
title: Background rates
description: Every single-molecule measurement has a background — detector dark counts, buffer Raman/scatter, and afterpulsing — that must be subtracted from burst signals for accurate FRET, brightness and correlation.
tags: [guides, corrections, bursts, fret, correlation]
---

# Background rates

:::{admonition} Theory
:class: seealso
See {ref}`concept-smfret-bursts` for the role of background in the E/S corrections.
:::

## What it does

Every single-molecule measurement has a background — detector dark counts, buffer
Raman/scatter, and afterpulsing — that must be subtracted from burst signals for
accurate FRET, brightness and correlation. The background photon rate is read
from the **inter-photon-time distribution**: background photons arrive as a
homogeneous Poisson process, so the *tail* of the inter-photon-time histogram
(the long gaps, dominated by background) is a single exponential whose rate is
the background count rate.

## In ChiSurf

The estimator fits the raw TTTR photons, not the rows of a burst table. The fitted rate is the background, not the mean rate of a
measurement that contains bright bursts.

The tool is the side tool **Background** of the burst workflow (**Spectroscopy → Single-Molecule →
Burst Analysis**; tick **Advanced** to see the side tools below the numbered steps). It has no
menu entry of its own. Inside
the workflow the measurements and the detector definition come from *1. Data
Selection*. Opened alone (`python -m chisurf.emtk --plugin burst_background`), it takes the
photon files you pick in its **Input** section; **Load example** loads a measurement to try. The window has three docks: **Fit parameters** (the file list, *Fit
Settings* and the green **Estimate Background** button, with *Detector setup*
on a tab behind it), **Inter-photon time**, and **Rates & results** (per-detector
bars beside a table of one row per file and detector, in kHz).
Each file's rates are also recorded beside its photons. A detector setup with
more detectors simply gives more rows — a third detector gives a third bar and
line.

```{figure} figures/15_burst_background.png
:name: fig-15-burst-background
:width: 100%

The tool after *Estimate Background* on the BH SPC-132 smFRET measurement
(`G|G` = routing channels 0/8, `R|G` = 1/9). In the **Inter-photon time** dock the
points are the histogram, the lines the fitted exponential tails, and the tag
marks the fit window (3.34–4.41 ms, seeded from the data). *Rates & results*
reads 1.647 kHz for `G|G` and 0.495 kHz for `R|G`.
```

```{figure} figures/15_burst_background_fit.png
:name: fig-15-burst-background-fit
:width: 90%

The **Fit Settings** in the *Fit parameters* dock: the window edges (**Fit from** / **Fit to**, also draggable
as the band on the plot), the histogram **Bin width** (0.1 ms) and **Min counts /
bin** (1).
```

The **Fit from** / **Fit to** window is seeded on the first estimate from
quantiles of every detector's inter-photon times (so all detectors have counts
inside it) and is kept on re-estimates; moving a slider re-fits the cached
intervals without re-reading the file. A window holding fewer than three
populated bins for a detector is named in the status line.

From a script, on the same file and window:

```python
import tttrlib
from chisurf.core.fluorescence.burst import background

tttr = tttrlib.TTTR("test/data/tttr/BH/132/BH_SPC132.spc", "SPC-130")
scale = tttr.header.macro_time_resolution * 1e3          # ticks -> ms
dt_ms = background._detector_interphoton_times(tttr, {"chs": [0, 8]}, scale)
rate_khz = background.estimate_background_from_interphoton_times(
    dt_ms, tail_range_ms=(3.335, 4.412))   # 1.647 kHz; omit the window for the fraction rule
```

The `burst-background analyze FILES -s setups.json -n <setup>` command runs the
same estimate over many files, but with the **fraction rule** only
(`--tail-fraction`, fit from `max(dt)·fraction` to the end); it has no window
option. On this file the fraction rule gives 1.48 / 0.59 kHz with the default fraction 0.2, but
0.25 kHz for `G|G` and no rate for `R|G` (too few bins with counts) with 0.8, and a 1–6 ms window 1.49 / 0.63 kHz, against 1.65 / 0.50 kHz for the
seeded window: the rate moves with the window, which is why the window is the setting to check. The seeded value
agrees with a direct maximum-likelihood fit of a truncated exponential to the same
intervals (1.70 / 0.51 kHz); a fraction near 1 fits a few one-count bins and is not to be trusted.

The side tool **IRF & Background** (`burst_irf_bg`, below **Background** in the list)
additionally recovers a scatter-derived **IRF** from the same non-burst photons
(the photons the burst search rejects are the built-in scatter/background),
feeding both the correction factors and the MLE lifetime fit — with no separate
buffer acquisition. See [Lifetime from photon bursts](21_lifetime_from_bursts.md).

## Stored results

Each **Estimate Background** stores its rates with the detector definition,
reader corrections, bin width, minimum bin count and fit window, so a stored
rate says how it was obtained. Dragging the fit window re-fits on screen only;
press **Estimate Background** again to store the new result.

## Choosing the fit window

The one judgement call. The **Fit from** and **Fit to** sliders set the window in
milliseconds, and the shaded band on the inter-photon-time plot is the same
setting — drag the band or type the numbers, whichever the picture makes easier.

Both edges matter, for opposite reasons:

- **Too low a lower edge** and burst photons are fitted as background, so the
  rate comes out too high.
- **Too high an upper edge** and the fit is dominated by the far tail, which is
  bins holding one count each. On a real ALEX calibration measurement an
  unbounded window fitted 17–22 ms, where one detector has no counts at all; the
  same data over 1–6 ms gives 2.2 and 3.2 kHz. Without counts in the window there is
  no rate: the table shows **nan**, and no correction uses it.

Put the window where the points are still dense, and check that the fitted line
lies on them inside the band rather than only crossing it.

## Result

A simulated inter-photon-time histogram (2 kHz background plus bright bursts):
the first bin holds the short gaps inside bursts; beyond it the counts fall as
one exponential whose slope is the background rate. A weighted fit over the
1–4 ms window returns 1.98 kHz.

```{figure} figures/background.png
:name: fig-background
:width: 90%

Background from inter-photon times.
```

## Where the rates go

Each measurement's rates are stored in its analysis container. Once a burst
search has run, the step also takes the **strict selection** of background
photons around that run's bursts (the bursts widened by their flanks, then only
the stretches at the background's local count rate — the selection Burst MLE
uses) and stores each detector's rate with the run, as `<run>/background`
(`Detector`, `Rate` in kHz, `Source`, `Seconds`), derived from the run's burst
table. ndX opens the run with these as `Bg_G|G`, `Bg_R|G`, `Bg_R|R` (a buffer
measurement of Data Selection wins over them), and every corrected burst
quantity takes off rate × the burst's duration (kHz × ms = photons). On
a measured FRET sample without a buffer the inter-photon tail of all photons gives
1.79 / 0.69 / 0.43 kHz, the strict selection around the bursts 1.95 / 0.67 /
0.39 kHz.

The strict selection needs time at the background level. When less than 1 s
or less than 1 % of the measurement is left, as in a file where molecules are
in the focus nearly all the time, the background is **not determined**. The
record `<run>/background` then lists the detectors without a rate and gives
the reason. Every tool that takes the rates of the run says it, for example

> Background not determined: only 0.4 s (0.2% of the measurement) are at the
> background level: too little for a background. Nothing is subtracted; measure
> longer or more dilute, or give the rates of a buffer measurement.

in the entry *Background* of the Results list of the ALEX Suite, in the result
text of Accurate FRET, in the notes of Burst Variance (there: *The static
bounds are shot noise only*) and in the calibration window of ndX. Nothing
takes the place of such a background unasked. The inter-photon tail of all
photons is not used for the bursts, because molecules in the focus raise it;
the Background step still shows it and says that it is not subtracted. The
rates of a buffer measurement are used when there is one. Rates that were
determined for the same bursts before stay in use.

## See also

- {src}`chisurf/core/fluorescence/burst/background.py`, `.../irf_bg.py`; plugin `burst_background`.
- Tools: **Burst Background Estimation** (`chisurf/plugins/burst/burst_background/`);
  **Burst IRF & Background** (`chisurf/plugins/burst/burst_irf_bg/`).
