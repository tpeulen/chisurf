---
type: Manual Page
title: Live-cell FCS and FCCS
description: Worked example, bimodal membrane diffusion of a labelled receptor, crosstalk controls, and the fraction of molecules that carry both labels.
tags: [manual, fcs, fccs, cells]
---

# Live-cell FCS and FCCS

The second part of the example uses the setup of {doc}`fcs_calibration` on living cells: the
β2-adrenergic receptor (β2AR) in the plasma membrane, labelled green in its third intracellular loop
(β2AR-IL3-eGFP), red through a SNAP tag at the N-terminus (NT-SNAP-β2AR), or both
{cite}`hemmen2021`. The settings are those of the calibration, so its volumes and factors apply.

Two things differ from a dye in solution. The receptor diffuses in a membrane, in two dimensions. And
its concentration is set by the expression of the cell, not by a pipette.

## Models

Two diffusion components describe the membrane data. The models ship with ChiSurf; choose them in
**Model** of the *Parse-Model* editor. Lag times are in ms.

**2x 2D diffusion**, for cross-correlation curves, which usually show no triplet:

$$
G(t_c) = b + \frac{1}{N}\left[\frac{a_1}{1+t_c/t_{D1}} + \frac{1-a_1}{1+t_c/t_{D2}}\right]
$$

**2x 2D diffusion & 1x relaxation**, for autocorrelation curves; $a_R$ and $t_R$ describe the triplet:

$$
G(t_c) = b + \frac{1}{N}\left[\frac{a_1}{1+t_c/t_{D1}} + \frac{1-a_1}{1+t_c/t_{D2}}\right]
         \left[1 - a_R + a_R\, e^{-t_c/t_R}\right]
$$

$a_1$ is the fraction of the component with $t_{D1}$. To change an equation or to add your own, see
{doc}`/reference/user_models`.

## Single-labelled cells

Load the green autocorrelation, prompt window (`G|G`), of β2AR-IL3-eGFP and the red autocorrelation,
delay window (`R|R`), of NT-SNAP-β2AR.

| | β2AR-IL3-eGFP | NT-SNAP-β2AR |
| --- | --- | --- |
| Model | 2x 2D diffusion & 1x relaxation | 2x 2D diffusion & 3x relaxation, `ba3` fixed to 0 |
| slow diffusion | 118 ms (54 %) | 49 ms (49 %) |
| fast diffusion | 1.9 ms | 2.7 ms |
| relaxation | 9 µs (25 %) | 5 µs (12 %), 180 µs (11 %) |
| $N$ | 5.9 | 35 |
| count rate, both channels (kHz) | 4.68 | 60.7 |
| brightness (kHz per molecule) | 0.80 | 1.7 |
| receptors per µm² | 13 | 82 |

- The data are noisy at short lag times. Do not over-interpret the relaxation terms there. The 180 µs
  term may be unbound SNAP substrate that crosses the focus, not photophysics.
- The brightness is count rate over $N$. Subtract the background of untransfected cells from the count
  rate first; the table does not include this correction.
- For a membrane, give a surface density, $N/(\pi w_0^2)$ with the $w_0$ of the calibration. A
  concentration $N/(V_\mathrm{eff} N_A)$ assumes that the molecules fill the whole volume.

## Controls for crosstalk

The single-labelled cells also show how much false signal reaches the other colour. Plot the
correlations that should be flat: from the green-only cells the red autocorrelation (`R|R`) and the
cross-correlation, from the red-only cells the green autocorrelation (`G|G`) and the cross-correlation.

```{figure} _images/image_rId87.png
:width: 60%

Green-only cells (β2AR-IL3-eGFP).
```

```{figure} _images/image_rId89.png
:width: 60%

Red-only cells (NT-SNAP-β2AR).
```

Only the cross-correlations are flat here. The red-delay curve of the green-only cells and the
green-prompt curve of the red-only cells are not: they show signal of the wrong colour. The
cross-correlation with pulsed interleaved excitation is therefore the curve to trust for co-diffusion.

## Double-labelled cells

Load the green, the red and the cross-correlation curve of the cells with both labels. Fit the two
autocorrelations with **2x 2D diffusion & 1x relaxation** and the cross-correlation with **2x 2D
diffusion**. Shorten the fit range where noise at short lag times leaves nothing to fit, above all in
the red and the cross-correlation curve.

The amplitudes are $N_\mathrm{eGFP}$ = 7.41, $N_\mathrm{SNAP}$ = 12.13 and, for the cross-correlation,
$1/G(0)$ = 91. The ratios and the DNA values of the
[calibration](#fccs-overlap-calibration) give:

| | ratio | divided by the DNA value | meaning |
| --- | --- | --- | --- |
| $r_{GR}$ | 7.41/91 = 0.081 | 0.081/0.57 = 14 % | of the SNAP-labelled receptors also carry eGFP |
| $r_{RG}$ | 12.13/91 = 0.133 | 0.133/0.68 = 20 % | of the eGFP-labelled receptors also carry the SNAP dye |

The two percentages differ because they refer to different populations. As a check, both must give the
same amount of double-labelled receptor: 14 % of 12.13 is 1.7 and 20 % of 7.41 is 1.5 molecules.

Such small cross-correlation amplitudes carry a large error. Search for cells with low expression,
that is low fluorescence: $G(0) = 1/N$ is then large. And measure long enough.

Next: {doc}`fcs_fret_dynamics`.
