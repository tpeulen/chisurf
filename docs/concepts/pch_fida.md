---
type: Concept
title: Photon-counting histogram (PCH) and FIDA
description: 'Where FCS reads the time structure of intensity fluctuations, the photon-counting histogram (PCH) and fluorescence-intensity distribution analysis (FIDA) read their amplitude structure: how often a fixed sampling interval collects exactly…'
tags: [concepts, photons, fcs, structure, sampling]
anchor: concept-pch-fida
---

(concept-pch-fida)=
# Photon-counting histogram (PCH) and FIDA

Where FCS reads the *time structure* of intensity fluctuations, the
**photon-counting histogram (PCH)** and **fluorescence-intensity distribution
analysis (FIDA)** read their *amplitude* structure: how often a fixed sampling
interval collects exactly $k$ photons. That single histogram $P(k)$ separates
two quantities that a mean intensity trace, and even the FCS amplitude, cannot
disentangle on their own — the **molecular brightness** $\varepsilon$ (counts per
molecule per second, "cpm") and the **number of molecules** $N$ in the
detection volume. Brightness is the fingerprint of stoichiometry: a dimer is
twice as bright as its monomer at the *same* concentration and the *same*
diffusion time, so PCH/FIDA resolve oligomerization that FCS alone leaves
ambiguous.

For the step-by-step workflow in ChiSurf, see the guide
{doc}`/guides/04_fida_pch`.

## Why the histogram carries brightness

If molecules were perfectly stationary point sources of equal brightness, the
photon count per bin would be pure Poisson, whose variance equals its mean.
Real fluctuations make the histogram **super-Poissonian** — broader than a
Poisson of the same mean — because at any instant a random *number* of
molecules sit at random *positions* in a non-uniform detection volume. The
excess width over Poisson is precisely the brightness information:

$$
\langle k\rangle = N\,\varepsilon\,T,\qquad
\mathrm{Var}(k) - \langle k\rangle = \gamma_2\,N\,(\varepsilon\,T)^2 ,
$$

where $T$ is the bin time, $\varepsilon$ the molecular brightness in counts per second per
molecule (so $\varepsilon T$ is counts per molecule per bin), and $\gamma_2$ a shape factor
of the detection volume (for a 3-D Gaussian, $\gamma_2 = 1/2^{3/2} \approx 0.354$). $N$
is the mean number of molecules in $V = \int \bar{PSF}\,\mathrm{d}V$. The PCH tool and
the model `PCH multi-component` count their number ⟨N⟩ in a larger reference volume,
$4\pi w^3$ ($4\pi w_{xy}^2 w_z$ for a focus that is longer than wide):
$\langle N\rangle = 6.38\,N$ and $\langle k\rangle = 0.157\,\langle N\rangle\,\varepsilon T$.
The first equation is just
the mean; the second — the **excess variance** — is quadratic in $\varepsilon T$ and only
linear in $N$, so mean and variance together solve for both. This is the **moment /
Number & Brightness (N&B)** route ({cite}`qian1990`): from the apparent brightness
$B = \mathrm{Var}(k)/\langle k\rangle$ a photon-counting detector gives
$\varepsilon T = B - 1$ and $N = \langle k\rangle/(\varepsilon T)$, the classic N&B convention
that folds $\gamma_2$ into the reported brightness (so N&B brightnesses are *apparent*
and compare only within one instrument). Moments are fast but throw away the shape of
$P(k)$; PCH and FIDA fit the *whole* histogram and so tolerate multiple species and
background far better.

**Worked numbers — why intensity alone is not enough.** Two samples, both giving
the *same* mean count rate at $T = 50\ \mu\mathrm{s}$:

| sample | $\varepsilon$ | $N$ | $\varepsilon T$ | $\langle k\rangle$ | $\mathrm{Var}-\langle k\rangle$ | $B$ |
|---|---|---|---|---|---|---|
| few, bright | 20 kHz | 2 | 1.0 | 2.0 | 0.71 | 1.35 |
| many, dim | 10 kHz | 4 | 0.5 | 2.0 | 0.35 | 1.18 |

Halving the brightness and doubling the concentration leaves the intensity
trace *identical* — no intensity measurement can tell these apart. The excess
variance differs by exactly the factor 2 in $\varepsilon T$, and the full histogram
differs even more distinctly in shape. That separation of $\varepsilon$ from $N$ is
the entire reason to build the histogram.

```{figure} figures/pch_brightness.png
:name: fig-pch-brightness
:width: 100%

**Two samples no intensity measurement can tell apart.** Open-system photon-counting histograms from {src}`chisurf/core/models/pch/pch.py#pch_open_system`: few bright molecules ($\varepsilon T = 1.0$, $N = 2$) against many dim ones ($\varepsilon T = 0.5$, $N = 4$). Both give $\langle k\rangle = 2$ and an identical intensity trace; the *shape* of $P(k)$ is where the difference is.
```

## Single-species PCH

The full histogram follows from two nested randomizations
({cite}`chen1999`). First, a single molecule sitting at position
$\mathbf{r}$ emits with a local brightness $\varepsilon\,\bar{PSF}(\mathbf{r})$ set
by the point-spread function, and its photon count is Poissonian at that rate.
Integrating over all positions weighted by the PSF-shaped detection profile
gives the **single-molecule histogram**

$$
p^{(1)}(k) = \frac{1}{V}\int_V
  \frac{\big[\varepsilon\,\bar{PSF}(\mathbf{r})\big]^{k}}{k!}\,
  e^{-\varepsilon\,\bar{PSF}(\mathbf{r})}\; \mathrm{d}\mathbf{r}.
$$

In ChiSurf the confocal volume is the 3-D Gaussian (3DG), so the radial
brightness profile is $\bar{PSF}\propto e^{-2x^2}$ and the integral is taken over
the reduced coordinate $x = r/w$ with the spherical volume element
$\mathrm{d}\mathbf{r} = 4\pi w^3 x^2\,\mathrm{d}x$ ({src}`chisurf/core/models/pch/pch.py#pch_single_species`) — that
$x^2$ shell weight is what makes the volume three-dimensional; without it the
same integral describes a *1-D* Gaussian and returns $\gamma_2 = 2^{-1/2}$
instead of $2^{-3/2}$. Second, the actual number of
molecules in an *open* volume is itself Poisson-distributed with mean $N$, so
the observed histogram is the sum over occupancies of $p^{(1)}$ **self-convolved**
$n$ times — $n$ independent molecules add their counts:

$$
P(k) = \sum_{n=0}^{\infty} \mathrm{Poisson}(n;N)\;
       \big(p^{(1)}\big)^{\ast n}(k) .
$$

That is exactly
{src}`chisurf/core/models/pch/pch.py#pch_open_system`: the sum over all $n$, evaluated without a cut
by the recursion of the compound Poisson distribution,
$k\,P(k) = N\sum_{j=1}^{k} j\,p^{(1)}(j)\,P(k-j)$ with $P(0)=e^{-N(1-p^{(1)}(0))}$.

## Multiple species

Independent species simply **convolve**: the total count in a bin is the sum of
the counts contributed by each species, so their histograms combine by
successive convolution,

$$
P(k) = P_1 \ast P_2 \ast \cdots \ast P_S \,(k),
$$

each $P_s$ being an open-system PCH with its own $(\varepsilon_s, N_s)$. ChiSurf's
{src}`chisurf/core/models/pch/pch.py#pch_mixture` evaluates this in one recursion, and the fit returns per-species
brightness $\varepsilon_s$, occupancy $N_s$, and amplitude fractions.

## FIDA: the generating-function route

Repeated convolutions are exact but stiff; **FIDA** ({cite}`kask1999`) recasts the same physics through the probability **generating function**
$G(\xi)=\sum_k P(k)\,\xi^k$, which turns convolutions into products and integrals
into an exponent:

$$
G(\xi) = \exp\!\Big\{\sum_i N_i\!\int_0^1\! w(x)\,
         \big[e^{(\xi-1)\,q_i x}-1\big]\,\mathrm{d}x
         \;+\;(\xi-1)\,\lambda_\text{bg}\Big\}.
$$

Here $w(x)$ is the **spatial brightness profile** $\mathrm{d}V/\mathrm{d}x$ — the
volume element that emits at relative brightness $x\in(0,1]$, normalized to
$\int w\,\mathrm{d}x = 1$ — and $\lambda_\text{bg}$ is the mean background per
bin. Crucially, $w(x)$ is an *explicit, adjustable* description of the optics:
an ideal 3-D Gaussian gives $w(x)\propto(-\ln x)^{1/2}/x$
({src}`chisurf/core/models/pch/fida.py#dvdx_gaussian`), but a real, aberrated PSF deviates from Gaussian in exactly
the way that biases brightness, and FIDA corrects for it by fitting a modified
$w(x)$ (the first- and second-order spatial corrections of {cite}`kask1999`). The
histogram is recovered as the Taylor coefficients of $G$ — evaluate $G$ on the
complex unit circle and inverse-FFT ({src}`chisurf/core/models/pch/fida.py#fida_pch`). 

FIDA and PCH are two computational routes to the same brightness $\varepsilon$: for the
same histogram FIDA's $q$ on the default grid of the profile is 0.7 % above the
$\varepsilon$ of PCH. Their particle numbers refer to different volumes. $w(x)$ of a
Gaussian cannot be normalized down to $x = 0$, so the profile is cut at
$x_\mathrm{min} = 10^{-4}$, and FIDA's $N$ counts the molecules in the volume that the
grid stands for. On the default grid (256 points, evenly spaced in $x$) this is 22.6
times the $4\pi w^3$ of PCH. It is 6.9 times the volume of a Gaussian focus that is
brighter than the cut, because the first grid point stands for a whole step of dim
volume. Compare $\varepsilon$ between the two, not $N$. FIDA takes any profile $w(x)$;
PCH is fixed to the Gaussian volume.

## Relation to N&B and to FCS

PCH, FIDA, N&B and FCS all read the same underlying molecular brightness and
concentration, at different levels of detail:

- **N&B** uses only the first two moments (mean and variance) of $P(k)$; it is the
  low-order truncation of PCH/FIDA and maps to it via $B - 1 = \gamma_2\,\varepsilon T$ and
  $\langle k\rangle/(B-1) = N/\gamma_2$; N&B quotes these apparent values, i.e. it sets
  $\gamma_2 = 1$.
- **Cumulants** sit between the two. Taking moments beyond the second — the
  route that historically came first {cite}`palmer1989` — recovers brightness
  without ever building the full histogram, and the cumulant form makes the
  species contributions additive, which is what makes it cheap
  {cite}`muellerjd2004`. The catch is noise: each higher cumulant is estimated
  from the tail of $P(k)$, so the usable order is set by how many bins were
  collected, and in practice stops at the third or fourth
  {cite}`qian1990b`. PCH and FIDA avoid that ceiling by fitting the whole
  histogram at once.
- **FCS** reads brightness through the **zero-lag amplitude**: the ACF
  extrapolates to $G(0)\propto 1/N$, so FCS gives $N$ (hence concentration) and,
  combined with the mean count rate $F$ after the background is subtracted,
  the count rate per molecule $\varepsilon=F/N$ — the same brightness observable
  (see {doc}`/concepts/fcs_correlation`). But FCS obtains $\varepsilon$ only as an
  average and is entangled with the diffusion model; PCH/FIDA obtain a
  *distribution* of brightnesses at a single time scale, **independent of
  diffusion**, and so resolve a bright minority against a dim majority.

The practical payoff is stoichiometry. Two samples with identical FCS curves —
same $N$, same $\tau_D$ — can differ in PCH if one has half as many particles
each twice as bright: monomer-versus-dimer, ligand binding, aggregation. That
brightness axis is what PCH and FIDA add on top of FCS.

## Choosing the bin time, and where PCH breaks

**The bin time is the one setting that can invalidate the result.** PCH assumes
each molecule holds a *fixed* brightness for the whole bin, which is only true
if the molecule barely moves in time $T$. The requirement is therefore
$T \ll \tau_D$. As $T$ approaches the diffusion time, each molecule samples both
bright and dim regions of the PSF within one bin, its effective brightness
averages toward the mean, the histogram narrows toward Poisson, and the fitted
$\varepsilon$ is **biased low** while $N$ is biased high — smoothly, with no
warning sign in the fit quality.

The size of the bias follows from the excess variance of counts that are summed
over a bin {cite}`muellerjd2004`. The fit returns about $B_2(T)\,\varepsilon$ and
$N/B_2(T)$ with the binning factor

$$
B_2(T) = \frac{2}{T^2}\int_0^T (T - t)\,g(t)\,\mathrm{d}t, \qquad
g(t) = \Big(1 + \frac{t}{\tau_D}\Big)^{-1}\Big(1 + \frac{t}{S^2\tau_D}\Big)^{-1/2},
$$

where $g$ is the diffusion term of the FCS curve ({ref}`concept-fcs-correlation`)
and $S = w_z/w_{xy}$. For $S = 3$:

| $T/\tau_D$ | 0.02 | 0.1 | 0.2 | 0.5 | 1 | 2 | 5 |
|---|---|---|---|---|---|---|---|
| $B_2$ | 0.99 | 0.97 | 0.94 | 0.86 | 0.76 | 0.63 | 0.43 |
| fitted $\varepsilon$ / true, simulated | 1.00 | 0.94 | 0.91 | 0.84 | 0.74 | 0.61 | 0.41 |

The last row is a Brownian simulation of 61 molecules, binned at each $T$ and
fitted with the PCH tool. $\chi^2_r$ stayed between 0.4 and 1.4 at every bin time.

Pushing $T$ down has its own limit: once $\langle k\rangle \ll 1$ the histogram is
almost all zeros and ones and carries little shape, so precision comes only from very
many bins. With a typical confocal $\tau_D \approx 200\ \mu\mathrm{s}$ for a small dye,
$T \approx \tau_D/10 = 20\ \mu\mathrm{s}$ with $\langle k\rangle$ of order 0.1–5 is a
reasonable working point. Fitting the same data at two or three bin times is
the cheapest sanity check available: a brightness that drifts systematically with $T$
means the assumption is being violated.

**Brightness resolution is coarse.** Separating two species by brightness alone
is far harder than separating them by lifetime. Below a brightness ratio of
roughly 1.5–2 the mixture fit becomes badly conditioned and the amplitudes trade
against each other; fix what you can independently ($N$ from FCS, or one species'
$\varepsilon$ from a pure sample) rather than floating everything.

Simulated histograms of $10^6$ bins with ⟨N⟩ = 4 and 1 show where this sets in
(mean ± scatter of 20 histograms; last column: one species fitted to the same
histogram):

| True brightness (counts per bin) | Fitted brightness | Fitted ⟨N⟩ | $\chi^2_r$, one species |
|---|---|---|---|
| 1 and 4 | 0.99 ± 0.07, 3.98 ± 0.12 | 4.01 ± 0.06, 1.02 ± 0.08 | 117 |
| 1 and 2 | 0.91 ± 0.24, 2.01 ± 0.38 | 3.8 ± 0.7, 1.4 ± 1.0 | 3.8 |
| 1 and 1.5 | 0.66 ± 0.52, 1.9 ± 1.3 | 49 ± 70, 2.6 ± 2.0 | 0.45 |

At a ratio of 1.5 one species describes the histogram, and the two numbers are
not determined.

**Other systematics.** Uncorrelated **background** must be modelled explicitly —
absorbed into the signal it dilutes the apparent brightness. The model `FIDA` has
the background `bg` for it. The PCH tool and the model `PCH multi-component` have
no background term. Detector **dead
time** truncates the high-$k$ tail (pushing the histogram sub-Poissonian) and
**afterpulsing** adds spurious low-$k$ pairs; both matter at high count rates.
**Triplet blinking** in the microsecond range sits squarely in the PCH bin window
and lowers apparent brightness. Finally, the **3-D Gaussian PSF is an
idealization** — real volumes have wings, which is why FIDA carries an explicit
volume-shape correction ({src}`chisurf/core/models/pch/fida.py#dvdx_gaussian`)
rather than assuming the ideal profile.

(concept-pch-fida-summary)=
## Model summary

This is what the **PCH** tool and the two fit models of the experiment *PCH*,
`PCH multi-component` and `FIDA`, compute. The histograms come from tttrlib.

**Assumptions.** The molecules are independent and evenly distributed, so
their number in any volume is Poisson distributed. A molecule neither moves nor
changes its brightness during a bin. The detection volume is a
three-dimensional Gaussian (PCH) or has the brightness profile $w(x)$ (FIDA).
The detector counts every photon: no dead time, no afterpulses. The bins are
independent of each other.

**Equations as computed.** PCH: with the brightness $\varepsilon$ in counts per
molecule per bin and $x$ the distance from the centre in units of the waist,

$$
p^{(1)}(k) = \int_0^5 \frac{(\varepsilon e^{-2x^2})^k}{k!}\,
             e^{-\varepsilon e^{-2x^2}}\,x^2\,\mathrm{d}x \quad (k \ge 1),
\qquad p^{(1)}(0) = 1 - \sum_{k \ge 1} p^{(1)}(k),
$$

$$
k\,P(k) = \sum_{j=1}^{k} j\,u_j\,P(k-j), \qquad
u_j = \sum_s \langle N\rangle_s\,p^{(1)}_s(j), \qquad
P(0) = \exp\Big[-\sum_{j \ge 1} u_j\Big].
$$

The second line is the sum over every number of molecules of every species.
$P(k)$ is divided by its sum over the counts of the data. Its moments are

$$
\langle k\rangle = 0.1567 \sum_s \varepsilon_s \langle N\rangle_s, \qquad
\mathrm{Var}(k) - \langle k\rangle = 0.0554 \sum_s \varepsilon_s^2 \langle N\rangle_s .
$$

FIDA: the generating function $G(\xi)$ of
[the section above](#fida-the-generating-function-route) with the profile
$w(x) \propto (-\ln x)^{1/2}/x$ on 256 points from $10^{-4}$ to 1, evaluated at
$8\,(k_\mathrm{max}+1)$ points of the unit circle and transformed back. Its
moments are $\langle k\rangle = 0.00692 \sum_i q_i N_i + \lambda_\mathrm{bg}$
and $\mathrm{Var}(k) - \langle k\rangle = 0.00243 \sum_i q_i^2 N_i$.

**Names in the program.**

| Where | Name | Symbol | Unit | Meaning |
|---|---|---|---|---|
| PCH tool | **Bin time** | $T$ | µs | length of a bin; 100 at first |
| | **Channels**, **Micro time** … **to** | | | the detector channels and the micro-time window that are counted |
| | **Components** | | | number of species |
| | **ε** | $\varepsilon T$ | counts per molecule per bin | brightness of a molecule at the centre of the focus; divide by $T$ for a count rate |
| | **⟨N⟩** | $\langle N\rangle$ | 1 | mean number of molecules in $4\pi w_{xy}^2 w_z$ |
| `PCH multi-component` | `ε_1` … `ε_3`, `N_1` … `N_3` | | | as **ε** and **⟨N⟩** of the tool |
| `FIDA` | `q_1` … `q_3` | $q_i$ | counts per molecule per bin | brightness, as **ε** |
| | `N_1` … `N_3` | $N_i$ | 1 | mean number in the volume of the profile grid: 22.6 times **⟨N⟩** |
| | `bg` | $\lambda_\mathrm{bg}$ | counts per bin | mean background |
| | `mean` | $\langle k\rangle$ | counts per bin | computed, not fitted |
| reader **PCH (TTTR)** | **Bin time (µs)**, **µtime min**, **µtime max** | | | as in the tool |

In both models a species is off when its brightness or its number is 0;
**➕ Add component** and **➖ Remove** switch species on and off, and the
parameters of a species that is off are fixed.

**Objective and uncertainty.** The data are $y_k = h_k/M$, where $h_k$ of the
$M$ bins hold $k$ photons, with the error $\sqrt{h_k}/M$ ($1/M$ for $h_k = 0$).
The tool minimises $\sum_k (h_k - M P(k))^2/h_k$ over the counts of the fit
range that occur, and $\chi^2_r$ divides by their number less two per species.
It reports no uncertainty. The fit models minimise the same weighted residuals;
their uncertainties come as for every fit
({ref}`concept-parameter-uncertainty`).

**Where it fails.** A bin time that is not short against the diffusion time
([above](#choosing-the-bin-time-and-where-pch-breaks)): the brightness is too
low by the factor $B_2(T)$ and the fit does not show it. Two species whose
brightness differs by less than a factor of about 2. A background in the PCH
tool. High count rates, where dead time removes counts. A focus that is not
Gaussian. Blinking on the time scale of the bin.

**Checked.** The single-molecule term and $P(k)$ of the program equal a numpy
evaluation of the equations above within $10^{-15}$ (brightness 0.2 to 6,
⟨N⟩ 3 to 40), and both moments equal the two sums. 400 000 bins of molecules
at random positions in a focus of 1 : 1 : 3 give the program's histogram for
their number in $4\pi w_{xy}^2 w_z$ (Pearson $\chi^2$ = 10.6 for 14 counts). A
mixture equals the convolution of its species within $10^{-16}$, in either
order. From 40 simulated histograms of $10^6$ bins (ε = 1.5, ⟨N⟩ = 5) the tool
returns ε = 1.4998 ± 0.0072 and ⟨N⟩ = 5.002 ± 0.022; with 50 000 bins
1.494 ± 0.027 and 5.02 ± 0.09. The model `PCH multi-component` reports errors
of 0.0066 and 0.022 where 12 histograms scatter by 0.0052 and 0.019. FIDA
equals a numpy inversion of its generating function up to the weight of the
counts beyond the histogram ($3 \times 10^{-7}$ for 15 bins at
$\langle k\rangle$ = 1.2, $10^{-15}$ for 31 bins), and on simulated histograms
the model `FIDA` returns $q$ = 1.513 ± 0.010 for a brightness of 1.5.

The order of the species has no meaning. A fit may return them in either
order; a brightness and its number belong together.

## See also

- Guide: {doc}`/guides/04_fida_pch`; related FCS concept:
  {doc}`/concepts/fcs_correlation`.
- ChiSurf source: single-species and mixture PCH in
  {src}`chisurf/core/models/pch/pch.py`; the FIDA generating-function
  model in {src}`chisurf/core/models/pch/fida.py`.
- Tools in ChiSurf: the **PCH** plugin (`chisurf/plugins/pch/`) fits the histogram, and **Number & Brightness** (`chisurf/plugins/microscopy/img_pixel_nb/`) reads the same two moments per pixel of an image.

## References

- {cite}`chen1999` — PCH itself: the histogram derived from the detection
  profile, and the open-system convolution above.
- {cite}`kask1999` — FIDA: the same physics through the generating function,
  with an adjustable description of the optics.
- {cite}`qian1990` — the moment analysis that Number & Brightness is, and the
  low-order truncation of both.
- {cite}`palmer1989` — higher moments used to separate aggregation from
  concentration, before the full histogram was fitted.
- {cite}`qian1990b` — how far the moment expansion can be pushed before shot
  noise dominates: the practical ceiling on cumulant order.
- {cite}`muellerjd2004` — cumulant analysis as the cheap route to brightness,
  and how species combine in it.
