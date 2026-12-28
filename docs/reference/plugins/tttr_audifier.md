---
type: Plugin Reference
title: Audifier
description: Convert TTTR photon streams to audio, with a live micro-time / lifetime waterfall preview.
resource: chisurf/plugins/tttr/audifier/
tags: [reference, plugins, tttr-audifier, tools, photon-data, tttr, analysis]
anchor: plugin-tttr_audifier
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-tttr_audifier)=
# Audifier

**In ChiSurf:** [Tools → Photon data → Audifier](chisurf:tool/tttr_audifier) · [load the example](chisurf:example/tttr_audifier) · [guided tour](chisurf:guide/tttr_audifier)

Listen to a photon stream and see it as a picture of time against micro time or lifetime. This is for teaching and for finding unusual events; it is not an analysis.

## What goes in

A photon stream (TTTR) from the **Photon stream** tab. [Load example](chisurf:example/tttr_audifier) brings one. A Becker & Hickl `.spc` file needs its type in the detector setup first.

## Steps

1. Pick the stream and press **Use selected**.
2. Check the [detectors](chisurf:tool/tttr_audifier#detector_rows) and their colours, and the [notes](chisurf:tool/tttr_audifier#channel_rows) of the channels: chord, pitch, gain and micro-time range.
3. Choose **Mode**: *Micro-time* or *Lifetime*. Enter the range of the lifetimes in ns.
4. Press [Update](chisurf:tool/tttr_audifier#update).
5. Press [Play](chisurf:tool/tttr_audifier#play). A white line follows the sound.
6. [Save WAV](chisurf:tool/tttr_audifier#save_wav) writes the sound to a file.

**Range start** and **Range end** are seconds from the start of the measurement; an end of 0 means the whole rest.

## Results

The picture has the time from left to right and the micro time or lifetime from bottom to top. The colour stands for the detector, the brightness for the number of photons. The loudness follows the count rate.

## Problems

- The lifetimes of the picture come from a smoothed inversion without the instrument response. Fit the decay to get a value.
- There is no sound: this computer has no audio output. **Save WAV** still works.

## Learn more

- Theory: [The two clocks of a photon record](/concepts/tttr_stream_tools.md)
- Guide: [Audifier: photon streams as sound and as a waterfall](/guides/94_tttr_audifier.md)
- Guide: [Detector setup: channels, PIE windows, timing and LUTs](/guides/87_channel_definition.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `tttr_audifier` |
| Menu path | Tools → Photon data → **Audifier** |
| Categories | Tools, Photon data, TTTR, Analysis |
| Version | 2.0.0 |
| Surfaces | emtk |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Audio

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Bin width | `bin_width` | float |  | 0.001 … 1.0 (step 0.01) | Macro-time bin width used to build the amplitude envelope. |
| Envelope | `env_mode` | choice |  | choices: linear, sqrt, log | Envelope compression applied to per-bin photon counts. |
| Sample rate (Hz) | `sample_rate` | int |  | 8000 … 192000 (step 100) | Audio sample rate (Hz). |
| Master gain | `master_gain` | float |  | 0.0 … 2.0 (step 0.05) | Overall output gain of the rendered audio (0 to 2). |
| Env floor | `env_floor` | float |  | 0.0 … 0.99 (step 0.05) | Lowest envelope level; counts below it are silent (0 to 0.99). |
| Env scale | `env_scale` | float |  | 0.1 … 10.0 (step 0.1) | Multiplier applied to the envelope before it is compressed (0.1 to 10). |
| Attack | `attack_frames` | int |  | 0 … 100 | Frames over which a channel's envelope rises when photons start. |
| Release | `release_frames` | int |  | 0 … 200 | Frames over which a channel's envelope falls when photons stop. |

### Waterfall params

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Mode | `waterfall_mode` | choice |  | choices: microtime, lifetime | Show a micro-time histogram waterfall or an ILT lifetime waterfall. |

### Micro-time

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Bin width | `wf_bin_width` | float |  | 0.001 … 1.0 (step 0.01) | Macro-time bin width of the micro-time waterfall. |
| Micro bins | `wf_micro_bins` | int |  | 32 … 1024 | Number of micro-time bins of the waterfall. |
| Log scale | `wf_log` | bool |  |  | Show log(1+counts) instead of counts. |

### Lifetime

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Bin width | `lt_bin_width` | float |  | 0.001 … 1.0 (step 0.01) | Macro-time bin width of the lifetime waterfall. |
| τ min | `lt_tau_min` | float |  | 0.1 … 100.0 | Shortest lifetime of the lifetime grid. |
| τ max | `lt_tau_max` | float |  | 0.1 … 100.0 | Longest lifetime of the lifetime grid. |
| N τ points | `lt_n_tau` | int |  | 20 … 500 | Number of lifetimes of the grid. |
| Regularization | `lt_reg` | float |  | 1e-06 … 1.0 (step 0.001) | Regularization strength of the lifetime inversion. |

## Source

- Plugin package: `chisurf/plugins/tttr/audifier/`
- Manifest: {src}`chisurf/plugins/tttr/audifier/manifest.json`
- UI spec: {src}`chisurf/plugins/tttr/audifier/gui/audifier.view.json`
