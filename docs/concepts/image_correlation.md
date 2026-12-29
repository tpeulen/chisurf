---
type: Concept
title: 'Image correlation: one correlation array, four methods'
description: RICS, STICS, TICS and iMSD are computed from the same spatiotemporal correlation array, but they differ in what acquisition they need, where their lag time comes from, what they estimate and what they report.
tags: [concepts, imaging, correlation]
anchor: concept-image-correlation
---

(concept-image-correlation)=
# Image correlation: one correlation array, four methods

RICS, STICS, TICS and iMSD are computed from the same object — the
spatiotemporal correlation of an image stack. Sharing that array is a
computational convenience. They are still **four methods**: they need different
acquisitions, take their lag time from different clocks, use different
estimators and report different observables. This page shows the shared array,
then what separates the methods, then what ChiSurf implements today.

For the confocal single-point analogue, see {ref}`concept-fcs-correlation`; for
the flow-map workflow, the {doc}`pair-correlation guide </guides/55_pair_correlation>`;
for fitting a correlation curve in general, the {doc}`FCS guide </guides/09_diffusion_fcs>`. For
choosing the scan settings *before* recording — the dwell time is a physics
parameter, not a convenience — see {ref}`concept-scan-precision`.

## The object: a correlation carpet

Take a stack of images of a fluorescent sample. Correlate it with itself over
three lags at once:

- $\xi$ — a shift along the **fast** (pixel) scan direction,
- $\psi$ — a shift along the **slow** (line) direction,
- $\Delta$ — a shift in whole **frames**.

The result is a three-dimensional **correlation carpet**

$$
G(\xi, \psi, \Delta).
$$

Each method reads a different region of it, with a different estimator.

(concept-image-correlation-carpet)=
## How the carpet is computed

The reader takes the stack $I_i(x, y)$ of $n$ frames and correlates its
fluctuations $\delta I = I - \bar I$:

$$
G(\xi, \psi, \Delta) =
\frac{\big\langle\, \delta I_i(x + \xi,\, y + \psi)\;\delta I_{i+\Delta}(x, y) \,\big\rangle}
     {\langle I \rangle^2} .
$$

The average in the numerator runs over the pixel pairs that exist at this lag
and over the $n - \Delta$ pairs of frames. $\langle I\rangle$ is the mean count
of all pixels in all frames.

**No pixel is paired with the opposite edge.** In an image of $n_x \times n_y$
pixels a lag has $(n_x - |\xi|)(n_y - |\psi|)$ pixel pairs, and the sum of the
products is divided by this number. The amplitude of the map therefore does
not depend on the size of the image. The largest lags average the fewest pairs
and are the noisiest.

**A region can have any shape.** With a region (rectangle, ellipse, polygon or
mask) only its pixels count, and every lag is divided by the number of pixel
pairs that the region holds at this lag {cite}`hendrix2016`. A lag at which the
region has no pair has no weight in a fit.

**Subtract avg** chooses what the fluctuations are measured from:

| **Subtract avg** | $\bar I$ | What it removes |
| --- | --- | --- |
| **Mean of the whole stack** | one number for the stack | only the mean |
| **Mean of each frame** (at first) | one number for every frame | changes of the brightness from frame to frame: bleaching, drifting laser power |
| **Mean image** | one number for every pixel | everything that does not move during the stack, and part of what moves slowly |

With all three choices the map is that of the fluctuations and falls to about
zero far from its peak.

**The zero lag has no weight.** At $\xi = \psi = \Delta = 0$ every photon is
paired with itself, which adds $1/\langle I\rangle$ to the map (shot noise). The
model does not describe this point, so its error is set to $10^9$ and a fit
ignores it.

**Error bars.** The error of a point is the standard error of its value over
the pairs of frames. A stack with one frame has none; all points then weigh
the same and $\chi^2_r$ has no meaning. Neighbouring lags vary together: one
bright particle raises many points of the map at once. The errors of the
fitted parameters are therefore not taken from these error bars alone
(see [Errors of the parameters](#errors-of-the-parameters)).

**The map is slightly negative far from the peak.** The mean is taken from the
same pixels as the fluctuations. With **Mean of each frame** the fluctuations
of a frame add up to zero, so the positive peak is balanced by a negative
level elsewhere, of about $-(\gamma/N)\,\pi w_r^2$ divided by the area of the
image. For the example below (64 × 64 pixels of 50 nm, $w_r$ = 0.25 µm, $N$ =
2, $\gamma$ and $N$ as in the model) this is $-0.005$, and $-0.02$ for a
region of 32 × 32 pixels; the fits gave $-0.006$ and $-0.021$. The other two
choices gave half of it. The model has the offset $G_0$ for this level, free
at first.

## Three clocks on a raster scan

A laser-scanning microscope does not photograph a frame at an instant. It visits
pixels **one after another**. So within a raster scan a displacement in the
carpet is also a *delay*:

$$
\tau(\xi, \psi, \Delta) = \bigl|\, \xi\,t_\mathrm{pixel} + \psi\,t_\mathrm{line} - \Delta\,t_\mathrm{frame} \,\bigr|
$$

The carpet pairs the displaced pixel of frame $i$ with the reference pixel of frame
$i+\Delta$. A pixel or line lag therefore delays the first of the two and a frame lag
the second, which is why the frame term has the opposite sign.

The three lag axes are three clocks running at very different rates. The pixel
and line clocks exist only for a sequential raster scan; a camera stack has the
frame clock alone, so it supports STICS, TICS and iMSD but not RICS.

### Where the three times come from

$D$ and a flow velocity are proportional to these times, so a wrong time is a
wrong result with a perfect fit.

- **A photon file** carries the scanner's markers. With **Pixel dur (µs)**,
  **Line dur (ms)** and **Frame dur (ms)** left at 0 the reader measures the
  times from them: the time on a pixel is the median duration of a line divided
  by its pixels, the line time is the median time from the start of a line to
  the start of the next (the way back included), and the frame time is the
  median time from the start of a frame to the start of the next (a pause
  between frames included). The header of the file is not used for this; many
  files leave these entries empty.
- **An image file** (TIFF) has no times. Enter them. Left at 0, the reader
  assumes 11.1 µs per pixel and 3.33 ms per line, takes the frame time as
  (lines per frame) × (line time), and writes a warning into the log: *The file
  has no scan times: 11.1 µs per pixel and 3.33 ms per line assumed. Enter the
  times of your scan, D and the flow depend on them.* The example stack below,
  recorded with 10 µs and 1 ms, then gives $D$ = 1.41 instead of 5.0 µm²/s.
- A value that is entered always wins. A frame time of 0 beside an entered
  line time means (lines per frame) × (line time), counted over all lines of
  the image, also when a region is selected.
- When the file names a pixel size that differs by more than 1 % from **Pixel
  size (nm)**, the reader warns: *The file names a pixel size of … nm, … nm is
  set.*

### Worked numbers

Take a typical confocal raster: 10 µs pixel dwell, 3 ms per line, 0.6 s per
frame. One step along each axis costs:

| Step | Lag time | Ratio to previous |
| --- | --- | --- |
| one pixel, $\xi = 1$ | 10 µs | — |
| one line, $\psi = 1$ | 3 ms | ×300 |
| one frame, $\Delta = 1$ | 0.6 s | ×200 |

Within a **single frame**, scanning 100 lines already spans 10 µs to 0.3 s. This
is the answer to the question people usually ask first about RICS — *how can one
image measure diffusion?* — the image is not one time point. It is a time series
smeared across space by the scan pattern.

```{note}
A fifth method uses the same array to answer a different kind of question — not
*how fast* but *where to*. Follow the carpet column a distance
$\delta$ away from the origin instead of the one at zero and its peak is the time
molecules take to travel that distance. That is the pair correlation, and it is
what shows a barrier, a connection, or a direction: see
{ref}`concept-pair-correlation`.
```

### Which method is which

| | RICS | STICS | TICS | iMSD |
| --- | --- | --- | --- | --- |
| **Input** | raster scan only | frame series (scanned or camera) | frame series | frame series |
| **Region of $G$** | $\Delta = 0$, intra-frame $\xi, \psi$ | $\Delta > 0$, full $\xi, \psi$ map | $\xi = \psi = 0$ | $\xi, \psi$ at every $\Delta$ |
| **Lag time from** | pixel + line clock | frame clock | frame clock | frame clock |
| **Estimator** | fit the whole map with a scan-convolved model | track the peak **position** against $\Delta$ | fit the amplitude **decay** | track the peak **width** $\sigma^2(\tau)$ |
| **Observable** | $D$, $N$, brightness | a **velocity field** | $\tau_D$, flow, blinking | an **MSD curve** (free, confined or anomalous) |
| **Assumes a transport model** | yes | no | yes | no |

Two consequences matter in practice. STICS {cite}`hebert2005` follows where the peak *moves*,
model-free and per sub-region, so it yields a map; fitting one global velocity
to the whole carpet is a different and weaker measurement. iMSD reads the
*shape* of $\sigma^2(\tau)$ — a plateau means confinement — so fitting an
anomalous exponent presumes the power law iMSD exists to test.

The family grew roughly in that order. Correlating a *single* frame
against itself came first and gave densities and aggregation states but no
dynamics {cite}`petersen1993`; adding a second colour turned it into a
colocalisation measurement {cite}`wiseman2000`. The step that produced RICS was
the realisation that a raster scan is not one instant — the pixel and line dwell
times already stamp a range of lag times onto a perfectly ordinary image stack,
so the dynamics were in data everyone was already collecting
{cite}`digman2005b`. Correlating in the spatial-frequency domain instead of real
space separates directed flow from diffusion more cleanly than fitting a
drifting peak {cite}`kolin2006`.

## The model ChiSurf fits

ChiSurf fits the carpet with one Gaussian transport model. $N$ mobile particles
and $N_\mathrm{imm}$ immobile ones in a focus with the lateral waist $w_r$ and
the axial waist $w_z$ give the equation below. $w_r$ is the $1/e^2$ radius
$w_{xy}$ of the {ref}`table of symbols <symbols-and-units>`; this page writes
it as the model names it, `w_r`.

$$
G(\xi, \psi, \Delta) = G_0 + \frac{\gamma}{(N + N_\mathrm{imm})^2}
  \Big[\, N\; T(\tau)\; A(\tau)\; S(\xi, \psi, \tau) \;+\; N_\mathrm{imm}\; S_\mathrm{imm}(\xi, \psi) \Big]
$$

with

$$
\begin{aligned}
T(\tau) &= 1 + \frac{a_T}{1 - a_T}\, e^{-\tau/\tau_T}
  && \text{blinking} \\
A(\tau) &= \Big(1 + \tfrac{\mathrm{MSD}}{w_r^2}\Big)^{-1} \Big(1 + \tfrac{\mathrm{MSD}}{w_z^2}\Big)^{-1/2}
  && \text{decay of the amplitude} \\
S(\xi, \psi, \tau) &= \exp\!\left[-\frac{\delta x^2 + \delta y^2}{w_r^2 + \mathrm{MSD}}\right]
  && \text{spatial correlation} \\
S_\mathrm{imm}(\xi, \psi) &= \exp\!\left[-\frac{(a\xi - s_x)^2 + (a\psi - s_y)^2}{w_\mathrm{imm}^2}\right]
  && \text{immobile particles}
\end{aligned}
$$

and the mean square displacement

$$
\mathrm{MSD}(\tau) = 4 D \tau^{\alpha} .
$$

$\delta x, \delta y$ are the scan displacement in µm, reduced by any flow travelled
between the two pixels and by a fixed shift: $\delta x = a\,\xi - v_x\,(\xi\,t_\mathrm{pixel} +
\psi\,t_\mathrm{line} - \Delta\,t_\mathrm{frame}) - s_x$ with pixel size $a$. The bracket is
$\tau$ with its sign. For a frame lag it is negative, so the peak moves *against* the
flow ({ref}`concept-pair-correlation`), and the fitted `v_x`, `v_y` are the velocity of
the sample, with the same sign as in **Flow Maps**.

**Two geometries.** The model holds two equations. *Image correlation (3D)*
is the equation above with $\gamma = 2^{-3/2}$, for particles in solution.
*Image correlation (2D membrane)* leaves out the factor with $w_z$ and has
$\gamma = 1/2$, for particles in a plane.

**What $N$ counts.** For a focus $\exp(-2r^2/w_r^2)$ the amplitude is
$\gamma/N$ with $N = c\,\pi w_r^2/2$ in a membrane ($c$ particles per area)
and $N = c\,(\pi/2)^{3/2} w_r^2 w_z$ in solution ($c$ particles per volume).
$N$ counts all particles, the dark ones of the blinking term included. A sample
in solution fitted with the membrane model gives an $N$ that is $\sqrt 2$ too
large (3.07 for 2.12 in a simulation).

**Point-like immobile particles have $w_\mathrm{imm} = w_r$.** A larger
$w_\mathrm{imm}$ describes immobile structures that are wider than the focus.

**The width term is not an iMSD.** The spatial Gaussian has width
$w_r^2 + \mathrm{MSD}(\tau)$, the quantity an iMSD analysis measures slice by
slice. Fitting it here imposes $\mathrm{MSD} = 4D\tau^\alpha$; an iMSD reads
$\sigma^2(\tau)$ without that assumption, which is what lets it show
confinement. A model-free width readout is not implemented yet.

**$\alpha$ is an anomalous-diffusion fit.** At $\alpha = 1$,
$\mathrm{MSD} = 4D\tau$ and $D$ is a diffusion coefficient in µm²/s. Releasing
$\alpha$ fits subdiffusion ($\alpha < 1$, crowding, transient binding) or
superdiffusion ($\alpha > 1$). As in FCS, **one anomalous component and two
normal components fit almost equally well**, so do not release $\alpha$ and add
a second component and expect either to be meaningful.

## Using it in ChiSurf

Choose the experiment **Image correlation** and read a photon file or a TIFF
stack ({doc}`/reference/file_formats/ics_files`). The settings of the
correlation are in the panel **Acquisition** of the reader:

| Setting | Meaning |
| --- | --- |
| **X range** … **to**, **Y range** … **to** | the rectangle of pixels that is correlated; −1 = to the edge |
| **Subtract avg** | the average the fluctuations are measured from (see {ref}`above <concept-image-correlation-carpet>`) |
| **Max frame lag Δ** | 0: the map within a frame (RICS). Larger: the carpet up to this frame lag, fitted at all lags at once |
| **Drift correction** | **Off**, **First frame**, **Previous frame**, **Stack mean**: shift every frame onto a reference before correlating |
| **Center zero lag** | put the zero lag in the middle of the map |
| **Pixel dur (µs)**, **Line dur (ms)**, **Frame dur (ms)** | the three times; 0 = from the markers of a photon file |
| **Pixel size (nm)** | edge of a pixel in the sample, $a$ |

A region of another shape is set from a script (`roi` of the reader, a region
of {src}`chisurf/core/roi/__init__.py`).

Then add a fit with the model **Image correlation (RICS/STICS/TICS/iMSD)**.
**Geometry** at the top of its form chooses the equation: **3D (solution)**,
which it opens with, or **2D (membrane)**. `N`, `D` and `offset` are free at
first. The other terms start at a value that switches them off:

| Release this | To fit |
| --- | --- |
| `alpha` | anomalous diffusion |
| `aT` and `tauT` | triplet or blinking |
| `N_imm` | immobile particles (needs frame lags, see below) |
| `v_x`, `v_y` | one uniform flow or drift over the whole field |
| `sx`, `sy` | a cross-correlation displacement (ccRICS) |

Releasing `v_x`, `v_y` is not STICS: it fits one velocity, not a field. The
STICS velocity **map** — per-tile peak tracking — is the
**Flow Maps** tool (`chisurf/plugins/microscopy/img_flow/`). TICS decay models
and an iMSD width readout are not implemented yet.

### The lags that are fitted

At first the fit uses the whole map. **First column**, **Last column**,
**First row** and **Last row** in the **Analysis** panel restrict it to a
rectangle of lags, the same rectangle for every frame lag. Columns and rows
are counted from 0, and both ends are included. With **Center zero lag** on,
as the reader has it at first, the zero lag is at column $n_x/2$ and row
$n_y/2$ (rounded down). In a map of 64 × 64 pixels it is at column 32 and
row 32, so the lags up to ±10 pixels are the columns 22 to 42 and the rows 22
to 42.

The yellow box on **Residuals 2D** is the same rectangle: drag one of its
edges and let go, and exactly the lags inside it are fitted. The opposite edge
follows, so that the box stays symmetric about the zero lag; the fields in
**Analysis** show the new rectangle, and a saved project opens with it.

Far lags have few pixel pairs and larger error bars, but their errors are
correlated with each other, which a fit point by point does not know. How much
this costs depends on how fast the particles are. Six simulated stacks each
(membrane, $N$ = 2, 64 × 64 pixels of 50 nm, $w_r$ = 0.25 µm, 10 µs per pixel,
1 ms per line, 300 frames, about 4 counts per pixel), fitted over the whole
map and over the central lags only:

| True $D$ (µm²/s) | Whole map | Lags up to ±16 | Lags up to ±8 |
| --- | --- | --- | --- |
| 50 | 50.7 ± 0.8 | 50.3 ± 0.7 | 50.1 ± 0.7 |
| 5 | 4.99 ± 0.32 | 5.04 ± 0.10 | 5.03 ± 0.10 |
| 0.5 | 0.53 ± 0.26 | 0.52 ± 0.13 | 0.52 ± 0.05 |

(Mean and standard deviation of the six results.) The mean is right in every
column. At 50 µm²/s the range makes no difference. At 5 and 0.5 µm²/s a single
whole-map fit scatters three to five times more than a fit of the lags up to
±8. $N$ of a single stack differed from the number in the run by up to 5 %
over the whole map at 0.5 µm²/s and by up to 2 % over the lags up to ±8. For
slow particles, restrict the fit to the lags where the peak is.

From a script, `set_fit_grid_range(first column, last column, first row,
last row)` of the API sets the rectangle. The map, its errors and the lags are
in `meta_data["ics"]` of the dataset (`correlation`, `error`, `pixel_shift`, `line_shift`,
`frame_lags`), and the model is
{src}`chisurf/core/models/ics/models.py#image_correlation`.

### Errors of the parameters

The error bars of the points assume that every lag is an independent
measurement. They are not: neighbouring lags vary together, and consecutive
frames of a slow sample show the same particles. Errors of the parameters
that rest on the error bars alone are then too small, by a factor of 2 to 13
in simulated scans.

The errors of the fitted parameters are therefore taken from the data
themselves. The series is cut into up to 50 consecutive parts of the same
number of frames, each part gives its own map, and the scatter between these
maps is carried through the fit ({src}`chisurf/core/fitting/repeats.py`).
This needs at least 5 pairs of frames at every frame lag. $\chi^2_r$ is not
changed by it. Under the summary the fit says how many parts the errors rest
on.

Simulated scans with known $D$ ($w_r$ = 250 nm, pixels of 50 nm, maps of
64 × 64 lags; the scatter is the standard deviation of the results of the
scans, the stated error is what the fit gives):

| True $D$ (µm²/s) | Fitted lags | $D$ fitted | Scatter | Stated error |
| --- | --- | --- | --- | --- |
| 2 | whole map | 1.99 | 0.46 | 0.44 |
| 2 | up to ±10 pixels | 2.00 | 0.14 | 0.13 |
| 2 | up to ±4 pixels | 2.00 | 0.09 | 0.09 |
| 0.5 (100 frames) | up to ±8 pixels, frame lag 0 | 0.497 | 0.064 | 0.099 |
| 0.5 (100 frames) | up to ±8 pixels, frame lags 0 to 3 | 0.486 | 0.019 | 0.023 |
| 0.05 | frame lags 0 to 3 | 0.0503 | 0.0016 | 0.0020 |

In the fifth row the error from the error bars alone was 0.003.

Four limits remain:

- **One image** has no errors at all, and $\chi^2_r$ has no meaning.
- **Fewer than 5 pairs of frames at a frame lag** are too few parts. The
  errors then come from the error bars alone and are too small. The fit says
  so under the summary.
- **The error of $N$ of a slow sample** is still too small, by a factor of 2
  to 3 at $D$ = 0.05 µm²/s. Particles that stay in the focus over several
  frames are in neighbouring parts, so the parts are not independent.
- **Scans of $\chi^2$ and sampling** ({ref}`concept-parameter-uncertainty`)
  take the points as independent. Their intervals are too narrow.

## Where it fails

The numbers are from simulations with known truth (the stacks of the table
above unless said otherwise), read by the reader and fitted by the model.

**Wrong scan times.** $D$ scales with the inverse of the line time and of the
frame time. For an image file with the frame time left at 0 the reader takes
(lines per frame) × (line time). A stack with 64 lines of 1 ms and a frame time
of 80 ms then gives a $D$ from the frame lags that is 80/64 = 1.25 times too
large (0.086 against 0.069 µm²/s with the right frame time).

**Slow samples: the error bars of the points are too small.** Consecutive
frames of a slow sample show the same particles, so the pairs of frames are
not independent repeats. $\chi^2_r$ of a right model was 0.9 to 1.1 for $D$ =
50 µm²/s, 1.5 to 4.3 for 0.5 µm²/s and 31 for 0.05 µm²/s with frames of 80 ms.
A $\chi^2_r$ above 1 is then no sign of a wrong model. The errors of the
fitted parameters do not rest on these error bars
(see [Errors of the parameters](#errors-of-the-parameters)); only the error of
$N$ stays too small, by a factor of 2 to 3. With fewer than 5 pairs of frames
at a frame lag, take the scatter between several stacks as the error.

**Background.** Counts that do not come from the particles lower the
amplitude: $N$ comes out too large by $(1 + B/S)^2$ for a background $B$ and a
signal $S$ per pixel. With $B$ = 4.0 and $S$ = 3.67 counts per pixel a fit
gave $N$ = 8.0 for 1.84. The reader
has no field for a background; divide $N$ by this factor.

**Immobile particles.** In a map without frame lags an immobile particle
cannot be told from a slow one, and a released `N_imm` takes any value (1.9 in
a sample with one immobile particle per focus, 1.0 in a sample without any).
With five frame lags and `N_imm` free, mobile and immobile numbers of about
2.08 and 1.04 came back as 2.14 and 0.89, with $D$ = 0.38 for 0.5 µm²/s. **Mean
image** takes the immobile particles out of the fluctuations but not out of
$\langle I\rangle$: $N$ is then too large by about
$(1 + I_\mathrm{imm}/I_\mathrm{mobile})^2$ (5.1 for 2.08, where this factor
gives 4.7), while $D$ is nearly right (0.58 for 0.5).

**Mean image and slow particles.** A particle that stays near its place for
much of the stack is partly in the mean image. With $D$ = 0.05 µm²/s and a
stack of 24 s a fit gave $N$ = 2.9 for 1.96 and $D$ = 0.029.

**A flow that is not released doubles $D$.** A sample that moves with
+1.0 and −0.5 µm/s and diffuses with 0.05 µm²/s, fitted over three frame lags:
`v_x` = +0.99, `v_y` = −0.50, $D$ = 0.041 with the flow released, and $D$ =
0.11 without ($\chi^2_r$ 38 instead of 10). Within one frame a flow of
+40 and −20 µm/s beside $D$ = 5 µm²/s comes back as +40.7 and −22.2 with $D$ =
4.6, and gives $D$ = 10.9 when it is not released. A slow flow cannot be read
from a map without frame lags (+2.5 and −0.3 for +1.0 and −0.5 µm/s).

**Blinking.** For a dark share of 0.30 that relaxes in 30 µs the fit gave
`aT` = 0.27 and `tauT` = 0.023 ms. On a sample that does not blink, a released
blinking term runs to a `tauT` far below the time on a pixel; `aT` then has
no meaning (values from 0.005 to 0.40 fit equally), and $N$ and $D$ are not
changed.

**Bleaching.** With 36 % of the particles bleached during the stack (2.0 in
the focus at the start, 1.76 on average) the fit gave $N$ = 1.63 with **Mean
of each frame**, 1.65 with **Mean of the whole stack** and 2.11 with **Mean
image**. **Mean of the whole stack** leaves the decay of the brightness in the
map as a positive offset (+0.017), which the free $G_0$ takes; **Mean of each
frame** removes it.

**High frame lags are the noisiest data.** A stack of $n$ frames has only
$n - \Delta$ pairs of frames at lag $\Delta$.

**Diffusion can be too fast for the frame axis.** A protein in solution
($D \approx 90$ µm²/s) leaves a focus of 0.25 µm within 0.2 ms. Every map
with $\Delta > 0$ is then flat, and the information is in the pixel and line
lags of the map within a frame.

(concept-image-correlation-summary)=
## Model summary

The reader **Image correlation (RICS/STICS/TICS/iMSD)** computes the carpet
({src}`chisurf/core/experiments/ics/ics_core.py`), and the fit model of the
same name describes it with one of two equations, *Image correlation (3D)* and
*Image correlation (2D membrane)* ({src}`chisurf/core/models/ics/models.py`).

**Assumptions.**

1. The particles are independent, equally bright and much smaller than the
   focus.
2. The focus is Gaussian: $\exp(-2r^2/w_r^2)$ in the plane and
   $\exp(-2z^2/w_z^2)$ along the axis.
3. The motion is diffusion with $\mathrm{MSD} = 4D\tau^\alpha$, with one
   uniform velocity added.
4. The sample is the same everywhere in the image or region and does not
   change during the stack, apart from what **Subtract avg** removes.
5. The scanner moves in one direction along a line and from line to line with
   the three times of the data.

**Equations as computed.** The carpet is that of
{ref}`How the carpet is computed <concept-image-correlation-carpet>`, the model
that of [The model ChiSurf fits](#the-model-chisurf-fits), with the lag time
$\tau = |\xi\,t_\mathrm{pixel} + \psi\,t_\mathrm{line} - \Delta\,t_\mathrm{frame}|$.

**Names in the program.**

| Shown | Name | At first | Panel |
| --- | --- | --- | --- |
| $N$ | `N` | 1, free | **Transport** |
| $D$[µm²/s] | `D` | 2, free | **Transport** |
| $\alpha$ | `alpha` | 1 | **Transport** |
| $G_0$ | `offset` | 0, free | **Transport** |
| $t_\mathrm{pix}$[µs], $t_\mathrm{line}$[ms], $t_\mathrm{frame}$[ms] | | from the dataset, shown only | **Imaging (acquisition)** |
| $a$[nm] | `pxl_size` | **Pixel size (nm)** of the reader | **Imaging (acquisition)** |
| $w_r$[µm], $w_z$[µm] | `w_r`, `w_z` | 0.2, 1.0 | **Imaging (acquisition)** |
| $\tau_T$[ms], $a_T$ | `tauT`, `aT` | 0.002, 0 | **Blinking** |
| $N_\mathrm{imm}$, $w_\mathrm{imm}$[µm] | `N_imm`, `w_imm` | 0, 0.2 | **Immobile fraction / shift** |
| $s_x$[nm], $s_y$[nm] | `sx`, `sy` | 0 | **Immobile fraction / shift** |
| $v_x$[µm/s], $v_y$[µm/s] | `v_x`, `v_y` | 0 | **Flow** |

All but `N`, `D` and `offset` are fixed at first. The three times are not
parameters: the model takes them from the dataset. For `alpha` ≠ 1 the unit of
`D` is µm²/s^α. The waists are not fitted from the sample: take them from a
calibration (beads, or a dye of known $D$) and leave them fixed, because $N$,
$D$ and $w_r$ cannot be separated in one map.

**Objective and uncertainty.** Weighted least squares over the points of the
carpet in the rectangle of lags (**First column** to **Last column**, **First
row** to **Last row**; the whole map at first), with the standard error over
the pairs of frames as weight. The errors of the parameters come from the
scatter between up to 50 consecutive parts of the series, carried through the
fit; with fewer than 5 pairs of frames at a frame lag they come from the error
bars alone and are too small, and one image has none
(see [Errors of the parameters](#errors-of-the-parameters)).

**Where it fails.** Wrong scan times; slow samples ($\chi^2_r$ above 1 for a
right model, scatter of a whole-map fit, error of $N$ too small by a factor of
2 to 3); series with fewer than 5 pairs of frames at a frame lag (errors too
small);
intervals from scans and sampling (too narrow); background; immobile
particles without frame lags; a flow that is not released; **Mean image** with
slow or immobile particles. Each is described with numbers in
[Where it fails](#where-it-fails) and in
[Errors of the parameters](#errors-of-the-parameters).

**Checked.** Raster scans of Brownian particles simulated for this page
(positions advanced pixel by pixel, Gaussian focus, Poisson counts) give, for
$N$ = 2.01 and $D$ = 5 µm²/s in a membrane: $N$ = 2.04, 2.04 and 2.03 and
$D$ = 4.71, 4.76 and 4.77 µm²/s for the three choices of **Subtract avg** in
one stack, with offsets of −0.006 to −0.003. The same stack correlated in a
rectangle of 32 × 32 pixels, a rectangle of 48 × 16, a disc, an L shape and
two separate squares gives $N$ = 1.96 to 2.07. Images of 0.02 counts per pixel
give a zero-lag value of 47.50 to 47.57 for an expected
$1/\langle I\rangle + \gamma/N$ = 47.59 and $N$ = 2.24 to 2.26 for 2.11. In solution $N$ = 2.12 for 2.04 and
$D$ = 4.94 for 5. With a frame time of 80 ms and five frame lags a $D$ of
0.05 µm²/s comes back as 0.069 over the whole carpet and as 0.051 over the
central lags.

## Runnable examples

* `examples/notebooks/RICS_Simulation_And_Recovery.ipynb` (with its `.py`
  cell-script twin) — raster-scan a freely diffusing population with a known
  `D`, look at the images and the correlation map, and fit `D` back out. It
  makes the fast/slow axis asymmetry visible, shows the `N`-`D`-waist
  degeneracy, finds the slow end of the working range, and demonstrates the
  three ways to produce a scan that looks healthy and carries no diffusion
  information at all.

## References

- {cite}`petersen1993` — image correlation spectroscopy: the spatial
  autocorrelation of one frame, read as cluster density and aggregation state.
- {cite}`wiseman2000` — ICS at video rate and its two-colour cross-correlation
  form, the basis of image cross-correlation.
- {cite}`digman2005b` — RICS: the scan's own pixel and line clocks as the lag
  axis, which is what makes a normal image stack yield $D$.
- {cite}`hebert2005` — STICS: the peak of the correlation map followed over
  the frame lags gives a velocity.
- {cite}`kolin2006` — k-space ICS, separating flow from diffusion in the
  spatial-frequency domain.
- {cite}`hendrix2016` — RICS in a region of any shape: every lag is divided by
  the number of pixel pairs that the region holds.
- {cite}`digman2008b` — Number & Brightness: per-pixel mean and variance mapped
  to oligomeric state, the imaging counterpart of {ref}`concept-pch-fida`.
  In ChiSurf: {ref}`concept-number-and-brightness`.

## See also

- Tools in ChiSurf: **RICS-Precision** (`chisurf/plugins/calculator/rics_precision/`) for choosing the dwell time, and **Flow Maps** (`chisurf/plugins/microscopy/img_flow/`) for the STICS velocity field.
