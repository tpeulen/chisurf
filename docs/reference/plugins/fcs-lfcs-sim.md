---
type: Plugin Reference
title: Lifetime-FCS Simulator
description: Simulate diffusing species with distinct fluorescence lifetimes and optional interconversion, then recover them by lifetime-filtered (FLCS) correlation.
resource: chisurf/plugins/fcs/fcs_lfcs_sim/
tags: [reference, plugins, fcs-lfcs-sim, spectroscopy, fluorescence-correlation-spectroscopy, correlation]
anchor: plugin-fcs-lfcs-sim
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-fcs-lfcs-sim)=
# Lifetime-FCS Simulator

**In ChiSurf:** [Spectroscopy → Correlation → Lifetime-FCS Simulator](chisurf:tool/fcs-lfcs-sim) · [guided tour](chisurf:guide/fcs-lfcs-sim)

Learn what filtered FCS (FLCS) can separate and when it fails: the tool simulates two diffusing species with different lifetimes, makes the filters and shows the species curves. Because the species are known, you can see whether the curves are right.

## Steps

1. Set the two [lifetimes](chisurf:tool/fcs-lfcs-sim#tau1_ns) (ns).
2. Set the two [diffusion coefficients](chisurf:tool/fcs-lfcs-sim#d1_um2_ms) (µm²/ms).
3. Set the [exchange rate](chisurf:tool/fcs-lfcs-sim#exchange_rate_ms) (1/ms); 0 means that the species do not interconvert.
4. Set the number of [photons](chisurf:tool/fcs-lfcs-sim#n_photons) and press **Run**.
5. Read the condition number, then compare the curves with the diffusion times that you set.

## What is simulated

Molecules diffuse through a 3-D Gaussian focus (w₀ = 0.3 µm) and emit photons
whose micro-times follow their species' exponential decay. Each species has its
own **lifetime** and its own **diffusion coefficient**, and may interconvert with
the other at a symmetric rate.

The diffusion time follows from the waist:

**τ_D = w₀² / (4·D)**

so with the defaults — D₁ = 8 µm²/ms and D₂ = 0.5 µm²/ms — the two species pass
through the focus in **2.8 µs** and **45 µs**. That 16-fold separation is chosen
to make the demo unambiguous; by Stokes–Einstein it is a 16-fold difference in
hydrodynamic radius, which is a much bigger difference than most real pairs.
D₂ (500 µm²/s) is about that of a free dye in water; D₁ (8000 µm²/s) is about twenty
times faster than any real dye.

## What the filters do, and what they cannot do

Every photon carries a micro-time. Given each species' normalised decay, a
photon's micro-time says something — not everything — about which species emitted
it, and the filter is the weight that makes the weighted correlation come out
right *on average*. Correlating the weighted streams then gives the curves you
would have measured if you could have detected each species separately.

**Filtered FCS adds no information. It redistributes it.** The photons are the
same photons; the filters only reallocate them, and the price is noise. Species
curves are always noisier than the raw autocorrelation of the same measurement,
and the more similar the two decays, the more aggressive the filters and the
worse the noise. There is no setting that avoids this.

**The condition number** tells whether the separation works.
It is printed after every run, and it measures how nearly degenerate the two
reference decays are. Small — a few — means the decays are genuinely different
and the separation is well posed. Large means the filter matrix is close to
singular: the "separated" curves are then dominated by amplified noise, and they
will still *look* like correlation curves. Watch it while you bring τ₂ closer to
τ₁.

## Isolating exchange

With `k = 0` the species are static and each autocorrelation shows only its own
diffusion.

With `k > 0` a molecule can change species while it crosses the focus, and the
signature is in the **cross-correlation**: it becomes *anti*-correlated on the
exchange timescale, because a photon counted towards one species is followed by
photons counted towards the other.

To see that cleanly, **set the two diffusion coefficients equal**. Otherwise the
cross-correlation mixes the exchange with the difference in diffusion time and
the two are hard to tell apart, as on real samples.

## Results

- **Check the condition number first.** Everything else is conditional on it.
- **Reference decays must be the right ones.** The filters are only as good as
  the patterns they are built from. Here they are exact by construction; on real
  data they come from separate measurements, and any mismatch — a different
  buffer, a shifted IRF, a slightly different lifetime — biases every species
  curve without making the fit look worse.
- **A cross-correlation is not automatically exchange.** Imperfect filters leak
  one species into the other's channel and produce cross-correlation with no
  kinetics at all. Distinguish them by the shape: leakage looks like the
  autocorrelation, exchange is anti-correlated on its own timescale.
- **Raise the photon budget before believing structure.** A feature that
  disappears when you double the photons was noise.

## Problems

- The curves are very noisy: more photons, or lifetimes that differ more.
- For measured data use the [FCS Filter Calculator](chisurf:tool/fcs_filter_calculator) and [FCS](chisurf:tool/fcs_correlator); this tool reads no files.

## Learn more

- Introduction: [Introduction to simulation](/getting_started/intro_simulation.md)
- Theory: [Simulating single-molecule photon streams](/concepts/photophysics_simulation.md)
- Theory: [Filtered FCS (fFCS/FLCS) and 2D-FLCS](/concepts/filtered_fcs.md)
- Theory: [FCS: the correlation curve and its models](/concepts/fcs_correlation.md)
- Guide: [TTTR simulation of diffusing particles](/guides/18_tttr_simulation.md)
- Guide: [Filtered FCS (fFCS / 2D-FLCS)](/guides/17_filtered_fcs.md)
- Guide: [Diffusion FCS](/guides/09_diffusion_fcs.md)
- Literature: {cite}`boehmer2002`; {cite}`felekyan2012`

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `fcs-lfcs-sim` |
| Menu path | Spectroscopy → Correlation → **Lifetime-FCS Simulator** |
| Categories | Spectroscopy, Fluorescence Correlation Spectroscopy, Correlation |
| Version | 1.0.0 |
| Surfaces | emtk |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Species

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| τ₁ (ns) | `tau1_ns` | float |  | 0.05 … 50.0 (step 0.1) | Fluorescence lifetime of species 1. |
| D₁ (µm²/ms) | `d1_um2_ms` | float |  | 0.001 … 100.0 (step 0.1) | Translational diffusion coefficient of species 1. τ_D = w₀²/(4·D). |
| τ₂ (ns) | `tau2_ns` | float |  | 0.05 … 50.0 (step 0.1) | Fluorescence lifetime of species 2. |
| D₂ (µm²/ms) | `d2_um2_ms` | float |  | 0.001 … 100.0 (step 0.1) | Translational diffusion coefficient of species 2. |

### Kinetics / statistics

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| k (1/ms) | `exchange_rate_ms` | float |  | 0.0 … 1000.0 (step 0.5) | Symmetric species interconversion rate (0 = static species). Set the two diffusion coefficients equal to isolate the exchange in the cross-correlation. |
| Photons | `n_photons` | int |  | 50000 … 20000000 (step 50000) | Photon budget. More photons = cleaner filtered correlations (and a slower simulation). |
| Seed | `seed` | int |  | 0 … 1000000 (step 1) | RNG seed (deterministic output). |

## Source

- Plugin package: `chisurf/plugins/fcs/fcs_lfcs_sim/`
- Manifest: {src}`chisurf/plugins/fcs/fcs_lfcs_sim/manifest.json`
- UI spec: {src}`chisurf/plugins/fcs/fcs_lfcs_sim/gui/lfcs_sim.view.json`
