---
type: Guide
title: Multi-parameter E–S histograms and correction factors
description: 'With alternating-laser excitation (ALEX) or pulsed-interleaved excitation (PIE) each burst gets two coordinates: the FRET efficiency $E$ (from the donor-excitation photons) and the stoichiometry $S$ (donor-excitation vs total signal).'
tags: [guides, corrections, bursts, fret]
---

# Multi-parameter E–S histograms and correction factors

:::{admonition} Theory
:class: seealso
The definitions of accurate $E$ and $S$, and the four correction factors
(leakage, direct excitation, $\gamma$, $\beta$) that straighten the FRET line,
are derived in the concept page {ref}`concept-smfret-bursts`.
:::

## What it does

With alternating-laser excitation (**ALEX**) or pulsed-interleaved excitation
(**PIE**) each burst gets two coordinates: the **FRET efficiency** $E$ (from the
donor-excitation photons) and the **stoichiometry** $S$ (donor-excitation vs
total signal). The 2-D $E$–$S$ histogram cleanly separates the FRET
sub-populations (at $S\approx0.5$) from **donor-only** ($S\to1$) and
**acceptor-only** ($S\to0$) species, which are then excluded.

Accurate $E$ requires **correction factors**: donor leakage into the acceptor
channel, direct acceptor excitation, and the $\gamma$ factor (relative detection
efficiency × quantum yield); the stoichiometry additionally needs the excitation
$\beta$ factor. These are estimated from the donor-only and acceptor-only
populations the $E$–$S$ plot isolates.

## In ChiSurf

### Where the E–S histogram is drawn

| Your data | Tool | Where |
|---|---|---|
| a first look at one photon file | *Spectroscopy → Single-Molecule → FRET check* | page **E / S** ({doc}`112_fret_check`) |
| µs-ALEX or PIE files, with corrections | *Spectroscopy → Single-Molecule → ALEX Suite* | **2. Results**, plot **E–S map** (Advanced: step **6. E–S histogram**; {doc}`66_alex_suite`) |
| bursts of *Burst Analysis* | step **2. Burst Selection**, button **Open in ndX** | any two burst columns against each other, with gates ({doc}`26_2d_peak_fitting`) |

FRET check draws the uncorrected values (proximity ratio and $S$); in its Advanced mode
**Auto-calibrate** corrects them. The ALEX Suite draws the corrected values, with the
factors of its step **5. Accurate FRET**, the tool below.

### In the GUI: Accurate FRET

**Spectroscopy → Single-Molecule → Burst Analysis**, side tool **Accurate FRET**
(tick **Advanced** to see the side tools; step **5. Accurate FRET** of the ALEX Suite;
on its own: `python -m chisurf.emtk --plugin accurate_fret`) finds all four
factors from one burst table. Drop the table on ChiSurf and pick it in the tool's
**Input** section (a burst table is a *table* row of the workspace), check the columns **Channels** guessed — **I_DD (donor)**,
**I_DA (FRET)**, **I_AA (acceptor)** and optionally **Donor lifetime** — and press
**Calibrate**. The tool classifies donor-only, acceptor-only and doubly labelled
bursts with a Gaussian mixture in $S$, takes α from the donor-only and δ from the
acceptor-only bursts, and γ, β from the $1/S = \Omega + \Sigma E$ fit across the
FRET populations, iterating until the classification is stable. The tabs on the
right show the factor table (**Correction factors**, with what determined each
factor), **Populations**, the **Report**, and the corrected **E–S populations**,
**E–lifetime and FRET lines** and **Accurate-E histogram** plots;
**Store calibration on setup** (under *Data, session and catalogue actions*)
saves the factors with the detector setup. The full workflow is in
[Accurate FRET](41_accurate_fret.md).

```{figure} figures/14_accurate_fret.png
:name: fig-accurate-fret-es
:width: 100%

Accurate FRET on a simulated ALEX burst table (two FRET populations,
E = 0.28 and 0.72, 500 donor-only and 500 acceptor-only bursts; true
α = 0.08, δ = 0.06, γ = 0.65, β = 1.4) — the test data hold no ALEX/PIE
measurement. Recovered: α = 0.0800, δ = 0.0600, γ = 0.658, β = 1.391, each a
*data estimate*, with 488 donor-only and 487 acceptor-only bursts found. The corrected $E$–$S$ plot
puts the FRET populations at $S \approx 0.5$, donor-only at $S \to 1$ and
acceptor-only at $S \to 0$.
```

### From a script

```python
import tttrlib

# leakage & direct-excitation from the donor-only / acceptor-only populations
leak  = tttrlib.leakage_from_donor_only(i_dd, i_da)
dir_a = tttrlib.direct_excitation_from_acceptor_only(i_da, i_aa)

# global gamma/beta from the FRET populations
est = tttrlib.global_es_correction(i_dd, i_da, i_aa, labels, alpha=leak, delta=dir_a)
```

The three calls take per-burst counts of the respective population
(`labels` marks the FRET sub-populations, at least two). On simulated counts
with α = 0.08, δ = 0.06, γ = 0.65, β = 1.4 they return α = 0.0801,
δ = 0.0609, γ = 0.651 and β = 1.396 (`est` also carries Ω and Σ).

The per-burst $E$/$S$ are computed by tttrlib (`tttrlib.corrected_es`)
(ALEX/PIE-aware). See also the
[RCM detection calibration](07_rcm_calibration.md) for the full channel matrix.

## Result

A simulated ALEX $E$–$S$ histogram: two FRET populations (low- and high-E) at
mid stoichiometry, a donor-only band at high $S$ and an acceptor-only band at low
$S$.

```{figure} figures/es.png
:name: fig-es
:width: 90%

Multi-parameter E–S histogram.
```

## See also

- tttrlib `corrected_es` / `global_es_correction` (accurate-FRET kernels, shared with ndX), {src}`chisurf/core/fluorescence/fret/calibration.py`.
- Tools: **Accurate FRET** (`chisurf/plugins/burst/accurate_fret/`); the **Burst
  Browser** (`chisurf/plugins/burst/burst_browser/`) plots and gates the burst
  table.
