---
name: tcspc-pol-resolved
description: >-
  Analyse polarization-resolved TCSPC experiments: VV/VH (or HH/HV) decay
  pairs measured with polarized excitation, compute the G-factor from a
  reference dye (tail-matching), apply the L1/L2 polarization-mixing
  corrections, and fit time-resolved anisotropy decays (r0, rotational
  correlation times, wobbling-in-a-cone) globally across the polarization
  channels. Use when the user has VV/VH or polarized TCSPC data, asks for the
  G-factor, L1/L2, anisotropy, or a polarization-resolved lifetime fit.
triggers:
  - vv vh
  - vv/vh
  - polarization resolved
  - pol resolved
  - polarized
  - polarisation
  - g factor
  - g-factor
  - l1
  - l2
  - l1 l2
  - polarization mixing
  - anisotropy
  - anisotropy decay
  - time resolved anisotropy
  - trfa
  - rotational correlation
  - wobbling in a cone
  - hindered rotor
  - tail matching
  - hv hh
experiments: [TCSPC, Anisotropy]
uses:
  - time-resolved-anisotropy
  - fit-decay
  - global-fitting
tools:
  - list_files
  - load_data
  - list_datasets
  - get_curve
  - create_fit
  - get_fit
  - set_parameter
  - link_parameters
  - run_fit
  - fit_report
  - plot_fit
  - ask_user
  - run_python
---

# Polarization-resolved TCSPC (VV/VH) with G, L1/L2 and anisotropy

A polarization-resolved TCSPC experiment records the fluorescence decay in two
orthogonal emission polarizations, conventionally **VV** (parallel) and **VH**
(perpendicular) for vertically polarized excitation. Two things must be settled
before any anisotropy number is meaningful: the detector **G-factor**
(sensitivity ratio of the two channels) and the **L1/L2 polarization-mixing**
factors of the detection path.

The anisotropy decay is

$$r(t) = \frac{I_{VV}(t) - G\, I_{VH}(t)}{(1 - 3L_2)\, I_{VV}(t) + (2 - 3L_1)\, G\, I_{VH}(t)}$$

(see `chisurf.core.fluorescence.anisotropy.rt.rt_curves` and
`chisurf.plugins.vv_vh_g_factor.core.calculations.compute_steady_state_anisotropy`
— the L1/L2-corrected denominator is exactly `(1-3·l2)·sp + (2-3·l1)·g·ss`).

## The procedure

1. **Load the VV and VH files.** TCSPC readers accept stacked VV/VH files
   (`mode='vv/vh'` / `is_vv_vh`); when they are separate files, load both —
   `load_data(paths=["sample_vv.dat", "sample_vh.dat"])` — and read them back
   with `list_datasets`/`get_curve` to tell which dataset is which channel.
   Name files so the channel is unambiguous (`*_vv.dat`, `*_vh.dat`).
   **From a photon file, check which detector is parallel.** Routing numbers
   do not say it. With G from the reference dye's tail, the parallel channel
   is the one *above* G times the other at early times (r > 0). A swapped pair
   turns every anisotropy negative and every magic-angle sum wrong. Seen on
   real data: ch2 was VV and ch0 was VH, and the earlier analysis had assumed
   the opposite.
2. **Get or measure the G-factor from a reference.** ChiSurf's convention
   (Schaffer et al. 1999) is $G = S_\parallel / S_\perp$. It multiplies VH in
   r(t), and in the model VH carries 1/G, so in the tail of a dye whose
   anisotropy has decayed, $G = I_{VV}/I_{VH}$. The same quantity is
   $\int I_{HV} / \int I_{HH}$ when horizontal excitation exists. Tail-match a
   freely rotating dye (Rh110, fluorescein). The window must start where r(t)
   is gone, at least 5ρ after the peak (for Rh110 4 ns after the peak is safe),
   and the background must be subtracted. **Never match over the whole
   decay**: the rise and the anisotropic part bias G. `region_bounds` are in
   channels:
```python
import numpy as np
from chisurf.plugins.vv_vh_g_factor.core.calculations import calculate_g_factor_core
p = int(np.argmax(vv.y)); dt = vv.x[1] - vv.x[0]
res = calculate_g_factor_core(parallel_data=list(vv.y), perpendicular_data=list(vh.y),
                              region_bounds=[p + int(4 / dt), p + int(14 / dt)],
                              use_bg=True, bg_region_bounds=[2, p - int(1.5 / dt)])
g, g_sd = res["g_factor_corrected"], res["g_factor_stddev_corrected"]
```
   If the user already has a calibrated G, use theirs — ask with `ask_user`
   when both exist.
3. **L1/L2 (polarization mixing).** Detection-path mixing factors, set by the
   objective's NA and the optics: about 0.01–0.05 for a 1.2 NA water objective,
   larger on some setups. Use the values the lab calibrated (the user may give
   them, e.g. l1 = 0.1, l2 = 0.2). The VV channel mixes with L1, the VH channel
   with L2. They are
   estimated from a slow-rotating reference (a protein whose steady-state
   anisotropy you can predict via Perrin,
   `vv_vh_g_factor.perrin_steady_state` /
   `solve_linked_l_from_steady_state`) or from the settings
   (`chisurf.core.settings` `anisotropy` block / the TCSPC reader's
   `g_factor`, `l1`, `l2`, `link_l1_l2`). Default 0/0 means "no mixing
   correction" — state that assumption when you use it.
4. **Fit the two channels globally, not r(t) directly.** The noise in
   I_VV and I_VH is Poisson; the noise in r(t) is non-Gaussian and correlated,
   so fitting r(t) alone is statistically wrong. Create a `Lifetime` fit per
   channel (`create_fit(model_name="Lifetime", datasets=[vv_idx, vh_idx])`),
   attach each channel's own IRF (`set_irf`; see step 4a), and link the shared photophysics
   (lifetimes, amplitudes where physically shared) with
   `link_parameters(source_fit=<vv_fit>)`. The model's anisotropy group
   carries the parameters `anisotropy.r0`, `anisotropy.g`, `anisotropy.l1`,
   `anisotropy.l2` and the rotation group `rotation.time` (ρ, the rotational
   correlation time) / `rotation.amplitude` — set `anisotropy.g` to the
   reference G, `anisotropy.l1`/`l2` to the mixing factors, and leave
   `rotation.time` free.
4a. **One IRF per detector, from the reference dye.** The two detectors' IRFs
   differ in shape and delay (measured: FWHM 0.64 vs 0.70 ns, delay 0.06–0.15 ns),
   so one IRF for both leaves structured residuals that no extra lifetime
   removes. The later peak of the VH *decay* (0.29 ns here) is mostly rotation,
   not a detector delay: read delays off IRFs, not decays. Plot both IRFs with
   the decays when reporting. Extract both from the reference dye measured in
   the same session:
```python
from chisurf.plugins.fluorescence_decay.irf_estimator.core.extraction import irf_from_reference
ref = irf_from_reference(vv_rh, vh_rh, dt_ns, listed_tau_ns=4.0, dye="Rh110", g_factor=g)
irf_vv, irf_vh = ref.halves          # each normalised to one; ref.text says how it was made
```
   Measured: water-scatter IRF, χ²r 3–4; Rh110-deconvolved IRFs, χ²r 1.1–2.2
   (same decays, 10⁶–10⁷ photons).
4b. **Scripted joint fit.** The same model headless, with a Poisson deviance,
   per-channel background and IRF shift, and a magic-angle seed:
```python
from chisurf.plugins.fluorescence_decay.lltf.core.polarized import fit_polarized, PolarizedData
r = fit_polarized(PolarizedData(t_ns, vv, vh, {}), "irf_vv.dat", irf_vh="irf_vh.dat",
                  config={"lifetime_fit_parameter": {"find_optimal": False, "number_of_lifetimes": 2},
                          "polarization_parameter": {"number_of_rotations": 2}},
                  g_factor=g, l1=l1, l2=l2)
r["lifetimes"], r["rotations"], r["r0"], r["reduced_chi_square"], r["model"]["vv"]
```
   IRFs are two-column files (t, counts), one per channel. Add lifetimes only
   while χ²r drops and no component turns degenerate. Add rotations the same way.
   **Start the fit on the decay, not on the rise.** The default
   `analysis_range_parameter.start_fraction` is 0.005, which fits the whole
   rising edge. No IRF reproduces that edge to 10⁻³ at 10⁷ photons, and the
   fast rotation absorbs the mismatch. Pass
   `config={..., "analysis_range_parameter": {"start_fraction": 0.85}}` to start
   where the rise reaches 85 % of the peak. Measured on pooled 0 nM and 1 µM
   decays: χ²r 2.57 → 1.37 and 3.27 → 1.41, and b_fast left its 0.40 bound.
   **`r["model"]` covers the fit range only.** `model["time"]` starts at the
   fit start (`r["time_range"]["start_idx"]` into the data). Plot and compute
   r(t) of the model against `model["time"]`, with the data sliced
   `[start_idx:start_idx + len(model["vv"])]`. Drawn against the data's own time
   axis, the model is shifted by the fit start, and model r(t) looks wrong by
   0.2–0.3 while the fit is fine.
4c. **A series (titration, temperature): share what is physical.** The global
   tumbling time of a complex is one number for the whole series; only its
   amplitude changes with the bound fraction. Free per point, it wanders and
   swaps roles with the local rotation. Fit it globally: given the shared ρ,
   the remaining fits are independent, so the global optimum is the ρ that
   minimises the summed deviance of all points (scan, then
   `scipy.optimize.minimize_scalar`). `fit_polarized` has no fixed-parameter
   switch, so subclass `PolarizedDecay` and pin that ρ's bounds in `_optimize`
   (parameter order: fractions, lifetimes, b's, ρ's, shifts, backgrounds).
   Global GUI fits link the parameter across fits with `link_parameters` instead.
5. **Set the polarization selector.** The TCSPC lifetime model's anisotropy
   panel has a `polarization` choice (VM/VV/VH/VV-VH); set the VV fit to
   VV (1.0) and the VH fit to VH (2.0) via `set_parameter(parameter="polarization", ...)`
   so the anisotropy diagnostics window (`anisotropy_diagnostics`) can pair
   them.
6. **Run** `run_fit(fits=[...])`, then `fit_report` — check r0 ≤ 0.40 (the
   one-photon limit) and that a local correlation time is shorter than the
   global one. `fit_polarized` bounds each b at 0.4 but not their sum. A b at
   0.40, or a sum above 0.4, means the fast component is soaking up something
   else: L1/L2 too large, a wrong G, or an IRF mismatch at the rise. Report it;
   do not quote that r0 as physics.
7. **Report** r(t) (uncorrected and G/L1/L2-corrected), r0, the rotational
   correlation time(s), and state the G, L1, L2 you used and where they came
   from. Use `plot_fit` for the decay; the r(t) curves come from
   `model.rt_decays()` on the model's anisotropy group (via `run_python`).

## Interpreting

* r0 ≈ 0.38–0.40 for collinear absorption/emission dipoles; lower r0 means
  angle between them or fast local motion.
* For a globular protein, θ ≈ 0.4–0.5 ns/kDa in water at room temperature —
  use that as a sanity band, not a verdict.
* A single exponential r(t) is the rigid-rotor model
  r(t) = r0·exp(−t/θ); a plateau r∞/r0 = S² is the wobbling-in-a-cone order
  parameter — both are in the `time-resolved-anisotropy` skill.

## Pitfalls

* Never compute r(t) from the raw decays and fit that with ordinary least
  squares — fit the channels jointly (step 4).
* G ≠ 1 assumed silently is the most common wrong anisotropy; always state
  the G used, its convention (ChiSurf: VV/VH) and where it came from.
* A swapped VV/VH assignment (step 1) and a G in the other convention look
  alike: both make `VV + 2·G·VH` the wrong magic-angle sum. With G ≈ 1 the
  error is small but not zero. At 10⁷ photons it alone produces χ²r ≈ 30.
* One IRF for two detectors (step 4a).
* VV/VH file formats differ (stacked two-block files vs two separate files);
  check `list_datasets` after loading which curve is which before pairing.
