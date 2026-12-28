---
type: Plugin Reference
title: BVA
description: Burst Variance Analysis for single-molecule FRET experiments.
resource: chisurf/plugins/burst/burst_bva/
tags: [reference, plugins, burst-bva, spectroscopy, single-molecule]
anchor: plugin-burst_bva
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-burst_bva)=
# BVA

**In ChiSurf:** [Open the tool](chisurf:tool/burst_bva) · [load the example](chisurf:example/burst_bva) · [guided tour](chisurf:guide/burst_bva)

Find out whether the FRET efficiency of a molecule changed while it crossed the focus (burst variance analysis). For the stoichiometry and the anisotropy as well, use [Burst Variance](chisurf:tool/burst_variance).

## What goes in

A burst run of the Datasets and a detector setup. [Load example](chisurf:example/burst_bva) brings one.

## Steps

1. Pick the [burst run](chisurf:tool/burst_bva#workspace_input_rows) and press **Use selected**.
2. Check that donor and acceptor are the right [detectors](chisurf:tool/burst_bva#Detectors).
3. Set the [photons per slice](chisurf:tool/burst_bva#BVA%20Settings), usually 5 to 10.
4. Press [Run](chisurf:tool/burst_bva#run) and read the [plot](chisurf:tool/burst_bva#bva_plot).

## Why shot noise is the reference

A genuinely static molecule can only vary its apparent efficiency through **shot
noise** — the random way a finite number of photons partitions into donor and
acceptor counts. A molecule that interconverts *during* the burst adds variance
on top of that floor. BVA makes the excess visible.

## What is computed

Each burst is sliced into consecutive sub-windows of *n* photons. Every slice
gets its own proximity ratio E_i = n_A/n, and the burst contributes one point:
its mean efficiency against the **standard deviation of its slices**.

The comparison is not against zero. If the molecule is static, the acceptor count
in a slice is binomial, so the per-slice efficiency has standard deviation

**σ_sn(E) = √( E(1−E) / n )**

— the **static line**, a semicircle-like curve, zero at E = 0 and E = 1 and
largest at ½, narrowing as *n* grows. ChiSurf draws this closed form. It is the
*mean* scatter, and static bursts lie above it too: in simulations with slices of
five photons, 10 to 25 % of the bursts with three slices and about 40 % of those
with thirty. Each burst is
therefore classified against its own **static bound**, a quantile (default 0.95) of
binomial simulations with the burst's own slices: bursts above their bound are
drawn in red as dynamic (*BVA Class* 0).

At n = 5 photons a **perfectly
static** molecule at E = 0.5 still scatters by σ = √(0.25/5) = **0.224** — more
than ±0.2 in apparent efficiency, from shot noise alone. At n = 20 it is 0.112.

## Results

- **On the line** — static on the burst timescale. A folded protein, a rigid
  labelled duplex, a donor-only species.
- **Clearly above the line** — excess variance: the molecules visit at least two
  FRET states *within* one burst. The height above the line grows with the
  amplitude of the change and with the exchange rate relative to the burst
  duration.
- **An arch bridging two spots** — the signature of two-state exchange, and it
  survives even when the time-averaged *E* histogram shows a single smeared peak.

Two static species that are *not* interconverting give two separate spots **on**
the line, not an arch.

## Settings

**Photons per slice** trades stability against time resolution. Small *n* gives
many slices and sensitivity to fast exchange, but a noisier per-burst σ and a
taller static line; large *n* smooths σ and lowers the line but goes blind to the
fastest dynamics. Typical values are 5–10. The **same** *n* must be used for the
data and for the static line, so the line is drawn for the value the shown run used.

**Min window length** belongs to slicing by a fixed time instead of a fixed photon
count, which is the right choice when the count rate varies strongly across a
burst. It takes effect with *Slice by photons* off. The windows then hold different
photon numbers, and the static line is drawn for their median.

**Donor (G|G) and acceptor (R|G)** come from the detector setup on the *Channel
Definitions* tab. Get them backwards and the analysis still completes.

## Problems

*“The detector setup has no acceptor (R|G) detector”*: burst variance needs donor and acceptor
photons. Add the missing detector to the setup and search the bursts again.

"Above the static line" means *excess variance*. It does not mean *conformational
dynamics*, and everything below produces it too:

- **Acceptor blinking or bleaching** — a dye going dark mid-burst is the
  same signal, and it is the most common wrong interpretation.
  Bleaching is irreversible, so it biases the *late* slices; an ALEX stoichiometry
  filter or a photon-by-photon check separates it from real exchange.
- **Background.** Its share is larger at the dim edges of a burst than in the
  middle, and this adds a little scatter: at most a few per cent of σ with 5-photon
  slices, most for *E* near 0 or 1 and with longer slices.
- **Too few slices.** A σ estimated from *m* slices carries a relative
  uncertainty of order 1/√(2m), so short bursts scatter widely in *both*
  directions. Apply a minimum photon count and read the density, not individual
  points.
- **Linker dynamics, dye sticking, rotational states** — real distance or
  quantum-yield changes that are not the process you are asking about.

**What only moves a population along the line.** The plot shows the raw proximity
ratio. Crosstalk, direct excitation and a constant background share change the
probability that a photon is counted as acceptor, so the slices stay binomial and
a static population moves *along* the static line, not off it. Compare positions
on the *E* axis only after the corrections.

**A negative result rules out dynamics in one window only.** BVA sees exchange
between roughly the slice duration and the burst duration — about 10⁻⁴ to 10⁻³ s
for a 1 ms burst and a 5-photon slice at 50 kHz. Faster exchange averages inside
every slice and looks static; slower exchange catches each molecule in one state
and gives two static spots. Filtered-FCS and ns-FCS cover the faster decades;
recurrence analysis and binned-trace HMMs the slower ones.

BVA shows only that something varies more than shot noise.
The photophysical explanations have to be excluded before the conformational one
is accepted.

## Learn more

- Introduction: [Introduction to single-molecule burst analysis](/getting_started/intro_bursts.md)
- Theory: [Burst Variance Analysis (BVA)](/concepts/bva.md)
- Theory: [FRET-2CDE and ALEX-2CDE](/concepts/burst_2cde.md)
- Theory: [Photon-by-photon HMM (H2MM)](/concepts/h2mm.md)
- Theory: [Single-molecule FRET: burst analysis (E, S, corrections)](/concepts/smfret_bursts.md)
- Guide: [Burst Variance Analysis (BVA)](/guides/08_burst_variance_analysis.md)
- Literature: {cite}`torella2011`

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `burst_bva` |
| Menu path | not in the menus (opened from a hub or another tool); display name Spectroscopy → Single-Molecule → **BVA** |
| Categories | Spectroscopy, Single-Molecule |
| Version | 2.1.0 |
| Surfaces | cli, emtk, services |
| State namespace | `burst_bva` |

## Parameters

This plugin's window is an EMTK app without declarative parameter sections: its controls are described in the plugin's guide. Any fit/model parameter it edits is defined in the [parameter glossary](../parameters.md).

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `burst_bva.jobs.compute` | yes | Run Burst Variance Analysis over burst data. |
| `burst_bva.workflow.prepare` | no | Resolve BVA settings and folders from workflow context. |
| `burst_bva.contract.describe` | no | Return the BVA workflow contract. |

## Source

- Plugin package: `chisurf/plugins/burst/burst_bva/`
- Manifest: {src}`chisurf/plugins/burst/burst_bva/manifest.json`
- UI spec: {src}`chisurf/plugins/burst/burst_bva/gui/window.view.json`
- UI spec: {src}`chisurf/plugins/burst/burst_bva/gui/windows_check.view.json`
