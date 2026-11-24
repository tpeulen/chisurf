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
2. **Get or measure the G-factor from a reference.** G is the tail ratio
   $G = \int I_{HV} / \int I_{HH}$ of a freely rotating dye (rhodamine 110,
   fluorescein) whose anisotropy decays to zero, or by tail-matching a
   long-lived sample. `chisurf.plugins.vv_vh_g_factor` computes it
   (`vv_vh_g_factor.calculate` RPC / the VV/VH G-Factor tool); from the
   agent, compute it from the loaded curves with `run_python`:
```python
import numpy as np
from chisurf.plugins.vv_vh_g_factor.core.calculations import calculate_g_factor_core
res = calculate_g_factor_core(parallel_data=list(vv.y), perpendicular_data=list(vh.y),
                              region_bounds=[0, len(vv.x)], use_bg=False)
g = res["g_factor"]
```
   If the user already has a calibrated G, use theirs — ask with `ask_user`
   when both exist.
3. **L1/L2 (polarization mixing).** Small (~0–0.05) detection-path mixing
   factors; the VV channel mixes with L1, the VH channel with L2. They are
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
   attach the same IRF to both (`set_irf`), and link the shared photophysics
   (lifetimes, amplitudes where physically shared) with
   `link_parameters(source_fit=<vv_fit>)`. The model's anisotropy group
   carries the parameters `anisotropy.r0`, `anisotropy.g`, `anisotropy.l1`,
   `anisotropy.l2` and the rotation group `rotation.time` (ρ, the rotational
   correlation time) / `rotation.amplitude` — set `anisotropy.g` to the
   reference G, `anisotropy.l1`/`l2` to the mixing factors, and leave
   `rotation.time` free.
5. **Set the polarization selector.** The TCSPC lifetime model's anisotropy
   panel has a `polarization` choice (VM/VV/VH/VV-VH); set the VV fit to
   VV (1.0) and the VH fit to VH (2.0) via `set_parameter(parameter="polarization", ...)`
   so the anisotropy diagnostics window (`anisotropy_diagnostics`) can pair
   them.
6. **Run** `run_fit(fits=[...])`, then `fit_report` — check r0 ≤ 0.40 (the
   one-photon limit) and that a local correlation time is shorter than the
   global one.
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
  the G used.
* VV/VH file formats differ (stacked two-block files vs two separate files);
  check `list_datasets` after loading which curve is which before pairing.
