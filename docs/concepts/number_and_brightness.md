---
type: Concept
title: 'Number & Brightness: molecule number and oligomeric state from pixel fluctuations'
description: How the per-pixel mean and variance of an image stack separate how many molecules there are from how bright each one is — for photon-counting and analog detectors, across two channels, and what bleaching, immobile structure and dead time do to it.
tags: [concepts, imaging, photons, structure]
anchor: concept-number-and-brightness
---

(concept-number-and-brightness)=
# Number & Brightness: molecule number and oligomeric state from pixel fluctuations

An intensity image cannot tell ten molecules of brightness 1 from five of
brightness 2. Their **fluctuations** can. Number & Brightness (N&B)
{cite}`digman2008b` records the same field many times and, pixel by pixel, reads
the molecule number and the brightness per molecule from the mean and the
variance of the counts over the frames. Because a dimer is twice as bright as its
monomer, the brightness map is a map of oligomeric state. For the workflow in
ChiSurf see the {doc}`guide </guides/67_number_and_brightness>`.

## Moments of a fluctuating pixel

Let a pixel hold $n$ molecules in a frame, with $n$ Poisson-distributed around
$\langle n\rangle$ as molecules diffuse in and out between frames, and let each
molecule contribute on average $\varepsilon$ counts during the pixel dwell. The
recorded counts $k$ are Poisson given $n$, so by the law of total variance

$$
\langle k\rangle = \varepsilon\langle n\rangle, \qquad
\sigma^2 = \underbrace{\varepsilon\langle n\rangle}_{\text{shot noise}}
         + \underbrace{\varepsilon^2\langle n\rangle}_{\text{number fluctuation}} .
$$

The **apparent** brightness and number are the ratios anyone can form,

$$
B = \frac{\sigma^2}{\langle k\rangle} = 1 + \varepsilon, \qquad
N = \frac{\langle k\rangle^2}{\sigma^2},
$$

and the **true** molecular brightness and number follow once the shot-noise
floor (the $1$) is removed:

$$
\varepsilon = \frac{B - 1}{\gamma}, \qquad
n = \frac{\gamma\,\langle k\rangle}{B - 1} .
$$

A pixel with nothing moving through it — an immobile structure, pure background —
has $B = 1$ and $\varepsilon = 0$ whatever its intensity. $\gamma$ is the shape
factor of the observation volume; with $\gamma = 1$ the numbers are those of
Digman et al., with $\gamma = 2^{-3/2} = 1/\sqrt{8}$ (3-D Gaussian) they are the
$\gamma$-corrected values some packages report. For a Gaussian focus with the
radii $w_{xy}$ and $w_z$ (at $1/e^2$) the two choices mean:

| $\gamma$ | $\varepsilon$ is | $n$ is the number of molecules in |
|---|---|---|
| 1 | the brightness in the centre of the focus times $2^{-3/2}$ | $\pi^{3/2} w_{xy}^2 w_z$, the effective volume $V_\mathrm{eff}$ of FCS |
| $2^{-3/2}$ | the brightness in the centre of the focus | $(\pi/2)^{3/2} w_{xy}^2 w_z$ |

The variance is the **unbiased** sample variance (divided by $K-1$ for $K$
frames). The population variance underestimates $\sigma^2$, and therefore $B$, by
$(K-1)/K$ — 2 % for 50 frames, enough to bias $\varepsilon$ of a dim species
visibly.

## Analog detectors

A detector that integrates current rather than counting photons reports
$k = S\cdot(\text{photons}) + k_0$ plus read noise of variance $\sigma_0^2$. With
$I = \langle k\rangle - k_0$ and $V = \sigma^2 - \sigma_0^2$ {cite}`dalal2008`,

$$
B = \frac{V}{I}, \qquad
\varepsilon = \frac{V - S I}{S I\,\gamma}, \qquad
n = \frac{\gamma I^2}{V - S I} .
$$

$S$ and $k_0$ are not guesses. Image a sample that does **not** fluctuate but spans a
range of intensities (a dye film under an illumination gradient): every pixel then
carries only detector noise, $\sigma^2 = S(\langle k\rangle - k_0) + \sigma_0^2$, and a
straight line through the $(\langle k\rangle, \sigma^2)$ cloud gives the slope $S$ and,
with $\sigma_0^2$ from a dark measurement, the offset. Using the photon-counting formula
on analog data returns $S(1+\varepsilon) - 1$ instead of $\varepsilon$ (at
$\gamma = 1$, without offset and read noise): for a dim molecule that is
essentially the gain, whatever the brightness. With an offset the value can
even be negative: −0.60 for $\varepsilon$ = 0.5, $S$ = 3, $k_0$ = 100 and
$\sigma_0$ = 4.

## Cross N&B

Two detection channels $a$ and $b$ of the same field give the covariance
$C = \langle k_a k_b\rangle - \langle k_a\rangle\langle k_b\rangle$ and
{cite}`digman2009cross`

$$
B_\text{cross} = \frac{C}{\sqrt{\langle k_a\rangle\langle k_b\rangle}}, \qquad
N_\text{cross} = \frac{\langle k_a\rangle\langle k_b\rangle}{C} .
$$

There is **no** $-1$: shot noise in one detector is independent of shot noise in
the other, so the cross term has no noise floor to remove. Uncorrelated species
give $B_\text{cross} \approx 0$; a species carrying both labels with brightnesses
$\varepsilon_a$, $\varepsilon_b$ gives $\sqrt{\varepsilon_a\varepsilon_b}$.
Copying the auto formula here biases every value by $-1$.

## Everything else that fluctuates

N&B attributes all excess variance to number fluctuations, so anything else that
changes the counts between frames masquerades as brightness.

**Photobleaching** makes $\langle n\rangle$ drift down through the stack; the
drift adds variance. *Segmented detrending* fits a straight line to every pixel
within each of several time segments, subtracts it, and adds the pixel's own mean
back. The mean restoration is not optional — the residuals have zero mean and
$B$ divides by the mean. Each fitted line also removes two degrees of freedom,
so the variance is divided by $K - 2\cdot\text{segments}$; with ten-frame segments,
ignoring that biases $B$ low by 20 %.

**Immobile structure and slow drifts** are removed by subtracting a pixel mean or a
sliding box average and adding a mean back. That is a different operation from
detrending: it removes structure shared across frames, not a trend in time.

A sliding average over $m$ frames holds $1/m$ of the pixel's own fluctuation, so
subtracting it takes part of the brightness away. A wider box in the image does
not help, because neighbouring pixels inside the focus fluctuate together. In a
simulated image with a focus of 2.5 pixels radius, the box that the tool offers
at first (3 pixels, 3 frames) returned 61 % of $\varepsilon$, a box of 3 pixels
and 10 frames 88 %, and one of 5 pixels and 20 frames 96 %. Light that does not
fluctuate read $\varepsilon$ = −0.04 with the first box. Use 20 frames or more
when $\varepsilon$ is the result.

**Dead time** loses counts in bright pixels and makes their distribution
narrower than Poisson. Light that does not fluctuate then reads
$B - 1 \approx -2\langle k\rangle\tau/T$ for a dead time $\tau$ and a pixel
dwell $T$: −0.18 for 20 counts per dwell and $\tau/T$ = 0.005. ChiSurf corrects
the two moments, for a detector that is dead for a fixed time after every
count. With $c = 1/(1 - \langle k\rangle\tau/T)$, where $\langle k\rangle$ is
everything the detector counted, background included:

$$
\langle k\rangle_\text{true} = c\,\langle k\rangle, \qquad
\sigma^2_\text{true} = c^4\sigma^2 - (c - 1)\,c\,\langle k\rangle .
$$

The second term is there because a dead time divides the variance of the
shot noise by $c^3$ and that of a changing rate by $c^4$. The correction
takes $c$ from the mean. For constant light it leaves $\varepsilon$ within
0.002 of zero up to $\langle k\rangle\tau/T$ = 0.1, and +0.015 at 0.4. When
the rate fluctuates it is of first order: simulated molecules of $\varepsilon$ = 2 and $n$ = 5 with
$\tau/T$ = 0.01 gave 1.30 without the correction and 1.96 with it;
$\varepsilon$ = 4, $n$ = 3 and $\tau/T$ = 0.02 gave 1.75 and 3.85, and a mean of
11.3 for 12. Correcting every count as $k/(1 - k\,\tau/T)$, as other programs
do, restores the mean but leaves $B - 1 \approx +\langle k\rangle\tau/T$ for
constant light.

**Background** $b$ is a constant number of counts per dwell that does not come
from the molecules. It is taken off the mean, and its shot noise $S\,b$ off the
variance. Without the second step constant light of 4 counts, of which 2 are
background, would read $\varepsilon$ = 1. Without any background correction
$\varepsilon$ is too small by the share of the background in the counts, and
$n$ too large.

**Smoothing** the mean and standard-deviation maps (box, disk or Gaussian) trades
resolution for precision. The program smooths $\sigma$, not $\sigma^2$, as the
reference implementation does. That lowers $\varepsilon$ a little when frames
are few: for $\varepsilon$ = 0.5 and a radius of 3 pixels the map averaged
0.480 with 50 frames, 0.493 with 200 and 0.497 with 1000. The **median filter**
does the same, because the distribution of $\varepsilon$ over pixels is
skewed: 0.462, 0.485 and 0.495.

## Gating a population

The readout of an N&B experiment is rarely a single number. Pixels are scattered
on a **parameter plane** — intensity against $B$ is the classic one — where
species of different brightness form separate clouds at the same intensity. A
region drawn round a cloud selects pixels, and those pixels, mapped back onto the
image, show *where* that oligomeric state is. Maps that were thresholded to NaN
(background, masked cells) are smoothed with weights restricted to valid pixels,
so the masked region does not bleed into the edge of the map.

## Reference implementation

The estimators, the moment filters (box, disk and
Gaussian with MATLAB-style kernels and mirrored borders), the median filter, the
cross channel, the counts histogram and the outlier-trimmed display ranges were
verified against the N&B of PAM {cite}`schrimpf2018` run under Octave, to
$10^{-10}$ relative; the data and the script that made them are in `test/data/nb/`.

Two corrections differ from PAM on purpose. PAM corrects the dead time count by
count; ChiSurf corrects the moments, as described above. PAM takes a background
off the mean only; ChiSurf takes its shot noise off the variance as well. A
stack with a dead time or a background therefore gives other values of
$\varepsilon$ and $n$ in the two programs. `dead_time_correct`, the correction
count by count, is still there for a comparison and agrees with PAM.

## References

- {cite}`digman2008b` — the method: per-pixel $B$ and $N$, the $-1$, oligomer maps.
- {cite}`dalal2008` — analog detectors and the gradient calibration of $S$ and the offset.
- {cite}`digman2009cross` — cross N&B: the covariance of two channels and the complexes that carry both labels.
- {cite}`schrimpf2018` — PAM, the reference implementation compared against.

## Synthetic demonstration

The tool's **Demo** (`make_demo()` in {src}`chisurf/plugins/microscopy/img_pixel_nb/demo.py`)
simulates a monomer/dimer field with known brightness and number and analyses it,
so the maps and gates can be compared against the simulator's inputs. It is
cached under `demos/img_pixel_nb` in the settings folder; `overwrite=True`
regenerates it. The [N&B workflow](../guides/67_number_and_brightness.md) walks
through it.

(concept-number-and-brightness-summary)=
## Model summary

This is what **Run** of the N&B tool computes
({src}`chisurf/core/fluorescence/imaging/number_brightness.py#nb_pipeline`).

**Assumptions.** The number of molecules in a pixel is Poisson distributed and
independent from frame to frame: the frame time is longer than the diffusion
time through the focus. The pixel dwell is shorter than that diffusion time.
The mean does not change over the stack, or the change is removed by
detrending. All molecules in a pixel have one brightness; a mixture gives an
intensity-weighted mean. The detector counts photons without loss, or its
gain, offset and read noise are given.

**Equations as computed.** For $K$ frames, per pixel, with $k_f$ the counts of
frame $f$ after the corrections:

$$
\langle k\rangle = \frac{1}{K}\sum_f k_f, \qquad
\sigma^2 = \frac{1}{K - d}\sum_f \big(k_f - \langle k\rangle\big)^2,
$$

with $d = 1$, or $d = 2\times$ the number of segments when detrending is on.
With $c = 1/(1 - \langle k\rangle\tau/T)$ ($c = 1$ without a dead time) and the
background $b$, which is counted in $\langle k\rangle$ here:

$$
I = c\,\langle k\rangle - b - k_0, \qquad
V = c^4\sigma^2 - (c - 1)\,c\,\langle k\rangle - S\,b - \sigma_0^2,
$$

and

$$
B = \frac{V}{I}, \qquad N = \frac{I^2}{V}, \qquad
\varepsilon = \frac{V - S I}{S I\,\gamma}, \qquad
n = \frac{\gamma I^2}{V - S I}.
$$

The order is: mean added back and moving average subtracted, background
subtracted, detrending, moments, dead time, shot noise of the background,
smoothing of the mean and of the standard deviation, ratios, median filter.
Cross N&B uses the same settings: the two means are corrected as above and the
covariance is multiplied by $c_a^2 c_b^2$.

**Names in the program.**

| Name | Unit | At first | Meaning |
|---|---|---|---|
| **Subtract**, **Add back**, **Box (px)**, **Box (frames)** | pixels, frames | none, none, 3, 3 | moving average that is subtracted, and the mean that is added back |
| **Background** | counts per dwell | 0 | $b$, in the units of the stack |
| **Detrend segments** | | 0 (off) | number of time segments with a straight line each |
| **Dead time (ns)**, **Pixel dwell (µs)** | ns, µs | 0, 0 | $\tau$ and $T$; 0 in either switches the correction off |
| **Gain S**, **Offset**, **Read variance σ₀²** | counts per photon, counts, counts² | 1, 0, 0 | $S$, $k_0$, $\sigma_0^2$; **Calibrate analog** fits $S$ and $k_0$ |
| **Shape factor γ** | 1 | 1 | $\gamma$ |
| **Moment smoothing**, **Radius** | pixels | none, 3 | kernel for $\langle k\rangle$ and $\sigma$ |
| **Median filter (ε, n)** | | off | 3 × 3 median of the two maps |
| maps `B`, `N`, `epsilon`, `n` | | | $B$, $N$, $\varepsilon$, $n$ |

**Objective and uncertainty.** Nothing is fitted. The standard deviation of
$B$ in one pixel is close to $B\sqrt{2/(K-1)}$: for $\varepsilon$ = 0.5 it is
0.32 with 50 frames, 0.16 with 200 and 0.07 with 1000. The program shows no
error per pixel; the width of the cloud on the parameter plane is the measure.
With few frames the distribution of $\varepsilon$ over the pixels is skewed
(median 0.46, mean 0.50 at 50 frames): average the moments of a region before
the ratio is formed, not the ratios.

**Where it fails.** Frames faster than the diffusion through the focus: the
counts of neighbouring frames are correlated and the variance is too small.
Bleaching, drift and cell movement without detrending. A moving average over
few frames. A dead time beyond the range tested here
($\langle k\rangle\tau/T$ up to 0.24 with molecules), or a detector that is
not of the kind assumed. A background that is not constant
over the image. Analog data analysed as photon counts. A mixture of oligomers: one
$\varepsilon$ per pixel cannot name its parts.

**Checked.** A simulated stack with $\varepsilon$ = 0.5 and $n$ = 4 gives
0.4992 and 4.02 from 1000 frames. The population variance gives a $B$ smaller
by exactly $(K-1)/K$. Molecules placed at random in a Gaussian focus of peak
brightness 2.0 give $\varepsilon$ = 0.704 with $\gamma$ = 1 and 1.990 with
$\gamma = 2^{-3/2}$, and $n$ = 0.839 and 0.297 where 0.834 and 0.295 molecules
are in the two volumes of the table. A stack that bleaches by 40 % over 100
frames gives 0.533 without detrending and 0.498, 0.499 and 0.500 with 1, 5 and
10 segments; with $K - 1$ in place of $K - 2\times$ segments it would give
0.483, 0.363 and 0.212. An analog detector ($S$ = 3, $k_0$ = 100,
$\sigma_0$ = 4) gives 0.494 and 4.04, and the calibration on a film without
fluctuations returns $S$ = 3.00 and $k_0$ = 100.05. A species with both labels
(0.6 and 0.3) gives $B_\text{cross}$ = 0.423 for $\sqrt{0.6\cdot 0.3}$ = 0.424
and $N_\text{cross}$ = 5.01 for 5; two independent species give 0.0004.

With the settings that are zero at first: molecules of 0.5 and $n$ = 4 on a
background of 0.5, 2 and 8 counts give $\varepsilon$ = 0.499, 0.500 and 0.507
and $n$ = 4.01, 4.00 and 3.95; without **Background** the second case gives
0.250 and 16.0. A detector with a real dead time, simulated photon by photon,
gives for constant light $\varepsilon$ = −0.001, −0.002 and +0.015 at
$\langle k\rangle\tau/T$ = 0.01, 0.1 and 0.4, and the numbers of the paragraph
on dead time for molecules. Background 6 and a dead time of 0.01 dwell
together, with molecules of 2.0 and $n$ = 5: 1.96 and 5.03. Cross N&B of
labels of 2.0 and 1.0 on the same molecules, with a background of 2 and the
same dead time: 0.82 without corrections, 1.10 with **Background** only, 1.40
with both, for $\sqrt{2}$ = 1.41.

## See also

- {ref}`concept-pch-fida` — the full photon-counting histogram, of which N&B uses the first two moments.
- {ref}`concept-image-correlation` — the spatial and temporal correlation of the same image stacks.
