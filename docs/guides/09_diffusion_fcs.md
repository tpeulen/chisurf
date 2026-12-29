---
type: Guide
title: Diffusion FCS
description: Fluorescence correlation spectroscopy (FCS) measures the temporal autocorrelation of fluorescence fluctuations as molecules diffuse through the confocal volume.
tags: [guides, diffusion, fcs, correlation]
---

# Diffusion FCS

**Fluorescence correlation spectroscopy (FCS)** measures the temporal
autocorrelation of fluorescence fluctuations as molecules diffuse through the
confocal volume. The correlation amplitude gives the mean number of molecules
$N$ (hence the concentration); the decay time gives the diffusion time $\tau_D$
(hence the diffusion coefficient / hydrodynamic radius); fast photophysics
(triplet blinking) adds a short-lag shoulder.

:::{admonition} At a glance
:class: tip
**Aim.** The number of molecules $N$, the diffusion time or coefficient and, if
present, a triplet term from one correlation curve.

**Data.** A correlation curve with its errors. Without one of your own:
**Load example** on the Start page writes and reads a simulated curve.

**Time.** About 10 minutes.

**Result.** For the example curve the numbers are given in
[Check your result](#check-your-result).
:::

:::{admonition} Theory
:class: seealso
The physics — the $G(\tau)$ decomposition, the confocal Gaussian volume, the
$\tau_D$-vs-$D$ parameterizations, and the photodynamic factors — is in the
concept page {ref}`concept-fcs-correlation`. This guide shows how to run the
analysis in ChiSurf.
:::

## In ChiSurf

A correlation curve is computed from a photon file by the **FCS** tool
(**Spectroscopy → Correlation → FCS**, {doc}`75_fcs_toolbox`; see also
{doc}`16_fret_fcs` and {doc}`17_filtered_fcs`). It is fitted as a dataset of the
experiment **FCS** with a model of the catalogue
{src}`chisurf/core/models/fcs/models.yaml`. The lag time is in ms.

The **composable FCS model editor** builds the correlation function from
independent factors — pick a diffusion geometry, then add bunching /
anti-correlation terms as needed:

```{figure} figures/fcs_model_editor.png
:name: fig-fcs-model-editor
:width: 90%

The composable FCS model editor. The **Type** selector switches the diffusion
term (MDF / single-focus Gauss / a sum of components / two-focus). The live **Equation** box shows the
currently active $G(\tau)$; the parameter table exposes $N$, the diffusion
coefficient $D$, the lateral/axial waists $w_r$/$w_z$ ($w_r$ fixed), the offset
$b$, the background rate `BG`, and the derived structure parameter $s=w_z/w_r$
and brightness $\varepsilon$. The **Bunching terms** and **Anticorr terms**
fold-outs add triplet/blinking and reaction dynamics.
```

Each row of the parameter table in {numref}`fig-fcs-model-editor` maps onto the
theory in {ref}`concept-fcs-correlation`: $N$ is the amplitude ($G(0)-b=1/N$),
$D$/$w_r$/$w_z$ set the diffusion shoulder via $\tau_D=w_r^2/4D$, `BG` drives the
$(1-B/I)^2$ background correction, and the Bunching/Anticorr terms are the
photodynamic factor $P(\tau)$.

```{note}
A bunching term is written as $1 - a + a\,e^{-\tau/\tau_b}$, which is 1 at $\tau = 0$. $N$ therefore counts only
the molecules that are not in the dark state. The total number, and with it the concentration, is $N/(1-a)$.
Many papers write $1 + \frac{T}{1-T}e^{-\tau/\tau_T}$ instead; there $T = a$ and $N$ is the total number.
```

### Steps

1. Get the curve into **Datasets**. From a photon file: drop the file on the
   ChiSurf window, open **Spectroscopy → Correlation → FCS**, take the file with
   **Use selected** and press **Run remaining**; the curve is added as
   `FCS · <file>` ({doc}`75_fcs_toolbox`). A curve of another program: in
   **Read data** set **Experiment** to **FCS** and **File type** to its format,
   then press **Add data…** ({doc}`/reference/file_formats/fcs_files`).
2. Select the curve in **Datasets**, choose
   `FCS (general: diffusion + bunching/anticorr)` under **Model** and press
   **Add fit**; the model editor ({numref}`fig-fcs-model-editor`) is in the
   **Analysis** dock.
3. Choose the diffusion **Type**. In one focus the curve depends on $D$ only
   through $D/w_r^2$ and $D/w_z^2$, so $w_r$ starts **Fixed**: set it to the waist
   calibrated with a dye of known $D$ before reading $D$
   ({doc}`/manual/fcs_calibration`; the **Two-focus** type
   frees it, as its known focus separation sets the length scale). For a
   mixture, for example free dye beside a labelled protein, choose
   **Components**: the box *Diffusion components* then holds one amplitude `x`
   and one `D` per component and shows the share `f` of each
   ({ref}`concept-fcs-correlation-summary`). If the curve
   rises at short lag, open **Bunching terms** and press **add** for a triplet
   term. Press **Fit**.
4. Read $N$, $D$, $s$ and the brightness $\varepsilon$ from the
   *3D Gaussian (single-focus)* table. The **MDF** type adds an
   **Outputs (MDF mode)** panel with $V_\text{eff}$, the concentration and
   $\tau_D$; it is hidden in the other modes, which do not compute them.

### From a script

The same model computes without the GUI:

```python
import numpy as np

def g_3d_gauss(tau, N, td, s, trip_a=0.0, trip_t=1e-6):
    g = (1.0 / N) / (1 + tau / td) / np.sqrt(1 + (tau / td) / s ** 2)
    return g * (1 - trip_a + trip_a * np.exp(-tau / trip_t))

tau = np.logspace(-6, 0, 300)          # seconds
G = g_3d_gauss(tau, N=2.0, td=1e-4, s=5.0, trip_a=0.2, trip_t=3e-6)
```

## Result

The 3-D Gaussian diffusion correlation for three diffusion times (faster
diffusion → shorter decay), and the effect of adding a triplet term (dashed,
$\tau_D = 0.1$ ms, 20 % triplet at 3 µs): an extra fast decay at short lag, so
the curve sits below the triplet-free one (blue) beyond the triplet time.

```{figure} figures/fcs_diffusion.png
:name: fig-fcs-diffusion
:width: 80%

3-D Gaussian diffusion FCS for three diffusion times, with (dashed) and without
a triplet term.
```

## Check your result

The example curve of **Load example** was simulated with $N$ = 2,
$\tau_D$ = 0.5 ms and an axis ratio of 4. Fitted as it comes:

| Model | Result | $\chi^2_r$ |
|---|---|---|
| `FCS (general: diffusion + bunching/anticorr)`, `w_r` fixed at 250 nm | `N` = 2.00, `D` = 30.2 µm²/s, `w_z` = 819 nm, `b` = 1.001 | 0.87 |
| `Parse-Model`, entry `3D Gauss` | `N` = 2.00, `td` = 0.517 ms, `s` = 3.28, `b` = 1.001 | 0.87 |
| `Parse-Model`, entry `3D diffusion (tauD, triplet)` | `N` = 0.713, `tau_D` = 536 µs, `p` = 2.96 | 0.87 |

The first two rows are the same result: $w_r^2/(4D)$ = 0.517 ms and
$w_z/w_r$ = 3.28. The third `N` counts the molecules in the smaller confocal
volume; times $\sqrt 8$ it is 2.02 ({ref}`concept-fcs-correlation-summary`).
The axis ratio comes out as 3.3 instead of 4: a single curve holds little
information on it, which is why the focus is calibrated with a reference dye
({ref}`concept-fcs-calibration`).

## See also

- Concept: {ref}`concept-fcs-correlation` (model summary:
  {ref}`concept-fcs-correlation-summary`) · all FCS plugins:
  {doc}`/reference/plugins/index`.
- Model catalogue: {src}`chisurf/core/models/fcs/models.yaml`; correlator:
  `chisurf/plugins/fcs/fcs_correlator/`.
- A quick correlation of one photon file: {doc}`73_tttr_decay_and_correlation`.
- Absolute concentrations & two-focus: {doc}`05_enderlein_mdf_two_focus_fcs`.
- Higher-order statistics: {doc}`06_nsfcs_second_order`.
