---
type: Plugin Reference
title: ALEX Creator
description: Convert ALEX macro-time modulation into micro-time (single, batch or merged) — the one ALEX→PIE converter — writing TTTR files or .pto containers, for PIE-style analysis of .sm and other TTTR files.
resource: chisurf/plugins/tttr/ptu_alex_creator/
tags: [reference, plugins, ptu-alex-creator, tools, photon-data, tttr]
anchor: plugin-ptu_alex_creator
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-ptu_alex_creator)=
# ALEX Creator

**In ChiSurf:** [Tools → Photon data → ALEX Creator](chisurf:tool/ptu_alex_creator) · [load the example](chisurf:example/ptu_alex_creator) · [guided tour](chisurf:guide/ptu_alex_creator)

Convert a µs-ALEX measurement, in which two lasers alternate every few microseconds, into a file that is analysed like PIE data: the phase in the alternation becomes the micro time of each photon.

## What goes in

A photon file (TTTR, also `.sm`) from the **Input** table. [Load example](chisurf:example/ptu_alex_creator) makes one.

## Steps

1. Pick the file and press **Use selected**.
2. Press [Detect period](chisurf:tool/ptu_alex_creator#detect_period). It measures the period from the photons. A file whose detectors do not alternate is refused, and the period is kept.
3. Adjust [Period and Shift](chisurf:tool/ptu_alex_creator#period_shift) if needed. Both are in units of the macro time, not in seconds. **Shift** moves the start of the donor excitation; choose it so that no excitation range is cut by the ends of the histogram.
4. Check the [excitation ranges](chisurf:tool/ptu_alex_creator#redetect_regions) that were found, correct their bounds and tick **Review**.
5. Press [Save as…](chisurf:tool/ptu_alex_creator#choose_save).

For many files, pick them under [Batch](chisurf:tool/ptu_alex_creator#batch_files), choose an output folder and press [Run batch](chisurf:tool/ptu_alex_creator#run_batch). **Convert each** writes one file per input; **Merge into one** puts the measurements behind each other in time and writes one file.

## Results

The histogram shows the photons of each detector over one period. The detector that sees the donor is bright in one range and dark in the other. The new file holds every photon of the old one; its micro time is the phase, and the old micro time is gone.

The excitation ranges describe the file for the detector setup. They remove no photons.

## Problems

- The two ranges smear into each other: the period is slightly wrong. An error of one part in 10 000 is enough to shift the phase over a long measurement; use **Detect period**.
- No clear ranges: the file may hold no alternation, or the lasers overlap. The conversion works, but *S* will have no meaning.
- The macro time still contains the alternation. Analyses of arrival times (H2MM, FCS) see it; the theory page explains how it is taken out.

## Learn more

- Introduction: [Introduction to single-molecule burst analysis](/getting_started/intro_bursts.md)
- Theory: [µs-ALEX — alternating excitation, and the titration it enables](/concepts/us_alex.md)
- Theory: [Folding the µs-ALEX alternation out of the clock](/concepts/alternation_fold.md)
- Guide: [Turning ALEX alternation into micro-time (ALEX Creator)](/guides/100_alex_creator.md)
- Guide: [Folding the µs-ALEX alternation](/guides/118_alternation_fold.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `ptu_alex_creator` |
| Menu path | Tools → Photon data → **ALEX Creator** |
| Categories | Tools, Photon data, TTTR |
| Version | 2.0.0 |
| Surfaces | cli, emtk, services |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Formats

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Input | `input_format` | choice |  | choices: `input_format_options` | Force the input container type, or Auto to detect it from the file. |
| Output | `output_format` | choice |  | choices: `output_format_options` | Container format written when saving (differs from input ⇒ transcode). |

### ALEX modulation

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Period | `alex_period` | int |  | 1 … 65536 (step 100) | ALEX alternation period (macro-time units) mapped onto micro-time. |
| Shift | `period_shift` | int |  | -1000000 … 1000000 (step 1) | Phase shift of the ALEX period before the macro→micro mapping. |

### Batch

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Mode | `batch_mode` | choice |  | choices: convert, merge | Convert every file to its own ALEX output, or merge them all into one. |
| batch_files | `batch_files` | path_list |  |  | Files queued for the batch run. |
| Output folder | `batch_output_folder` | directory |  |  | Convert requires a folder; merge defaults to the folder of the first input. |

### Input file

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| File | `input_file` | file |  |  | The TTTR file being converted: pick it in the Input section below (files dropped on ChiSurf land in the workspace). |

### Excitation regions

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Detectors | `detector_groups` | str |  |  | Blank uses every routing channel separately. Combine polarization channels as 0,8;1,9;2,10. Every observed channel must belong to one group. |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `alex.convert` | yes | Convert one ALEX file per input to micro-time. |
| `alex.merge` | yes | Merge several ALEX files into a single micro-time file. |
| `alex.histogram` | no | Return the ALEX micro-time histogram of a file. |
| `alex.contract.describe` | no | Describe the ALEX Creator workflow contract. |

## Source

- Plugin package: `chisurf/plugins/tttr/ptu_alex_creator/`
- Manifest: {src}`chisurf/plugins/tttr/ptu_alex_creator/manifest.json`
- UI spec: {src}`chisurf/plugins/tttr/ptu_alex_creator/gui/alex.view.json`
- UI spec: {src}`chisurf/plugins/tttr/ptu_alex_creator/gui/alex_emtk.view.json`
