---
type: Guide
title: Filtered FCS (fFCS / 2D-FLCS)
description: When two species share the same diffusion time but differ in fluorescence lifetime (or spectrum, or polarisation), ordinary FCS cannot separate them.
tags: [guides, fcs, diffusion, tcspc, lifetime]
---

# Filtered FCS (fFCS / 2D-FLCS)

:::{admonition} Theory
:class: seealso
The micro-time filter construction (the weighted pseudo-inverse
$F=(D^\mathsf{T}WD)^{-1}D^\mathsf{T}W$), afterpulse removal, species auto/cross
correlations, and 2D-FLCS lifetime–lifetime maps are explained in the concept
page {ref}`concept-filtered-fcs`.
:::

## What it does

When two species share the same diffusion time but differ in **fluorescence lifetime**
(or spectrum, or polarisation), ordinary FCS cannot separate them. **Filtered FCS**
({cite}`boehmer2002,kapusta2007,felekyan2012`) uses the micro-time (TCSPC) pattern as a
fingerprint: from the species' reference decay patterns it computes statistical
**weighting filters** such that correlating the filter-weighted photons yields the
*species-selective* auto- and cross-correlations. **2D-FLCS** extends this to a
lifetime–lifetime correlation map.

The filters are the weighted least-squares solution
$F = (D^\top W D)^{-1} D^\top W$ for the column-normalised pattern matrix $D$ and
the diagonal weight $W = \mathrm{diag}(1/I)$.

## In ChiSurf

```python
import numpy as np
from chisurf.core.fluorescence.fcs.filtered import calc_ffcs_filters

patterns = np.vstack([decay_species_1, decay_species_2])   # normalised micro-time patterns
filters, reconstruction, weighted_residuals = calc_ffcs_filters(total_decay, patterns)
# weight each photon by filters[:, its micro-time channel], then correlate
```

If the total decay has empty micro-time bins where a pattern still has weight
(for example a decay gated to a PIE window against an ungated pattern), pass
`empty_bins="exclude"` so those bins are left out instead of being weighted as
one-photon bins; see "Empty bins" in {ref}`concept-filtered-fcs`. For VV
and VH detectors sharing one filter, concatenate their decays and
patterns on one micro-time axis.

The tools **FCS Filter Calculator** and **2D-FLCS** (both under
**Spectroscopy → Correlation**) design the filters and compute the maps in a
window; the **Lifetime-FCS Simulator** makes data with a known answer to test
them.

### The Filter Calculator

The calculator opens at 1100 × 720. The window layout is remembered; the
analysis is not — **Save project...** keeps it across restarts (pick the saved project in
the **Data** tab to restore it). Hover a truncated legend label to read its full name.

```{figure} figures/fcs_filter_primary_window.png
:name: fig-filter-calculator-primary-window
:width: 100%

The calculator with the built-in example of convolved lifetimes: filters,
reconstruction and residuals.
```

**Spectroscopy → Correlation → FCS Filter Calculator**, or **Filter Calc...** in step 4 of the
**FCS** tool, opens with a built-in example (two lifetimes,
scatter and afterpulsing) so the panel is never empty; a measured decay (`.pto`, TTTR, or a
text histogram) picked in the **Data** tab replaces it — drop the file on the ChiSurf window to
put it in the Datasets workspace first. The window has a **Sources** tab, a **Data** tab, a **Detector setup** tab (the shared detector editor), **Auto-fit**, **Instrument** and **Info** tabs on the left and the three plots on the right:

- **Sources** — the toolbar (**Auto-fit**, **Unmix**, **Compute filters**, **Save project...**, **Export results...**, **Load example**, **Guide**, **Help**), *Inputs* (**Polarized (VV, VH)** for filters of the VV and VH detectors,
  **Reject scattered light (IRF)**, **Reject afterpulsing and dark counts**), the **Detectors** of the
  selected setup with a per-detector IRF *Width*, *Skew*, *Shift* and IRF file
  (picked in the **Data** tab for the selected row), **Global (stacked) detectors**, the **Mixed decay** with
  **Fit start / Fit stop** (TAC bins; the two lines on the reconstruction plot drag them), and the
  **Components** table (**Use** ticks one, double-click the name to rename it; select a row and press **Edit**, **Duplicate** or **Remove**; the **Add ...** buttons open a form of the component's model);
- **Data** — what the tool reads, picked from the Datasets workspace: the **Mixed decay**
  (photon streams or decay curves, several at once), a **Measured pattern** (reference decays
  added as a component), the **IRF of the selected detector**, and a saved **Project**;
- **Lifetime filters** and **Reconstruction** — the filters per component and
  detector, and data vs. reconstruction under a strip of the unmixing's weighted
  residuals on the same TAC axis;
- **Info** (per-detector fit ranges, a text summary), **Instrument** (below),
  **Auto-fit** (**Type** lifetime or FRET species, **Components / states**,
  **Lifetime min/max**, **Fit + filters**, and the fitted model's
  parameters as a table with **Fixed**, **Link...** and **Unlink**), **Detector setup** (the shared detector editor).

**Auto-fit** decomposes the mixed decay into *N* components and adds them as
species; **Unmix** fits their non-negative amplitudes and computes the
filters. **Save project...** saves the whole state (picking the project in the **Data** tab
restores it) and **Export results...** writes the filters.

```{figure} figures/17_filter_calculator.png
:name: fig-17-filter-calculator
:width: 100%

The built-in example (two lifetimes with scatter and afterpulse) after **Auto-fit** with 2
components and **Unmix**: 1.16 ns (67 %) and 3.38 ns (33 %), χ²ᵣ = 1.04. The nuisance
terms (afterpulse, scatter/IRF; grey, dashed) are fitted alongside but are not species.
```

```{figure} figures/17_filter_calculator_autofit.png
:name: fig-17-filter-calculator-autofit
:width: 100%

The **Auto-fit** tab after the fit: settings, the reduced χ², and the fitted model's
parameters (amplitudes, lifetimes, scatter, background, IRF shift, width and skew) as an editable table.
```

A component pinned on a **Lifetime min/max** bound is the fit saying the model
is not what the data hold — a real dilute smFRET sample, such as the BH SPC-132
burst recording, is not a two-lifetime mixture. Use Auto-fit components as a starting set and prefer measured
reference patterns.

### 2D-FLCS on many molecules, with error bars

Single-molecule 2D-FLCS data are one photon stream per molecule. Build the matrices
per molecule (they are summed, never mixed), then redraw the molecules for an error
on every element:

```python
from chisurf.plugins.fcs.flc_2d import api

molecules = [(d.macro_times, d.micro_times) for d in map(api.load_tttr, files)]
sep = api.separate_data_2d_fdc(
    molecules, dT_ticks=[100, 1000, 100_000], ddT_ticks=10,  # longest lag = background
    tMin=125, tMax=3050, lint_bin_factor=4, logt_imax=100,
)
matrices = sep.total()                    # lin/log, cor_lin/cor_log, short_*, fdc_1d_*
boot = api.bootstrap_2d_fdc(sep, 200, group_factor=2, seed=1)
signal, error = matrices["cor_log"], boot.std["cor_log"]
```

or from the command line, one TTTR file per molecule:

```bash
csc flc-2d bootstrap mol_*.ptu --dt 100 --dt 1000 --dt 100000 --ddt 10 \
    --tmin 125 --tmax 3050 --replicates 200 -o fdc_bootstrap.npz
```

To check a fitted map, rebuild the matrix it predicts on another binning and compare
it with the data there: `api.reproduce_2d_fdc(A, G, time_axis_ns, tau_grid=tau)`
for parameters, `api.reproduce_fit(result, time_axis_ns)` for a fit result, or
`flc-2d reproduce params.json`. See "Checking an inversion by reproducing it" in
{ref}`concept-filtered-fcs`.

The original code's own analysis scans the IRF position and averages around the best
one, fitting the log-binned matrices with a basis summed over each bin:

```python
kw = dict(irf=irf, xdata_ns=irf_t, estimates=[0, 1, 1, 0.3, 1, 3, 0.3],
          t_min_ns=0.5, t_max_ns=12.2, t_step_ns=0.004, lint_bin_factor=4, logt_imax=100)
scan = api.search_irf_rise_2d(matrices, center=310, n_points=20, **kw)
avg = api.average_2d_mem(matrices, center=scan.best, n_points=5, **kw)
```

(`flc-2d rise-search-2d` / `flc-2d average-2d` on the command line.) To fit a log matrix with the
plugin's own inversions, pass `basis=api.exp_curves(...).binned_log` and its
`tau_grid` to `api.two_d_spectrum`.

### Instrument parameters

When a species is a coupled smFRET decay rather than a plain lifetime spectrum,
its `G|G`/`R|G`/`R|R` patterns depend on the correction factors, so the filter
calculator carries an **Instrument** tab holding $\alpha$ (donor leakage),
$\beta$ (excitation rate of the acceptor under its laser over that of the donor under its laser,
$\sigma_{A|R}I_R/(\sigma_{D|G}I_G)$), $\gamma$
(detection / quantum yield), $\delta$ (direct acceptor excitation), the
polarization calibration $G$, $l_1$, $l_2$, the Förster radius $R_0$ and the
laser period.

These are **pre-filled from the detector setup** you pick in the **Detector
setup** tab. Measure them once with the [Accurate FRET tool](41_accurate_fret.md)
and press **Store calibration on setup**; every later session that selects the same setup starts
from the measured values instead of the defaults. Anything you edit here wins
over the stored value for the current session.

```{note}
$\beta$ is a *ratio*, so its neutral value is **1**, not 0. The excitation
matrix is $\begin{pmatrix}1 & \delta\\ 0 & \beta\end{pmatrix}$: at $\beta = 0$
the acceptor laser excites nothing and the acceptor-excitation (`R|R`) pattern
is identically zero, which silently removes that channel from the filters.
```

## Result

**Left:** two species with a long and a short lifetime and their measured mix.
**Right:** the statistical filters (from the real `calc_ffcs_filters`) — the
long-lifetime filter up-weights late micro-time channels, the short-lifetime
filter the early ones, so the filtered correlations separate the species.

```{figure} figures/filtered_fcs.png
:name: fig-filtered-fcs
:width: 90%

Filtered FCS patterns and filters.
```

## See also

- {src}`chisurf/core/fluorescence/fcs/filtered.py`; plugins `fcs_filter_calculator`, `flc_2d`.
- Tool: the **FCS Filter Calculator** (`chisurf/plugins/fcs/fcs_filter_calculator/`) and **2D-FLCS** (`chisurf/plugins/fcs/flc_2d/`).
