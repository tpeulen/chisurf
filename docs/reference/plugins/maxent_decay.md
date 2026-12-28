---
type: Plugin Reference
title: MaxEnt MEM
description: Maximum-entropy analysis of TCSPC decays (lifetime and FRET distance).
resource: chisurf/plugins/fluorescence_decay/maxent_decay/
tags: [reference, plugins, maxent-decay, spectroscopy, fluorescence-decay, decay]
anchor: plugin-maxent_decay
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-maxent_decay)=
# MaxEnt MEM

**In ChiSurf:** [Spectroscopy → Decay → MaxEnt MEM](chisurf:tool/maxent_decay) · [load the example](chisurf:example/maxent_decay) · [guided tour](chisurf:guide/maxent_decay)

Find the distribution of lifetimes, or of donor-acceptor distances, that agrees with a decay, without deciding beforehand how many components there are (maximum entropy method, MEM).

## Steps

1. Pick the [decay and its IRF](chisurf:tool/maxent_decay#workspace_input_rows), or press [Load example](chisurf:example/maxent_decay).
2. Set the range of lifetimes (**τ min (ns)**, **τ max (ns)**) wider than what you expect.
3. Press [Run MEM](chisurf:tool/maxent_decay#maxentBtnRun).
4. Press [L-curve](chisurf:tool/maxent_decay#maxentBtnLcurve): it sets ν to the corner of the curve. Press **Run MEM** again.
5. Repeat with half and twice this ν and see which peaks stay.
6. Read mean, width and peaks with their errors in the [Result](chisurf:tool/maxent_decay#result) table.

## What goes in

The data comes from the Datasets workspace, in the **Input** sections: the decay and its IRF (the
curve named IRF or prompt is the response, else the second one picked), an optional prior, and in
FRET mode the donor-only spectrum. Drop a file on the ChiSurf window to add it to the workspace.

Use it when you suspect a continuum — a dye sampling many environments, a
quencher at a range of distances, a disordered chain — or when you want to check
whether the components a discrete fit returned are real.

## Why regularization is unavoidable

Recovering a distribution from a decay is an inverse Laplace transform, and it is
ill-posed: wildly different distributions produce decays that differ by less than
the photon noise. The unregularized solution oscillates and changes when a single
count changes.

Maximum entropy picks, out of all distributions that fit, the one with the least
structure. It minimizes

    Q = χ² − ½ ν S,     S = Σ [ p − m − p ln(p/m) ]

with `m` the prior. Two consequences worth knowing: the solution can never go
negative (the logarithm forbids it), and every peak costs entropy — so a feature
appears only when the data insist on it.

## The setting ν

**ν** decides how much structure the distribution may show.

* Too small — the distribution oscillates and the peaks are noise.
* Too large — everything comes back as one broad hump on top of the prior.

**L-curve** sweeps ν and plots residual norm
against solution norm; the corner is the standard compromise, and the tool marks
it. Then **run again with half and twice this ν and see whether the peaks stay.** A peak that only exists in a
narrow window of ν is a regularization artefact, not a state.

## Results

Every run lists in the table **Result** what the decay determines, each number with its error:

* **Mean lifetime**, or **Mean distance** in FRET mode, and the mean lifetime weighted by intensity;
* **Width (standard deviation)** of the distribution;
* mean and share of each peak, when no distribution with a single peak fits the decay as well.

The error is one standard deviation from the photon noise. Report these numbers, not single points of
the curve: neighbouring points depend on each other. The band **± 1 σ** in the plot is the error of
each point alone.

The errors do not hold the choice of ν: another ν shifts the values too, so compare. They do not hold at
all when χ²ᵣ is well above 1; a line below the table then says so.

The error of a single peak depends on ν. In simulated decays with two peaks (10⁵ and 1.5·10⁶ photons)
it was 1.4 to 2.7 times the scatter between the decays at ν = 0.01, 0.9 to 1.7 times at ν = 0.001 and
0.6 to 1.4 times at ν = 0.00001: too large with a large ν, too small with a small one.

Before you believe a peak:

| Check | Why |
|---|---|
| Vary **ν** around the corner | A peak that moves, splits or vanishes is not real |
| Change the **grid** range and spacing | A peak at the grid edge is mass the data cannot constrain |
| Change the **prior** | Structure following the prior is the prior showing through |
| Compare with a discrete fit | If two exponentials fit and MEM gives two narrow peaks at the same lifetimes, the discrete reading is safe |
| Count your photons | Two lifetimes closer than about a factor of two will merge at any ν — the information is not in the data |

Regularization cannot add information; it only decides which of the many answers that fit is shown.

## Lifetime mode and FRET mode

**Lifetime** recovers p(τ) on a lifetime grid. **FRET** recovers p(R) directly on
a distance grid, using the same solver with the transfer kernel substituted — the
model-free counterpart to the Gaussian and polymer distance models. It needs a
donor-only reference, which is what the **Donor-only spectrum** input (a workspace
curve with lifetimes on x and amplitudes on y) and **Donor from fit** are for; getting that reference wrong puts the donor's own heterogeneity into your
distance distribution.

## Problems

- A peak near the shortest lifetime: scattered light, or an IRF that is shifted against the decay. Tick **Fit time shift and backgrounds**.
- χ²ᵣ stays far above 1: background or period is wrong.

## Learn more

- Introduction: [Introduction to fluorescence decays](/getting_started/intro_decays.md)
- Theory: [Lifetime distributions and maximum entropy](/concepts/maximum_entropy.md)
- Theory: [TCSPC: fluorescence-lifetime fitting](/concepts/tcspc_lifetime.md)
- Theory: [Distance distributions from the donor decay](/concepts/distance_distributions.md)
- Theory: [Photon statistics and goodness of fit](/fundamentals/photon_statistics.md)
- Guide: [Maximum-entropy decay analysis](/guides/62_maxent_decay.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `maxent_decay` |
| Menu path | Spectroscopy → Decay → **MaxEnt MEM** |
| Categories | Spectroscopy, Fluorescence decay, Decay |
| Version | 2.0.0 |
| Surfaces | cli, emtk, services |
| State namespace | `maxent_decay` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### MEM settings

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Mode | `mode` | choice | choices: Lifetime (`lifetime`), FRET (`fret`) | Invert a lifetime spectrum or a FRET-distance distribution (the FRET mode needs a donor-only spectrum). |
| Entropy weight ν | `nu` | float | 1e-08 … 1.0 (step 0.001) | Entropy regularization weight: small values fit the noise, large ones smooth the distribution. |
| MEM iterations | `max_iter` | int | 1 … 100000 (step 10) | Maximum iterations of the compiled MEM solver. |

### Lifetime grid

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| τ min (ns) | `tau_min` | float | 0.001 … 1000.0 (step 0.01) | Smallest lifetime of the grid (set from the IRF width when data is taken from a fit). |
| τ max (ns) | `tau_max` | float | 0.001 … 1000.0 (step 0.1) | Largest lifetime of the grid. |
| τ points | `tau_bins` | int | 2 … 10000 (step 1) | Number of grid points. |

### Distance grid

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| τ0 (ns) | `tau0` | float | 0.01 … 100.0 (step 0.1) | Unquenched donor reference lifetime. |
| R0 (Å) | `R0` | float | 10.0 … 100.0 (step 1.0) | Foerster radius used to convert FRET rates to distances. |
| R/R0 min | `r_min_frac` | float | 0.001 … 10.0 (step 0.05) | Lower distance boundary relative to R0. |
| R/R0 max | `r_max_frac` | float | 0.001 … 10.0 (step 0.05) | Upper distance boundary relative to R0. |
| R points | `r_bins` | int | 2 … 10000 (step 1) | Number of distance grid points. |
| Donor-only fraction | `x_donly` | float | 0.0 … 1.0 (step 0.05) | Fraction of unquenched donor in the sample. |
| Fix donor-only fraction | `fix_x_donly` | bool |  | Keep the donor-only fraction at its value during nuisance optimization. |

### Periodic convolution

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Periodic convolution | `use_periodic` | bool |  | Include repeated excitation pulses instead of a single-shot decay. |
| Period (ns) | `period` | float | 0.1 … 1000.0 (step 1.0) | Pulse separation used with periodic convolution (initialised from the decay window). |

### Instrument

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Time shift (channels) | `timeshift` | float | -100.0 … 100.0 (step 0.01) | Response shift in histogram channels. |
| Background (counts) | `background` | float | 0.0 … 1000000000.0 (step 1.0) | Constant decay background. |
| IRF background (counts) | `irf_background` | float | 0.0 … 1000000000.0 (step 1.0) | Response baseline; zero selects the automatic baseline estimate. |
| Lamp scatter | `lamp_scatter` | float | 0.0 … 1000.0 (step 0.001) | Fixed amplitude of scattered excitation light. |

### Nuisance optimization

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Fit time shift and backgrounds | `optimize_nuisance` | bool |  | Let the solver fit the timeshift, background and IRF background whose fix switches are off. |
| Fix time shift | `fix_timeshift` | bool |  | Hold the timeshift at its value during nuisance optimization. |
| Fix background | `fix_background` | bool |  | Hold the background at its value during nuisance optimization. |
| Fix IRF background | `fix_irf_background` | bool |  | Hold the IRF background at its value during nuisance optimization. |

### L-curve

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Decades below ν | `lcurve_left` | float | 0.0 … 6.0 (step 0.5) | Decades below the current ν scanned by the L-curve. |
| Decades above ν | `lcurve_right` | float | 0.0 … 6.0 (step 0.5) | Decades above the current ν scanned by the L-curve. |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `maxent_decay.jobs.run_lifetime_mem` | yes | Run MaxEnt lifetime MEM on arrays. |
| `maxent_decay.jobs.run_fret_mem` | yes | Run MaxEnt FRET distance MEM on arrays. |
| `maxent_decay.jobs.run_lcurve` | yes | Sweep regularization values and return L-curve data. |
| `maxent_decay.contract.describe` | no | Return the MaxEnt workflow contract. |

## Source

- Plugin package: `chisurf/plugins/fluorescence_decay/maxent_decay/`
- Manifest: {src}`chisurf/plugins/fluorescence_decay/maxent_decay/manifest.json`
- UI spec: {src}`chisurf/plugins/fluorescence_decay/maxent_decay/gui/maxent_emtk.view.json`
