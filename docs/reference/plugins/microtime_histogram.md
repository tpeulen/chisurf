---
type: Plugin Reference
title: Histogram-Microtime
description: Create and inspect TTTR microtime histograms of photon streams from the Datasets workspace, with a detector setup row, optionally restricted to burst runs.
resource: chisurf/plugins/tttr/microtime_histogram/
tags: [reference, plugins, microtime-histogram, spectroscopy, fluorescence-decay, tttr, decay]
anchor: plugin-microtime_histogram
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-microtime_histogram)=
# Histogram-Microtime

**In ChiSurf:** [Spectroscopy → Decay → Histogram-Microtime](chisurf:tool/microtime_histogram) · [load the example](chisurf:example/microtime_histogram) · [guided tour](chisurf:guide/microtime_histogram)

Make a fluorescence decay from a photon file, ready for a lifetime fit.

## Steps

1. Pick the [photon streams](chisurf:tool/microtime_histogram#photon_input) and press **Use selected**, or press [Load example](chisurf:example/microtime_histogram).
2. Choose the detector and its [VV and VH channels](chisurf:tool/microtime_histogram#parallel_text).
3. Check the [time step](chisurf:tool/microtime_histogram#dt_ns) (ns per channel). It decides every lifetime.
4. Press [Compute](chisurf:tool/microtime_histogram#compute) and look at the [decay](chisurf:tool/microtime_histogram#plot).
5. [Save](chisurf:tool/microtime_histogram#save) it, or **Export dataset to Workspace** to fit it.

Process the sample, the IRF and the background with the same settings.

## What is computed

The micro times are histogrammed per detector, split into
parallel (VV) and perpendicular (VH) streams, gated by excitation window and optionally by bursts, and written as one
column.

## Inputs and options (tab 1)

- **Load example** writes a deterministic PTU to the application settings cache and replaces queued inputs
  with that file and its synthetic detector definition. It contains 3000 VV and 1500 VH photons, with 32 ps micro-time
  channels and a four-channel FWHM (0.128 ns). This is a control demonstration, not an instrument calibration.
  Press **Compute** separately; no saved setup or measurement file is overwritten.
- **Run** — **Compute** reads the selected photons in the background; **Save** writes the decay to *Output*; **Save as…**
  asks for another name; **Export dataset to Workspace** saves and adds the TCSPC dataset. *Autosave after compute* writes
  *Output* once the computation succeeds.
- **Photon streams** — the **Input** table lists the photon streams of the Datasets workspace (TTTR files, or the
  streams of a `.pto` container); files enter ChiSurf by dropping them on the ChiSurf window. Select streams -- and a
  detector setup row, to use that definition -- then **Use selected**; *Open in…* on a dataset or dragging it onto
  this window does the same. A stream of a container that an ALEX Suite run or a burst search has analysed brings the
  detector setup stored there, unless you have chosen one.
  Tick a queued stream to include it; **All / None / Remove / Clear** act on the list
  (right-click a row to remove it). Headerless SPC files need their subtype in *TTTR format*.
- **Burst selections** — pick burst runs of the workspace (`m000.pto/<run>`, a burst search's bursts in the
  measurement's provenance); photon bounds are inclusive, overlaps are counted once and bounds are clipped to the
  stream. **Find TTTR** queues the container that embeds the photons (one stream: a burst search counts the
  photons of all its streams in one sequence, so the bursts' indices are the container's), else looks four folders
  up for the matching photon files. Streams of a container queued one by one get the container's bursts shifted
  onto them. **From ndX**: *Send selection to → TCSPC decay* (or *Save → Burst IDs → Compute microtime
  histogram*) opens this tool on only the gated bursts and waits: set up the histogram, then **Compute**; the status
  line names the gate.
- **Detector and channels** — the detector chooses the interleaved routing channels (VV, VH, ...) and
  the G-factor; **VV** and **VH** can be edited. Switching *Polarization resolved* merges or splits the current
  ordered routes and synchronizes the working detector definition, retaining the time step, G-factor and shifts.
  Without polarization resolution the plot shows one curve, *Decay*, and the export contains one selected stream, with
  no VH photons appended.
- **Reading and gates** — *Excitation window* applies a half-open micro-time window `[start, stop)` (the setup's windows and gates), *Binning* groups adjacent bins.
- **Time step, G-factor and shifts** — **Channel width (ns)** is read from the file header (typing a value keeps it); a µs-ALEX
  container whose micro time is the folded alternation phase counts macro ticks, so the channel width is the macro-time tick
  (12.5 ns) even where its header still says 1 s; the shifts pad or
  clip the VV / VH histogram (the [Microtime Shifter](chisurf:tool/microtime_shifter) instead wraps the photons modulo the TAC period).

## Detector definition (tab 2)

The full shared detector editor: routing, PIE windows, TTTR reading, G-factor, TAC linearization and optical parameters.

## Results

The export is the VV bins followed by the VH bins as one integer column. The diagnostic combined trace is VV + 2G VH,
its FWHM is the width between the integer crossings of half the maximum. It hands the time step, G-factor and
polarization to the TCSPC workspace.

## Problems

- The decay has two peaks: it contains two excitation pulses (PIE). Choose one *Excitation window*.
- Fewer counts than expected: the binning or a burst selection leaves photons out; the status line gives the number.
- Too coarse: with *Binning* the channel must stay much narrower than the IRF.

Further reading: [Microtime histogram workflow](/guides/89_microtime_histogram.md),
[Histogram timing and polarization](/concepts/microtime_histogram.md),
[Decays and correlation curves straight from a photon file](/guides/73_tttr_decay_and_correlation.md),
[TCSPC lifetime fitting](/concepts/tcspc_lifetime.md).

## Learn more

- Introduction: [Introduction to fluorescence decays](/getting_started/intro_decays.md)
- Theory: [Micro-time histograms: the decay of a detector, a polarization and a window](/concepts/microtime_histogram.md)
- Guide: [Histogramming micro times per detector and polarization (Histogram-Microtime)](/guides/89_microtime_histogram.md)
- Guide: [Decays and correlation curves straight from a photon file](/guides/73_tttr_decay_and_correlation.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `microtime_histogram` |
| Menu path | Spectroscopy → Decay → **Histogram-Microtime** |
| Categories | Spectroscopy, Fluorescence decay, TTTR, Decay |
| Version | 1.0.0 |
| Surfaces | cli, emtk |
| State namespace | `microtime_histogram` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Detector and channels

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Detector | `detector` | choice | choices: `detector_options` | Detector of the setup whose interleaved routing channels (parallel, perpendicular, parallel, ...) and G-factor are used. |
| VV | `parallel_text` | str |  | Comma-separated routing channels of the parallel (VV) stream; choosing a detector fills them. |
| VH | `perpendicular_text` | str |  | Comma-separated routing channels of the perpendicular (VH) stream; empty when polarization resolution is off. |
| Polarization resolved | `polarized` | bool |  | Switch the current ordered routes between alternating VV/VH and one unpolarized stream. Manual channel edits update the working detector definition; time step, G-factor and shifts are retained. |

### Reading and gates

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Excitation window | `window` | choice | choices: `window_options` | Apply this excitation micro-time window (half-open: start included, stop excluded), or include all windows. |
| TTTR format | `filetype` | choice | choices: `format_options` | Container reader override; Auto uses the file header (headerless SPC data needs its subtype). |
| Binning | `binning` | choice | choices: 1, 2, 4, 8, 16, 32 | Group this many adjacent micro-time bins. |
| Inter-photon filter | `gap_filter` | bool |  | Keep only photons whose next selected photon follows within the gap below: the photons of bursts. With Invert, keep the isolated photons between them instead: a background decay from the same measurement. |
| Max gap (ticks) | `gap_ticks` | int | 1 … | Largest gap to the next selected photon, in macro-time ticks (200000 ticks is 2.7 ms at a 13.5 ns clock). |
| Invert (isolated photons) | `gap_invert` | bool |  | Keep the photons whose next selected photon is at least the gap away: the background between bursts. |

### Time step, G-factor and shifts

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Channel width (ns) | `dt_ns` | float | 0.0 … | Nanoseconds per binned TAC channel; reading derives it from the header. Typing a value keeps it (Manual time step). |
| Manual time step | `dt_manual` | bool |  | Keep the entered time step instead of the file header's resolution. |
| G-Factor | `g_factor` | float | 0.0 … | Weights VH by 2G in the combined VV + 2G VH trace. |
| VV shift (channels) | `vv_shift` | int |  | Pad or clip the VV histogram by this many bins; photon times are not wrapped. |
| VH shift (channels) | `vh_shift` | int |  | Pad or clip the VH histogram by this many bins; photon times are not wrapped. |

### Output

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Output | `output` | str |  | Single-column export: VV bins followed by VH bins, compatible with read_vv_vh. |
| Polarization | `polarization` | choice | choices: VM (VV + 2G VH) (`vm`), VV (`vv`), VH (`vh`) | TCSPC reader polarization mode used when the saved decay is transferred. |
| Autosave after compute | `auto_save` | bool |  | Write the cumulative decay to Output once the computation succeeds. |

## Source

- Plugin package: `chisurf/plugins/tttr/microtime_histogram/`
- Manifest: {src}`chisurf/plugins/tttr/microtime_histogram/manifest.json`
- UI spec: {src}`chisurf/plugins/tttr/microtime_histogram/gui/histogram.view.json`
