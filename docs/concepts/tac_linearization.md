---
type: Concept
title: 'TAC linearization: code widths from flat light or from a reference decay'
description: What a TAC lookup table corrects, how the code widths are read from a flat-light measurement, and how they are estimated from the decay of a reference dye when no flat light was recorded — with what that estimate cannot separate.
tags: [concepts, tcspc, decay]
anchor: concept-tac-linearization
---

(concept-tac-linearization)=
# TAC linearization: code widths from flat light or from a reference decay

A TAC code $c$ is a time interval of width $\Delta\,w_c$ ($\Delta$ the nominal code width). Real converters (Becker &
Hickl SPC-130 in particular) have widths that scatter from code to code, the **differential non-linearity** (DNL), and
drift slowly along the TAC, the **integral non-linearity** (INL). A photon arriving uniformly in time falls into code $c$
with probability proportional to $w_c$, so every decay histogram is the true decay multiplied by $w$. The lookup table
`NTAC_fract`, the cumulative sum of $w$ scaled to the number of corrected channels, maps each raw code onto an
equal-width axis; photons are spread inside the mapped interval by a seeded dither
({doc}`/guides/37_tttr_microtime_lut`).

## From flat light

Uncorrelated light (room light, a lamp, scatter of a CW source) has a flat arrival-time density, so the expected count
of a code is $\bar n\,w_c$ and $w_c = n_c/\bar n$ directly {cite}`felekyan2005`.
The region the mean is taken over is the flat plateau of the
histogram; codes under the low-count threshold get width zero. This is the reference method: one parameter per code,
fixed by counts alone.

## From the decay of a reference dye

Older measurements often have no flat light, but do have the decay of a mono-exponential reference dye (Rh110,
fluorescein) recorded with the same TAC settings. Its counts are modelled as

$$
y_{kc} \sim \mathrm{Poisson}\!\left(\Delta\,w_c\,\lambda_k(t_c)\right),\qquad
\lambda_k(t) = a_k\,e^{-t'/\tau} + b_k ,
$$

for histograms $k$ of one routing channel (several measurements, or a flat histogram with $a_k = 0$), $t_c$ the
nominal time of code $c$, and $t' = t_c$ in the **tail** after the instrument response, $t' = t_c + T$ in the
**pre-pulse block** before it — the tail of the previous laser pulse, one period $T$ later. The instrument response
itself is never fitted: the windows lie outside it.

**What the counts fix.** With one free width per code the model is degenerate: any $w$ and $\tau$ reproduce the counts
as long as $w_c\,e^{-t_c/\tau}$ stays the same, so a slow exponential trend of $w$ is indistinguishable from a different
lifetime. Two things break it:

- **Separation of scales.** $w_c = S(t_c)\,d_c$ with $d$ the fast DNL (normalised to local mean 1 over a Hann window
  of ±128 codes) and $S = \exp\big(\sum_{j\le p}\kappa_j P_j(x)\big)$ a smooth INL of Legendre order $p$ over the
  range (without the free zones, below). $d$ is then fixed by the code-to-code scatter of the counts, which a lifetime cannot produce.
- **The period link.** The pre-pulse block sees the same dye one period later: $e^{-(t_c+T)/\tau}$. A trend of $S$ and
  a change of $\tau$ predict different ratios between the two blocks, so the order-1 INL is identified. Without the
  pre-pulse block only order 0 is meaningful.

All decays of one dye share $\tau$, which ties the routing channels to each other; the widths are normalised to mean 1
over the whole range. The estimator is `tttrlib.ReferenceDecayLinearization` (Fisher scoring with damping for
$\tau,\kappa,a,b$, alternated with the closed-form $d$ update; the INL order is raised one at a time from 0).

**Limits.** On simulations with ±5 % random DNL, every 16th code missing and a 4 %/ns INL the widths agree with the
flat-light construction within Poisson errors, and $\tau$ is recovered to ≈ 0.01–0.03 ns; a particular DNL pattern
projects onto $\tau$ by up to that amount, which a statistical error does not show. On real Rh110 data order 1 was
stable (τ ≈ 4.2–4.3 ns, two routing channels), order 0 gave ≈ 3.7 ns, and orders ≥ 2 diverged. The tool therefore
reports **order 0 and order 1 side by side**: their difference is the INL that the period link removed. The last codes
of a TAC often widen steeply: without a LUT the decay curves up over the last few hundred codes.

**The whole TAC is fitted.** The widening end is too steep for $S$ and too broad for $d$ (held to local mean 1), and
fitted together with the rest it pulls the lifetime (3.39 ns instead of 4.00 for +60 % over the last 300 codes). So the
last 1.4 ns are a **free zone**: each width there is estimated on its own, $w_c = \sum_k y_{kc} / \sum_k \Delta\,
\lambda_k(t_c)$, from the decay the rest of the TAC predicts, and those codes stay out of the lifetime and INL fit — a
free width per code carries no information on $\tau$, so leaving them out loses nothing. $S$ and its Legendre coordinate
cover the core; the widths are normalised over the whole range, the same assumption flat light makes. On that
simulation the lifetime is 4.00 ns and the end widths agree with the truth at 0.5 % rms (Poisson). Normalising over
the whole range also removed a bias of the slope $\kappa_1$ (−0.29 vs −0.24) that a range cut short of the end had.

**Under the response peak** (between the pre-pulse block and the tail) there is no decay model. The code-to-code widths
there come from a count-weighted local quadratic of log(counts) over ±16 codes, halved where the rise is steep. Structure
slower than that window stays in the data on purpose. From one measurement a slow wave of the widths cannot be told from
an **instrumental ripple** locked to the laser pulse (ringing of the timing electronics, reflections). That ripple is
another error source, and it must not go into a LUT, which is applied to every measurement. Two kinds of measurement
separate them:

- flat light, which sees the widths alone;
- the dye at two delays: widths stay on their codes, a ripple moves with the pulse.

Correcting such waves, or carrying them in the fit model as a perturbation of the decay, is an open question. On the
steepest 40–80 codes of the rise no single-measurement method separates the two (4–8 % width error against 1–2 %
counting noise).

**The instrument response must be over where the tail starts.** The model has no response in it. A detector with a slow
tail of 2 % of the peak at +1.5 ns (1 ns decay) read as a longer lifetime: τ = 4.30, 4.26, 4.16, 4.13, 4.04 ns
(true 4.00) for tail starts of 0.6, 1.0, 1.5, 2.0, 3.0 ns after the peak, with a 2–5 % error of the slow width trend;
with a clean response the lifetime stayed within 0.01 ns (order 0) over the same starts. The default start is
therefore 1.5 ns, and the tool reports the lifetime with the tail starting 0.5 and 1 ns later: a lifetime that still
moves means the windows are not clear of the response, and no width estimate is then free of it. Order 1 also drifts
slightly with a late start on its own (−0.04 ns at +2.5 ns with a clean response), because the tail's lever arm
for the slow trend shrinks. Where flat light exists it is the better reference.

## A known lifetime, and what the LUT costs

The pre-pulse block is short on most setups: on a 73.5 MHz SPC-130 the TAC covers about
10 of the 13.6 ns, so the block is a few hundred codes. With the lifetime fitted, the slow
trend $S$ and $\tau$ then trade against each other. On real data (three days, Rh110 in
water) order 1 gave 3.6–3.8 ns and order 2 2.8–3.0 ns, both with good deviance. A dye whose
lifetime is known ends that: **Known lifetime** fixes $\tau$ (Rh110 in water 4.0 ns) and
leaves the LUT to the trend and the widths.

The SPC header records only the 13.6 ns macro clock, so the code width has to be known. The
deviance of the tail does not give it. It picked 3.69 ps here, but the tail does not see the
pulse before it. A fit of the whole recorded range, with the response and the periodic pulse
train, gives 3.87 ps, and with that width a free Rh110 lifetime of 4.00 ns. A width that is too
small makes every lifetime too short by the same factor.

Checked on held-out data, still with a width of 3.7 ps: a LUT was made from one binomial half of the Rh110 photons. The
other half was then fitted globally (VV and VH, each with its own H₂O response, shift and
background; shared $\tau$, $\rho$, $r_0$, G). The results were τ 3.98–4.06 ns (no LUT:
3.0–3.2 ns) and $\rho$ 119–175 ps, against the expected ≈ 120 ps. The best-sampled day,
Q344C.Q525C, gave 119 ps. Rh101 came out at 3.81–3.95 ns (no LUT: 2.9–3.1 ns). A wider
window under the peak (±128 instead of ±16) made the deviance slightly worse and $\rho$
longer on every day. Absorbing the waves did not help.

**A LUT carries the noise of its reference.** The corrected counts are Poisson only to the
extent that the reference has more photons per code than the data it corrects:

$$\frac{\text{deviance}}{\text{dof}} \approx 1 + \frac{N_\text{data}}{N_\text{reference}}\quad\text{(per code).}$$

Measured: held-out half against the other half 1.7–2.2; Rh101 with 4.6 M photons against
an 8.7 M reference 1.4; 5.4 M against 0.85 M 10. Record the reference with many more
photons than any measurement it will correct.

### Waves of the widths

On two of the three hGBP1 days the tails of every sample (Rh110, Rh101, DNA) carry the same
±4 % waves, 150–400 codes long, at the same raw codes. They differ between routing channels.
A sample with a different decay shows them too, so they act on intensity, and a LUT can take
them. The fast widths $d$ are normalised to a local mean over the width window (±128 codes),
so structure that slow goes neither into $d$ nor into an order-1 trend. With a known lifetime
the window can be wide (**width window** 2048): the widths then follow the ratio of counts to
the known decay at every scale. This needs photons. Built from 0.4 M Rh110 photons per channel,
the waves were barely reduced (2.6 → 2.4 % rms), because the reference's own noise is that
large. Measured on a held-out half of the same Rh110, a channel's LUT made from 4.5 M photons
of its own day leaves the Rh110 tail straight: τ 3.99–4.02 ns, residual waves 0.6 %. Pooling
days with the same TAC setting works only with the same dye. One "Rh110" set of the series
decays at 3.15 ns, and pooling it pulled every lifetime down by up to 0.3 ns. Check each
reference's free lifetime before pooling.

## Two stages: a smooth LUT and a linearization table

Re-binning photons with the full per-code widths moves the reference's counting noise into
every measurement it corrects; the deviance then grows as $1 + N_\text{data}/N_\text{ref}$.
The correction is therefore split per routing channel:

1. **LUT** (re-bins the photons): the widths smoothed with a Hann window of ±128 codes. It
   carries the stretch onto the period and the slow non-linearity, and almost no noise.
2. **Linearization table** (multiplies the decay model): the rest, $w/\bar w$, on the
   corrected bins, smoothed over ±24 bins. This is the code-to-code DNL and the waves.
   It plays the role chisurf's TCSPC models give a flat-light linearization curve.

Both are stored in the setup (`channel_luts`, `channel_dnl`). The TTTR reader hands each
decay the table of its channels, weighted by their photons and binned and shifted like the
decay. A fit binds it to the model's linearization automatically; a table loaded by hand is
kept. On hGBP1 (tail fits, held-out Rh110, lifetime fixed at 4.0 ns in the reference):

| | one-stage LUT | two stages |
|---|---|---|
| Q344C Rh101 dev/dof, τ | 1.34–1.36, 3.94/4.02 | **1.00**, 3.99/4.01 |
| Q344C Rh110 (held out) | 1.62–1.64 | **1.05–1.07**, 4.01/4.02 |
| Q525C Rh101 | 2.78 | **1.27–1.51** |
| Q525C Rh110 (held out) | 1.12–1.14 | **1.02** |

## See also

- {doc}`/guides/37_tttr_microtime_lut` — the tool, the CLI and the Python API.
- {ref}`concept-microtime-histogram`, {ref}`concept-tcspc-lifetime`.
