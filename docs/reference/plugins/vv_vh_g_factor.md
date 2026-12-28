---
type: Plugin Reference
title: VV/VH G-Factor Calculator
description: Calculate detector G-factors using tail-matching on VV/VH format files.
resource: chisurf/plugins/vv_vh_g_factor/
tags: [reference, plugins, vv-vh-g-factor, spectroscopy, fluorescence-decay, decay]
anchor: plugin-vv_vh_g_factor
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-vv_vh_g_factor)=
# VV/VH G-Factor Calculator

**In ChiSurf:** [Spectroscopy → Decay → VV/VH G-Factor Calculator](chisurf:tool/vv_vh_g_factor) · [load the example](chisurf:example/vv_vh_g_factor) · [guided tour](chisurf:guide/vv_vh_g_factor)

Determine from reference dyes how your setup treats the two polarizations: the ratio G of the detection efficiencies, and the factors l₁ and l₂ by which the objective mixes the polarizations. You need them for every anisotropy.

## What goes in

- **Reference standard**: the VV/VH decay of a small, freely rotating dye (for example Rhodamine 110 in water).
- **Slow reference** (for l₁ and l₂): the VV/VH decay of a protein or dye that rotates slowly and whose fundamental anisotropy and rotation time you know.
- Samples to correct with the result.

[Load example](chisurf:example/vv_vh_g_factor) loads simulated references with G = 1.2, l₁ = 0.020 and l₂ = 0.045.

## Steps

1. Pick the [fast reference](chisurf:tool/vv_vh_g_factor#reference.workspace_input_rows) and press **Use selected**.
2. Set the range of the [tail](chisurf:tool/vv_vh_g_factor#parameter_rows) and of the background, in micro-time channels. The tail must start when the dye has lost its orientation, 5 to 10 times its rotation time after the pulse.
3. Move VH with **VH shift** until both rising edges coincide.
4. Pick the [slow reference](chisurf:tool/vv_vh_g_factor#slow.workspace_input_rows) and enter **rho** (ns), **tau** (ns) and **r0**.
5. [Export](chisurf:tool/vv_vh_g_factor#export) the calibration, or apply it to a list of samples and save the table of anisotropies.

## Results

- **G** is the ratio of the two channels in the tail, where the anisotropy is zero. The two curves must lie on each other there.
- **l₁** and **l₂** follow from the steady-state anisotropy of the slow reference, which is known from r₀, lifetime and rotation time (Perrin equation). One number cannot give two unknowns: the tool determines one common value l₁ = l₂. In the example it is 0.033, the mean of the two.

Errors come from the number of photons and, for l₁ and l₂, from the error of G.

## Problems

- G changes when you move the start of the tail: the dye still has an orientation there, or the background is wrong.
- A value of l₁ outside 0 to 0.5 is shown but not used. Check r₀ and the rotation time of the reference.
- G belongs to one setup: a new filter, dichroic mirror or alignment needs a new measurement.

## Learn more

- Introduction: [Introduction to fluorescence decays](/getting_started/intro_decays.md)
- Theory: [Time-resolved fluorescence anisotropy](/concepts/anisotropy.md)
- Guide: [The G-factor of a polarised setup (VV/VH G-Factor Calculator)](/guides/91_vv_vh_g_factor.md)
- Guide: [Fluorescence lifetime and anisotropy decay fitting](/guides/10_lifetime_anisotropy_fitting.md)
- Manual: [g-factor and depolarisation factors from two dyes](/manual/anisotropy_g_factor.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `vv_vh_g_factor` |
| Menu path | Spectroscopy → Decay → **VV/VH G-Factor Calculator** |
| Categories | Spectroscopy, Fluorescence decay, Decay |
| Version | 1.0.0 |
| Surfaces | cli, emtk, services |
| State namespace | `vv_vh_g_factor` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Channels

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Flip VV/VH | `flip` | bool |  |  | The file has VV and VH swapped: exchange the VV and VH channels consistently across the calculation and the plots. |
| Background correction | `background` | bool |  |  | Subtract separate channel means of the background region before matching the tails. |

### Tail matching

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Tail start (bin) | `tail_start` | float |  | 0.0 … 1000000.0 (step 1.0) | First TAC bin of the tail region used to match the reference dye channels. |
| Tail stop (bin) | `tail_stop` | float |  | 0.0 … 1000000.0 (step 1.0) | Last TAC bin of the tail region. |
| Background start (bin) | `background_start` | float |  | 0.0 … 1000000.0 (step 1.0) | First TAC bin of the signal-free region used for each channel's background (needs Background correction). |
| Background stop (bin) | `background_stop` | float |  | 0.0 … 1000000.0 (step 1.0) | Last TAC bin of the background region (needs Background correction). |
| VH shift (bins) | `shift` | float |  | -1000.0 … 1000.0 (step 0.1) | Shift the VH time axis by this many TAC bins, fractional bins included. |

### Polarization mixing

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Channel width (ns) | `fp_dt_ns` | float |  | 0.0001 … 1000.0 (step 0.01) | Nanoseconds per slow-reference bin. |
| ρ (ns) | `fp_rho_ns` | float |  | 0.001 … 100000.0 (step 1.0) | Rotational correlation time used in the Perrin relation. |
| r0 | `fp_r0` | float |  | -0.2 … 0.4 (step 0.01) | Limiting (fundamental) anisotropy of the reference fluorophore. |
| Manual lifetime | `manual_tau` | bool |  |  | Override the intensity first-moment lifetime of the slow reference. |
| τ (ns) | `tau_override` | float |  | 0.0 … 100000.0 (step 0.1) | Lifetime used in place of the estimate. |
| Manual target rS | `manual_rs` | bool |  |  | Override the Perrin steady-state anisotropy target. |
| Target rS | `rs_override` | float |  | -0.2 … 0.4 (step 0.01) | Steady-state anisotropy the slow reference should have. |

### General

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| VV/VH files | `batch_files` | path_list |  |  | VV/VH decays picked in the Input section; remove or clear them without deleting their files. |

### Sample decay

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| r-inf start (bin) | `sample_region_start` | float |  | 0.0 … 1000000.0 (step 1.0) | First bin of the region averaged to r-infinity. |
| r-inf stop (bin) | `sample_region_stop` | float |  | 0.0 … 1000000.0 (step 1.0) | Last bin of the region averaged to r-infinity. |
| r(SS) | `sample_r_ss_text` | str |  |  | Steady-state anisotropy r_SS calculated from integrated counts using calibrated G, l1, l2. |
| r(inf) | `sample_r_infty_text` | str |  |  | Mean anisotropy over the r-infinity region (five decimals). |
| Applied G | `applied_g_text` | str |  |  | Detector G-factor applied to sample anisotropy. |
| Applied l1 | `applied_l1_text` | str |  |  | Polarization mixing factor l1 applied to sample anisotropy. |
| Applied l2 | `applied_l2_text` | str |  |  | Polarization mixing factor l2 applied to sample anisotropy. |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `vv_vh_g_factor.calculate` | no | Calculate G-factor based on tail matching for VV/VH decays. |
| `vv_vh_g_factor.perrin_steady_state` | no | Perrin steady-state anisotropy for a sphere. |
| `vv_vh_g_factor.solve_linked_l` | no | Solve for the linked l1=l2 mixing parameter. |
| `vv_vh_g_factor.archive_g_factor` | no | Register reference decay and archive G-factor calibration in MMFDB. |

## Source

- Plugin package: `chisurf/plugins/vv_vh_g_factor/`
- Manifest: {src}`chisurf/plugins/vv_vh_g_factor/manifest.json`
- UI spec: {src}`chisurf/plugins/vv_vh_g_factor/gui/gfactor_emtk.view.json`
