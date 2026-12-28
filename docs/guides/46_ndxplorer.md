---
type: Guide
title: Exploring & fitting multidimensional data (ndX)
description: ndX (the ndxplorer package, formerly written out as ndXplorer) is ChiSurf's interactive explorer for tables with many columns — burst data (E, S, lifetime, brightness, …), imaging-derived parameters, or posterior draws.
tags: [guides, fitting, bursts, tcspc, lifetime, imaging]
---

# Exploring & fitting multidimensional data (ndX)

**No data at hand?** With nothing loaded, the empty map offers **Load example**: a simulated burst table (five populations with known FRET efficiency and stoichiometry, written once to the settings folder under `demos/ndxplorer`). The guided tour starts from it.

:::{admonition} Theory
:class: seealso
See {ref}`concept-multidimensional-exploration` for what a burst parameter space
is, why constants are fitting parameters, and how a marginal fit works;
{ref}`concept-accurate-fret` for the static FRET line this guide recovers.
:::

## What it does

ndX (the `ndxplorer` package, formerly written out as *ndXplorer*) is ChiSurf's
interactive explorer for tables with many columns — burst
data (E, S, lifetime, brightness, …), imaging-derived parameters, or posterior
draws. You **project** the cloud onto one or two axes, **gate** a sub-population,
**overlay** a parameterised curve, and **fit** that curve to the data on screen
— the two-dimensional distribution or an axis's marginal histogram — using
ChiSurf's own least-squares engine. Constants
(background, detection-efficiency ratios, Förster radius, donor-only lifetime)
are editable `FittingParameter`s that can be linked to a real ChiSurf fit, so the
calibration and the fit stay in sync.

## Launching

ndX is one window, drawn the same way on the desktop, in
ChiSurf and in a browser tab. It runs standalone or connected to a ChiSurf RPC
server (the latter enables the analysis {ref}`bridges <concept-md-bridges>`;
phasor analysis needs no ChiSurf, see [Phasor plots](#phasor-plots-are-overlays)):

```bash
python -m ndxplorer                              # standalone (also: ndxplorer)
python -m ndxplorer --folder "burstwise_All 0.1500#30"   # open a burst-analysis folder
python -m ndxplorer --file data.bur --size 1400x900      # a file, in a larger window
python -m ndxplorer --chisurf-rpc localhost:5555 # linked to a ChiSurf server
python -m ndxplorer.app.web                      # the same app in a browser tab
```

`--host native|tk` picks the window (native wgpu + glfw by default, Tk when
those are missing). The subcommands `python -m ndxplorer filter` and
`python -m ndxplorer image` gate a burst folder or render a parameter map
without opening a window.

Load an MFD table (a burst `.csv`/HDF5, or a ChiSurf posterior export). Each row
is one burst; each numeric column is a selectable axis.

(guide-ndx-in-chisurf)=
### ndX in ChiSurf

In ChiSurf, **Tools → Views → ndX** (the ribbon button) opens the same
application in a ChiSurf window. Messages ("Loaded 500 rows from …", what a
fit or a save did) appear in the **status bar** along the window's bottom edge,
with the axes — and, over the map, the point under the pointer — at its right. So do the tools that hand ndX a table: the
trace browser's one-click ndX, the MMFDB admin's *Open in ndX*, the imaging
tools' pixel table, H2MM's dwell table, the burst-selection output and the
ALEX Suite's E–S step. Hosted, the window gets what only ChiSurf has:

- **Send selection to** (right-click on the map; a submenu) — the gated bursts are exported as
  *Burst IDs* and the PDA, FCS, TCSPC-decay or PCH tool opens on them with its own
  settings, nothing is computed for you (the {ref}`bridges <concept-md-bridges>`).
  **File → Save → Burst IDs…** exports the same IDs without opening a tool.
  The IDs appear in the Datasets workspace as a **Burst IDs** folder under the burst run;
  any PDA, FCS or micro-time-histogram tool takes them from there (*Input* table).
  Hover a Burst IDs row for its gates and burst count. Double-click it for the full record
  (gates, source burst table, lineage, one row per burst) in the Table Viewer; see
  {doc}`120_pda_histograms`.
- **File → Import → From MMFDB…** — pick a burst selection registered in MMFDB
  (you must be logged in to ChiSurf's MMFDB) and open it here. **File → Save →
  Burst IDs…** then records the saved selection mask and gate settings in that same
  authenticated database, linked to the selected input artifact. The source
  artifact is not modified. Opening or merging another table detaches that
  identity; select it again through MMFDB before expecting write-back. If login
  expires or recording fails, the burst-ID files remain saved and the status
  reports the failure.
- **Open in ndX** on the right-click menu of a fit's *Chain diagnostics* panels
  opens the project's stored sampling chain here (see {doc}`39_parameter_uncertainty`
  §10). Outside ChiSurf the same file opens through **File → Import → ChiSurf
  project (\*.cs.pto)** or a drop; a project with several stored chains asks
  which one.
- The **constants** appear in the **Global View** as the group *ndX*, where a
  fit parameter can be linked to one; closing the window withdraws them.
- The **FRET** menu (calibration, save, load) and the **calibration restore**
  on opening a `.pto` are the app's own and work the same outside ChiSurf.

Phasor plots are not a hosted extra: they are ordinary overlays, the same in
and outside ChiSurf ([below](#phasor-plots-are-overlays)).

The ChiSurf shell docks the app. A
script or a tool reaches the open window — or has ChiSurf open one — with:

```python
from ndxplorer.core.data_source import DataSource
from chisurf.plugins.ndxplorer.gui.app import open_in_ndx, show_table_in_ndx
from chisurf.plugins.ndxplorer.calibration_bridge import find_ndx_windows

open_in_ndx("burstwise_All 0.1500#30")    # a folder, a .pto or a table file
show_table_in_ndx(DataSource.from_columns({"I_DD": dd, "I_DA": da}))  # in-memory
find_ndx_windows()                          # the open windows' constants and data
```

(guide-ndx-playback)=
## Play the measurement back

:::{admonition} Theory
:class: seealso
See {ref}`concept-md-playback` for why a static plot cannot tell a drifting
sample from a stable one with broader populations.
:::

Every burst carries the macro-time at which it was detected, so a burst table is
a time series and the plot you open is an integral over the whole acquisition.
The **Playback** panel at the top of the plot controls gates the plot on a slice
of one column and steps it. It starts folded — click the header to open it.

Every block of the plot controls folds the same way (**Playback**,
**Histogram**, **z axis**, **Draw Mask**, **Selection**), so the settings you set
once can be put away while you scrub. The panels themselves are drag-and-drop
dock tabs: drop one on an edge of the window to split the layout, or onto another
tab to stack them.

The axis is chosen from the data when a file is loaded — `Mean Macro Time (s)`
for a burst folder, the frame index for an image stack — and any other numeric
column can be picked in the **Axis** combo.

| Control | What it does |
| --- | --- |
| **Steps** | How many slices the range is cut into. The slice width is the range divided by this, so a one-hour and a one-minute measurement take the same time to play. A frame index starts at one step per frame. |
| **Step** | Which slice is on screen. Drag to scrub. |
| ◀◀ ◀ ⏸ ▶ ▶▶ | Step, play, stop. Pressing a play button again stops it; pressing the opposite one reverses. |
| **Mode** | *Window* — one slice, the population as it was then. *Integrate* — everything up to the current step, so a population that arrives late is visible as it arrives. *Stack* — no gating, the whole measurement (how a file opens). |
| **Speed** | Steps per second. A redraw takes a few tens of milliseconds, so above roughly 30 fps steps are dropped rather than shown faster. |

The readout under the controls names the slice and the number of points in it.

Playback is a gate like any other, so every other panel follows it: the marginals,
the 2-D map, a Gaussian fit and a curve fit all see only the surviving points. A
selection added with **Select** (in the *z axis* panel) while a slice is on screen records that slice
as part of the gate, so it keeps meaning the same thing after the playback moves
on.

To watch one population rather than the whole cloud, gate it first and then play:
the marginal of a gated blob over time is the cleanest way to see a state
depopulate.

## Constants: edit, fix/free, and link

The **parameter table** holds the calibration constants as `FittingParameter`s.
Each row has a value, a **fixed** box, and bounds — the same compact fitting-table
widget used across ChiSurf. Editing a value recomputes every derived column live.

To keep one number consistent between a fit and the explorer, **link** a constant
to a ChiSurf fit parameter (for example ndX's `tauD0` to the donor-only
lifetime of a TCSPC {doc}`lifetime fit <10_lifetime_anisotropy_fitting>`). The
linked constant then tracks the fit — re-fit the lifetime and the FRET columns
update. Constants default to **fixed**, so fitting a curve never silently moves
your calibration; free one deliberately and it joins the fit as a
[data parameter](#fitting-a-constant-moving-the-data-onto-the-curve).

## Overlay a curve and fit it to the data

1. Select the axes. The 2-D distribution is drawn, with a marginal per axis.
2. **Add an overlay curve** and type an expression in `x` — a static FRET line
   `1 - x/tau0`, a Gaussian `a*exp(-(x-mu)**2/(2*sig**2))`, or any expression
   the safe engine accepts. Undefined names become the curve's parameters.
3. They appear in the **same fitting-parameter table** as the constants and as a
   fit's parameters: a value, a **fixed** box and bounds per row, editable with
   the wheel, and a right-click **link** menu. Linking a curve parameter to a fit
   (a FRET line's `tau_d0` to a measured donor lifetime) makes the drawn line
   follow that fit.
4. Press **Fit** and choose what to fit against: the **displayed data**
   (one point per populated x column of the 2-D distribution) or an axis
   **marginal** (bin counts with Poisson weights). Free parameters are
   optimised, fixed ones held — including constants and linked parameters, whose
   values belong elsewhere. The fit reports a reduced $\chi^2_r$ and redraws the
   overlay.

### Lines pushed from another tool

In the {doc}`FRET-line tool <82_fret_lines>`, **Push to ndX** sends the computed
lines to the open ndX windows. ndX switches to fluorescence-weighted lifetime
on x and efficiency on y before adding the lines. Quantity hints `tau_f` and
`e_fret` resolve to columns such as `Tau (G|G)` and `FRET efficiency` when
there is exactly one match. The species-weighted lifetime `tau_x` is not a
substitute. If the table has missing or ambiguous columns, the push is rejected
rather than drawn on unrelated axes; the tool reports that rejection.

The resolved x/y column names stay with each line in the session. Changing to
another projection hides it; returning to its own projection shows it again.
**Save CSV** in the Overlays tab exports only lines drawn on the current axes.
A bad batch (conflicting projections or invalid coordinate lengths) changes
neither the axes nor existing overlays.

From Python, use explicit column names when aliases would be ambiguous:

```python
app.add_overlay_lines([{
    "name": "Reference line",
    "x": [0.0, 4.0], "y": [1.0, 0.0],
    "axes": {"x": "Tau (G|G)", "y": "FRET efficiency"},
}], source="My analysis")
```

```{figure} figures/ndxplorer_overlay_axes.png
:width: 100%

Measured MFD bursts in the ChiSurf ndX host after pushing a FRET line from a
reversed E/lifetime view: x is now `Tau (G|G)`, y is `FRET efficiency`, and
the orange line is bound to that projection. The Overlays tab lists it as a
tabulated curve, without fit parameters.
```

(phasor-plots-are-overlays)=
### Phasor plots are overlays

A phasor plot is a map whose axes are the phasor columns (`g (G|G)` against
`s (G|G)` on an image table), so its reference geometry is overlay curves
from the **Equation** list, and the apparent lifetimes are equations:

- **Universal circle** — $g = 1/(1+(\omega\tau)^2)$, $s = \omega\tau/(1+(\omega\tau)^2)$,
  $\tau$ from 0 to ∞ (a *parametric* curve, $\tau = \tan t/\omega$);
- **Lifetime points** — markers at single-exponential lifetimes, labelled
  "τ ns" (a *point set*; edit the t values and the label format);
- **FRET trajectory** — the donor quenched as $\tau_{DA} = \tau_0(1-E)$, $E$
  from 0 to 1, from the donor-only point to (1, 0); a donor-only fraction
  `x_DOnly` and a background fraction `bg` pull it inside the circle. Also
  **FRET trajectory (distance)**, **(Gaussian distance)**, **(WLC distance)**
  (worm-like chain: `t` is the contour length in Å, `lp` the persistence
  length; exact Kratky-Porod distance distribution), the
  **Two-component mixing line**, the **Iso-phase line** and the
  **Iso-modulation arc**.

Each has the frequency `f` (MHz) and `harmonic` as parameters, linked on Add to
the constants **f_rep** and **harmonic** of the Parameters tab (and `tau0` to
`tauD0`), so one edit there moves every phasor curve. The columns
`tau_phi` and `tau_m` ($\tau_\phi = s/(\omega g)$,
$\tau_M = \sqrt{1/(g^2+s^2)-1}/\omega$, $\omega = 2\pi f_{rep} n$) appear
wherever the table has g and s columns (per channel: `tau_phi (G|G)`).

```{figure} figures/ndxplorer_chisurf_phasor.png
An image table on g/s with three overlays from the list: Universal circle
(white), Lifetime points (yellow, 0.5–8 ns) and FRET trajectory (red, from the
4 ns donor-only point to (1, 0)). The Overlays tab shows each curve's x(t),
y(t), t range or t values, and its f / harmonic linked to f_rep / harmonic.
```

#### The background: `Bg_<detector>`, a rate times the burst's duration

A background is a **rate** per detector of the setup, `Bg_G|G`, `Bg_R|G`,
`Bg_R|R` (`Bg_A|A` for a detector called `A|A`), in **kHz**. A burst collects it
for as long as the burst lasts, so its background photons in a detector are
`Bg_<detector>` × `Duration (ms)` (kHz × ms = photons) — the burst's duration,
the window every detector's photons of the burst were counted in (a detector's
own `Duration (<det>) (ms)` is the span between its first and last photon: 0 for
one photon, −1 for none, not a time a background accumulates over). The
background is taken off the burst's **photon counts**, and E, S and the
proximity ratio are ratios of counts:

$$F_D = N_{G|G} - \mathrm{Bg}_{G|G}\,T,\quad
F_A = N_{R|G} - \mathrm{Bg}_{R|G}\,T - \alpha F_D - \delta F_{AA},\quad
F_{AA} = N_{R|R} - \mathrm{Bg}_{R|R}\,T$$

In the Parameters tab the leakage $\alpha$ is the constant `alpha`, and the direct excitation $\delta$ is the constant
`beta`. Do not enter the excitation-flux ratio $\beta$ of {doc}`41_accurate_fret` there; ndX's `r` is its inverse.

The window's `Fg`, `Fr` and `Fy` are these three divided by the burst's
duration $T$, in kHz; the duration cancels in the ratios. Values are not cut at
0; a settings folder saved before 25 Dec 2026 takes the shipped definitions on
loading. Ratios of the per-detector **count rates**
are not ratios of counts: each rate is divided by its own detector's photon
span. A table without photon numbers has nothing else and uses them. On simulated bursts with a known background (E = 0.30, S = 0.50,
`test_background_rates.py`) the shipped equations give E 0.300 / S 0.500; the
earlier rate-minus-placeholder form (`Bg` 1.2, `Br` 0.6 kHz) gave E 0.32 /
S 0.53, and even with the true rates the rate ratios gave E 0.31.

**Where the values come from.** When ndX opens a run Burst Analysis wrote
(`m000.pto/<run>`), the `Bg_<detector>` values are the run's own background,
per detector, in this order: a **buffer** measurement's rate (Data
Selection's Buffer row, in the run's calibration report), else the run's
**strict selection** of background photons around its bursts
(`<run>/background`, written by the Background step), else the measurement's
inter-photon estimate of all photons. The tooltip of each row in the
Parameters tab says which, and how much time it was measured over. A detector
of the bursts with no stored background gets `Bg_<detector>` = 0 and says so.

```{figure} figures/ndxplorer_background_parameters.png
The Parameters tab on a measured FRET sample without a buffer measurement: `Bg_G|G`
1.945, `Bg_R|G` 0.670, `Bg_R|R` 0.391 kHz from the strict selection around the
run's bursts, the tooltip naming the run and the 2410 s of background it kept.
```

A settings folder written before these definitions (`~/.ndxplorer` from an
ndX before 25 Dec 2026) takes the shipped definitions of ndX's equations on load, and its
retired constants (`Bg`, `Br`, `By`, `B_<detector>`, `n_bg`, `g_bg`, `s_bg`)
are dropped; the user's own equations and values stay.

#### Referencing the phasor to the instrument and removing background

A phasor computed from raw micro-times carries the instrument: the IRF's
position rotates it and the background shrinks it, so an image's pixels sit
*outside* the universal circle and `tau_phi` is meaningless. ndX corrects the
columns with equations in the form of tttrlib's `DecayPhasor`: the background photons of the row are taken out, then
the phasor is divided by the IRF phasor,

$$z_{corr} = \frac{z}{(1 - f_{bg})\, z_{irf}},\qquad
z = g + i s,\; z_{irf} = g_{irf} + i s_{irf},\;
f_{bg} = \mathrm{Bg}_{det}\,T / N_{det} .$$

A flat background (dark counts, the uncorrelated background a buffer shows) has
the phasor 0, so only its share $f_{bg}$ of the photons enters. The columns are
`g corr`, `s corr` (referenced to the IRF only: no detector, no background
rate) and `f_bg`, `g corr`, `s corr` per detector (`(G|G)`, `(R|G)`);
`tau_phi` / `tau_m` read `g corr` / `s corr`. A table without a burst
duration (a pixel table) has `f_bg (<det>)` = 0. The constants (Parameters
tab, defaults meaning *no correction*): `g_irf`, `s_irf` per channel (1, 0) and
the `Bg_<detector>` above.

**FRET > Phasor reference from IRF…** fills `g_irf`, `s_irf` per colour with
tttrlib from an IRF (scatter or mirror; or a dye of known **reference
lifetime**, whose place on the circle is divided out,
$z_{irf} = z_{ref}(1 - i\omega\tau_{ref})$) at `f_rep` × `harmonic`, its flat
background (dark counts) removed first. Compute shows the values, Apply writes
them. A channel without an IRF (an `R|G` detector the mirror did not reach) is
refused rather than turned into a phasor of noise.

```{figure} figures/ndxplorer_phasor_reference_dialog.png
FRET > Phasor reference from IRF… on the image test table (made from
`pq_ht3_clsm.ht3`, 32 MHz), with its mirror measurement `crn_clv_mirror.ht3` as
IRF: green g_irf = 0.981, s_irf = 0.181 (3.6 % dark counts removed).
```

```{figure} figures/ndxplorer_phasor_uncorrected.png
Before: `g (G|G)` against `s (G|G)` with the Universal circle (f_rep 32
MHz). The cloud lies outside the circle, rotated by the IRF's phase.
```

```{figure} figures/ndxplorer_phasor_corrected.png
After: `g corr (G|G)` against `s corr (G|G)`. The cloud is on the circle;
the median pixel moves from (0.69, 0.47), outside, to (0.79, 0.33), inside, and
`tau_phi (G|G)` is 2.4 ns. The remaining spread is shot noise: a pixel of one
frame holds 3–30 photons.
```

### Fit through the cloud, not through a summary of it

**Fit through** decides what the curve is compared with, and it matters more
than it sounds.

The obvious thing — reduce each x column to one point and fit the curve through
those — cannot describe a **population**. A blob is round: reduced column by
column it becomes a *horizontal streak* across its own columns, and no static
FRET line follows both that streak and the donor-only population further along.
Fitting a real measurement that way put the line beside the population and ended
it a nanosecond past the donor-only cluster.

- **the cloud** (default) fits the curve to the distribution itself. Every
  populated bin pulls on the curve, weighted by what it counted, and a bin more
  than a couple of bins away stops pulling harder — so the curve follows the
  populations and ignores the junk around them. This is what puts a static FRET
  line through the FRET population *and* through the donor-only cluster at its
  end.
- **the population of each column** reduces a column to its densest
  population (the local mode). Useful when the curve really is a function of x
  and you want that reading.
- **the mean of each column** is the plain weighted average, for a distribution
  you know to be single-peaked. Note that the average of a *mixture* lies where
  nothing is — on real data the column mean runs some $0.1$ in $E$ below the
  FRET population's ridge.

**Scan first** (on by default) evaluates a coarse grid over the free parameters
before fitting and starts the fit at the best point, then keeps whichever of
that fit and the fit from your own start ends lower. A least-squares run only
goes downhill from where it starts, and a constant that scales the data against
a curve parameter that scales the model is exactly the degenerate pair that
strands it. See
[finding the minimum](../concepts/parameter_uncertainty.md#finding-the-minimum-before-describing-it).

### Fitting a constant: moving the data onto the curve

Below the curve's parameters the fit dialog shows a second table: ndX's
own constants — the ones an equation actually reads. Freeing one puts it in the
same optimisation, but it does something different there. A constant is not part
of the curve: it is an input of the equations that build the plotted axes, so
moving it moves the **burst population**, not the line. Every step of the fit
re-derives the derived columns and re-reduces them, on the bin edges and columns
the fit started with.

That is how a detection-correction factor is determined in the first place: fix
the static FRET line at the donor lifetime you measured, free `gG/gR`, and the
fit returns the $\gamma$ for which the population sits on the line. The same
works for `alpha` (leakage), `beta` (direct excitation), the background rates or `PhiA`/`PhiD`.

Three things worth knowing:

- **It is slower** — a step costs a recompute plus a re-reduction, so this is
  seconds where a curve-only fit is milliseconds. A progress bar with a Cancel
  button runs in the dialog meanwhile; stopping puts every parameter back.
  Only the columns the fit reads (the two plotted axes) are recomputed per step,
  and only the rows visible when it started, which is what makes it seconds
  rather than minutes.
- **The fitted value lands in the Parameters tab**, and the plots — the
  histograms and the overlay curves with them — are rebuilt from the data the
  fit ended on. (A curve is drawn in bin coordinates, so every redraw of the
  histogram redraws the curves over it: they always describe the plot you are
  looking at.) The other derived
  columns, which the fit skipped, are brought up to date in the same breath. The
  constants table and the dialog show the same parameters, so there is nothing
  to copy across.
- **Free one constant at a time.** Calibration factors trade off against each
  other and against the curve's own parameters (scaling the data is nearly the
  same as scaling a slope), so a fit with several freed at once will find *a*
  solution rather than *the* solution. When the factors themselves are what you
  are after, the photon-statistics route in
  {doc}`accurate FRET <41_accurate_fret>` estimates them jointly.

The same works from a script. Fit a curve to the displayed distribution:

```python
from ndxplorer.analysis.curve_fit import fit_equation_to_histogram

counts, x_edges, y_edges = np.histogram2d(tau, E, bins=(60, 60))
res = fit_equation_to_histogram(
    "1 - x/tau0", {"tau0": 3.5}, counts, x_edges, y_edges,
)
print(res.ok, res.chi2r, res.params["tau0"])   # -> the static-line lifetime
```

...or to a marginal, which is the same engine over 1-D counting data:

```python
import numpy as np
from ndxplorer.analysis.curve_fit import bin_centers, fit_equation_to_marginal

counts, edges = np.histogram(E, bins=70, range=(-0.1, 0.9))
x = bin_centers(edges)

res = fit_equation_to_marginal(
    "a1*exp(-(x-m1)**2/(2*s1**2)) + a2*exp(-(x-m2)**2/(2*s2**2))",
    initial={"a1": counts.max(), "m1": 0.05, "s1": 0.03,
             "a2": counts.max() * 0.6, "m2": 0.45, "s2": 0.06},
    x=x, counts=counts.astype(float),
    constant_names=["Bg_G|G"],   # any constant in the equation is fixed by default
)
print(res.ok, res.chi2r, res.params["m2"])   # -> FRET peak position
```

### Curves that trace a line rather than evaluate one

The predefined FRET lines are not `y = f(x)`: they sweep a mean distance and
return the `(tau, E)` pair of arrays they trace out. Those have no `ParseModel`,
so they are optimised through the function itself: for a trial set of parameters
the line is traced, and each data point's residual is its **distance to that
line**, measured in units of the point's own uncertainties (the column width
across, the population's standard error up). Parameters named `num_points` (and
the like) set the curve's *resolution*, not its shape, and start fixed.

A distance rather than a vertical offset, because a traced curve does not span
the whole plot: interpolating it onto the data's x gives a point the line does
not reach *no* residual at all — so the optimiser is rewarded for making the
line **shorter** until it covers only what it already fits, which is exactly
what a static FRET line did. It collapsed to $\tau_{D0} \approx 1$ ns, covering
a third of the columns, and reported a better $\chi^2$ for it.

Fitting the cloud, that same distance is weighted by what the bin counted and
flattens off beyond a couple of bins, and everything pushed *outside* the
plotted range is charged for — otherwise a fit with a free constant has a
trivial way out: shove the population off the axes, and a cloud with nothing in
it matches every curve perfectly.

Two warnings that fall out of this, and are the reason the **fixed** box matters:

- A traced line can be **degenerate**. The Gaussian-distribution static line
  depends on the Förster radius and the distribution width only through their
  *ratio* (the distance axis scales with $R_0$), so fitting both recovers the
  ratio and an arbitrary pair — $R_0 = 29\,\text{Å}, \sigma = 4.2\,\text{Å}$
  fits a line generated with $55$ and $8$ just as well. Fix $R_0$ at the value
  your dye pair gives and the width comes back right ($\sigma = 7.96$ for a
  truth of $8$, with $\tau_{D0} = 3.50$ for $3.5$).
- The line only constrains where it *is*. Data beyond the traced span
  contributes nothing, which is a feature — but a start so far off that the line
  misses the cloud entirely has no gradient to follow. Drag the parameters until
  the overlay is near the data, then fit.

For a persistent handle you can edit and re-run (fix/free a parameter, change
bounds, fit again), build a {py:class}`~ndxplorer.analysis.curve_fit.CurveFit`
with `build_marginal_fit(...)` / `build_histogram_fit(...)` and call
`.set_fixed(name, True)` / `.run()`. `seed_from_group(curve.parameter_group)`
takes the values, bounds and fix/free straight from the curve's own table, and
`write_back(...)` returns the result to it.

Constants are attached to such a handle as
{py:class}`~ndxplorer.analysis.curve_fit.DataParameters` — the parameters plus
the callback that re-derives the data for them:

```python
from ndxplorer.analysis.curve_fit import DataParameters

def refresh(changed):                 # changed: the names that moved
    recompute_columns(changed)        # ndX: data_source.compute_columns(...)
    return x, y, ey                   # the fit's target, on the same x grid

cf.attach_data_parameters(DataParameters(parameters=[gamma], refresh=refresh))
gamma.fixed = False
result = cf.run()
print(result.data_params["gG/gR"])
```

`refresh` must return the same number of points every time — hold the columns
with `ridge_from_values(..., keep=...)`, which reports an emptied column as
`nan` instead of dropping it. In the window this is done by
`ndxplorer.analysis.curve_fit_setup.build_data_parameters(...)`, and `cf.set_progress(cb)` reports each
step to `cb(step)` — return `False` there to stop the fit.

Three numerical details are load-bearing, and all three are easy to get wrong:

- Reduce the **unbinned** values (`ridge_from_values`), not the y bins. A binned
  column mean only moves when a burst crosses a bin edge, so the optimiser's
  finite difference measures a derivative of exactly zero and the fit returns
  instantly, unchanged.
- Take that difference over a **per-mille step** (`FINITE_DIFFERENCE_STEP`), not
  the default ~1e-8: counting data is discrete, a traced curve is a set of
  points, and a probe that small sees neither move.
- **Freeze the weights.** The uncertainty of a reduced point is estimated from
  the data, so letting it move with the fit hands the optimiser a way to lower
  $\chi^2$ that has nothing to do with the curve — blur the population and every
  residual shrinks. Taken once, at the start, and held (`freeze_weights`).

## Worked example: two smFRET populations and the static FRET line

A mixture of a **no-FRET** species and a **FRET** species is the canonical test.
Simulate each burst's efficiency with binomial shot noise and place it on the
static line $\tau = \tau_0\,(1 - E)$ (see {ref}`concept-accurate-fret`):

```python
rng = np.random.default_rng(3); tau0 = 4.0
N = rng.integers(40, 200, 6000)
Etrue = np.r_[np.full(2400, 0.02), np.full(3600, 0.50)]
E = rng.binomial(N, Etrue) / N
tau = tau0 * (1 - E) + rng.normal(0, 0.05, E.size)
```

Fit the **E marginal** with two Gaussians (the snippet above) — it recovers the
no-FRET peak near $0.02$ and the FRET peak near $0.50$. Fit the **static FRET
line** through both clusters with a one-parameter model — the overlay's own
**Fit**, against the displayed data:

```python
counts, x_edges, y_edges = np.histogram2d(tau, E, bins=(60, 60))
res = fit_equation_to_histogram("1 - x/tau0", {"tau0": 3.5},
                                counts, x_edges, y_edges)
print(res.params["tau0"])   # -> 4.04 ns
```

`fit_equation_to_histogram` reduces each $\tau$ column to its densest
population — the dialog's *the population of each column* — and that lands
0.9 % above the 4.00 ns the bursts were made with. It is the data, not the
optimiser: the lifetime carries its own scatter (0.05 ns here), so a column
mixes bursts of neighbouring efficiencies and its densest $E$ sits toward the
population's centre, the errors-in-variables flattening of a slope. The
dialog's default, **the cloud**, fits every populated bin and returns
$\tau_0 = 4.007$ ns ($\chi^2_r = 0.19$) on the same table.

```{figure} figures/ndxplorer_marginal_fit.png
:name: fig-ndxplorer-marginal
:width: 100%

Left: every burst lies on the static FRET line $E = 1 - \tau/\tau_0$ fitted
through the displayed 2-D data ($\tau_0 = 4.04$ ns for a truth of 4.00).
Drawn by `make_figures.py::fig_ndxplorer` from the code above. Right: the E marginal fitted with two Gaussians
via ndX's `fit_equation_to_marginal` engine. The FRET peak (broad) is well
described; the near-zero-efficiency peak is shot-noise-discretised rather than
Gaussian, so its $\chi^2_r$ is elevated — the cue to hand that population to a
{ref}`PDA bridge <concept-md-bridges>` for a shot-noise-aware line shape.
```

(ndx-gaussian-panel)=

## Fit 2-D Gaussians to the populations on the map

A marginal is a projection: two populations that overlap in $E$ can be well
separated in $S$. The **Gaussian Fit** dock fits the populations in the plane
they are actually separated in. Theory: {ref}`concept-md-2d-gaussians`.

1. **View → Fit Gaussians** opens the dock (the menu entry toggles it; the
   window remembers whether it was open). **Select point** is ticked; click a
   population on the 2-D map. A component is added with its centre at the click
   and its width estimated from the bins around it, and its 1σ / 2σ / 3σ
   ellipses appear on the map. The clicked centre starts **Fixed** — you placed
   it — so the fit moves widths, correlation and weights; untick *Fixed* to let
   it move too, or turn that default off in **Settings** (*Fix new means by
   default*). (**add** puts one
   in the middle of the visible map instead; **del** removes the selected row.)
2. Press **Fit**. Expectation–maximisation optimises every free parameter
   against the bursts inside the visible range — not against the binned image, so
   the answer does not move when you change the binning.
3. **Select** turns the chosen rows (the only one when there is one) into $n\sigma$ selections (the **Selection
   σ** box sets $n$), which is how a fitted population becomes a gate a
   [bridge](#from-marginal-to-full-model-bridges) can hand on.

Each Gaussian is six **rows** of the same parameter table used everywhere else in
ChiSurf — centre $x$, $y$, widths $\sigma_x$, $\sigma_y$, correlation $\rho$ and
weight $w$, each with its own value and **Fixed** box. They are stacked rather
than spread across the panel, because six numbers side by side is a dozen columns
and the dock does not have them; a row names the Gaussian it belongs to
($x_1$, $\sigma_{x,1}$, …), and selecting one selects that Gaussian.

- **Hold what you know.** A *Fixed* centre — a clicked one, or the donor-only
  corner you typed — is held *inside* the fit, while that component's width and
  weight are still optimised.
- **Link what is shared.** Right-click a cell → **Link…** and pin the
  parameter to another one: a parameter of a ChiSurf fit, an ndX constant, or the
  matching parameter of another Gaussian (to test a mixture against one shared
  width). A linked parameter is held by the fit and follows its master, so
  re-fitting the thing it is pinned to moves the ellipse on the map.
- **Bounds are armed** where a value outside them is meaningless ($\sigma \ge 0$,
  $|\rho| \le 1$, $w \ge 0$), and shown in the table's *Lo* / *Hi* columns.
- **del** and the **Delete** key both remove the selected Gaussian; **Save** /
  **Load** write the components, with their held flags, to JSON/CSV alongside
  the histogram, the model and both marginals.

```{figure} figures/ndxplorer_gaussian_panel.png
:name: fig-ndxplorer-gaussian-panel
:width: 100%

The Gaussian-fit panel after fitting two simulated populations — the parameter
table, stacked one parameter per row so the panel stays narrow. The second
component's x centre was held (ticked *Fixed*, returned unchanged at 0.74)
while everything else was optimised onto the data.
```

(ndx-population-wise)=

## Population-wise parameters: one value per population

Any parameter — a constant, an overlay curve's, a Gaussian's — can hold **one
value per population**: right-click its row and choose **Make vector…**, give
how many populations (`2`: populations 0 and 1) or their names (`HF, LF`), and
the burst column that says which population a burst is in (**Picked by**,
`Cluster Label` by default; a calibration writes `Population` with probability
columns `P(FRET n)`). The row becomes an expandable `name [n]` with its
*(global)* value — what a burst in no population gets — and one element per
population, each with its own value, fixed flag, bounds and link.
**Populations…** changes the populations, **Make scalar** drops the elements.

What a vector *does* depends on where it is:

- **A constant** is evaluated burst by burst in the equations: a burst takes its
  population's element (or the probability-weighted mix).
- **An overlay curve** is drawn **once per population**, each curve tinted from
  the curve's colour and labelled with its population at its right end. A curve
  parameter *linked* to a vector constant does the same with the constant's
  elements. Its **Fit** is one **joint fit**: the displayed data is split by the
  vector's column (every population sees the same bins, weighted by
  membership), each population gets the fit the curve would get alone, and the
  optimiser moves the shared parameters once and each element for its own
  population only. The status line reports the overall and each population's
  reduced $\chi^2$ (`χ²ᵣ[0]=1.27, χ²ᵣ[1]=1.13`), and the fitted elements are
  written back into the curve. The constants that shape the data are not offered
  to a population-wise fit.
- **A Gaussian** becomes one component **per population**: a burst of
  population *q* is drawn from $\sum_k w_k[q]\,\mathcal N(\mu_k[q], \Sigma_k[q])$,
  where a vector parameter takes its element for *q* and every other parameter
  is shared. The EM fits an element from its population's bursts and a shared
  parameter from all of them; the map draws each population's ellipses (tinted,
  labelled at the centre) and the marginals each population's curve, weighted by
  its share of the bursts. Unlike adding a second Gaussian, the population a
  burst belongs to is *observed* (the column), not inferred. **Save** keeps the
  vectors (the JSON carries the parameter state), **Load** restores them.

```{figure} figures/ndxplorer_curve_populations.png
:name: fig-ndxplorer-curve-populations
:width: 100%

An overlay curve $S = 1/(\Omega + \Sigma E)$ on the cal1 measurement whose
$\Omega$ is a vector over two populations: one curve per population, labelled
`[0]` and `[1]`; the curve's table shows the vector opened.
```

```{figure} figures/ndxplorer_gaussian_populations.png
:name: fig-ndxplorer-gaussian-populations
:width: 100%

One Gaussian whose centre $x_1$ is population-wise, fitted to cal1's two FRET
populations (label column from $E < 0.5$): centres 0.32 and 0.78, widths
shared.
```

From a script, the same fits are
{py:func}`~ndxplorer.analysis.curve_fit_populations.build_population_fit`
(``ndxplorer.analysis.curve_fit_setup.build_curve_fit_for`` picks it for a
curve with a vector) and
{py:func}`~ndxplorer.analysis.gaussian_populations.fit_population_mixture` /
``write_population_fit``.

(ndx-find-projections)=

## Find the informative projections

Instead of paging through the axis combos, let ndX rank the views
(theory: {ref}`concept-md-ranking`).

1. Load the burst table and choose **View → Find informative projections…**,
   directly below *UMAP*; **View → Find informative projections (z axis)…**
   ranks the third axis instead. Both entries are greyed out until a table is
   loaded, as *UMAP* is.

   ```{figure} figures/ndxplorer_view_menu_rank.png
   :name: fig-ndxplorer-view-menu-rank
   :width: 50%

   The two ranking entries in ndX's View menu, below UMAP.
   ```

2. The panel opens and starts at once, ranking by **Separation**: which views
   split the bursts into clearly separated islands — donor-only, acceptor-only
   and FRET species in $E$ vs $S$, a dynamic population off the static FRET
   line. **Rank by** switches to **Correlation** (parameters that move
   together); with a gate, a painted mask or a *Cluster* run it also offers
   **Classes** (views that keep them apart). For Separation, **Bursts** can
   weight each burst by its photons or keep only bursts with at least **Min
   photons**, since dim bursts are wide and fill the valleys.
3. The table fills while it computes, best first, with the score as a bar and
   the number of **Islands**. The selected row's line under the table says
   what the number means (e.g. *5 islands holding 40 %, 16 %, 16 %, 14 %, 8 % of
   the 5000 sampled bursts; 58 % sit clearly inside one*) and which other
   parameters are the same view. **Pause** stops, **Start** continues; closing
   the panel pauses and reopening resumes. Changing **Rank by**, **Classes**,
   **Bursts** or **Sample** pauses and the next **Start** ranks again.
4. **Click a row** to set x and y. When the ranking finishes the best row is
   applied. Picking axes by hand marks their row, so you see where your own
   choice ranks. The filter box narrows the rows to a parameter name. **Show
   islands on the map** colours the map by the islands of the view on the axes.
5. **Use islands as clusters** labels every burst of the table by the island of
   the view on the axes. The labels become the clusters (*Cluster Label* and
   *Cluster Probability*) and a column *Island Label (x vs y)*; the islands are
   numbered by size, the largest first. **Label** chooses which bursts get a
   label: *Whole islands* labels every burst in an island's catchment basin,
   *Cores only* the bursts clearly inside an island, so that the bursts between
   two species keep −1.

The panel dims the rest of the window while it is open. Close it (**×**) to see
the view it has set; the islands stay on the map.

```{figure} figures/ndxplorer_find_projections.png
:name: fig-ndxplorer-find-projections
:width: 80%

The cal1 ALEX measurement (44 270 bursts, 5000 of them sampled) ranked by
Separation in ndX: 406 pairs of parameters, best first. The second row is
selected, proximity ratio against stoichiometry $S$, with five islands; the
line under the table gives their shares.
```

```{figure} figures/ndxplorer_find_projections_map.png
:name: fig-ndxplorer-find-projections-map
:width: 80%

The same view after the panel was closed: proximity ratio (x) against
stoichiometry (y), the map coloured by the five islands (*Show islands on the
map*).
```

From Python, the scores are plain functions on arrays:

```python
from ndxplorer.analysis.projection_scores import ProjectionRanker, RankingTable

table = RankingTable(columns)                        # a dict of name -> array
ranker = ProjectionRanker(table, "populations")      # or "correlation"; "separation"
ranker.prepare()                                     #   needs RankingTable(labels=...)
scored = sorted((ranker.compute_score(s), s) for s in ranker.iterate_states()
                if ranker.compute_score(s) is not None)
best = ranker.row_for_state(*scored[0])
print(best.cells, best.tooltip)
```

## From marginal to full model: bridges

A marginal fit gives peak positions and widths. To resolve the shot-noise
distance distribution ({doc}`PDA <11_pda2c>`), the multi-exponential donor decay
({doc}`lifetime <10_lifetime_anisotropy_fitting>`) or the diffusion/dynamics
({doc}`FRET-FCS <16_fret_fcs>`) of a gated population, use a **bridge**: gate the
sub-cloud, and ndX resolves the selection to its bursts' photons and starts
the matching ChiSurf fit over the RPC link, overlaying the result back in the
parameter space. See {ref}`concept-md-bridges`.

## Session state in the measurement

A `.pto` measurement remembers how you last looked at it. When you open one
that holds a saved **session**, ndX returns to it after the bursts load: the
x/y/z parameters with their bins, ranges and log/norm/auto flags, the weight,
the colormap, log counts, the colour limits and the NaN/inf masks, the gates
(intervals, 2-D Gaussians, painted masks, drawn regions), the clusters (also
*Use islands as clusters*) with the chosen cluster and the colouring, the
overlay curves (equations, colours, parameters and their per-population
vectors), the Gaussian Fit components, the constants and — when you changed
them — the equations, the playback settings and the settings of the *Find
informative projections* windows. The status line says when the restored
session was saved.

- **File → Save session** (Ctrl+S) writes it now. The window also saves it
  when you open another file and when you close the window, but only if the
  view changed since it was restored or saved — opening a file and closing it
  leaves the file untouched. There is no timed autosave: the measurement keeps
  the last five sessions, and each is a state you chose to leave behind.
- **File → Revert to saved session** goes back to the newest saved one;
  **File → Forget session** removes them all from the file.
- A session saved on a different table (another burst search, other columns,
  another number of bursts) is applied where it still fits; the status line
  lists what was not restored ("gate G (no column 'Tau (G|G)')", "cluster
  labels (the table has another number of rows)").
- If another program (ChiSurf) is writing the file, the save says so and the
  window carries on; save again once that program is done.
- In the **browser** the dropped file is an in-memory copy: the session is
  written into it, and **File → Download .pto with session** hands the file
  back as a download (on a desktop it saves a copy where you choose).
- A newer calibration wins: if a FRET calibration was stored after the session
  (FRET → Save calibration), its constants are kept and the session's are not.

The window layout (docks, marginal sizes) is yours, not the measurement's, and
stays in `~/.ndxplorer/ndxplorer_layout.json`. The session is one JSON object, `ndx_session`, of the mmfdb artifact
kind `analysis_view_state`, with its schema version, the ndX version and the
identity of the table it was made on.

```{figure} figures/ndxplorer_session_restored.png
The cal1 measurement reopened: axes, bins, colormap, the photon gate, the two
clusters coloured, the overlay line, and "Restored the session saved …" in
the status line.
```

## See also

- Theory: {ref}`concept-multidimensional-exploration`, {ref}`concept-accurate-fret`.
- `ndxplorer/analysis/curve_fit.py` (engine); {src}`chisurf/core/support/expressions.py`
  (safe equation engine); histogram fitting alternative:
  {doc}`FRET-efficiency histogram fitting <29_fret_histogram_fitting>`.
- Tool: **ndX** (`chisurf/plugins/ndxplorer/`).
