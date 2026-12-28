---
type: Plugin Reference
title: FCS Filter Calculator
description: Compute filtered-FCS (fFCS) lifetime filters from microtime decay patterns.
resource: chisurf/plugins/fcs/fcs_filter_calculator/
tags: [reference, plugins, fcs-filter-calculator, spectroscopy, fluorescence-correlation-spectroscopy, correlation]
anchor: plugin-fcs_filter_calculator
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-fcs_filter_calculator)=
# FCS Filter Calculator

**In ChiSurf:** [Spectroscopy → Correlation → FCS Filter Calculator](chisurf:tool/fcs_filter_calculator) · [load the example](chisurf:example/fcs_filter_calculator) · [guided tour](chisurf:guide/fcs_filter_calculator)

Compute the weights with which a filtered FCS (FLCS) separates two species, or a species and scattered light, by their fluorescence decays.

## What goes in

The micro-time histogram of the mixture, and the decay of each component: measured on the pure species, or from a fit. [Load example](chisurf:example/fcs_filter_calculator) brings a case with a known answer.

## Steps

1. Load the [mixed decay](chisurf:tool/fcs_filter_calculator#Mixed).
2. Load the decays of the components, or press [Auto-fit](chisurf:tool/fcs_filter_calculator#Auto-fit).
3. Press [Unmix](chisurf:tool/fcs_filter_calculator#Unmix).
4. Check the result as described below and save the filters.
5. In [FCS](chisurf:tool/fcs_correlator), step **Correlator**, pick the file under **Lifetime filters**.

## Why filter

Ordinary FCS correlates the *total* intensity. When two species have the same
diffusion time, or a detector artefact rides on top of the real signal, the plain
autocorrelation cannot separate them — there is nothing in one intensity trace to
separate.

Filtered FCS uses more: every photon
carries a **nanosecond arrival time after the excitation pulse**, and different
species have different decay patterns. This tool turns those patterns into
per-photon **weights**, and correlating the weighted streams gives
species-selective curves.

## What a filter actually is

Give the tool the normalised micro-time pattern *p<sub>s</sub>(t)* of each
component. A photon at micro-time *t* could have come from any of them, so it is
not assigned to one — it is given a **filter value** *F<sub>s</sub>(t)* saying how
much it counts towards component *s*.

Two consequences:

**Filter values go negative.** They are not probabilities. A negative weight is
how the method *subtracts* a component's expected contribution from a region of
the decay it shares with another. Only patterns that do not overlap at all (for
example two PIE windows) give filters that stay between 0 and 1. Any overlap makes
them negative somewhere, and the more alike the patterns are, the larger the
excursions of both signs.

**The filters depend on the patterns and on the mixed decay.** The mixed decay sets
the weight of each micro-time channel (its counting noise); the patterns decide
what is separated. An error in a pattern goes straight into the species curves,
which is why everything on this page is about getting the patterns right.

## Where the patterns come from

**From the FCS workflow.** *Filter Calc...* in the FCS Correlator step opens this tool
with the workflow's checked files as the mixed decay, on the correlator's micro-time
binning, so the filters fit the correlation's micro-time axis. A mixed decay you
loaded here yourself is kept.

**Auto-fit** decomposes the measured mixed decay into *N* lifetime components and
offers them as species. It is a starting set, not an answer: a two-component fit
to a three-component sample gives two patterns that are each a blend.

**Measured references** are better whenever you can get them — the pure species
measured separately, under the same optics.

**Unmix** fits non-negative component intensities and computes the filters.

## What decides the quality

**The patterns must be genuinely different.** Two lifetimes within about 20 % of
each other are very expensive to separate. For 4.0 and 3.3 ns the filter values reach
about ±25 to ±30, and the variance of a species' weighted count is 30 to 50 times that
of the photons counted without a filter. More photons reduce this noise, but not the
error of a wrong pattern: a small IRF shift or a slightly wrong reference lifetime is
amplified just as much.

**The IRF and the fit range.** The patterns are compared over a micro-time range
you choose. Include the rise and you are partly fitting the IRF; start too late
and you have thrown away where the components differ most.

**Scatter and background are components too.** Scattered excitation light has its
own micro-time pattern — essentially the IRF — and if you do not give it a
component it will be absorbed into the others, distorting both.

## Results

1. **Do the amplitudes look sane?** Filter values in the tens or hundreds mean an
   ill-conditioned separation, not a sensitive one.
2. **Does the reconstruction match the measured decay?** If the components cannot
   rebuild the mixed decay, they do not describe the sample.
3. **Do the species cross-correlations behave?** For species that do not
   interconvert, the cross-correlation should be flat. Structure in it is the
   most direct sign that the patterns are wrong.
4. **Change the number of components.** A real separation is stable; an
   over-specified one redistributes wildly.

## Problems

- **Filter Calc…** of the FCS tool takes its checked files as the mixed decay. A mixed decay that you loaded here yourself is kept.
- The filters do not fit the photon file: they must have the same **Micro-time binning** as the correlator.
- The amplitude of a species curve changes with the start of the micro-time range: a pattern or the IRF is wrong.

## Learn more

- Introduction: [Introduction to fluorescence correlation spectroscopy](/getting_started/intro_fcs.md)
- Theory: [Filtered FCS (fFCS/FLCS) and 2D-FLCS](/concepts/filtered_fcs.md)
- Theory: [FCS: the correlation curve and its models](/concepts/fcs_correlation.md)
- Guide: [Filtered FCS (fFCS / 2D-FLCS)](/guides/17_filtered_fcs.md)
- Guide: [Diffusion FCS](/guides/09_diffusion_fcs.md)
- Guide: [FRET-FCS](/guides/16_fret_fcs.md)
- Manual: [FRET dynamics in FCS curves](/manual/fcs_fret_dynamics.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `fcs_filter_calculator` |
| Menu path | Spectroscopy → Correlation → **FCS Filter Calculator** |
| Categories | Spectroscopy, Fluorescence Correlation Spectroscopy, Correlation |
| Version | 1.0.0 |
| Surfaces | cli, emtk, services |
| State namespace | `fcs_filter_calculator` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Inputs

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Polarized (VV, VH) | `polarized` | bool |  |  | Stack VV and VH detector-routing channels for anisotropy-aware filter computation. |
| Reject afterpulsing and dark counts | `fit_background` | bool |  |  | Add and reject a constant afterpulse and dark-count nuisance filter. |
| Reject scattered light (IRF) | `scatter_irf` | bool |  |  | Add and reject the detector's measured or synthetic IRF as a scattered-light nuisance filter. |
| Global (stacked) detectors | `stacked` | bool |  |  | Global (stacked) multi-detector filters: use the inter-detector relative species brightness in one global filter solve. |

### Mixed decay

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Fit start | `fit_start` | int |  | 0 … 1000000 (step 1) | First TAC bin included in the filter fit. |
| Fit stop | `fit_stop` | int |  | 1 … 1000000 (step 1) | Exclusive upper TAC bin of the filter fit. |

### General

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Periodic convolution | `periodic` | bool |  |  | Model the finite laser repetition period: the previous pulse's decay tail wraps into the window. |

### Auto-fit

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Type | `autofit_kind` | choice |  | choices: `autofit_kinds` | Fit lifetime components, or FRET distances against the Forster radius. |
| Components / states | `autofit_components` | int |  | 1 … 12 (step 1) | Number of lifetime components or FRET states, 1 to 12. |
| Lifetime min (ns) | `autofit_tau_min` | float |  | 0.01 … 1000.0 (step 0.1) | Lower fitted lifetime bound in nanoseconds. |
| Lifetime max (ns) | `autofit_tau_max` | float |  | 0.02 … 1000.0 (step 0.5) | Upper lifetime bound; the donor lifetime for FRET fitting. |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `fcs_filter.compute` | no | Compute fFCS filters from arrays. |
| `fcs_filter.compute_from_files` | no | Compute fFCS filters from histogram files. |
| `fcs_filter.compute_mfd` | no | Compute MFD fFCS filters from arrays. |
| `fcs_filter.compute_mfd_from_files` | no | Compute MFD fFCS filters from files. |

## Source

- Plugin package: `chisurf/plugins/fcs/fcs_filter_calculator/`
- Manifest: {src}`chisurf/plugins/fcs/fcs_filter_calculator/manifest.json`
- UI spec: {src}`chisurf/plugins/fcs/fcs_filter_calculator/gui/filter_emtk.view.json`
- UI spec: {src}`chisurf/plugins/fcs/fcs_filter_calculator/gui_parts/instrument_options.view.json`
