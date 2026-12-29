---
type: Guide
title: FRET-2CDE / ALEX-2CDE burst dynamics
description: 'Single-molecule FRET bursts from freely-diffusing molecules can hide sub-burst dynamics: a molecule that inter-converts between two FRET states while crossing the confocal spot produces one burst with an intermediate apparent efficiency…'
tags: [guides, fret, bursts, dynamics]
---

# FRET-2CDE / ALEX-2CDE burst dynamics

:::{admonition} Theory
:class: seealso
The two-channel kernel-density estimator, the FRET-2CDE dynamics score, and the
ALEX-2CDE brightness-heterogeneity score are explained in the concept page
{ref}`concept-burst-2cde`.
:::

## What it does

Single-molecule FRET bursts from freely-diffusing molecules can hide **sub-burst
dynamics**: a molecule that inter-converts between two FRET states while crossing
the confocal spot produces one burst with an intermediate apparent efficiency,
indistinguishable — on the E histogram alone — from a genuinely static
intermediate state. **2CDE** (two-channel kernel density estimator; Tomov et
al., *Biophys. J.* 2012) flags these dynamic bursts without a kinetic model.

For every photon a kernel-density estimate of the local donor and acceptor
brightness is formed (Laplace kernel, time constant `τ`), and per burst

$$\mathrm{FRET\text{-}2CDE} = 110 - 100\,\big[(E)_D + (1-E)_A\big].$$

A **static** burst gives ≈ 10; a burst with millisecond dynamics rises to 30–100.
**ALEX-2CDE** is the analogous quantity for ALEX/PIE data and flags acceptor
blinking / donor-only contamination: a clean burst scores ≈ 0, and Tomov kept
bursts below 4–10.

## In ChiSurf

2CDE is step **2.3 Burst 2CDE** of **Spectroscopy → Single-Molecule → Burst Analysis** and
**4.3 Burst 2CDE** of the ALEX Suite. In *Simple* mode it runs by itself once the bursts are
there; tick *Advanced* to see the step. On its own the window opens with
`python -m chisurf.emtk --plugin burst_2cde`: drop the measurement container (`.pto`)
with its bursts on the ChiSurf window and pick the burst run in the **Input** section, or
press **Load example**. The result keeps one row
per burst, in order: a burst whose photon file is missing gets a missing-value
row (zero in the legacy numeric companion), so later bursts do not shift.

```{figure} figures/burst_2cde_native_primary_window.png
:width: 90%

The FRET-2CDE view on measured data: 138 of 152 bursts have a finite score with
a 50 µs Laplace kernel and the displayed routing channels. The horizontal line
at 10 (*Threshold*) is a reference, not an inferred kinetic rate or a universal
cutoff; drag it to read off a different level.
```

The computation is the `tttrlib.TwoCDE` burst feature (a bit-exact port of the
FRETBursts reference, parallel over bursts). It is wrapped by the `burst_2cde` plugin,
exposed as the command `csc burst-2cde compute`, the `burst_2cde.jobs.compute` RPC
service, and the guided-workflow one-liner `Bursts.two_cde(...)`.

In the burst workflow (**Spectroscopy → Single-Molecule → Burst Analysis → 2.3 Burst 2CDE**),
**the step computes as soon as you open it** — everything
it needs was decided upstream. It runs in the background, so the window stays
usable, and **Stop** in the toolbar interrupts it. Opening the step again does
not recompute; see [53 — Reusing results](53_reusing_results.md).

A run is parameterised by the settings as they stood when it started, so the
settings form is **locked while it computes** — change *Variant*, *Kernel*, τ or
a channel list and press **Run** again to compute the other answer. The plot and
the status line always name the variant that actually ran.

```python
import numpy as np
import tttrlib

# One in-memory TTTR with donor (ch 0) and acceptor (ch 1) photons, one row per burst.
eng = tttrlib.TwoCDE(tttr)
eng.set_donor([0])
eng.set_acceptor([1])
eng.compute(burst_bounds, 40e-6, tttrlib.TwoCDE.FRET_2CDE, tttrlib.TwoCDE.LAPLACE)   # tau in s
fret_2cde = eng.two_cde          # one value per burst; NaN if a stream is empty
```

The **FRET-2CDE tool** computes the score of a burst run and plots it
against the proximity ratio; the controls set the KDE variant, kernel and time
constant $\tau$ and the routing channels of `G|G` and `R|G`:

```{figure} figures/burst_2cde_tool.png
:name: fig-2cde-tool
:width: 90%

The FRET-2CDE tool on the plugin's demo data (60 simulated bursts: static ones
at a constant acceptor fraction of 0.15 or 0.8, every fourth burst switching
half-way). The controls select the variant **FRET-2CDE**, the kernel **Laplace**,
$\tau=100\,\mu s$, and name the routing channels of the detectors (donor 0 and 8,
acceptor 1 and 9). The plot is a 2-D histogram of 2CDE against the proximity ratio: the two **static** populations sit near the $\approx10$
baseline at low/high FRET, while the **dynamic** bursts, averaging to E ≈ 0.45,
reach 35–65 — the separation the score is built to reveal (see
{ref}`concept-burst-2cde`).
```

From the guided burst workflow:

```python
bursts = workflow.select_bursts(...)
res = bursts.two_cde(donor="G|G", acceptor="R|G", tau=100e-6, variant="fret")
res.dynamic_fraction(threshold=12.0)   # fraction of bursts flagged dynamic
res.plot().figure.save("2cde.png")     # or just res.plot() in a notebook
```

## Result

Static bursts (constant acceptor probability) and dynamic bursts (alternating
between low and high FRET within each burst) were simulated and their FRET-2CDE
computed. The static population sits on the ≈ 10 baseline across all efficiencies;
the dynamic population is clearly elevated.

```{figure} figures/2cde.png
:name: fig-2cde
:width: 90%

FRET-2CDE separates static from dynamic bursts.
```

## See also

- Plugin: `chisurf/plugins/burst/burst_2cde/`
- Engine: `tttrlib.TwoCDE` (base class `tttrlib.BurstFeature`)
- The complementary variance-based dynamics test: Burst Variance Analysis (`burst_bva`).
