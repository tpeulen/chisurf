---
type: Manual Page
title: FRET dynamics in FCS curves
description: Worked example on simulated data, the anticorrelation of a two-state FRET exchange, its size, how triplet hides it, and how filtered FCS brings it back.
tags: [manual, fcs, fccs, fret, dynamics]
---

# FRET dynamics in FCS curves

A molecule that switches between two FRET states changes its green and red signal in opposite
directions. The green–red cross-correlation then dips at lag times shorter than the relaxation time of
the exchange. This example shows the effect on simulated data {cite}`hemmen2021`, where the right
answer is known.

## The simulated sample

A membrane receptor with both labels on the cytosolic side (β2AR-IL3-eGFP-CT-SNAP), close enough for
FRET. The photons were simulated with Burbulator, part of the MFD software package {cite}`kalinin2010`.

| | |
| --- | --- |
| Diffusion | 30 % with $t_{D1}$ = 1 ms, 70 % with $t_{D2}$ = 100 ms |
| FRET states | low FRET (LF), $E$ = 0.2, donor lifetime 2.4 ns; high FRET (HF), $E$ = 0.7, 0.9 ns; equally populated |
| Exchange | relaxation time $t_R$ = 71 µs |
| Triplet (third data set) | 16 % at 5.5 µs, donor only |
| Dyes | lifetime 3 ns, quantum yield 0.8, 10 kHz per molecule, rotation 100 ns, $r_0$ = 0.38 |
| Setup | $\gamma$ = 1, G = 1, crosstalk 0.1, background 1 kHz green and 0.5 kHz red |
| Volume | 3D Gaussian, $w_0$ = 0.5 µm, $z_0$ = 1.5 µm, box size 20, $N$ = 0.01 |
| Data | $10^7$ photons, Becker & Hickl `.spc`, 4096 channels of 4.07 ps, period 13.596 ns |

The slow diffusion is long compared with the simulated time, so the curves are fitted up to 1 s only.

## Five curves, one fit

| Curve | Correlates | Contains |
| --- | --- | --- |
| green-prompt | green, prompt | diffusion, exchange |
| red-prompt | FRET-induced red, prompt | diffusion, exchange |
| red-delay | directly excited red, delay | diffusion |
| PIE-CCF | green prompt with red delay | diffusion |
| FRET-CCF | green prompt with red prompt | diffusion, exchange as a **dip** |

Fit the autocorrelations with **2x 2D diffusion & 1x relaxation** and the FRET-CCF with **2x 2D
diffusion & 1x anticorrelation**:

$$
G(t_c) = b + \frac{1}{N}\left[\frac{a_1}{1+t_c/t_{D1}} + \frac{1-a_1}{1+t_c/t_{D2}}\right]
         \left[1 - a_R\, e^{-t_c/t_R}\right]
$$

This is the equation of the anticorrelation model; in the relaxation model the last bracket is
$\left[1 - a_R + a_R\, e^{-t_c/t_R}\right]$ ({doc}`fcs_live_cell`). Lag times are in ms.

Link $t_{D1}$, $t_{D2}$ and $t_R$ over all five curves
({doc}`joint fit step by step <fit_of_a_fcs_curve>`). In the simulation both colours see the same volume. In an experiment they do not: link only $t_R$ there.

| Joint fit | green-prompt | red-prompt | red-delay | FRET-CCF | PIE-CCF |
| --- | --- | --- | --- | --- | --- |
| $N$ (apparent) | 3.90 | 1.09 | 0.455 | 2.04 | 1.23 |
| $a_1$ (slow component) | 0.710 | 0.687 | 0.694 | 0.677 | 0.687 |
| $a_R$ | 0.203 | 0.144 | 0 | 0.213 | 0 |

The shared values are 86 ms and 0.93 ms for the diffusion and $t_R$ = 77 µs, close to the 100 ms, 1 ms
and 71 µs that were put in.

For more than one relaxation time use **2x 2D diffusion & 3x anticorrelation**, where the bracket is
$\big[1 - a_f \sum_i a_{Ri}\, e^{-t_c/t_{Ri}}\big]$ with $\sum_i a_{Ri} = 1$; $a_f$ is the total amplitude.

## How deep is the dip?

The amplitude $a_R$ depends on how far the two states are apart. With the green and red signal $g$ and
$r$ of each state:

$$
a_R = 1 - \frac{\langle g\, r\rangle}{\langle g\rangle\langle r\rangle} .
$$

For $E$ = 0.2 and 0.7 with 10 % crosstalk this gives 0.20; the fit found 0.21. For $E$ = 0 and 0.95 it
gives 0.73, and the fit 0.66: background lowers it.

```{figure} figures/fcs_fret_ccf_models.png
:width: 90%

FRET-CCF computed with the shipped models and the fitted values above: the dip grows with the
difference between the states, and triplet blinking fills it.
```

## Triplet hides the dip

Triplet blinking of the donor adds a positive correlation at short lag times, exactly where the dip is.
Use **2x 2D diffusion & 1x anticorrelation, 1x relaxation**, which multiplies the equation above by
$\left[1 - a_T + a_T\, e^{-t_c/t_T}\right]$ (`aR` and `tR` in this model are the triplet, `aRa` and `tRa` the
exchange).

(fcs-filtered-dynamics)=
## Filtered FCS brings it back

The two FRET states also differ in their donor decay. Filtered FCS {cite}`boehmer2002`
{cite}`felekyan2012` weights every photon by its micro-time so that each curve belongs to one state.
Triplet affects both states alike and no longer masks the exchange. Theory:
{ref}`concept-filtered-fcs`; the steps in ChiSurf: {doc}`/guides/17_filtered_fcs`.

1. Take the decays of the instrument response, the LF state and the HF state, each for the VV and the VH
   detector.

   ```{figure} _images/image_rId97.png
   :width: 60%

   Normalised decays of the three patterns.
   ```

2. Compute the filters from them.

   ```{figure} _images/image_rId99.png
   :width: 60%

   The filters: each is positive where its own pattern dominates.
   ```

3. Correlate with the filters. This gives two species autocorrelations (LF–LF, HF–HF) and two species
   cross-correlations (LF–HF, HF–LF).

   ```{figure} _images/image_rId101.png
   :width: 60%

   Below 0.1 ms the autocorrelations rise and the cross-correlations fall: the exchange, no longer
   hidden by the triplet.
   ```

4. Fit the autocorrelations with **2x 2D diffusion & 3x relaxation** and the cross-correlations with
   **2x 2D diffusion & 1x anticorrelation**. Link the diffusion times, and link $t_R$ of the
   cross-correlations to one relaxation time of the autocorrelations.

$N$ of a filtered curve is an apparent number. It no longer gives a concentration.
