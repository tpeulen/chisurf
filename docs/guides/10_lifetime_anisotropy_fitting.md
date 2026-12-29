---
type: Guide
title: Fluorescence lifetime and anisotropy decay fitting
description: Fit lifetimes to a fluorescence decay with its IRF, judge the fit and read the errors; fit the polarised decays VV and VH with the Anisotropy Wizard.
tags: [guides, tcspc, lifetime, anisotropy, fitting, decay, photons]
---

# Fluorescence lifetime and anisotropy decay fitting

## What it does

Time-correlated single-photon counting (TCSPC) records the arrival time of each
photon relative to the excitation pulse, building a **fluorescence decay**. The
decay is the fluorophore's intensity response convolved with the instrument
response function (IRF):

$$I(t) = \mathrm{IRF}(t) \ast \sum_i a_i\,e^{-t/\tau_i}.$$

Fitting the lifetime spectrum $\{a_i, \tau_i\}$ reports on the environment and,
for a FRET donor, on the transfer efficiency — a shorter average lifetime means
higher FRET. Polarised detection additionally gives the **anisotropy decay**
$r(t) = r_0\,e^{-t/\rho}$, whose rotational correlation time $\rho$ reports on
rotational mobility (and on dye/protein tumbling).

:::{admonition} At a glance
:class: tip
**Aim.** Lifetimes and their fractions from a fluorescence decay; with two
polarized decays also the rotational correlation times and $r_0$.

**Data.** The decay and the instrument response (IRF), recorded with the same
settings. For anisotropy: the decays VV and VH with their two IRFs, and the
$G$ factor. Without data of your own: **Load example** in the Anisotropy Wizard.

**Time.** About 15 minutes for a lifetime fit, 30 minutes for the anisotropy.

**Result.** For the example the numbers are given in
[Check your result](#check-your-result).
:::

:::{admonition} Theory
:class: seealso
The reconvolution model, IRF, multi-exponential decay, average-lifetime
definitions, and the scatter/background/pile-up nuisances are covered in
{ref}`concept-tcspc-lifetime` (the fitted equation and every row of the editor:
{ref}`concept-tcspc-lifetime-summary`); the anisotropy decay, the G-factor, and
the rotational-correlation-time model are in {ref}`concept-anisotropy`
({ref}`concept-anisotropy-summary`). This guide shows how to fit in ChiSurf.
:::

## In ChiSurf

### A lifetime fit, step by step

You need the decay and the IRF as two curves with the same channels.

1. **Read both curves.** In the **Read data** dock choose *Experiment* `TCSPC`
   and the *File type*: `TXT/CSV` for a text file, `Becker-SDT` for an `.sdt`
   file, `TTTR-file` for a photon file (give the routing channels under
   **Detector**). For a text file set *Skip rows*, **Header**, the columns,
   the *Channel width (ns)* and the *Repetition rate (MHz)* of the laser; the
   file does not tell them. Then press **Add data…** and choose the decay and
   the IRF ({doc}`/manual/data_import`). To cut the photons of a photon file
   first, use *Spectroscopy → Decay → Histogram-Microtime*
   ({doc}`89_microtime_histogram`).
2. **Add the fit.** Select the decay in **Datasets**, choose `Lifetime` under
   **Model** and press **Add fit**.
3. **Give the IRF.** In the **Analysis** dock open **Convolution**, press
   **Choose…** beside **IRF** and pick the IRF. Leave **Excitation** on
   *Periodic* for a pulsed laser and check `rep`, the repetition rate (MHz).
4. **Fit.** Press **Fit**. The range was chosen from the data; **Auto range**
   chooses it again, **First point** and **Last point** set it by hand.
5. **Judge.** $\chi^2_r$ stands in the corner of the plot. It must be near 1,
   and the weighted residuals and their autocorrelation above the decay must
   show no pattern. The shift `ts` of the IRF must stay within a few channels.
   If the residuals have a pattern, press **add** in **Lifetimes** and fit
   again. Keep the second lifetime only if $\chi^2_r$ falls clearly and the
   pattern is gone ({doc}`78_model_comparison_and_batch`).
6. **Read the error.** The column *Error* is one standard deviation, from the
   curvature of $\chi^2$ at the optimum. For an interval that does not assume
   a parabola open the *Parameter scan* tab of the fit window and press
   **Smart scan** ({doc}`/manual/parameter_scan`,
   {doc}`39_parameter_uncertainty`).
7. **Save.** *File → Fits → Save Current Fit…* writes the curves, the values
   and a report ({doc}`/manual/saving__exporting_the_results`).

Example: the donor-only decay of the IBH sample in the source code
(`test/data/tcspc/ibh_sample`, `Decay_577D.txt` with `Prompt.txt`; *Skip rows*
8, **Header** ticked, *Channel width (ns)* 0.0141; the installers do not contain
the test data). One lifetime gives 4.157 ± 0.001 ns with $\chi^2_r$ = 1.57 and
`ts` = −0.6 channels. With a second lifetime $\chi^2_r$ is 1.17: 4.205 ns and
1.44 ns, the second with an amplitude of 0.054 beside 1 of the first.

Without a decay of your own, *Spectroscopy → Decay → Synthetic Decay
Generator* makes one with an IRF and noise: **Generate**, then **Fit group**.

### The model editor

The **Analysis** dock shows the decay model as tables of parameters:

```{figure} figures/tcspc_lifetime_editor.png
:name: fig-tcspc-lifetime-editor
:width: 90%

The TCSPC lifetime model editor. **Convolution** selects the IRF curve and the
**Excitation** (*Periodic*, *Single pulse* or *Full*); **Generic** holds the scatter
`sc` and background `bg` amplitudes and the background and measurement times
`tBg` / `tMeas`; **Lifetimes** is
an add/remove table of amplitude–lifetime pairs ($x_L$, $\tau_L$) with
normalization and linking; **Anisotropy** adds the polarised $r(t)$ model.
```

Each group in {numref}`fig-tcspc-lifetime-editor` corresponds to a factor in the
reconvolution model of {ref}`concept-tcspc-lifetime`: the **Lifetimes** table is
the $\sum_i a_i e^{-t/\tau_i}$ spectrum, **Convolution** applies the
$\mathrm{IRF}\ast(\cdot)$, and **Generic** adds the scatter/background terms.
Unticking the checkbox of the **Convolution** group drops the
$\mathrm{IRF}\ast(\cdot)$ factor — the model is then the ideal decay itself (tail
fitting), with the inter-pulse tail kept while **Excitation** is *Periodic*.

A parameter table in a narrow dock drops whole columns rather than scrolling
sideways: first the bounds (**Lo**, **Hi**, **Bounds**, and the **Prior**), then
**Error** (or the link columns, where a table has them), then **Fixed**. The name
and the value are always shown. Widen the dock and the columns come back in
reverse order. While a column is hidden this way, hovering a row lists the
hidden cells in its tooltip.

```python
import numpy as np
from chisurf.core.fluorescence.tcspc.convolve import convolve_lifetime_spectrum

n, dt = 4096, 0.016                        # channels, ns/channel
t = np.arange(n) * dt
irf = np.exp(-0.5 * ((t - 0.6) / 0.05) ** 2); irf /= irf.sum()

def decay(spectrum):                       # spectrum = [a1, tau1, a2, tau2, ...]
    out = np.zeros(n)
    convolve_lifetime_spectrum(out, np.asarray(spectrum, float), irf, -1, t)
    return out

d_noFRET = decay([1.0, 3.5])               # single 3.5 ns donor
d_FRET   = decay([0.6, 3.5, 0.4, 0.7])     # + a 0.7 ns FRET-quenched fraction
```

## The Anisotropy Wizard (time-resolved anisotropy)

*Tools → Wizards → Anisotropy Wizard*
builds the linked VV/VH global fit from four
measured curves. It fits VV and VH themselves, linked, never the ratio $r(t)$ (forming the ratio first
destroys the Poisson weights). The window has the six steps listed on the left, each with a check mark
once it is complete; **Back** and **Next** (bottom right) walk them, **Guide** starts the guided tour and
**Help** opens the background text.

1. **Data.** **Load example** fills in four simulated files (one 4 ns lifetime, one 2 ns rotation,
   $r_0 = 0.38$) with matching reader settings. Otherwise type or paste the four paths (IRF VV, IRF VH, Data VV, Data VH), use **Browse**, or drop the
   files on the window (a dropped file fills the next empty path; a dropped `.spk.json` loads spectra).
   *Two stacked VV/VH files* switches to one IRF file and one data file that hold both channels. The
   reader settings (*Bin width*, *Repetition rate*, *Header rows*, *Use file header*, *First column is
   time*) say how the text decays are read; a field that does not apply to the chosen file layout is
   greyed.

   ```{figure} figures/tr_anisotropy_data.png
   :name: fig-tr-anisotropy-data
   :width: 90%

   The Data step after **Load example**: four files found, *First column is time* ticked, so *Bin width* is greyed.
   ```

2. **Normalize IRF.** **Load / reload data** reads the files. Place the green box on a signal-free stretch
   of the IRFs (drag its edges in the plot, or type *Background from* / *Background to*): the mean of
   that region is subtracted from both IRFs and the two are scaled to the same intensity. The mouse wheel
   zooms the plot. **Export corrected IRFs** writes the two corrected curves to a file.

   ```{figure} figures/tr_anisotropy_normalize.png
   :name: fig-tr-anisotropy-normalize
   :width: 90%

   The example's raw (faint) and corrected (solid) VV and VH IRFs with the background region 240–640.
   ```

3. **Corrections.** *g-factor* corrects the different sensitivity of the two channels: a value 10 % too large lowers every
   anisotropy by about 0.035, which looks like a wrong residual anisotropy; *l1* and *l2* correct the polarisation
   mixing of a high-aperture objective (zero on a low-NA setup).
4. **Components.** The lifetime spectrum (amplitude, lifetime) and the rotation spectrum (amplitude,
   correlation time) are shared by the VV and VH fits. Double-click a cell to edit it, select a row and
   press Delete or **Remove selected** to drop it, set *Amplitude* and the time and press **Add component**
   to append one. **Save spectra** writes both tables to a `.spk.json` file, **Load spectra** reads one.

   ```{figure} figures/tr_anisotropy_components.png
   :name: fig-tr-anisotropy-components
   :width: 90%

   The two spectra of the Components step, with the example's start values (one 3 ns lifetime, one
   1 ns rotation) near but not at the simulated answer.
   ```

5. **Finish.** **Create fits** adds the VV fit, the VH fit and the global fit to the session with the
   amplitudes, lifetimes, rotation components and the three corrections linked; check that r0 is at or
   below 0.4 first. Each fit uses its IRF only over the channels the pulse occupies (*IRF start* /
   *IRF stop* in the fit's model editor): the first to the last channel more than five background
   standard deviations (and 0.1 % of the peak) above the background. The model clips the corrected IRF
   at zero, and over the whole range that would keep the positive half of the tail noise — a constant
   offset under the decay. It asks for **Load / reload data** again when the files or reader settings
   changed after loading. On **Load example** the global fit then returns χ²ᵣ ≈ 1.0 with τ 4.0 ns,
   ρ 2.0 ns and r0 0.38, the simulated values.

## Result

**Left:** IRF-convolved lifetime decays — the FRET decay (fast 0.7 ns component)
falls off faster than the unquenched 3.5 ns donor. **Right:** anisotropy decays
for three rotational correlation times.

```{figure} figures/lifetime_anisotropy.png
:name: fig-lifetime-anisotropy
:width: 90%

Fluorescence lifetime and anisotropy decays.
```

To keep one panel of a fit window, right-click it: **Export data as CSV…** writes
every curve as `<name> x`, `<name> y` columns, and **Export image…** writes the panel
as a PNG (or JPEG/TIFF by the suffix) at the size it is shown, drawn the way the fit
report draws its pictures. Both ask where to save in ChiSurf's own file dialog.

## Check your result

In the Anisotropy Wizard press **Load example**, walk to the last step, press
**Create fits** and fit the global fit. The example was simulated with one
lifetime of 4 ns, one rotational correlation time of 2 ns and $r_0$ = 0.38.
The fit must return these three values within 3 % with $\chi^2_r$ below 1.2.
A test of the program checks exactly this.

For a decay of your own there is no known answer. Check instead that
$\chi^2_r$ is near 1, that the weighted residuals and their autocorrelation
show no pattern, and that the shift `ts` of the IRF stays within a few
channels ({ref}`concept-tcspc-lifetime-summary`).

## See also

- Concept: {ref}`concept-tcspc-lifetime`.
- `chisurf/core/models/tcspc/` (lifetime, FRET, anisotropy, mixture, structural models).
- Building the decay from a photon file: {doc}`73_tttr_decay_and_correlation`.
- Lifetimes from single-molecule bursts: {doc}`21_lifetime_from_bursts`;
  ns-ALEX/PIE lifetimes: {doc}`32_nsalex_lifetime`.
- Distance-distribution FRET models: [Polymer distance distributions](03_polymer_distance_distributions.md).
- Tool: the **Anisotropy Wizard** (`chisurf/plugins/fluorescence_decay/tr_anisotropy/`), **VV/VH Anisotropy Decay** (`chisurf/plugins/vv_vh_anisotropy/`) and the **VV/VH G-Factor Calculator** (`chisurf/plugins/vv_vh_g_factor/`).

## VV/VH Anisotropy Decay (deprecated)

*Spectroscopy → Decay → VV/VH Anisotropy Decay* still opens and shows a
deprecation notice; prefer the Anisotropy Wizard above and the
[VV/VH G-Factor Calculator](../reference/plugins/vv_vh_g_factor.md). It loads one VV/VH file, applies **G-factor**,
backgrounds and a VH shift, and reports the mean $r_\infty$ over the shaded region.

```{figure} figures/vv_vh_native_primary_window.png
:width: 100%

A rotational-anisotropy example with $G = 2$. The shaded region gives the mean
$r_\infty$ over those bins — a finite-window average, not the true asymptote.
```

Its axis and shifts are in channel bins; do not read the bin axis as
nanoseconds without the measurement's time calibration.
