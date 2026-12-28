---
type: Plugin Reference
title: Split/Convert
description: Split a TTTR file into files of a fixed photon count, convert it to another container format, or bin its micro-times; one file or a batch.
resource: chisurf/plugins/tttr/tttr_splitter/
tags: [reference, plugins, tttr-splitter, file, data]
anchor: plugin-tttr_splitter
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-tttr_splitter)=
# Split/Convert

**In ChiSurf:** [File → Data → Split/Convert](chisurf:tool/tttr_splitter) · [load the example](chisurf:example/tttr_splitter) · [guided tour](chisurf:guide/tttr_splitter)

Convert a photon file (TTTR) to another format, or cut it into parts with a fixed number of photons.

## What goes in

One photon file or one photon stream of a container, from the **Input** table. [Load example](chisurf:example/tttr_splitter) makes a short one.

## Steps

1. Pick the file in the [Input table](chisurf:tool/tttr_splitter#input) and press **Use selected**.
2. Choose the [output folder](chisurf:tool/tttr_splitter#output).
3. Choose **Input format** (**Auto** reads it from the file) and **Output format**.
4. To cut the file, tick [Split into files](chisurf:tool/tttr_splitter#split) and set **Photons per file [k]** in thousands of photons. Untick it for one output file.
5. **Micro time binning** joins neighbouring micro-time channels: 2 halves their number. If the output format holds fewer channels than the input, more are joined.
6. Press [Convert / Split](chisurf:tool/tttr_splitter#run).

For many files with the same settings, pick them in the **Batch** panel, press **Use selected** and then **Start batch**.

## Results

The files are in the output folder and in the Datasets, under the file they come from. With **Reset macro times** the clock of each part starts at zero; without it, the parts keep the time of the whole measurement, which you need to join them again.

## Problems

- **Keep original** protects the source file. The stream of a container is never removed from it, whatever is set here.
- Not every format can hold everything: some have no micro times or no markers, some have fewer micro-time channels. The message after the conversion says what was left out or joined. Open the result in the [Photon Table](chisurf:tool/photon_table) and compare the number of photons.
- Splitting cuts a burst at the border of two parts. Search bursts in the whole file.

## Learn more

- Theory: [File tools: operations on the container, not the measurement](/concepts/file_tools.md)
- Guide: [Handling TTTR files](/guides/12_handling_tttr_files.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `tttr_splitter` |
| Menu path | File → Data → **Split/Convert** |
| Categories | File, Data |
| Version | 1.0.0 |
| Surfaces | emtk, script |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Input / Output

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Input format | `input_format` | choice |  | choices: `input_format_options` | Force an input container type, or Auto to detect it from the file. |
| Output format | `output_format` | choice |  | choices: `output_format_options` | Container format written to disk; differs from input ⇒ transcode. |

### Split options

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Photons/file | `photons_per_file_k` | int |  | 100 … 999999999 (step 100) | Photons per output file (×1000) when 'Split into files' is on. |
| µ-time binning | `microtime_binning` | choice |  | choices: 1, 2, 4, 8, 16 | How many micro-time channels are joined into one. More are joined if the output format holds fewer channels. |

### Batch

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| batch_files | `batch_files` | path_list |  |  | Files queued for the batch run. |
| Use file's parent as output folder | `batch_use_parent` | bool |  |  | Write each result next to its source file. |

## Source

- Plugin package: `chisurf/plugins/tttr/tttr_splitter/`
- Manifest: {src}`chisurf/plugins/tttr/tttr_splitter/manifest.json`
- UI spec: {src}`chisurf/plugins/tttr/tttr_splitter/gui/splitter.view.json`
