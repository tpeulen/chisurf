---
type: Plugin Reference
title: LUT Tools
description: Compute TTTR microtime LUTs and create channel LUT settings in one dockable workspace.
resource: chisurf/plugins/tttr/tttr_lut_tools/
tags: [reference, plugins, tttr-lut-tools, tools, tttr, microtime, lut]
anchor: plugin-tttr_lut_tools
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-tttr_lut_tools)=
# LUT Tools

Compute TTTR microtime LUTs and create channel LUT settings in one dockable workspace.

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `tttr_lut_tools` |
| Menu path | not in the menus (opened from a hub or another tool); display name Tools → TTTR → **LUT Tools** |
| Categories | Tools, TTTR, Microtime, LUT |
| Version | 1.0.0 |
| Surfaces | cli, emtk, services |
| State namespace | `tttr_lut_tools` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### General

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| files | `files` | path_list |  |  | Flat-illumination files used to compute the lookup table. |
| Preview channel | `channel` | choice |  | choices: `channels_options` | Preview / tune THIS routing channel's histogram + region. ‘Add to Detector setup’ computes and assigns a LUT for ALL channels. |

### Parameters

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Linear start | `linear_start` | int |  | 0 … 1000000 | First bin of the flat linear region (or drag the orange region). |
| Linear stop | `linear_stop` | int |  | 1 … 1000000 | First bin after the flat linear region. |
| TAC channels required | `ntac_required` | int |  | 2 … 1000000 | Target number of corrected NTAC bins (defaults to the input bin count). |
| Noffset | `noffset` | int |  | 0 … 1000000 | Offset subtracted from corrected NTAC indices (or drag the red line). |
| preview photons | `preview_photons` | int |  | 1000 … 100000000 | How many photons to use for the corrected-preview histogram. |
| Normalize by region mean | `normalize` | bool |  |  | Divide histogram counts by the selected region mean before comparing them with the low-count threshold. Bins below that normalized threshold are masked from LUT construction, so this setting can change the LUT and corrected preview. |

### Advanced

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| RNG seed | `seed` | int |  | 0 … 2147483647 | Seed for the stochastic rebinning (reproducible previews). |
| Low-count threshold | `threshold` | float |  | 0.0 … 1000000000.0 | Bins at or below this count are zeroed before building the LUT (or drag the green line). |
| Mitigate wrap spike (floor + ε) | `mitigate_wrap` | bool |  |  | Use floor rounding + a small ε to avoid a spike at the wrap boundary. |
| ε (wrap) | `eps` | float |  | 0.0 … 0.01 | Epsilon used when 'Mitigate wrap spike' is on. |

### LUT flow

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| stage_name | `stage_name` | choice |  | choices: Compute LUT, settings.tttr.json (optional) | Compute LUT: MAKE a per-routing-channel LUT from a flat / uniform-illumination measurement (the main tool). settings.tttr.json: OPTIONAL, save or load a portable settings file, or assign LUT files to channels by hand. |

### Compute LUT

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Preview channel | `channel` | choice |  | choices: `channels_options` | Preview / tune THIS routing channel's histogram and region. Add all channels to setup computes and assigns a LUT for ALL channels. |
| LUT from | `source_name` | choice |  | choices: `source_options` | Flat light: a measurement of uncorrelated light (room light, lamp, scatter), whose TAC histogram is flat. Reference-dye decay: for data without one -- the decay of a reference dye (Rh110, fluorescein) recorded with the same TAC settings; the code widths come from its tail and its pre-pulse block, and the region becomes the TAC range the LUT covers. |

### Reference decay

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Code width [ns] | `code_width_ns` | float |  | 0.0 … 1.0 | Nominal width of one raw TAC code, from the file header (micro-time resolution). |
| Laser period [ns] | `period_ns` | float |  | 0.0 … 1000.0 | Time between laser pulses. Taken from the header's macro-time resolution, which is the sync period for PicoQuant T3 data; for Becker & Hickl SPC files enter it (1 / sync rate). |
| INL order | `inl_order` | int |  | 0 … 3 | Order of the slow (integral) non-linearity. 0: code-to-code widths only. 1 (default): also an exponential-shaped trend along the TAC, separated from the lifetime through the pre-pulse block one laser period after the previous pulse. Higher orders are fitted from the order below; on real data order 1 was the stable choice. |
| Tail delay [ns] | `tail_delay_ns` | float |  | 0.05 … 10.0 | Time after the peak where the fitted tail begins (default 1.5 ns). The instrument response must be over by then. The info line also gives the lifetime with the tail starting 0.5 and 1 ns later: if it still moves, the detector response has a slow tail -- start later. |
| Known lifetime [ns] | `lifetime_ns` | float |  | 0.0 … 100.0 | The reference dye's lifetime when it is known (Rh110 in water: 4.0 ns), used as given; 0 fits it. A known lifetime is physics: it removes the trade-off between the lifetime and the slow trend that a short pre-pulse block leaves. On real SPC-130 data with a fitted lifetime the trend and the lifetime were not separable; with 4.0 ns given, held-out Rh110 fitted at 3.98-4.06 ns. |
| Free start [ns] | `free_start_ns` | float |  | 0.0 … 10.0 | ns at the start of the range whose widths are fitted code by code (counts over the decay the rest predicts), outside the lifetime fit. 0: none. |
| Free end [ns] | `free_end_ns` | float |  | 0.0 … 10.0 | ns at the end of the TAC whose widths are fitted code by code, outside the lifetime fit. The end of a TAC often widens steeply (the decay curves up without a LUT); 1.4 ns covers the ~350 codes of an SPC-130. Too short, and the widening pulls the lifetime and the trend. |
| Split repeats | `split_repeats` | int |  | 0 … 20 | Halve the photons this many times and fit each half: the scatter gives a statistical error of the lifetime (0: skip; each repeat fits twice). |

### settings.tttr.json

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Reading routine | `reading_name` | choice |  | choices: `reading_options` | Select the TTTR container format; Auto detects it from the file. |
| Show LUT panel | `show_lut` | bool |  |  | Inspect the active channel's cumulative LUT and bin increments. |
| Log counts | `log_y` | bool |  |  | Use a logarithmic histogram count axis. |
| Shift | `shift` | int |  | -1000000 … 1000000 | Photon-level shift of the active channel after LUT correction. |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `lut.autodetect_region` | no | Auto-detect the flat linear TAC region of a histogram. |
| `lut.compute` | no | Compute a TAC-linearization LUT from uniform-illumination TTTR files. |
| `lut.apply_preview` | no | Apply a LUT to one channel and return its corrected micro-time histogram. |
| `lut.settings_build` | no | Build a settings.tttr.json bundle from per-channel LUTs and shifts. |
| `lut.settings_load` | no | Load a settings.tttr.json bundle. |

## Theory and workflow

- **Theory** — [Detector setups: routing, windows, timing and calibration](/concepts/detector_setup.md)
- **Workflow** — [TAC linearization: microtime LUTs](/guides/37_tttr_microtime_lut.md), [The Settings window: one list, every settings panel](/guides/97_settings_hub.md)

## Source

- Plugin package: `chisurf/plugins/tttr/tttr_lut_tools/`
- Manifest: {src}`chisurf/plugins/tttr/tttr_lut_tools/manifest.json`
- UI spec: {src}`chisurf/plugins/tttr/tttr_lut_tools/gui/lut_compute.view.json`
- UI spec: {src}`chisurf/plugins/tttr/tttr_lut_tools/gui/lut_tools_emtk.view.json`
