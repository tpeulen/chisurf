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

## What the model computes

ChiSurf evaluates the interpolation formula of Becker, Rosa and Everaers
{cite}`becker2010` for the end-to-end vector of the chain on the distance
axis of the model. The equation, its check against the exact second moment,
and the weight that each distance gets in the fit are in
{ref}`the theory of the model <concept-wlc>`. Persistence lengths fitted
with a version before release 26.1 are too long:
{ref}`the paragraph on the weights <concept-wlc-weights>` says why. The weights are then
converted into a donor decay as for every distance distribution: each distance
contributes the transfer rate
$k_\mathrm{RET} = (1/\tau_0)\,(R_0/R_{DA})^6$, and the decay is the weighted
sum over the distances ({ref}`concept-distance-distributions-summary`).

The stiffness enters as the ratio $\kappa = l_p / l$; a chain much longer
than its persistence length is flexible and its end-to-end distribution
approaches a Gaussian, while $l \lesssim l_p$ gives a stiff rod with a
narrow, strongly peaked distribution.

## Parameters

| Parameter | Meaning |
| --- | --- |
| `l` | Contour length of the chain in Å (default 100). For a polypeptide, about 3.5 Å per residue between the labelling positions. |
| `lp` | Persistence length in Å (default 30). Denatured proteins are usually described with a few Å; double-stranded DNA with ~500 Å. |
| `w` | Width of the dye-linker distribution in Å (default 6), used only when **Use dye linker** in the box **Chain** is switched on. The linker adds its own spread on top of the chain's, and ignoring it biases $l_p$ low. |

Both lengths are fitted like any other parameter, and both are strongly
correlated with the Förster radius: fix $R_0$ from the dye pair before
reading a persistence length off a fit.
