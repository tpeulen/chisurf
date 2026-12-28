---
type: Plugin Reference
title: 2CDE
description: FRET-2CDE / ALEX-2CDE per-burst dynamics feature (Tomov et al. 2012).
resource: chisurf/plugins/burst/burst_2cde/
tags: [reference, plugins, burst-2cde, spectroscopy, single-molecule]
anchor: plugin-burst_2cde
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-burst_2cde)=
# 2CDE

**In ChiSurf:** [Open the tool](chisurf:tool/burst_2cde) · [load the example](chisurf:example/burst_2cde) · [guided tour](chisurf:guide/burst_2cde)

Find the bursts in which the FRET efficiency (FRET-2CDE) or the brightness of a dye (ALEX-2CDE) changed while the molecule crossed the focus.

## What goes in

A burst run of the Datasets; for ALEX-2CDE from PIE or ALEX data. [Load example](chisurf:example/burst_2cde) brings one.

## Steps

1. Pick the [burst run](chisurf:tool/burst_2cde#workspace_input_rows) and press **Use selected**.
2. Choose the [variant](chisurf:tool/burst_2cde#twocde_variant). Start with ALEX-2CDE if you can.
3. Set the time constant [τ](chisurf:tool/burst_2cde#tau_us) (µs) and the [kernel](chisurf:tool/burst_2cde#twocde_kernel).
4. Press [Run](chisurf:tool/burst_2cde#run).
5. Compare the [plot](chisurf:tool/burst_2cde#twocde_plot) with the value of a static molecule, about 10 for FRET-2CDE.

## Why a value per burst

A burst's mean FRET efficiency says *where* the molecule sat on the *E* axis. It
does not say whether it **stayed** there. A molecule that switches between a low-
and a high-FRET state while it crosses the focus produces one burst at some
intermediate efficiency — on the *E* histogram it is indistinguishable from a
genuinely static intermediate.

2CDE (Tomov *et al.* 2012) is a single number per burst that separates the two,
straight from the photon arrival times, with no kinetic model and no binning.

## What is computed

Around every photon, the local **rate** of each colour is estimated with a
kernel centred on its macro time — a symmetric-exponential (Laplace) kernel of
time constant τ, Tomov's original choice, or a Gaussian one. The two colours'
rate time-courses are then compared *within* each burst.

**FRET-2CDE = 110 − 100·[(E)_D + (1−E)_A]** asks whether donor and acceptor
brightness rise and fall **together**. In a static burst they do — both track the
same molecule crossing the beam — the two weighted estimates sum to ≈ 1, and the
score settles near a baseline of **≈ 10 regardless of the actual efficiency**. If
the molecule switches state mid-burst the two colours become anticorrelated in
time (donor bright while acceptor dim, then the reverse) and the score rises,
typically into 30–100 for clear millisecond dynamics.

**ALEX-2CDE = 100 − 50·(BR_Dex + BR_Aex)** (Tomov eq. 12) runs the same machinery on the two
*excitation* streams instead, and scores how uniformly donor and acceptor
brightness are distributed across the burst. It needs ALEX or PIE data. A clean
single molecule with one active donor and one active acceptor is bright in both
streams throughout the burst and lands low; a donor-only or acceptor-only
species, an acceptor that blinks or bleaches mid-burst, or two molecules
coinciding in the volume all push it up.

The two are complementary and not interchangeable: FRET-2CDE reports within-burst
**dynamics**, ALEX-2CDE reports within-burst **brightness heterogeneity**. Where
you have ALEX/PIE data, screen with ALEX-2CDE first — several of the things that
raise FRET-2CDE are impurities, not conformational change.

## Settings

**τ** (default 100 µs) sets the timescale over which brightness is averaged. It
must be short enough to resolve a within-burst change and long enough to collect
several photons per kernel; 40–100 µs sits between the microsecond inter-photon
spacing and the millisecond burst duration. The published filters use 45 µs for
FRET-2CDE and 75 µs for ALEX-2CDE {cite}`tomov2012`: set these for a comparison with
the paper.

**Kernel.** Laplace is the published choice and what a comparison with the
literature should use. Gaussian estimates the rate more accurately and depends
far less on where it is evaluated — the Laplace kernel, sampled *at* the photon
positions, always sits on its own peak and over-estimates the rate.

**G|G / R|G routing channels** are the physical detector routing channels of
the donor and the FRET acceptor. Get
them backwards and the analysis still completes and still looks plausible.

The excitation windows come from the burst run's recorded setup. FRET-2CDE
uses the donor-excitation window on each detector; ALEX-2CDE compares both
detectors in that window with R|R, the acceptor in the acceptor-excitation
window. ALEX-2CDE requires separated windows and reports an error when they
are missing. A setup's recorded micro-time channel width is used to convert
the windows when the measurement has a different binning.

Older 2CDE results may have been calculated without excitation windows. The
tool warns when it finds such a result in the selected measurement container;
choose each affected variant and press **Run** or **Restart** to recompute.
The older artifact remains in the container and must not be used for filtering.

**Variant** picks which of the two columns is computed. A run produces one, not
both; `FRET-2CDE` and `ALEX-2CDE` are written into the burst run's measurement
container (`m000.pto/<run>/2cde fret`), one row per burst, so the burst browser and
ndX can gate on them; the table also appears in the Datasets view, under the run.

## Results

**τ and the burst duration limit what can be seen.** Exchange
much faster than τ is averaged away inside the kernel and the burst looks static.
Exchange much slower than the ~1 ms transit means the molecule never switched
while you were watching, and it *also* looks static. A FRET-2CDE at baseline
means "no dynamics **in this window**" — never "no dynamics". Re-run with a
different τ before concluding anything.

**The baseline is a statistic, not a constant.** The ≈ 10 static value emerges
from averaging noisy per-photon ratios, so a burst with few photons scatters
around it much more widely than a photon-rich one. A fixed cutoff of 12
consequently flags a larger fraction of *dim* bursts as dynamic purely by shot
noise. Apply a photon-count threshold first, and treat a dynamic fraction as
comparative between similarly filtered datasets rather than as an absolute
number.

**It is not a rate.** 2CDE says a burst changed. It does not say how
fast, how many states, or in which direction. Use it to *select* dynamic bursts,
then hand them to a method that models kinetics — H2MM for photon-by-photon
rates, PDA for distributions, or a FRET-line analysis.

## Problems

**“The detector setup has no acceptor (R|G) detector”.** 2CDE compares donor and acceptor photons.
Add the missing detector to the setup and search the bursts again.

**Other things raise it.** Acceptor blinking or bleaching mid-burst is a genuine
brightness anticorrelation and lifts FRET-2CDE exactly like a conformational
transition, as does a second molecule entering the volume.

**NaN rows are not zeros.** A burst with an empty donor or acceptor stream has no
two-colour ratio at all and is returned as `NaN`. The status line reports how
many of the bursts were valid; those rows must be dropped, not read as zeros.

## Learn more

- Introduction: [Introduction to single-molecule burst analysis](/getting_started/intro_bursts.md)
- Theory: [FRET-2CDE and ALEX-2CDE](/concepts/burst_2cde.md)
- Theory: [Burst Variance Analysis (BVA)](/concepts/bva.md)
- Theory: [Photon-by-photon HMM (H2MM)](/concepts/h2mm.md)
- Theory: [Single-molecule FRET: burst analysis (E, S, corrections)](/concepts/smfret_bursts.md)
- Guide: [FRET-2CDE / ALEX-2CDE burst dynamics](/guides/01_fret_2cde.md)
- Literature: {cite}`tomov2012`

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `burst_2cde` |
| Menu path | not in the menus (opened from a hub or another tool); display name Spectroscopy → Single-Molecule → **2CDE** |
| Categories | Spectroscopy, Single-Molecule |
| Version | 1.0.0 |
| Surfaces | cli, emtk, services |
| State namespace | `burst_2cde` |

## Parameters

This plugin's window is an EMTK app without declarative parameter sections: its controls are described in the plugin's guide. Any fit/model parameter it edits is defined in the [parameter glossary](../parameters.md).

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `burst_2cde.jobs.compute` | yes | Compute the FRET-2CDE / ALEX-2CDE burst feature. |
| `burst_2cde.workflow.prepare` | no | Resolve 2CDE settings and folders from a burst workflow context. |
| `burst_2cde.contract.describe` | no | Return the 2CDE workflow contract. |

## Source

- Plugin package: `chisurf/plugins/burst/burst_2cde/`
- Manifest: {src}`chisurf/plugins/burst/burst_2cde/manifest.json`
- UI spec: {src}`chisurf/plugins/burst/burst_2cde/gui/window.view.json`
