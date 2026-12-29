---
type: Concept
title: 'FCS: the correlation curve and its models'
description: Fluorescence correlation spectroscopy (FCS) measures the temporal autocorrelation of fluorescence-intensity fluctuations as molecules diffuse through a small confocal detection volume.
tags: [concepts, fcs, correlation]
anchor: concept-fcs-correlation
---

(concept-fcs-correlation)=
# FCS: the correlation curve and its models

Fluorescence correlation spectroscopy (FCS) measures the **temporal
autocorrelation of fluorescence-intensity fluctuations** as molecules diffuse
through a small confocal detection volume. This page explains what a correlation
curve *is*, how ChiSurf's fit-model catalogue is built from independent physical
factors, and how the fit parameters map onto physical quantities.

For the step-by-step workflow in ChiSurf, see the guide
{doc}`/guides/09_diffusion_fcs`; correlating a photon file directly is
{doc}`/guides/73_tttr_decay_and_correlation`.

## What the correlation function is

Write the detected intensity as a mean plus a fluctuation,
$I(t) = \langle I\rangle + \delta I(t)$. The **normalized autocorrelation
function** asks how much a fluctuation at time $t$ still resembles the
fluctuation a lag $\tau$ later:

$$
G(\tau) = \frac{\langle \delta I(t)\,\delta I(t+\tau)\rangle}{\langle I\rangle^{2}}
        = \frac{\langle I(t)\,I(t+\tau)\rangle}{\langle I\rangle^{2}} - 1 .
$$

Two conventions are in circulation and differ by exactly one: the form above
decays to $0$, while $G(\tau) = \langle I(t)I(t+\tau)\rangle/\langle I\rangle^2$
plateaus at $1$. ChiSurf carries the offset as a fitted parameter ($G_\infty$,
`b`/`y_0`) precisely so either convention can be fitted without rescaling the
data — but it means you must know which one your correlator produced before
comparing amplitudes between programs.

The central result is that the **zero-lag amplitude counts molecules**. For a
Poisson-distributed number of independent particles in the volume,
$\langle\delta N^2\rangle = \langle N\rangle$, so

$$
G(0) = \frac{\langle \delta N^{2}\rangle}{\langle N\rangle^{2}} = \frac{1}{N} .
$$

This is why FCS is a *concentration* method and why it only works at low
occupancy: at $N = 1000$ the relative fluctuation is 3 %, and the correlation
amplitude vanishes into the noise. FCS wants $N \sim 0.1$–$10$, i.e. nanomolar
concentrations in a femtolitre volume — if a curve has almost no amplitude, the
sample is usually simply too concentrated.

Two practical consequences follow from $G$ being a *statistical* quantity:

- **Anything that adds uncorrelated photons lowers the amplitude** without
  changing its shape, so an uncorrected background makes $N$ too large and the
  brightness too low. Hence the $X_B$ factor below.
- **Anything correlated that is not the process of interest is
  indistinguishable by shape alone** — detector afterpulsing mimics fast
  photodynamics, and a slow drift mimics a slow diffusing component.

(concept-fcs-photon-correlation)=
## Correlating photon time tags

A TTTR file holds no intensity trace to correlate, only arrival times
$t^{(1)}_i$ and $t^{(2)}_j$ in two channels (the same channel for an
autocorrelation). The correlator counts photon pairs whose separation falls in
lag bin $k$, $[\tau_k, \tau_k+\Delta\tau_k)$,

$$
n_k = \sum_{i,j} w^{(1)}_i\, w^{(2)}_j\;
      \mathbb{1}\!\left[\tau_k \le t^{(2)}_j - t^{(1)}_i < \tau_k + \Delta\tau_k\right],
$$

with photon weights $w$ (all one for plain FCS), and normalizes by the pairs
uncorrelated photons would give:

$$
G(\tau_k) = \frac{n_k}{r_1\, r_2\, \Delta\tau_k\, (T - \tau_k)},
\qquad r_c = N_c / T .
$$

$T-\tau_k$ is the stretch of the measurement over which a pair at that lag can
occur. This $G$ plateaus at **1**, the convention with $G_\infty = 1$ above.

- **Multiple-tau binning.** The lag axis is $n_\text{casc}$ cascades of $B$
  equal bins; each cascade doubles the bin width. Between cascades the time tags
  are halved (integer division), and photons that fall on the same coarse tag are
  merged by adding their weights, so every cascade costs about the same
  {cite}`wahl2003`. The longest lag is roughly $B\,2^{\,n_\text{casc}}$ clock
  ticks, and the relative lag resolution is constant on a logarithmic axis
  (this is tttrlib's `wahl` method).
- **Arbitrary bins.** Counting pairs directly against a sorted list of lag edges
  gives any bin layout at comparable speed {cite}`laurence2006` (`laurence`).
  Its normalization is *symmetric*: the rates $r_1$, $r_2$ are taken only over
  the photons that can have a partner at that lag (channel 1 before
  $T_\text{end}-\tau$, channel 2 after $T_0+\tau$), which removes the long-lag
  upturn a slowly decaying intensity produces with the global rates
  {cite}`schatzel1990`.
- **Macro plus micro time.** Replacing each macro-time by
  $t = t_\text{macro}\, n_\text{TAC} + \mu$ makes the clock one TAC channel
  wide, so one curve spans picoseconds (antibunching, rotation) to seconds
  {cite}`felekyan2005` (`felekyan`, and **Use the micro times** in the FCS **Correlator**). It
  needs the macro clock to be the laser period, and $n_\text{casc}$ must grow by
  $\log_2 n_\text{TAC}$ to reach the same longest lag.
- **Weights are filters.** Non-unit weights give time-gated FCS (weight 1 inside
  a micro-time window, 0 outside) and lifetime- or species-filtered FCS
  {cite}`boehmer2002,kapusta2007,felekyan2012`; see
  {ref}`concept-filtered-fcs`.

### Afterpulsing and dead time: cross-correlate two detectors

A single detector adds two artefacts of its own. An **afterpulse** is a second,
spurious count a few hundred nanoseconds to microseconds after a real one; it is
correlated with that photon, so the autocorrelation gains an additive term at
exactly the lags of triplet blinking. **Dead time** removes pairs closer than
$t_d$, a hole in $G(\tau)$ at $\tau < t_d$
({ref}`fundamentals-photon-counting`).

Splitting the fluorescence 50/50 onto two detectors and **cross-correlating**
them removes both, because one detector's afterpulses and dead time are
uncorrelated with the other's photons. For identical detection volumes the
cross-correlation equals the true autocorrelation; this split-beam arrangement
is that of {cite}`hanburybrown1956`. The price is half the photons per channel,
not a smaller amplitude. Where only one detector is available, the afterpulse
term can be measured and subtracted {cite}`zhao2003`, or filtered out using the
micro-time — afterpulses are flat in micro-time, unlike fluorescence
{cite}`enderlein2005afterpulsing`.

### Error bars

$G$ at each lag is an average over photon pairs, so its noise depends on the
measurement time, the count rate, $N$ and the bin width; long lags, with wide
bins, are better determined than short ones. {cite}`koppel1974` gives the standard deviation for an exponentially decaying correlation function; the multiple-tau correlator's own
noise is analysed in {cite}`schatzel1990`. The FCS **Correlator** cuts the
measurement into equal-time **Splits** and correlates each; the **FCS Merger**
averages them and takes the error bar from their spread, and a single curve
gets a Koppel-type noise model evaluated for its duration and count rate
({src}`chisurf/core/fluorescence/fcs/__init__.py#noise`, `suren`). The
scatter between splits is the model-free check: a split that disagrees with the
rest is an aggregate, a bleaching step or a focus drift. The three ways of
getting $\sigma$ are compared in {ref}`concept-fcs-error-bars`.

## The anatomy of a correlation curve

Every model in ChiSurf's catalogue
({src}`chisurf/core/models/fcs/models.yaml`) is a **product of independent factors**,
each describing a different physical process on a different timescale:

$$
G(\tau) = G_\infty \;+\; \frac{1}{N}\cdot X_B\cdot
\underbrace{P(\tau)}_{\text{photodynamics}}\cdot
\underbrace{D(\tau)}_{\text{diffusion}}
$$

- **$G_\infty$ (offset, `b` / `y_0`)** — the baseline as $\tau\to\infty$.
  Normalized ACFs plateau at $G_\infty=1$; background-subtracted curves at $0$.
- **$1/N$ (amplitude)** — the zero-lag amplitude is inversely proportional to the
  number of molecules $N$ in the volume. *Fewer molecules → larger fluctuations →
  higher $G(0)$.* This is the basis of concentration measurement by FCS.
- **$X_B$ (background correction)** — uncorrelated background photons
  dilute the amplitude by $X_B = (1-B/I)^2$ ($I$ total, $B$ background
  count rate); the `(1-BG/Counts)**2` factor in the `… + background` models.
- **$P(\tau)$ (photodynamics)** — fast blinking of a *single* molecule (triplet,
  protonation, antibunching): raises/dips the curve at short lag.
- **$D(\tau)$ (diffusion / transport)** — the slow decay from molecules leaving
  the volume by diffusion (plus optional flow, scanning, or a second focus).

Reading a model name is reading which $P$ and $D$ factors it switches on.

```{figure} figures/fcs_factors.png
:name: fig-fcs-factors
:width: 100%

**A correlation curve is a product, not a shape.** The diffusion factor alone ($\tau_D = 38$ µs, $s = 5$), the photodynamics factor alone (an 18 % triplet at $\tau_\mathrm{trip} = 3$ µs), and the curve a correlator actually returns — their product, scaled by $1/N$ with $N = 2$. The two processes sit on separate timescales, which is what makes them separable; when they overlap the two factors trade against one another.
```

## The diffusion factor and the confocal Gaussian volume

The detection volume is a **confocal PSF** — the point-spread function of a
focused excitation spot observed through a pinhole — and is only approximated
by a 3-D Gaussian with lateral $1/e^2$
half-axis $w_{xy}$ (ChiSurf `w_r`) and axial $w_z$; their ratio is the
**shape parameter** $s = w_z/w_{xy}$ (`s` in the general model and in the
`3D Gauss` models, `p` in the PAM-derived ones; called structure parameter and
written $\gamma$, $\kappa$ or $S$ elsewhere).
For one freely diffusing 3-D species,

$$
g(\tau) = \left(1 + \frac{\tau}{\tau_D}\right)^{-1}
          \left(1 + \frac{1}{s^2}\,\frac{\tau}{\tau_D}\right)^{-1/2}.
$$

### Two parameterizations of the same physics

The catalogue carries each core model twice:

- **Diffusion time $\tau_D$** (`… (tauD, …)`) — the mean residence time in the
  focus; model-intrinsic, needs no calibration, compares curves on one setup.
- **Absolute diffusion coefficient $D$** (`… (D, …)`) — the physical transport
  coefficient via $4D\tau/w_{xy}^2$; needs a *calibrated* $w_{xy}$ but yields a
  µm²/s value comparable across instruments.

They are linked by

$$
\boxed{\;\tau_D = \frac{w_{xy}^2}{4D}\;}
$$

Choose $\tau_D$ to compare curves on one setup; choose $D$ to report a transport
coefficient. Calibrate $w_{xy}$ from a reference dye of known $D$ via
$w_{xy}=\sqrt{4D\,\tau_D}$.

### Anomalous, 2-D and geometry variants

- **Anomalous** (`… anomalous`, `Abnormal diffusion`) replace $\tau/\tau_D$ with
  $(\tau/\tau_D)^{\alpha}$; $\alpha<1$ is sub-diffusion (crowding), $\alpha>1$
  super-diffusion. Inside a cell $\alpha<1$ is the rule rather than the
  exception — macromolecular crowding alone produces it {cite}`banks2005` — and
  $\alpha$ is not a constant of the sample: it depends on the length scale the
  measurement probes, so a single $\alpha$ fitted over one focal volume is a
  summary, not a transport coefficient {cite}`hofling2011`. *Caveat:* one
  anomalous component often fits as well as two normal components — distinguish
  them with orthogonal evidence, not $\chi^2$.
- **2-D membrane** models drop the axial factor.
- **Flow / two-focus / scanning** multiply in a transit-time, a known-distance
  cross-term (an internal ruler for absolute $D$; see
  {doc}`/guides/05_enderlein_mdf_two_focus_fcs`), or a periodic scan term.
  Moving the beam decouples the observation time from diffusion, which is what
  makes slow membrane dynamics measurable at all — a stationary focus would
  bleach the molecule before it left {cite}`ruan2004`. Scanning many foci in
  parallel turns the same idea into a spatial map {cite}`sisan2006`.

## The photodynamics factor

- **Triplet / blinking** (`… bunching`, `… triplet`) — a transiently dark fraction
  *bunches* photons, raising the curve at short lag:
  $\big(1-\Theta+\Theta\,e^{-\tau/\tau_\text{trip}}\big)$. In this form the fitted $N$
  counts the molecules that are not dark, $N = N_\text{total}(1-\Theta)$. The form
  $1+\tfrac{\Theta}{1-\Theta}e^{-\tau/\tau_\text{trip}}$ found in the literature has the
  same shape and gives $N_\text{total}$.
- **Anti-correlation** — a short-lag *dip* from reversible reaction/conformational
  exchange, relaxation time $\tau_R=(k_\text{on}+k_\text{off})^{-1}$.
- **Rotational depolarization** also fluctuates the detected signal, on the
  correlation time $\rho$ rather than $\tau_D$ {cite}`ehrenberg1974`. In a
  polarized ns-FCS measurement it appears as a further short-lag term, which is
  why an ns-FCS curve is read together with the anisotropy
  ({ref}`concept-anisotropy`) rather than alone.
- **Photon antibunching** (`ns-FCS`) — the quantum dip at ns lag; a single emitter
  cannot emit two photons at once {cite}`paul1982`. The depth of the dip counts
  emitters: $g^{(2)}(0) \approx 1 - 1/n$. Note that a dip at zero lag and
  sub-Poissonian counting statistics are related but not the same property, and
  a measurement of one is not a measurement of the other
  {cite}`zou1990`. See {doc}`/guides/06_nsfcs_second_order`.
- **Afterpulsing** — a detector artifact, modeled as an additive
  (stretched-)exponential; better removed upstream with an FLCS filter
  ({doc}`/guides/17_filtered_fcs`).

## Derived quantities

- **Effective volume** $V_\text{eff} = \pi^{3/2}\,s\,w_{xy}^3 = \pi^{3/2}\,w_{xy}^2\,w_z$.
- **Concentration** $c = N/(N_A V_\text{eff})$.
- **Molecular brightness (cpm)** $= (I-B)/N$ — rises with oligomerization; the
  observable behind Number & Brightness.

(concept-fcs-correlation-amplitude)=
### What $N$ counts: two conventions for the amplitude

The amplitude of a correlation curve fixes the product of concentration and
volume, and *which* volume is a convention. For a detection profile $W(\mathbf r)$
and a concentration $C$ of independent molecules,

$$
G(0) - G_\infty = \frac{1}{C}\,\frac{\int W^2\,\mathrm dV}{\big(\int W\,\mathrm dV\big)^2}
               = \frac{1}{C\,V_\text{eff}}, \qquad
V_\text{eff} = \frac{\big(\int W\,\mathrm dV\big)^2}{\int W^2\,\mathrm dV}.
$$

For the 3-D Gaussian
$W = \exp\!\big(-2(x^2+y^2)/w_{xy}^2\big)\exp\!\big(-2z^2/w_z^2\big)$ the two
integrals are $\int W\,\mathrm dV = (\pi/2)^{3/2} w_{xy}^2 w_z$ and
$\int W^2\,\mathrm dV = \pi^{3/2} w_{xy}^2 w_z/8$, so

$$
V_\text{eff} = \pi^{3/2}\,w_{xy}^2\,w_z, \qquad
V_\text{conf} \equiv \int W\,\mathrm dV = \Big(\frac{\pi}{2}\Big)^{3/2} w_{xy}^2\,w_z
             = \frac{V_\text{eff}}{\sqrt 8}.
$$

The same curve can therefore be written with either volume:

$$
G(0) - G_\infty = \frac{1}{N_\text{eff}} = \frac{1}{\sqrt 8\,N_\text{conf}},
\qquad N_\text{eff} = C\,V_\text{eff},\quad N_\text{conf} = C\,V_\text{conf}.
$$

Both conventions are in use, and both are in the model list of ChiSurf:

| Models | Amplitude | The fitted `N` is | Concentration |
|---|---|---|---|
| `FCS (general: diffusion + bunching/anticorr)`, `FCS MDF (Gauss-Lorentz)`, `FCS dye shape`, and the catalogue entries `3D Gauss…` | $1/N$ | $N_\text{eff}$ | $c = N/(N_A\,\pi^{3/2} w_{xy}^2 w_z)$ |
| 18 catalogue entries taken over from PAM {cite}`schrimpf2018`: every name that begins with `3D diffusion`, `3D anomalous diffusion`, `Two-focus`, `Scanning FCS`, `FRET-FCCS`, `SCCF` or `Full FCS` | $1/(\sqrt 8\,N)$ | $N_\text{conf} = N_\text{eff}/\sqrt 8$ | $c = N/\big(N_A\,(\pi/2)^{3/2} w_{xy}^2 w_z\big)$ |

The concentration is the same in both rows. An `N` of the second family put
into the volume of the first gives a concentration that is too low by
$\sqrt 8 \approx 2.83$. This documentation writes $N$ for $N_\text{eff}$ unless
it says otherwise.

The lag time is in milliseconds for every model. The 18 entries of the second
row keep the units of PAM for their own parameters: `tau_D`, `tau_T` and the
other relaxation times in microseconds, `D` in µm²/s, `w_r`, `w_z` and `diam`
in micrometres, `Counts` and `BG` in kHz. The entry
`ns-FCS antibunching + bunching + triplet` has its times in nanoseconds and the
amplitude $1/N$. The text under the field **f(x)** of the *Equation* box gives
the units of the entry that is chosen.

On the example curve of **Load example** on the Start page (truth
$N_\text{eff} = 2$, $\tau_D = 0.5$ ms) `3D Gauss` returns `N` = 2.00 and
`td` = 0.517 ms, and `3D diffusion (tauD, triplet)` returns `N` = 0.713 and
`tau_D` = 536 µs, both with χ²ᵣ 0.87. The second `N` times $\sqrt 8$ is 2.02.
The two diffusion times differ because the second entry also fits a triplet
term and finds another axis ratio (`p` = 2.96 against `s` = 3.28).

(concept-fcs-calibration)=
### A worked calibration

Take a reference dye of known diffusion coefficient — Rhodamine 6G, whose
$D \approx 4.1\times10^{2}\,\text{µm}^2/\text{s}$ at 25 °C — and suppose the
fitted diffusion time is $\tau_D = 38\,\text{µs}$ with a shape parameter
$s = 5$. Then

$$
w_{xy} = \sqrt{4 D \tau_D}
       = \sqrt{4 \times 410\,\text{µm}^2\text{/s} \times 38\times10^{-6}\,\text{s}}
       \approx 0.25\,\text{µm},
$$

so $w_z = s\,w_{xy} \approx 1.25\,\text{µm}$ and

$$
V_\text{eff} = \pi^{3/2}\,s\,w_{xy}^{3}
             \approx 5.57 \times 5 \times 0.0156\,\text{µm}^3
             \approx 0.43\,\text{µm}^3 \approx 0.43\,\text{fL}.
$$

A fitted $N = 2.0$ in that volume is
$c = N/(N_A V_\text{eff}) \approx 2.0/(6.022\times10^{23} \times 4.3\times10^{-16}\,\text{L})
\approx 7.7\,\text{nM}$. Every later measurement on the same setup reuses this
$w_{xy}$, which is why the calibration must be repeated whenever the alignment,
objective correction collar, or refractive index of the buffer changes.

### Where the reference $D$ comes from

Diffusion is a property of the species, not of the experiment, so ChiSurf keeps
no private dye table: $D(25\,°\text{C}, \text{water})$ is stored in the
metadata database next to the dye's quantum yield and extinction coefficient
(the `d25` probe property, in µm²/s, with its literature citation). The FCS
diffusion/volume calculator and the dye-volume model read the list from there,
and the values are curated in the **MMFDB admin** tool (*Spectra* →
*Fluorophores* → **D₂₅**), so correcting a coefficient once corrects it
everywhere. The shipped set covers the common calibration dyes (rhodamines,
fluorescein, Oregon Green, ATTO, Alexa, Cy5 — mostly from the PicoQuant
absolute-diffusion compilation) plus BSA, sucrose and RNase A.

Values are tabulated at 25 °C; at the measurement temperature they are scaled
with $D \propto T/\eta(T)$, so record the sample temperature and the buffer
viscosity rather than reusing the tabulated number directly.

## Assumptions, and when they break

The 3-D Gaussian model is a convenient approximation, not the true confocal
detection profile — the real one follows from the excitation point-spread
function and the pinhole, and departs from a Gaussian most where it matters
least for $G(0)$ and most for $\tau_D$ {cite}`qian1991`. Watch for:

- **Wrong shape parameter.** $s$ is strongly correlated with $\tau_D$
  and is poorly determined by the fit itself. Fix it from a dye calibration
  rather than floating it, or the diffusion time absorbs the error.
- **Photobleaching** shortens the apparent transit time — a "faster" diffusing
  species that gets faster still as you raise the laser power is bleaching, not
  diffusing. Check for power dependence.
- **Optical saturation and aberrations** distort the volume away from Gaussian; the fitted $N$ then
  no longer converts to a true concentration. Refractive-index mismatch (a coverslip-corrected
  objective used dry, or deep imaging) is the usual cause {cite}`hess2002`. Saturation acts in the
  opposite direction to bleaching: it flattens the centre of the profile, widening the effective
  volume and lengthening the apparent $\tau_D$. Both grow with the excitation power, so a power
  series is the test for both {cite}`loman2008`. Two-focus FCS is comparatively robust here, because
  the known separation of the two volumes fixes the length scale even when their shape is wrong
  {cite}`muellercb2008`.
- **Two components need to be well separated before a fit can see them.** Two
  species resolve only when their diffusion times differ by roughly a factor of
  1.6, and even then only at high signal — which, since $\tau_D \propto D^{-1}$
  and $D \propto M^{-1/3}$, means a mass ratio of about four. A fit that
  cheerfully returns two components from a monomer/dimer mixture is reporting the
  starting values, not the sample {cite}`meseth1999`.
- **Too few molecules is also a failure mode.** At very low $N$, rare bright
  events dominate and the curve needs impractically long acquisition to converge.
- **A slowly drifting baseline** (aggregates, focus drift, evaporation) adds
  correlation at long lag that is easily mistaken for a large slow component.
  When it is confined to stretches of the measurement, leave those out rather
  than fitting them: the correlator's time regions
  ({ref}`fig-fcs-toolbox-regions`) keep only the photons of the clean stretches.
  Which stretches were kept is part of the result: the settings file written
  beside every `.cor` records them with the raw files and settings, so the
  curve can be computed again from the photons.
- **Triplet and diffusion must be separated in time.** The triplet term is only
  reliably resolved when $\tau_\text{trip} \ll \tau_D$; if they overlap, the two
  factors trade against one another.

More generally, remember the caveat noted above for anomalous diffusion: FCS
curves are smooth and featureless, so **several physically different models fit
one curve about equally well**. Distinguishing them needs orthogonal evidence —
a concentration series, a viscosity or temperature series, two-focus FCS for an
absolute $D$, or a lifetime/anisotropy measurement — not a marginally better
$\chi^2$.

(concept-fcs-error-bars)=
## Error bars on a measured curve

This expands the short *Error bars* note under
{ref}`concept-fcs-photon-correlation`. A fit minimizes $\chi^2 = \sum_i w_i^2\,[G_i - G_\text{model}(\tau_i)]^2$ with
$w_i = 1/\sigma_i$ — ChiSurf stores the weight, not the variance
(`correlation_amplitude_weights`, the inverse of the `ey` column). Without
$\sigma_i$ the short-lag points, which are noisy by orders of magnitude more
than the tail, decide the fit. The weights are only approximately right in any
case: neighbouring multi-tau channels share photons, so their errors are
correlated and a diagonal $\chi^2$ is not a true likelihood
{cite}`schatzel1990`.

There are three ways to get $\sigma_i$, in order of trust.

**From repeats.** Split the measurement into $n$ chunks (or record $n$
measurements), correlate each, and take the standard error of the mean,

$$
\bar G(\tau) = \frac{1}{n}\sum_{k=1}^{n} G_k(\tau), \qquad
\sigma(\tau) = \frac{s_G(\tau)}{\sqrt{n}},
$$

with $s_G$ the sample standard deviation across chunks. Averaging independent
measurements gives the most accurate $\sigma$ {cite}`wohland2001`; its cost is
that a chunk must be long compared with $\tau_D$ and the slowest process, or the
long-lag points of every chunk are poorly sampled. The acquisition times of the
chunks add, and the count rate is their duration-weighted mean. The chunks are
also the place to reject what the photon statistics cannot see — an aggregate
passing the focus spoils one chunk, not the average of ten. Where the chunks
happen to agree exactly (common at long lags) $s_G = 0$; a zero $\sigma$ inverts
into an infinite weight, so such points are completed from the model below.

**From photon statistics.** For a curve with amplitude $G_0$ decaying roughly
exponentially, Koppel's result gives the variance of the point at lag
$\tau = m\,\Delta\tau$ measured with lag-channel width $\Delta\tau$ over an
acquisition $T$ {cite}`koppel1974`:

$$
\sigma^2(\tau) = \frac{1}{M}\left\{ G_0^2\left[\frac{(1+q^2)(1+q^{2m})}{1-q^2}
 + 2m\,q^{2m}\right] + \frac{2G_0\,(1+q^{2m})}{\langle n\rangle}
 + \frac{1+G_0\,q^{m}}{\langle n\rangle^{2}}\right\},
$$

with $M = T/\Delta\tau$ samples, $\langle n\rangle = I\,\Delta\tau$ the mean
counts per channel at count rate $I$, and $q = e^{-\Delta\tau/\tau_D}$: the curve
is approximated by $G_0\,q^{m} = G_0\,e^{-\tau/\tau_D}$, and $q^{2m}$ is its square.
The three terms are the intrinsic
fluctuation of the particle number, shot noise times signal, and pure shot
noise. The program takes for $\tau_D$ the lag time at which the curve has lost
half of its amplitude, and above a lag time of 10 ms it multiplies the
variance by 10 ms$/\tau$, which is not part of Koppel's result. Two consequences worth knowing: at the low occupancies FCS uses, the
signal-to-noise ratio is set by the counts per molecule per channel, not by the
concentration {cite}`koppel1974,qian1990c`; and at lags approaching the chunk
length a further *particle noise* — too few molecules entered and left during
the dwell — takes over {cite}`saffarian2003`. The formula needs $T$ and $I$,
which is why ChiSurf's `.cor` files carry both in their third column.

**From the curve itself.** Without repeats or acquisition metadata, the local
scatter of the curve about a smooth spline on a log-lag axis estimates $\sigma$
{cite}`mueller2014`; empirical models with correlator-specific constants are
the alternative {cite}`starchev2001`. Both are last resorts: a spline cannot
tell noise from a real fast process.

(concept-fcs-parameter-errors)=
### Errors of the fitted parameters

The error that a least-squares fit states for a parameter assumes independent
points ({ref}`concept-parameter-uncertainty`). The points of a correlation
curve are not independent, as said above: one slow fluctuation of the
measurement moves many lag times together. The errors of $N$ and $D$ then
come out too small, however good the $\sigma_i$ are.

For a curve that the FCS Merger averaged from at least five pieces, ChiSurf
takes the errors from the scatter of the pieces instead. Piece $k$ alone
would move the estimate by $(J^\mathsf{T}J)^{-1} s_k$ with
$s_k = J^\mathsf{T} W\,(G_k - \bar G)$, where $J$ is the Jacobian of the
weighted residuals and $W$ the diagonal matrix of the weights $1/\sigma_i$.
The covariance of the parameters of the mean curve is therefore

$$
C = (J^\mathsf{T}J)^{-1}\Big[\frac{1}{n(n-1)}\sum_{k=1}^{n} s_k\,s_k^\mathsf{T}\Big](J^\mathsf{T}J)^{-1}.
$$

For independent points with correct $\sigma_i$ the bracket is $J^\mathsf{T}J$
on average and $C$ is the usual $(J^\mathsf{T}J)^{-1}$. The pieces travel in
the settings file beside the merged curve (`<name>.cor.json`, key `repeats`).
A line under the fit result in the **Analysis** dock says what the errors
rest on: *The error bars come from the scatter of the 8 merged curves.* or
*The error bars are too small: neighbouring points of a correlation curve
vary together.* The second appears for fewer than five pieces and for curves
without their pieces, for example from another program. Parameter scans and
sampling take the points as independent in both cases; for a correlation
curve their intervals are too narrow.

Checked on 40 simulated merges of 8 pieces each, with $N$ = 1,
$D$ = 100 µm²/s and a slow fluctuation of 1 % common to all lag times of a
piece: the fitted $D$ and $N$ scatter by 0.63 µm²/s and 0.0045, and the
stated errors are 0.60 µm²/s and 0.0045. Without the pieces the stated errors
are 0.24 µm²/s and 0.0010, too small by factors of 2.7 and 4.5. Module:
`chisurf/core/fitting/repeats.py`.

Two conventions matter when curves change hands. The offset question — $G$
plateauing at $1$ or at $0$ — is the one discussed at the top of this page, and
file formats differ on it. And a stored uncertainty column may be a standard
error of the mean over repeats, a model $\sigma$, or absent; a reader that finds
none has to fall back to a model, so the numbers in a fit report depend on which
it was.

## Burst-wise correlation

[Burst-wise FCS](../guides/16_fret_fcs.md) correlates only the photons inside
selected bursts, for declared channel pairs. Its micro-time windows are
half-open — the start channel included, the stop channel excluded, as in the
detector windows that produced the burst table — so adjacent windows share no
boundary photon; an empty window list is ungated. The lag axis is in
milliseconds throughout (the Kristine writer, reader and fitter); a BH SPC-132
macro tick of 13.5 ns is 0.0000135 ms.

Two fits read the curve. **Simple** estimates one diffusion time; **MaxEnt**
estimates a regularized distribution of diffusion times (GUI grid 0.001–20 ms;
0 asks for a data-dependent bound, as `None` does in the Python API). Both
depend on the fitted lag window: the GUI excludes lags below 0.002 ms, the
Python API defaults to no bound, so set it explicitly when comparing the two.
Every input burst keeps a row in the results, a NaN sentinel where no estimate
was made, so a skipped burst cannot shift later diffusion times onto the wrong
bursts.

(concept-fcs-correlation-summary)=
## Model summary

This is what the model `FCS (general: diffusion + bunching/anticorr)` of the
experiment FCS computes when **Type** is *Gauss* (the start value),
*Components* or *Two-focus*. *MDF* replaces the diffusion factor by a
numerically computed one: {doc}`/guides/05_enderlein_mdf_two_focus_fcs`. The models of the equation
catalogue (`Parse-Model`) show their own equation in the editor; for their
amplitude see {ref}`concept-fcs-correlation-amplitude`.

**Assumptions.** One species diffuses freely in three dimensions; with
*Components*, several species that differ in $D$ and do not interconvert. The
detection volume is a three-dimensional Gaussian with the $1/e^2$ radii
$w_{xy}$ and $w_z$. Blinking does not depend on the position of the molecule,
so its factors multiply the diffusion factor. Background photons are not
correlated.

**Fitted equation.**

$$
G(\tau) = b + \frac{X_B}{N}\; g_D(\tau)\;
          \prod_i \Big(1 - a_{b,i} + a_{b,i}\, e^{-\tau/\tau_{b,i}}\Big)\;
          \prod_j \Big(1 - a_{ac,j}\, e^{-\tau/\tau_{ac,j}}\Big),
$$

$$
g_D(\tau) = \Big(1 + \frac{4D\tau}{w_{xy}^2}\Big)^{-1}
            \Big(1 + \frac{4D\tau}{w_z^2}\Big)^{-1/2}
            \exp\!\Big[-\frac{d^2}{w_{xy}^2 + 4D\tau}\Big],
\qquad
X_B = \Big(\frac{\langle I\rangle - B}{\langle I\rangle}\Big)^{2}.
$$

The exponential with the distance $d$ of the two foci is there only with
*Two-focus*; it follows from correlating two Gaussian volumes that are $d$
apart. $\langle I\rangle$ is the mean count rate that the file of the curve
carries. Without a count rate in the file, or with $B = 0$, $X_B = 1$.

With *Components* the diffusion factor is a sum over the components, which
share the focus:

$$
g_D(\tau) = \sum_i f_i \Big(1 + \frac{4D_i\tau}{w_{xy}^2}\Big)^{-1}
             \Big(1 + \frac{4D_i\tau}{w_z^2}\Big)^{-1/2},
\qquad f_i = \frac{x_i}{\sum_j x_j}.
$$

The fluctuations of independent species add. For species with the numbers
$N_i$ and the brightnesses $\varepsilon_i$ this gives

$$
f_i = \frac{N_i\,\varepsilon_i^2}{\sum_j N_j\,\varepsilon_j^2},
\qquad
N = \frac{\big(\sum_i N_i\,\varepsilon_i\big)^2}{\sum_i N_i\,\varepsilon_i^2}.
$$

Only for equal brightness is $f_i$ the fraction of the molecules and $N$
their number. A dimer with twice the brightness of the monomer counts four
times per molecule in $f_i$.

**Parameters as the program shows them.**

| Box | Name | Symbol | Unit | Meaning |
|---|---|---|---|---|
| **3D Gaussian (single-focus)**, **(two-focus)**, **Diffusion components** | `N` | $N$ | 1 | mean number of molecules in $V_\text{eff} = \pi^{3/2} w_{xy}^2 w_z$ that are not dark |
| | `D[µm²/s]` | $D$ | µm²/s | diffusion coefficient; not with *Components* |
| | `w_r[nm]` | $w_{xy}$ | nm | lateral $1/e^2$ radius; fixed at first, 250 nm |
| | `w_z[nm]` | $w_z$ | nm | axial $1/e^2$ radius |
| | `b` | $b$ | 1 | baseline; 1 for a normalised curve |
| | `d_foci[nm]` | $d$ | nm | distance of the two foci; 0 with *Gauss* |
| | `BG[kHz]` | $B$ | kHz | count rate of the background; fixed at first, 0 |
| | `s` | $s$ | 1 | computed: $w_z / w_{xy}$ |
| | `ε[kHz]` | | kHz | computed: brightness $(\langle I\rangle - B)/N$ |
| **Diffusion components** | `x_1`, `x_2`, … | $x_i$ | 1 | amplitude of component $i$. Only the ratios count, so `x_1` is fixed at first |
| | `D_1[µm²/s]`, … | $D_i$ | µm²/s | its diffusion coefficient; starts at 300, 30, 3, … µm²/s |
| | `f_1`, … | $f_i$ | 1 | computed: its share of the amplitude |
| **Bunching terms** | `a_b1`, `a_b2`, … | $a_{b,i}$ | 1 | dark fraction of term $i$ |
| | `τ_b1[ms]`, … | $\tau_{b,i}$ | ms | its relaxation time |
| **Anticorr terms** | `a_ac1`, … | $a_{ac,j}$ | 1 | depth of dip $j$ |
| | `τ_ac1[ns]`, … | $\tau_{ac,j}$ | ns | its relaxation time |

The lag time of the curve is in milliseconds. Only $D/w_{xy}^2$ and $D/w_z^2$
are measured in one focus, so `D`, `w_r` and `w_z` cannot all be free: `w_r`
comes from a calibration with a dye of known $D$
({ref}`concept-fcs-calibration`). The diffusion time
is $\tau_D = w_{xy}^2/(4D)$.

**Objective.** Weighted least squares; the weights are the standard
deviations that the curve carries ({ref}`concept-fcs-error-bars`,
{ref}`concept-fitting-objectives`). **Uncertainty.** For a curve merged from
at least five pieces, from the scatter of the pieces
({ref}`concept-fcs-parameter-errors`). Otherwise as for every fit
({ref}`concept-parameter-uncertainty`), and then too small, because the
points of a correlation curve are not independent.

**Order of the calculation.** (1) Diffusion factor. (2) Bunching factors.
(3) Anticorrelation factors. (4) Amplitude $X_B/N$. (5) Baseline $b$.

**Where the model fails.** See *Assumptions, and when they break* above. In
short: the focus is not a Gaussian; $s$ is hardly determined by one curve;
bleaching and saturation change the apparent $\tau_D$; a relaxation time close
to $\tau_D$ cannot be separated from diffusion.

**Checked.** Program against the equation computed separately, on the lag
axis of the example (0.1 µs to 1 s, 160 points), with $N$ = 2, $D$ = 30 µm²/s,
$w_{xy}$ = 250 nm, $w_z$ = 800 nm: diffusion alone, with one bunching term
(0.2 at 3 µs), with an anticorrelation term added (0.5 at 5 ns), and
*Two-focus* with $d$ = 400 nm agree within 2 × 10⁻¹⁶. With a count rate of
20 kHz and `BG` = 1 kHz the amplitude is 0.9025 of the one without
background, which is $(19/20)^2$, and `ε` is 9.5 kHz. The fit of the example
(made with $N$ = 2, $\tau_D$ = 0.5 ms, $s$ = 4, that is $D$ = 31.25 µm²/s and
$w_z$ = 1000 nm at $w_{xy}$ = 250 nm) returns $N$ = 2.0009,
$D$ = 30.2 µm²/s, $w_z$ = 819 nm with χ²ᵣ = 0.870. *Components* with
`x` = 0.3 at 30 µm²/s and 0.9 at 300 µm²/s agrees with the sum above within
2 × 10⁻¹⁶ and shows `f` = 0.25 and 0.75. A simulated curve with $N$ = 2 and
the shares 0.6 at 300 µm²/s and 0.4 at 30 µm²/s, with the noise of the
example and $w_z$ fixed, is fitted with $N$ = 2.003, `f` = 0.62 and 0.38,
$D$ = 283 and 28 µm²/s (χ²ᵣ = 0.78). One component on the same curve gives
χ²ᵣ = 9.7 and $D$ = 120 µm²/s, between the two true values.

**Module.** {src}`chisurf/core/models/fcs/general.py` (diffusion factor,
amplitude, baseline) and {src}`chisurf/core/models/fcs/relaxation.py`
(bunching and anticorrelation).

## References

- {cite}`magde1972` — the original FCS experiment, a chemical relaxation read
  out of intensity fluctuations.
- {cite}`magde1974` — its experimental companion: the correlator, the focal
  geometry and the diffusion fit in the form still used.
- {cite}`elson1974` — the theory: what $G(\tau)$ is and why its amplitude
  counts molecules.
- {cite}`rigler1993` — confocal FCS as it is practised now, and the diffusion
  model fitted above.
- {cite}`widengren1995` — the triplet term, measured and separated from
  diffusion.
- {cite}`schwille1999` — dual-colour cross-correlation, the extension to
  binding.
- {cite}`haustein2007` — a review to read before choosing a model: the
  variations, and what each assumes.
- {cite}`krichevsky2002` — a longer review of the same ground, with the model
  derivations written out.
- {cite}`meseth1999` — how far apart two components must be before a fit can
  resolve them.
- {cite}`hess2002` — the focal volume treated as an optical system: which
  aberrations bias $G(0)$ and which bias $\tau_D$.
- {cite}`wahl2003`, {cite}`laurence2006`, {cite}`felekyan2005` — the three
  time-tag correlators tttrlib implements (multiple-tau, arbitrary bins, macro
  plus micro-time).
- {cite}`sheppard1977` — the theoretical foundation of confocal image formation; the PSF that FCS measures in.
- {cite}`koppel1974` — the variance of a measured curve from counting
  statistics; {cite}`wohland2001` — which way of estimating it to trust.

## See also

- Fundamentals: {ref}`fundamentals-quenching` (the triplet term) ·
  {ref}`fundamentals-instrumentation` (afterpulsing, and why two detectors).
- Guide: {doc}`/guides/09_diffusion_fcs` · photon-file correlation:
  {doc}`/guides/73_tttr_decay_and_correlation` · two-focus & absolute volume:
  {doc}`/guides/05_enderlein_mdf_two_focus_fcs` · filtered FCS:
  {doc}`/guides/17_filtered_fcs` · correlating, merging and converting
  curves: {doc}`/guides/75_fcs_toolbox`.
- Model catalogue: {src}`chisurf/core/models/fcs/models.yaml`; correlator plugin
  `chisurf/plugins/fcs/fcs_correlator/`.
- Tools in ChiSurf: the **Diffusion/Volume Calculator** (`chisurf/plugins/fcs/fcs_calculator/`) converts between $\tau_D$, $D$, $r_h$ and a concentration; **FCS-Merger** (`chisurf/plugins/fcs/fcs_merger/`) averages repeats; **Burst-wise FCS** (`chisurf/plugins/burst/burst_fcs_correlator/`) correlates inside bursts.

## The FCS workflow

The FCS window (`chisurf/plugins/fcs/fcs_correlator/`) is the correlator workflow behind a left rail: channel definitions,
files and steps, photon/burst filter, correlator (multi-tau settings and **Splits**, the number of chunks correlated
separately), and the merger. Splits give the merger repeats to average and reject; the mean and its standard error are
saved as a `.cor` file. 2D-FLCS, the Lifetime-FCS Simulator, Burst-wise FCS, the diffusion/volume calculator and the
fFCS filter calculator are tools of their own in the same ribbon group; **Filter Calc...** hands the workflow's files to
the filter calculator. Settings, the `.cor` format and the same from a script:
[FCS toolbox](../guides/75_fcs_toolbox.md).

Tools: FCS Definitions (`chisurf/plugins/fcs/fcs_channel_preset/`), FCS Converter (`chisurf/plugins/fcs/fcs_convert/`).
