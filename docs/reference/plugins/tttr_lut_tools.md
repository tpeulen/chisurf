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

**In ChiSurf:** [Open the tool](chisurf:tool/tttr_lut_tools) · [load the example](chisurf:example/tttr_lut_tools) · [guided tour](chisurf:guide/tttr_lut_tools)

Correct the unequal width of the micro-time channels of a detector. The tool computes a table (LUT) for each routing channel and adds it to the detector setup; from then on every tool reads the corrected micro times.

## What goes in

A measurement with constant light (daylight or a lamp, no laser), at least some million photons, or the decay of a reference dye. [Load example](chisurf:example/tttr_lut_tools) brings one.

## Steps

Real TCSPC / TAC hardware has differential non-linearity: the micro-time bins are not exactly
equal in width, so a uniform-illumination (flat-light) histogram, which should be flat,
is not. The Felekyan et al. (Rev. Sci. Instrum. 2005) construction turns that histogram into a
cumulative table that remaps every photon's raw micro-time onto an equal-width axis. The
non-linearity is per routing channel, so one LUT is computed per channel.

1. Pick the flat-light photon stream(s) in the **Input** table: the TTTR files and container
   streams of the Datasets workspace (files enter ChiSurf by dropping them on the ChiSurf window).
2. The upper plot is the raw TAC histogram of the Preview channel. Drag the orange region
   (its edges, or the small square in its middle) to the flat plateau. The red line is the
   offset (Noffset), the green line the low-count threshold. Auto-detect region finds
   a plateau by itself; it can fail on a histogram that is not flat, and says so in the status line.
3. The lower plot is the corrected preview: the same photons after linearization. It should
   be flat. It uses at most Preview photons photons.
4. Add all channels to setup computes a LUT for every routing channel (each channel's own
   plateau, except the shown one, which keeps your region) and assigns them all.

Save LUT file... and Export corrected... are optional: they write the LUT of the shown
channel, or the corrected micro-times of its photons, to a file.

## Without flat light: a reference-dye decay

Set LUT from to Reference-dye decay when no flat light was recorded but a reference dye
(Rh110, fluorescein) was, with the same TAC settings. The code widths are estimated from the
dye's tail and from the pre-pulse block before the peak (the previous pulse's tail, one laser
period later); all channels share the dye's lifetime.

* Code width and Laser period: from the header for PicoQuant T3 data; for Becker & Hickl SPC
  files enter the period (1 / sync rate).
* Linear start / stop are the range the LUT covers (default: every counted code).
* Free end (1.4 ns): a TAC end that widens (the decay curves up without a LUT) is fitted
  code by code from the decay the rest predicts, outside the lifetime fit.
* Known lifetime: give the dye's lifetime when it is known (Rh110 in water 4.0 ns). On real
  SPC-130 data a fitted lifetime traded against the slow trend; a given one did not.
* INL order 1 (default) needs the pre-pulse block; 0 corrects code-to-code widths only.
* Tail delay (default 1.5 ns) must clear the detector response. The info line repeats the
  lifetime with the tail starting 0.5 and 1 ns later; if it still moves, start later.
* The info line shows the lifetime at order 1 and at order 0: a large difference is a slow
  non-linearity that would otherwise have gone into the lifetime. Split repeats adds a
  statistical error. A lifetime far from the dye's known value means the windows or the range
  need attention.

## settings.tttr.json (optional)

Only needed to share a correction between setups, or to import a LUT you already have as a
file. Pick preview streams, pick a LUT file (or a settings.tttr.json) in the setup **Input**
table, select a LUT and assign it to the active channel
(Selected) or to all channels (All), set a photon-level Shift, then Save JSON.
The channel table's Show column chooses which channels the plot draws.

## Results

Opened from the detector setup, Apply to detector setup hands the assigned LUTs and shifts
to the setup. From then on every reader that selects that setup (with Apply TAC linearization
ticked) linearizes photons at read time, so previews here and production reads match.

## Problems

- The corrected histogram is not flat: the region contains an edge, or there are too few photons. Ten thousand photons per channel give 1 % noise.
- *Auto-detect region* fails: the light was not constant in time, or the laser was on.
- A table is valid for one electronics card, one range and one routing channel. Measure it again after a change.

## Learn more

- Introduction: [Introduction to fluorescence decays](/getting_started/intro_decays.md)
- Theory: [TAC linearization: code widths from flat light or from a reference decay](/concepts/tac_linearization.md)
- Guide: [TAC linearization: microtime LUTs](/guides/37_tttr_microtime_lut.md)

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
| Preview photons | `preview_photons` | int |  | 1000 … 100000000 | How many photons to use for the corrected-preview histogram. |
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
| Code width (ns) | `code_width_ns` | float |  | 0.0 … 1.0 | Nominal width of one raw TAC code, from the file header (micro-time resolution). |
| Laser period (ns) | `period_ns` | float |  | 0.0 … 1000.0 | Time between laser pulses. Taken from the header's macro-time resolution, which is the sync period for PicoQuant T3 data; for Becker & Hickl SPC files enter it (1 / sync rate). |
| INL order | `inl_order` | int |  | 0 … 3 | Order of the slow (integral) non-linearity. 0: code-to-code widths only. 1 (default): also an exponential-shaped trend along the TAC, separated from the lifetime through the pre-pulse block one laser period after the previous pulse. Higher orders are fitted from the order below; on real data order 1 was the stable choice. |
| Tail delay (ns) | `tail_delay_ns` | float |  | 0.05 … 10.0 | Time after the peak where the fitted tail begins (default 1.5 ns). The instrument response must be over by then. The info line also gives the lifetime with the tail starting 0.5 and 1 ns later: if it still moves, the detector response has a slow tail -- start later. |
| Known lifetime (ns) | `lifetime_ns` | float |  | 0.0 … 100.0 | The reference dye's lifetime when it is known (Rh110 in water: 4.0 ns), used as given; 0 fits it. A known lifetime is physics: it removes the trade-off between the lifetime and the slow trend that a short pre-pulse block leaves. On real SPC-130 data with a fitted lifetime the trend and the lifetime were not separable; with 4.0 ns given, held-out Rh110 fitted at 3.98-4.06 ns. |
| Free start (ns) | `free_start_ns` | float |  | 0.0 … 10.0 | ns at the start of the range whose widths are fitted code by code (counts over the decay the rest predicts), outside the lifetime fit. 0: none. |
| Free end (ns) | `free_end_ns` | float |  | 0.0 … 10.0 | ns at the end of the TAC whose widths are fitted code by code, outside the lifetime fit. The end of a TAC often widens steeply (the decay curves up without a LUT); 1.4 ns covers the ~350 codes of an SPC-130. Too short, and the widening pulls the lifetime and the trend. |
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

## Source

- Plugin package: `chisurf/plugins/tttr/tttr_lut_tools/`
- Manifest: {src}`chisurf/plugins/tttr/tttr_lut_tools/manifest.json`
- UI spec: {src}`chisurf/plugins/tttr/tttr_lut_tools/gui/lut_compute.view.json`
- UI spec: {src}`chisurf/plugins/tttr/tttr_lut_tools/gui/lut_tools_emtk.view.json`
