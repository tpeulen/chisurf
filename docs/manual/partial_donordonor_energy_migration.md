---
type: Manual Page
title: Partial donor-donor energy migration
description: A sample labelled with two chemically identical donors does not behave like a sample with one.
tags: [manual, fret, partial, donordonor, energy, migration]
---

# Partial donor-donor energy migration

```{seealso}
The physics of the transfer step itself: {ref}`concept-fret`. Homo-transfer
also depolarises the emission — see {ref}`concept-anisotropy`.

```

A sample labelled with **two chemically identical donors** does not behave like
a sample with one. Excitation hops back and forth between the two fluorophores
(homo-FRET, *energy migration*), and because the two positions are not
equivalent — different local quenching, different orientation — the observed
decay is not the decay of either one alone.

The **PDDEM** model (partial donor-donor energy migration) describes exactly
that case: two donor populations, *A* and *B*, each with its own multi-
exponential decay, coupled by transfer rates in both directions. It follows
Kalinin & Johansson, *J. Phys. Chem. B* **108** (2004) 3092-3097
([10.1021/jp038041q](https://doi.org/10.1021/jp038041q)).

Choose it in the model selector as
`PDDEM: partial donor-donor energy migration`.

## What the model computes

Each fluorophore contributes a lifetime spectrum (boxes **Fluorophore A
decay** and **Fluorophore B decay**, each a table of amplitudes `x_L,i` and
lifetimes `τ_L,i`, set up like any other
{doc}`multi-exponential decay <fluorescence_lifetime>`). The transfer rate is
taken from a **distance distribution** — the same Gaussian distribution
machinery the other FRET models use — so a distribution of separations between
the two dyes gives a distribution of migration rates rather than one rate.
The equations, and how they were checked, are in the
{ref}`model summary <concept-energy-migration-summary>`.

## Parameters

The box **PDDEM** is a table with a row for each quantity (*transfer*, *pure*,
*excitation*, *emission*, *α*) and a column for each fluorophore (*A*, *B*).

| Parameter | Meaning |
| --- | --- |
| `AtB` | Factor on the transfer rate from *A* to *B*, 0 to 10; 1 at first. 0 forbids the direction. |
| `BtA` | Factor on the transfer rate from *B* to *A*; 0 at first. Setting only one of the two gives one-way migration; setting both gives true back-and-forth hopping. |
| `xA`, `xB` | Excitation probabilities of *A* and *B* — how the excitation light is distributed over the two positions. Only their ratio shapes the decay. |
| `mA`, `mB` | Emission (detection) probabilities of *A* and *B*. Only their ratio shapes the decay. |
| `pureA`, `pureB` | Incomplete labelling: `pureA` is the probability that position *B* carries no dye, `pureB` that position *A* carries none. The share of molecules with only *A* is `pureA (1 - pureB) / (1 - pureA pureB)`; it equals `pureA` when `pureB` is 0. |
| `R_0`, `τ_0`, `κ²` (box **FRET parameters**) | Förster radius, the lifetime it was determined for, and the orientation factor. The rate at the distance $R$ is $\tfrac{3}{2}\kappa^2 (R_0/R)^6/\tau_0$. |
| row *α* | Results, not inputs: the share of *A* and of *B* in the detected emission, `mA / (mA + mB)` and `mB / (mA + mB)`. |

The excitation and emission probabilities are what make the model *partial*:
with `xA` = 1, `xB` = 0, `mA` = 0, `mB` = 1 only the migrated
excitation is observed, and the decay is dominated by the transfer step.

```{note}
The distances are computed on the distance axis of the model (box **Gaussian
distances**): 96 points from 1 to 130 Å, evenly spaced in $\ln R$ unless
**Linear distance axis** is ticked. Every distance gives two exponentials per
pair of lifetimes.
```
