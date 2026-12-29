---
type: Plugin Reference
title: PCH
description: Photon Counting Histogram (PCH) analysis for single-molecule fluorescence data. Compute PCH histograms from TTTR files and fit multi-species models to extract molecular brightness and occupancy.
resource: chisurf/plugins/pch/
tags: [reference, plugins, pch, spectroscopy, correlation]
anchor: plugin-pch
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-pch)=
# PCH

**In ChiSurf:** [Spectroscopy → Correlation → PCH](chisurf:tool/pch) · [load the example](chisurf:example/pch) · [guided tour](chisurf:guide/pch)

Determine how bright the molecules are and how many of them are in the detection volume, from how often a time bin contains 0, 1, 2, … photons (photon counting histogram).

## What goes in

A photon stream (TTTR) from the **Input** section, of a solution at rest with about 0.1 to 10 molecules in the focus. [Load example](chisurf:example/pch) brings one with a known answer.

## Steps

1. Pick the [stream](chisurf:tool/pch#file_loaded) and press **Use selected**.
2. Enter the [Channels](chisurf:tool/pch#channels) to count, for example `0, 2`. Empty means all.
3. Set the [Bin time](chisurf:tool/pch#bin_time_us) in µs. It must be short compared with the diffusion time.
4. Press [Compute PCH](chisurf:tool/pch#computed). The count rate and the histogram P(k) appear.
5. Drag the two lines to choose the [range of k](chisurf:tool/pch#region) for the fit.
6. Set the number of [Components](chisurf:tool/pch#n_components) and start values, and press [Fit Model](chisurf:tool/pch#fitted).
7. [Save Results](chisurf:tool/pch#save) writes numbers and pictures.

## Results

- **ε**: brightness of one molecule in counts per bin. Divided by the bin time it is the count rate per molecule.
- **⟨N⟩**: mean number of molecules in the detection volume.
- **fraction** of each species.

0.157 · ε · ⟨N⟩, summed over the species, is the mean number of counts per bin: ⟨N⟩ counts the molecules in the volume 4πw³ of the Gaussian focus. Check this against the count rate. A dimer has twice the brightness of the monomer. χ²ᵣ near 1 means that the model describes the histogram; look at the fit on the logarithmic scale too, where the rare bright bins show.

## Problems

- One species does not describe the histogram: bright aggregates give a tail at large k. Look at the count rate for spikes before you add a second species.
- ε depends on the bin time: the bin is not short compared with the diffusion time, or the molecules blink.
- Dead time and afterpulsing of the detector change P(k) at high count rates. Compare with a dilute dye on the same setup.

On the command line: `csc pch analyze data.ptu --components 2 --bin-time 50`.

## Learn more

- Introduction: [Introduction to fluorescence correlation spectroscopy](/getting_started/intro_fcs.md)
- Theory: [Photon-counting histogram (PCH) and FIDA](/concepts/pch_fida.md)
- Guide: [FIDA — photon-counting histograms](/guides/04_fida_pch.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `pch` |
| Menu path | Spectroscopy → Correlation → **PCH** |
| Categories | Spectroscopy, Correlation |
| Version | 2.0.0 |
| Surfaces | cli, emtk, services |
| State namespace | `pch` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Data settings

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| File | `filename` | str |  | The photon-stream file that is loaded: the one picked in the Input section above. |
| Channels | `channels` | str |  | Comma-separated routing channels whose photons are counted, for example 0,2. Empty uses all channels. |
| Bin time | `bin_time_us` | float | 0.1 … 1000000.0 (step 10.0) | Width of the counting interval in microseconds. The histogram is the distribution of photon counts per interval. |
| Micro time | `micro_time_min` | int | 0 … 65535 (step 1) | Lower micro-time gate (TAC channel): photons below it are not counted. |
| to | `micro_time_max` | int | 0 … 65535 (step 1) | Upper micro-time gate (TAC channel): photons above it are not counted. |

### Model fit

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Components | `n_components` | int | 1 … 10 (step 1) | Number of molecular species in the model. Each species has a brightness ε and a mean occupancy ⟨N⟩. |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `pch.load_tttr` | no | Opens a TTTR file with tttrlib and reports its metadata: available routing channels, total photon count, macro-time resolution and micro-time range. Call this first to discover which channels to select for pch.compute. |
| `pch.compute` | no | Bins the photon stream into counting intervals of bin_time_us and histograms the counts per bin into the photon counting histogram P(k). An optional micro-time window gates the photons before binning. |
| `pch.fit` | no | Fits an n-component PCH model to an experimental P(k), yielding per-species molecular brightness (epsilon), mean occupancy (N) and amplitude fractions plus chi-square statistics. Restrict the fitted k range with fit_low/fit_high. |

## Source

- Plugin package: `chisurf/plugins/pch/`
- Manifest: {src}`chisurf/plugins/pch/manifest.json`
- UI spec: {src}`chisurf/plugins/pch/gui/pch.view.json`
