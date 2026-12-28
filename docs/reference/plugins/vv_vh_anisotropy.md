---
type: Plugin Reference
title: VV/VH Anisotropy Decay
description: Compute and plot the anisotropy decay r(t) of a VV/VH file with a g-factor, backgrounds and a fractional VH shift.
resource: chisurf/plugins/vv_vh_anisotropy/
tags: [reference, plugins, vv-vh-anisotropy, spectroscopy, fluorescence-decay, decay]
anchor: plugin-vv_vh_anisotropy
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-vv_vh_anisotropy)=
# VV/VH Anisotropy Decay

**In ChiSurf:** [Spectroscopy → Decay → VV/VH Anisotropy Decay](chisurf:tool/vv_vh_anisotropy) · [load the example](chisurf:example/vv_vh_anisotropy) · [guided tour](chisurf:guide/vv_vh_anisotropy)

Compute the anisotropy r(t) from a parallel (VV) and a perpendicular (VH) decay, and the value r∞ it ends at.

**Deprecated.** For new work determine G with the [VV/VH G-Factor Calculator](chisurf:tool/vv_vh_g_factor) and fit both decays together with a polarization model; the [Anisotropy Wizard](chisurf:tool/tr_anisotropy) sets this up. A fit of both decays includes the instrument response and the photon statistics; the curve r(t) computed here does not.

## What goes in

A text file with the VV decay followed by the VH decay, or two curves named VV and VH, from the **Input** section. [Load example](chisurf:example/vv_vh_anisotropy) brings one.

## Steps

1. Pick the decay in the [Input section](chisurf:tool/vv_vh_anisotropy#workspace_input_rows).
2. Set the [G-factor](chisurf:tool/vv_vh_anisotropy#g_factor). **Flip VV↔VH** exchanges the channels of a file with the other order.
3. Tick **Apply backgrounds** and enter [BG VV and BG VH](chisurf:tool/vv_vh_anisotropy#bg_vv) in counts per channel. **Shift VH (channels)** moves the VH decay.
4. Drag the two green lines of the [anisotropy plot](chisurf:tool/vv_vh_anisotropy#anisotropy) to the range over which r∞ is averaged.
5. [Save outputs…](chisurf:tool/vv_vh_anisotropy#request_save) writes the shifted decays, r(t) and r∞. [Batch files…](chisurf:tool/vv_vh_anisotropy#open_batch) does the same for many files with these settings.

## Results

r(t) = (VV − G·VH) / (VV + 2·G·VH). It starts below 0.4 for a dye whose absorption and emission are parallel, and falls to 0 for free rotation. A value **r∞** above 0 means that the rotation is restricted, or that G or the background is wrong.

## Problems

- r(t) rises at the end of the decay: too few photons, or a wrong background. End the range earlier.
- r(t) is above 0.4: G is wrong, or scattered light contributes.
- Points where VV + 2·G·VH is zero or negative are left out.

## Learn more

- Introduction: [Introduction to fluorescence decays](/getting_started/intro_decays.md)
- Theory: [Time-resolved fluorescence anisotropy](/concepts/anisotropy.md)
- Guide: [The decay tools, Lazy Lifetime Analysis and synthetic decays](/guides/76_decay_analysis_tools.md)
- Guide: [Fluorescence lifetime and anisotropy decay fitting](/guides/10_lifetime_anisotropy_fitting.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `vv_vh_anisotropy` |
| Menu path | Spectroscopy → Decay → **VV/VH Anisotropy Decay** |
| Categories | Spectroscopy, Fluorescence decay, Decay |
| Version | 1.0.0 |
| Surfaces | emtk |
| State namespace | `vv_vh_anisotropy` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### VV/VH anisotropy

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| File | `loaded_file` | str |  |  | The VV/VH file that is loaded. |

### Correction

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| G-factor | `g_factor` | float |  | 0.0 … 10.0 (step 0.001) | Detector sensitivity correction applied to VH (0 to 10). |
| Apply backgrounds | `apply_bg` | bool |  |  | Subtract constant VV and VH backgrounds before calculation. |
| BG VV | `bg_vv` | float |  | -1000000000.0 … 1000000000.0 (step 1.0) | Constant background to subtract from VV. |
| BG VH | `bg_vh` | float |  | -1000000000.0 … 1000000000.0 (step 1.0) | Constant background to subtract from VH. |
| Flip VV↔VH | `flip` | bool |  |  | Swap channels when the source file has reversed polarization (data swapped in VV/VH). |
| Shift VH (channels) | `shift` | float |  | -150.0 … 150.0 (step 0.5) | Shift VH by a fractional channel using interpolation (-150 to 150). |

### r-infinity region

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Region start | `region_start` | float |  |  | First channel in the r-infinity averaging region. |
| Region end | `region_end` | float |  |  | Last boundary of the r-infinity averaging region. |
| r∞ | `r_infty_text` | str |  |  | r-infinity: the mean of r(t) over the region, five decimals; N/A when there is no valid point in it. |

## Source

- Plugin package: `chisurf/plugins/vv_vh_anisotropy/`
- Manifest: {src}`chisurf/plugins/vv_vh_anisotropy/manifest.json`
- UI spec: {src}`chisurf/plugins/vv_vh_anisotropy/gui/vv_vh_emtk.view.json`
