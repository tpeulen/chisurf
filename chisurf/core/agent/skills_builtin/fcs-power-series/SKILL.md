---
name: fcs-power-series
description: >-
  Analyse an FCS power series (saturation FCS): several correlation curves of
  the same sample measured at different known excitation powers, fitted
  together as one global fit with the photokinetic scheme, the optics and the
  diffusion coefficient linked, and only each curve's power fixed to its
  measured value. Use when the user has a power series (e.g. files named
  *_010uW, *_100uW, *_1mW, a "pwr" series) and wants the triplet/dark-state
  rates, the diffusion coefficient, or the saturation behaviour — not just one
  curve's diffusion time.
triggers:
  - power series
  - pwr series
  - saturation
  - saturation fcs
  - fcs saturation
  - power dependence
  - varying power
  - laser power series
  - triplet rate from fcs
  - dark state fcs
  - photokinetics
  - photobleaching fcs
  - excitation power series
  - uW series
  - mW series
experiments: [FCS, PCF]
uses:
  - fit-correlation
  - fit-series
tools:
  - list_files
  - load_data
  - list_datasets
  - create_fit
  - get_fit
  - set_parameter
  - link_parameters
  - list_links
  - run_fit
  - fit_report
  - export_fit_results
  - plot_fit
  - ask_user
---

# FCS power series (saturation FCS)

One saturated correlation curve does not determine a photochemical scheme:
its distortion is a product of the rates, the excitation power and the optics,
and several combinations reproduce one curve about equally well. A **power
series** breaks that degeneracy: the scheme, the optics and the diffusion
coefficient belong to the sample and the instrument, so they are the *same* in
every curve; only the power differs, and it is *known* (Widengren & Rigler,
Bioimaging 4 (1996) 149). Fitting the whole series at once with the shared
parameters linked is the measurement that determines the scheme.

## The procedure

1. **Find the series and read the powers out of the file names.** A series
   announces itself: `..._010uW`, `..._050uW`, `..._1mW`, `pwr_0.05mW.cor`,
   `pwr_0.5mW.cor`. Tell the user the order you inferred — everything
   downstream depends on it. Power may be encoded in uW, mW or W; normalise
   to **mW** (the `power` parameter of the kinetics model is in mW).
```python
import re


def power_mw(name):
    m = re.search(r"([\d.]+)\s*(uW|mW|W)", name)
    return float(m.group(1)) * {"uW": 1e-3, "mW": 1.0, "W": 1e3}[m.group(2)]


powers_mW = [power_mw(n) for n in names]
```
2. **Load every curve**: `load_data(directory=..., pattern="*.cor")`. Check
   `list_datasets` — each file is one dataset; sort them by the power you
   parsed so curve *i* gets power *i*.
3. **Create one kinetics fit per curve** with the saturation model:
   `create_fit(model_name="fcs kinetics", datasets=[...])` — the alias
   resolves to `FCS (kinetics)` (`FCSKineticsModel`). Do **not** use the
   plain `fcs` model here: it has no `power` parameter and no rate matrix,
   so there is nothing to link.
4. **Set each curve's measured power, fixed**:
   `set_parameter(parameter="power", fit=<i>, value=<power_mW>, fixed=True)`.
   The power is what distinguishes the curves and it was measured — fitting
   it would hand the optimiser a second route to the same distortion and undo
   the point of the series.
5. **Link what is shared across the series** from the first fit to the rest
   (`link_parameters(parameters=[...], source_fit=<first>, target_fits=<rest>)`):
   - the optics and instrument: `wavelength`, `extinction`, `w_r`, `w_z`
   - the sample: `D` (diffusion coefficient)
   - the whole photokinetic scheme: every `k*_*`, `sigma*_*` and `B_*` — read
     the exact names from `get_fit` (they depend on the number of states):
     ```
     from chisurf.core.fluorescence.fcs.power_series import scheme_parameter_names
     scheme = scheme_parameter_names(fits[first].model)
     ```
   Then `list_links` and confirm the free-parameter count dropped on every
   follower.
6. **Fix the instrument parameters to their known/calibrated values** on the
   source fit (`w_r`, `w_z` from a calibration measurement, `extinction` and
   `wavelength` of the dye/laser — ask the user via `ask_user` if they are not
   in the file names or metadata). Leaving them free makes them degenerate
   with `D` and the rates.
7. **Free the scheme you want to measure** on the source fit (the followers
   inherit the free flag through the link): the dark-state rates (`k2_3`,
   `k3_1` for a singlet–triplet scheme), the brightness ratios (`B_*`), and
   `D`. Per-curve `N` stays free (concentration drifts); `b` and `bg` stay
   fixed unless the data asks for them.
8. **Run all fits**: `run_fit(fits=[...])`. Check *every* chi2r, not just the
   first.
9. **Report**: the shared scheme parameters (with uncertainties from
   `fit_report`), the per-curve `N`, and the chi2r of each member. The scheme
   relaxation times per power are eigenvalues of the rate matrix — more light
   means faster relaxation; `series_relaxation_times` computes them if you
   need to show that trend.

## Units — get them right or the fit is silently wrong

* The kinetics model's lag axis is **milliseconds** (`_update_model_inner`
  reads `data.x` as ms). Correlator `.cor` files (Seidel Kristine format) are
  in **seconds**. The reader does not convert; a curve written in seconds
  fits against a model expecting ms and the diffusion time comes out 1000×
  off. When you generate or convert series files, write lag in **ms** (or
  scale by 1e-3 when writing seconds). Sanity check: a confocal diffusion
  time is ~0.1–1 ms, so `tauD`/`D` must come out in that range, not in
  seconds.
* `power` is in **mW**; `w_r`/`w_z` in **nm**; `extinction` in M⁻¹cm⁻¹;
  `wavelength` in nm; `D` in µm²/s; the dark rates in Hz (k⁻¹); the
  excitation cross-sections scale with intensity.
* The error column of a `.cor` file is the fourth column; make sure it is a
  sane, non-huge value (a `ey` of ~1e4 with `y` of ~2 makes chi2r ~1e-9 and
  the fit "perfect" — the weights are then meaningless).

## What to say

State which parameters were linked (the scheme, the optics, `D`), which were
fixed to measured/calibrated values (`power` per curve, `w_r`, `w_z`,
`extinction`, `wavelength`), and which were free (`N` per curve, the rates you
measured). A saturation scheme is only identifiable from a series — say so,
and report the per-power relaxation-time trend, not just one number. If the
series does not span enough power to saturate (all curves look alike), say
that plainly: the rates are then not constrained, and no amount of linking
fixes it.

## When it will not work

* Fewer than two curves is not a series — fit them individually
  (`fit-correlation` skill) and say a series needs at least two powers.
* If the linked fit's chi2r is much worse than each curve fitted alone, the
  "shared" quantity is not actually shared (sample changed between powers,
  drift) — report that as the finding instead of forcing the link.
* A brightness that scales every state uniformly cancels out of a normalised
  correlation curve and is not identifiable; only the ratios between states
  are. Keep the overall brightness scale fixed.
