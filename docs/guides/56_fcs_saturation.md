---
type: Guide
title: FCS saturation and focal-volume expansion
description: 'Tool: Tools → Calculators → FCS Saturation · CLI: csc fcs-saturation · Model: FCS (kinetics)'
tags: [guides, fcs, correlation, cli, headless, kinetics]
---

# FCS saturation and focal-volume expansion

**Tool:** Tools → Calculators → FCS Saturation · **CLI:** `csc fcs-saturation`
(or `python -m chisurf.plugins.calculator.fcs_saturation_calc.cli.main`) ·
**Model:** `FCS (kinetics)`

This guide answers one question: *at the power I am using, how wrong is the
concentration my FCS fit reports?* The theory is in
[Optical saturation in FCS](../concepts/fcs_saturation.md); here we drive the
tool.

## 1. Open the calculator and pick a scheme

Open **Tools → Calculators → FCS Saturation**. The **Photophysics and
kinetics** panel on the left holds the scheme, power, wavelength and dye; the
**FCS predictions** tabs on the right are output (the optics table sits on the
**State diagram** tab).

Start from a shipped scheme in the **Scheme** dropdown:

| Scheme | States | Use it for |
| --- | --- | --- |
| Two-state (ground + excited) | 2 | Pure excited-state saturation, no dark state |
| Rhodamine 6G (3-state, triplet) | 3 | A typical green dye, ISC yield about 1 % in the preset |
| Oxazine 1 (3-state, triplet) | 3 | A red dye with a higher triplet yield |
| Cyanine 5 (4-state, isomer + triplet) | 4 | A dye with a second dark state, the isomer. It returns thermally in 1 ms, but at 10–100 µW it relaxes within about 1 µs |

A new scheme starts as the three-state singlet/triplet case, which is what most
dyes do. A preset is a starting point, not a constraint: every rate,
cross-section and brightness stays editable, and **Number of states** goes up to six.

## 2. Set the optics — wavelength before ε

Three fields, in this order:

1. **Excitation λ** — the laser line, in nm. It sets how many photons a given
   power delivers.
2. **Dye (MMFDB)** — the box is type-to-search over ~700 entries and matches any
   part of the name, so `647` finds every 647 dye and `cherry` finds
   `LSSmCherry1`. Pick one and the molar extinction coefficient is read **at that
   wavelength** off the stored absorption spectrum. This is the step people skip:
   the catalogued ε is the *peak* value, and exciting off the maximum can mean a
   factor of hundreds. Leave the box empty to type ε in yourself.
3. **Laser power** — average power in the sample, in mW: the power measured before the
   objective times its transmission.
   The **Power (log)** slider below it is logarithmic, so the whole 0.001–100 mW range is reachable with
   even resolution. Drag it and the FCS curve follows: computed results are
   cached, so sweeping back over a power you already visited is instant.

Then set `w_r`, `w_z` and `D` in the **Optics and measurement** table under the
**State diagram**. At **P = 0** the saturated curve is identical to the unsaturated
Gaussian — that is the definition of unsaturated, and a useful sanity check.

## 3. A worked case: Rhodamine 6G at 514 nm

Set the Rhodamine 6G preset, λ = 514 nm, ε = 65 000 M⁻¹cm⁻¹ (its value *at
514 nm*; the peak at 530 nm is 116 000, and at 488 nm only 27 000 is left), `w_r` = 250 nm, `w_z` = 1000 nm,
D = 400 µm²/s. The unsaturated diffusion time is `w_r²/4D` = 39 µs. Now sweep
the power:

| Power | k_exc(0,0) | V_eff/V₀ | apparent τ_D | G(0) vs unsaturated, no bunching |
| --- | --- | --- | --- | --- |
| 0 | 0 | 1.00 | 39 µs | 1.00 |
| 0.05 mW | 33 µs⁻¹ | 1.24 | 45 µs | 0.81 |
| 0.2 mW | 131 µs⁻¹ | 1.66 | 55 µs | 0.60 |
| 1 mW | 654 µs⁻¹ | 2.54 | 73 µs | 0.39 |
| 2 mW | 1309 µs⁻¹ | 3.03 | 82 µs | 0.33 |
| 5 mW | 3272 µs⁻¹ | 3.77 | 95 µs | 0.27 |

The last column is the volume effect alone (`--no-bunching`). With the
photokinetic bunching term on — the default — G(0) *rises* instead (1.23 at
0.05 mW, 1.40 at 2 mW, CLI `amplitude_ratio`), because the triplet blinking adds
its own amplitude; neither is a reliable concentration.

Read the middle column as **the factor by which an unsaturated fit
overestimates N**. At 50 µW — a power most people would call gentle — it is
already 24 %; at 2 mW the concentration is out by a factor of three and the
apparent diffusion coefficient by two. The curve still looks like a
good FCS curve at every one of those powers, and still fits.

## 4. Read the four outputs

```{figure} figures/fcs_saturation_tool.png
:name: fig-56-fcs-saturation-tool
:width: 100%

The calculator (tab **FCS curve**) with the Rhodamine 6G scheme it starts with, at 2 mW and 488 nm
(ε = 27 000 M⁻¹cm⁻¹, `w_r` = 200 nm, `w_z` = 1000 nm, D = 400 µm²/s). The
saturated curve (red) sits on its own one-component fit (grey) — residual below
it — although it is 2.06× slower than the unperturbed Gaussian (blue). The
**Info** tab reports a peak focal rate of 807 µs⁻¹, G(0) 0.9959 →
1.494 and `V_eff/V₀` = 2.67.
```

* **FCS curve** — the unperturbed Gaussian (blue) against the saturated curve
  (red) and, with **1-component fit** ticked, the one-component Gaussian fitted
  to the saturated curve (grey), with its residual underneath. That the fit is
  good is the point: saturation does not show in the shape.
* **Volume profile** — the excitation rate, one population curve per state, and the
  emission profile `F(r) = Σ Q_i P_i(r)`. Watch the emission flatten, then
  hollow out, as you raise the power. That flattening *is* the saturation.
* **Volume(P)** and **Diffusion time** — the same two quantities swept over
  power, with your current power marked. This is the plot to look at before
  choosing an operating point: pick a power where the curve is still flat.
* **Info** — the summary tab. It holds the numbers: photon flux, ε(λ), the
  peak focal excitation rate, unperturbed and saturated G(0), `V_eff/V₀` —
  **the factor by which an unsaturated fit overestimates N** — the relaxation
  times of the scheme, the apparent one-component τ_D against the true one, and
  a two-diffusion-time fit.

The tabs (State diagram, FCS curve, Info, Volume profile, Volume(P), Diffusion
time) sit right of the controls; the bar between them drags. Wheel zooms a plot,
a drag pans it. **Compute** recomputes; every edit also updates the curves.

## 5. Build your own scheme

The state diagram shows the scheme (dark transitions orange, excitation pink,
the rate on each arrow). Edit a rate by double-clicking its cell in the **K_dark**
or **K_exc** table on the left (type, Enter). The row is the state a transition
starts from, the column the state it ends in: **K_dark** holds the rates in the
chosen rate unit, **K_exc** the excitation cross-sections. Diagonals are derived
and stay read-only.

**Save scheme** writes a scheme as JSON. To load one, drop its `.json` file on the
ChiSurf window and pick it under **Scheme** at the top of the controls:

```json
{
  "name": "My dye",
  "n_states": 3,
  "state_labels": ["S0", "S1", "T1"],
  "rate_unit": "1/us",
  "brightness": [0.0, 1.0, 0.0],
  "lifetime_rate": "k2_1",
  "dark_rates": {"k2_1": 250.0, "k2_3": 2.5, "k3_1": 0.5},
  "exc_rates": {"sigma1_2": 1.0}
}
```

`lifetime_rate` names which transition is the dye's fluorescence decay, so
picking a dye can set it from the database lifetime. Only a state that absorbs
may carry brightness — see the concept page for why.

## 6. From the command line

```bash
# Built-in scheme, JSON summary
python -m chisurf.plugins.calculator.fcs_saturation_calc.cli.main \
    --scheme triplet --power 2.0 --wavelength 514 --extinction 65000 \
    --diffusion 400 --json

# Read epsilon(lambda) from the dye repository, write the curves out
python -m chisurf.plugins.calculator.fcs_saturation_calc.cli.main \
    --scheme isomerisation --dye EGFP --wavelength 488 \
    --power 5 --out-csv curves.csv
```

`--scheme-file my_scheme.json` runs your own scheme (`dark_matrix`,
`exc_matrix`, `brightness` as nested lists). The reported `v_eff_over_v0` is the
number the **Info** tab shows as `V_eff/V₀`.

## 7. From the Python API

```python
import numpy as np
from chisurf.plugins.calculator.fcs_saturation_calc.api import (
    triplet_scheme, simulate_saturation, volume_expansion,
)

dark, exc, q = triplet_scheme(lifetime_ns=4.0, isc_yield=0.01,
                              triplet_lifetime_us=2.0)
tau_ms, g_ideal, g_sat = simulate_saturation(
    (dark, exc, q), power_mW=2.0, extinction=6.5e4, wavelength_nm=514.0,
    w_r_nm=250.0, w_z_nm=1000.0, D_um2s=400.0,
)
print(volume_expansion(2.0, 6.5e4, dark, exc, q, 250.0, 1000.0, wavelength_nm=514.0))
```

## 8. Fitting real data

The same physics is a fitting model: add a fit, choose **FCS (kinetics)**, and
the scheme, power, wavelength and dye controls are the ones described above.

Two things to get right:

* **Mode.** *Full* integrates the volume numerically and its amplitude carries
  `V₀/V_eff` — that is what you want if you are fitting `N`. *Fast* keeps the
  Gaussian volume and only the photokinetic bunching; it is much quicker for
  screening, but **do not read `N` off a high-power fit made in fast mode**.
* **What to fix.** `w_r`, `w_z`, ε and λ are calibration, not free parameters.
  Fit a dye standard at low power first, fix the waists, and only then release
  the scheme's rates.

The honest measurement is still a power series extrapolated to zero power; this
model tells you how far from zero you are.

## See also

* [Optical saturation in FCS](../concepts/fcs_saturation.md) — the physics
* [Diffusion and FCS](09_diffusion_fcs.md) — the unsaturated case
* [Photon-by-photon kinetics](../concepts/photon_by_photon_kinetics.md)
* Tool: the **FCS Saturation Calculator** (`chisurf/plugins/calculator/fcs_saturation_calc/`).
