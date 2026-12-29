---
type: Manual Page
title: Discrete FRET rate constants
description: Not every sample needs a distribution of donor-acceptor distances.
tags: [manual, fret, discrete, rate, constants]
---

# Discrete FRET rate constants

```{seealso}
The transfer rate and how a distance becomes one: {ref}`concept-fret`.

```

Not every sample needs a *distribution* of donor-acceptor distances. A construct
with two or three well-defined conformations is better described by a handful of
**discrete** states, each with its own separation and its own population
fraction — which is what this model fits.

Choose it in the **Model** list of a TCSPC fit as `FRET: discrete distances`.

## What the model computes

Each component $i$ carries a distance $R_{DA,i}$ and a species fraction
$x_i$ (the rows `R_DA,i` and `x_i` of the table **Discrete distances**; **add**
and **del** change the number of components, and the fractions are normalised
for you). Every distance is converted into a transfer rate,

$$
k_{T,i} = \frac{3}{2}\,\kappa^2\,\frac{1}{\tau_0} \left(\frac{R_0}{R_{DA,i}}\right)^6 ,
$$

with the Förster radius $R_0$, the lifetime $\tau_0$ that belongs to it and
$\kappa^2$ from the box **FRET parameters**. The FRET-induced donor decay is
the amplitude-weighted sum of exponentials with those rates. The observed decay
combines it with the donor's own fluorescence decay (box **Donor**), which can
have several lifetimes. `x_D,0` in **FRET parameters** is the fraction of
molecules without acceptor.

So the quenching is **not** uniform across the sample: each species is quenched
by its own rate. What *is* assumed is that within one species every molecule
shares that rate; a species with a genuinely broad distance distribution is
better fitted with the Gaussian or polymer models
({doc}`worm-like chain <wormlike_chain>`).

The *Distribution* page of the fit window draws the same result as a distance
distribution, as a distribution of FRET rate constants, or as a distribution of
fluorescence lifetimes; choose it under **Distribution** in the **Plot
settings** dock.
