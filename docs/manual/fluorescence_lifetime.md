---
type: Manual Page
title: Fluorescence Lifetime
description: The workhorse model for time-resolved data is a linear combination of exponential decays,
tags: [manual, tcspc, lifetime]
---

# Fluorescence Lifetime

```{seealso}
What a lifetime measures, why the model must be reconvolved with the
instrument response, and how amplitudes turn into physical numbers:
{ref}`concept-tcspc-lifetime`. The task-focused version:
{doc}`/guides/10_lifetime_anisotropy_fitting`.

```

The workhorse model for time-resolved data is a **linear combination of
exponential decays**,

$$
I(t) = \sum_i x_i \, e^{-t/\tau_i}, \qquad x_i \ge 0 ,
$$

with an amplitude $x_i$ and a lifetime $\tau_i$ per species. Almost
every time-resolved model in ChiSurf is this expression underneath: anisotropy
decays, FRET-induced donor decays, distance distributions and rate-constant
distributions all produce a *lifetime spectrum* — interleaved amplitudes and
lifetimes — that is then treated identically.

Adding and removing species is done in the model's parameter group; each species
contributes one amplitude and one lifetime, and amplitudes are normalised so
that the fractions are directly readable.

## Convolution modes

The measured decay is the model convolved with the instrument response function
(IRF). **Excitation** in the {doc}`Convolution box <nuisances>` says which laser pulses count:

| Excitation | Use it for |
| --- | --- |
| *Periodic* | The default. Excitation is periodic: the measured window also contains the tail of the earlier pulses. Set the repetition rate *rep* to that of the laser. |
| *Single pulse* | One laser pulse. Use it when the decay has ended before the next pulse, or for a single-shot simulation. |
| *Full* | For lifetime models the same result as *Single pulse*. |

With a repetition rate that is right, *Periodic* is never wrong: if the decay ends within the period, it gives the same curve
as *Single pulse*. The maximum-entropy models have no **Excitation**: they always take the laser as a pulse train.

Switching **Convolve** off leaves the ideal (unconvolved) decay, which is
useful for inspecting a model but is not what should be compared with data. The
scatter contribution is added on top of the convolved decay in every mode.
