---
type: Manual Page
title: Worm-like chain
description: A flexible linker or an unfolded chain does not hold the two dyes at one distance — it samples a distribution of them, and the donor decay is the average over that distribution.
tags: [manual, fret, tcspc, decay]
---

# Worm-like chain

```{seealso}
The polymer models and what their parameters mean physically:
{doc}`/guides/03_polymer_distance_distributions`. The FRET step that turns a
distance distribution into a decay: {ref}`concept-fret`.

```

A flexible linker or an unfolded chain does not hold the two dyes at one
distance — it samples a *distribution* of them, and the donor decay is the
average over that distribution. The worm-like chain (WLC) is the standard
description of such a chain: a continuous filament with a bending stiffness,
parameterised by its **contour length** $l$ (how much chain there is) and
its **persistence length** $l_p$ (how far along it a direction is
remembered).

Choose it in the **Model** list of a TCSPC fit as `FRET: worm-like chain`.

```{warning}
Persistence lengths fitted with a version before release 26.1 were too long.
Fit such data again: see
[Results of earlier versions](#results-of-earlier-versions).
```

## What the model computes

ChiSurf computes the distribution of the end-to-end **distance** of the chain
on the distance axis of the model,
$p(R_{DA}) \propto R_{DA}^2\,q(R_{DA}/l)$. Here $q$ is the interpolation
formula of Becker, Rosa and Everaers {cite}`becker2010` for the density of the
end-to-end vector. The equation, its check against the exact second moment,
and the weight that each distance gets in the fit are in
{ref}`the theory of the model <concept-wlc>`. The weights are then
converted into a donor decay as for every distance distribution: each distance
contributes the transfer rate
$k_\mathrm{RET} = (1/\tau_0)\,(R_0/R_{DA})^6$, and the decay is the weighted
sum over the distances ({ref}`concept-distance-distributions-summary`).

The stiffness enters as the ratio $\kappa = l_p / l$; a chain much longer
than its persistence length is flexible and the distribution of its end-to-end vector
approaches a Gaussian, while $l \lesssim l_p$ gives a stiff rod with a
narrow, strongly peaked distribution.

## Parameters

| Parameter | Meaning |
| --- | --- |
| `l` | Contour length of the chain in Å (default 100). For a polypeptide, at most 3.8 Å per residue between the labelling positions, the distance of neighbouring Cα atoms. Distances beyond `Rmax [Å]` of the distance axis (130 Å at first) get no weight: raise it for a longer chain. |
| `lp` | Persistence length in Å (default 30). Denatured proteins are usually described with a few Å; double-stranded DNA with ~500 Å. |
| `w` | Width of the dye linkers in Å (default 6), used only when **Use dye linker** in the box **Chain** is switched on. The two linkers together add a Gaussian vector to the end-to-end vector, with the standard deviation `w` along each axis. This adds $3w^2$ to the mean square distance. |

Both lengths are fitted like any other parameter, and both are strongly
correlated with the Förster radius: fix $R_0$ from the dye pair before
reading a persistence length off a fit.

## Values to compare with

With `l` = 100 Å, `lp` = 30 Å, no linker and $R_0$ = 52 Å the model gives:

| | Mean distance | Root mean square distance | $E$ |
| --- | --- | --- | --- |
| **Linear distance axis** on | 62.5 Å | 64.5 Å | 0.326 |
| **Linear distance axis** off (as at first) | 55.9 Å | 59.1 Å | 0.438 |
| 60 000 simulated chains | 63.4 Å | 65.3 Å | 0.310 |

The exact root mean square distance of this chain is 65.3 Å. With the linker
(`w` = 6 Å) the linear axis gives 65.4 Å and $E$ = 0.324.

The axis matters. Without **Linear distance axis** the points of the axis are
evenly spaced in $\ln R$ and each has the same weight, so short distances
count more ({ref}`the weights in the fit model <concept-wlc-weights>`). The model then reaches $E$ = 0.678 at
`lp` = 16.9 Å; on the linear axis at `lp` = 12.0 Å. Switch on
**Linear distance axis** in the box **Chain** before you compare a persistence
length with a value from another method, and say which axis you used.

## Results of earlier versions

Versions before release 26.1 weighted the distances by $q$, without the factor
$R_{DA}^2$, and had a wrong sign in one coefficient. Short distances had too
much weight, and a fitted persistence length was too long. With `l` = 100 Å and
$R_0$ = 52 Å those versions reached $E$ = 0.678 at `lp` = 37 Å, where the
chain has 12 Å. The factor is 2.2 to 3.2 for chains with `lp` from 30 to 8 Å
on a linear axis, and 2.4 to 4.6 on the logarithmic axis. It depends on the
chain, so an old value cannot be converted. **Repeat these fits.**
