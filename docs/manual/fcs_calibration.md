---
type: Manual Page
title: Calibrating an FCS/FCCS setup
description: Worked example, detection volume, concentration, brightness, crosstalk, direct excitation and the co-diffusion amplitude of a two-colour setup, from two dyes and a DNA.
tags: [manual, fcs, fccs, calibration]
---

# Calibrating an FCS/FCCS setup

This example takes a two-colour setup from raw correlation curves to the numbers every later
experiment needs:

| Sample | Gives |
| --- | --- |
| buffer (or untransfected cells) | background count rates |
| green dye (Alexa 488) | green detection volume, green brightness, crosstalk α |
| red dye (Alexa 568) | red detection volume, red brightness, direct excitation δ |
| DNA with both dyes, too far apart for FRET | overlap volume, amplitude of 100 % co-diffusion |

The example follows the published protocol {cite}`hemmen2021`. Repeat the
calibration on every measurement day. Theory: {ref}`concept-fcs-correlation`.

**Settings of the example.** Pulsed interleaved excitation at 485 nm (6 µW, *prompt*) and 561 nm
(1.4 µW, *delay*), powers measured at the objective; 10 MHz per laser line, 100 ns TAC window, 50 ns
between the pulses, 4 ps per TCSPC channel. The dye solutions are drops on the objective slide.
Detection channels 0 and 2 are green, 1 and 3 red: two detectors per colour, one for each
polarization.

## 1. Correlation curves

Correlate the photons with the **FCS** tool ({doc}`overview_2`, {doc}`/guides/75_fcs_toolbox`), or load
curves of the acquisition software. ChiSurf reads the formats listed in {doc}`/reference/file_formats/fcs_files`. In a `.cor`
file the columns are the lag time in ms, the amplitude, a column that starts with the measurement
time in s and the mean count rate in kHz, and optionally the standard deviation of the amplitude.
Without a standard deviation ChiSurf estimates it from the measurement time and the count rate, so a
wrong unit there gives wrong weights.

## 2. Background count rate

Measure buffer with the same excitation as the samples. The count rate is the number of photons of a
channel divided by the measurement time:

```python
import numpy as np
import tttrlib

d = tttrlib.TTTR("buffer.ptu")
for channel in np.unique(d.routing_channels):
    n = np.count_nonzero(d.routing_channels == channel)
    print(channel, n / d.acquisition_time / 1e3, "kHz")
```

With pulsed interleaved excitation, count the prompt and the delay window separately (add a condition
on `d.micro_times`). All count rates below are background-corrected.

## 3. Green detection volume

Fit the green autocorrelation of Alexa 488 with **3D Gauss, 1 bunching**;
{doc}`fit_of_a_fcs_curve` shows the fit step by step, including the joint fit of repeated
measurements. The example gives the diffusion time $t_D$ = 85.7 µs, the shape factor $s$ = 5.84 and
$N$ = 0.76.

With the known diffusion coefficient $D$ of the dye:

$$
w_0 = \sqrt{4 D\, t_D}, \qquad z_0 = s\, w_0, \qquad V_\mathrm{eff} = \pi^{3/2}\, w_0^2\, z_0 .
$$

$D$ = 414 µm²/s (25 °C, water) gives $w_0$ = 0.377 µm, $z_0$ = 2.20 µm and $V_\mathrm{eff}$ = 1.74 fL.

**Spectroscopy → Correlation → Diffusion/Volume Calculator** does the same arithmetic. Choose
**Fix D**, type $D$ into **D (µm²/s)**, $t_D$ into **τ (µs)** and $s$ into **S (wz/wxy)**: **Veff (fL)**
shows 1.74. With **N** = 0.76 the field **Conc (nM)** shows 0.73. For a sample choose **Fix Veff** and
type its diffusion time: the tool gives $D$ and the hydrodynamic radius.

$D$ depends on the dye, the temperature and the solvent: use the value for your conditions
({ref}`concept-reference-dye-calibration`). A relative error of $D$ appears 1.5 times in
$V_\mathrm{eff}$. The 414 µm²/s of the example is the value of Rhodamine 6G at 25 °C
{cite}`kapusta2010`. For Alexa 488 in water, scanning FCS gives 435 µm²/s at 22.5 °C
{cite}`petrasek2008`; with this value the volume of the example is 1.87 fL.

The concentration follows from $N$ and the volume:

$$
c = \frac{N}{V_\mathrm{eff}\, N_A}
  = \frac{0.76}{1.74\times10^{-15}\,\mathrm{L} \times 6.022\times10^{23}\,\mathrm{mol^{-1}}}
  \approx 0.73\ \mathrm{nM}.
$$

## 4. Red detection volume

Do the same with the red dye and the autocorrelation of the red channels in the delay window. The
example gives $t_D$ = 99.5 µs, $s$ = 6.78 and $N$ = 3.16–3.67 (mean 3.44). With $D$ = 345 µm²/s for
Alexa 568 (published values scatter between about 330 and 365 µm²/s): $w_0$ = 0.371 µm,
$z_0$ = 2.51 µm, $V_\mathrm{eff}$ = 1.92 fL and $c$ = 2.97 nM. The volume is larger than the green one,
as expected at longer wavelengths.

## 5. Crosstalk α and direct excitation δ

The spectra of the two dyes overlap, so some green fluorescence reaches the red channels (α) and the
green laser excites some of the red dye (δ).

```{figure} _images/image_rId77.png
:width: 60%

Excitation and emission spectra of eGFP and Alexa 568 with the two laser lines and the green
(525/50) and red (600/52) detection filters.
```

**α** from the green dye, prompt window:

$$
\alpha = \frac{CR_1 + CR_3}{CR_0 + CR_2} = \frac{0.87 + 0.85}{5.18 + 5.15} = 16.6\ \% .
$$

| Alexa 488, prompt | channel 0 | channel 2 | channel 1 | channel 3 |
| --- | --- | --- | --- | --- |
| count rate (kHz) | 5.30 | 5.38 | 1.23 | 1.53 |
| background (kHz) | 0.13 | 0.23 | 0.36 | 0.69 |
| corrected (kHz) | 5.18 | 5.15 | 0.87 | 0.85 |

**δ** from the red dye, prompt over delay window:

$$
\delta = \frac{(CR_1 + CR_3)_\mathrm{prompt}}{(CR_1 + CR_3)_\mathrm{delay}}
       = \frac{1.54 + 1.68}{3.88 + 4.12} = 40.3\ \% .
$$

| Alexa 568 | channel 1, delay | channel 3, delay | channel 1, prompt | channel 3, prompt |
| --- | --- | --- | --- | --- |
| count rate (kHz) | 4.24 | 4.81 | 1.90 | 2.37 |
| background (kHz) | 0.36 | 0.69 | 0.36 | 0.69 |
| corrected (kHz) | 3.88 | 4.12 | 1.54 | 1.68 |

- δ scales with the ratio of the green to the red laser power. Determine it at the powers you use for
  the samples.
- In a mixture of both dyes, subtract the green crosstalk from the red channels first.

The nomenclature of the correction factors follows {cite}`hellenkamp2018`; the same factors for
single-molecule FRET are in {doc}`/guides/41_accurate_fret`. α and δ matter most when one channel is
much dimmer than the other.

## 6. Molecular brightness

The brightness is the background-corrected count rate per molecule:

$$
B_\mathrm{green} = \frac{5.18 + 5.15}{0.76} = 13.6\ \mathrm{kHz}, \qquad
B_\mathrm{red} = \frac{3.88 + 4.12}{3.44} = 2.3\ \mathrm{kHz}.
$$

Write it down on every measurement day: a falling brightness is the first sign of misalignment or of
lost laser power.

(fccs-overlap-calibration)=
## 7. Overlap volume and 100 % co-diffusion

Load three curves of the double-labelled DNA:

| File | Curve | Detectors |
| --- | --- | --- |
| `DNA_gp.cor` | green autocorrelation, prompt | `G\|G` |
| `DNA_rd.cor` | red autocorrelation, delay | `R\|R` |
| `DNA_PIE.cor` | cross-correlation of the two | `G\|G` with `R\|R` |

1. Fit each with **3D Gauss, 1 bunching**. Fix $s$ of the two autocorrelations to the values of the
   dyes. Leave $s$ of the cross-correlation free; it should come out near those two values.
2. With several measurements, fit each kind of curve jointly and link `td`, `bt` and, for the
   cross-correlation, `s`.
3. Set the fit range so that the baseline is reached.

The photophysics of the two dyes is independent, so the cross-correlation should need no bunching
term. With strong triplet and much crosstalk an apparent one remains; the term absorbs it.

| DNA, 5 measurements | green | red | cross-correlation |
| --- | --- | --- | --- |
| $s$ | 5.84 (fixed) | 6.78 (fixed) | 4.63 |
| $t_D$ (µs) | 434 | 474 | 520 |
| $N$, or $1/G(0)$ of the cross-correlation | 7.5–11.6 | 8.7–14.7 | 13.4–20.4 |

**Overlap volume.** The green and red curves give the diffusion coefficient of the DNA,
$D = w_0^2/(4 t_D)$ = 81.8 and 72.4 µm²/s, mean 77.1 µm²/s. With it the cross-correlation gives
$w_0$ = 0.400 µm, $z_0$ = 1.85 µm and $V_\mathrm{eff}$ = 1.66 fL.

**Co-diffusion amplitude.** With $G_\mathrm{green}(0) = 1/N_G$, $G_\mathrm{red}(0) = 1/N_R$ and
$G_\mathrm{CC}(0) = N_{RG}/(N_G N_R)$ {cite}`bacia2012`, the ratio to the *green* autocorrelation is the
double-labelled fraction of all *red* particles, and vice versa:

$$
r_{GR} = \frac{G_\mathrm{CC}(0)}{G_\mathrm{green}(0)} = \frac{N_{RG}}{N_R}, \qquad
r_{RG} = \frac{G_\mathrm{CC}(0)}{G_\mathrm{red}(0)} = \frac{N_{RG}}{N_G} .
$$

Every DNA carries both dyes, so both ratios would be 1 if the volumes overlapped perfectly. The example
gives $r_{GR}$ = 0.57 and $r_{RG}$ = 0.68. Divide the ratios of a sample by these values:

$$
c_{RG} = \frac{r_{GR}}{r_{GR,\mathrm{DNA}}}\, c_\mathrm{red}
       = \frac{r_{RG}}{r_{RG,\mathrm{DNA}}}\, c_\mathrm{green} .
$$

## All numbers in one script

```python run
from math import pi, sqrt


def volume(D, td, s):
    """w0 and z0 (µm) and the effective volume (fL) from D (µm²/s) and td (µs)."""
    w0 = sqrt(4 * D * td * 1e-6)
    return w0, s * w0, pi**1.5 * s * w0**3


def nanomolar(N, V):
    return N / (V * 1e-15 * 6.022e23) * 1e9


w_green, _, V_green = volume(414, 85.7, 5.84)
w_red, _, V_red = volume(345, 99.5, 6.78)
c_green, c_red = nanomolar(0.76, V_green), nanomolar(3.44, V_red)

alpha = (0.87 + 0.85) / (5.18 + 5.15)
delta = (1.54 + 1.68) / (3.88 + 4.12)
brightness_green, brightness_red = (5.18 + 5.15) / 0.76, (3.88 + 4.12) / 3.44

D_dna = (w_green**2 / (4 * 434e-6) + w_red**2 / (4 * 474e-6)) / 2
w_pie, z_pie, V_pie = volume(D_dna, 520, 4.63)

N_green = [11.6, 8.53, 7.79, 7.54, 7.61]
N_red = [14.7, 10.8, 8.73, 9.01, 8.94]
N_pie = [20.4, 15.2, 13.6, 13.5, 13.4]  # 1/G(0) of the cross-correlation
r_gr = sum(g / x for g, x in zip(N_green, N_pie)) / 5
r_rg = sum(r / x for r, x in zip(N_red, N_pie)) / 5

assert round(V_green, 2) == 1.74 and round(V_red, 2) == 1.92 and round(V_pie, 2) == 1.66
assert round(r_gr, 2) == 0.57 and round(r_rg, 2) == 0.68
```

Next: {doc}`fcs_live_cell`.
