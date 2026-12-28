---
type: Plugin Reference
title: Microtime Shifter
description: Apply global and per-channel micro-time shifts to TTTR files.
resource: chisurf/plugins/tttr/tttr_microtime_shifter/
tags: [reference, plugins, microtime-shifter, tools, photon-data, tttr, editor]
anchor: plugin-microtime_shifter
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-microtime_shifter)=
# Microtime Shifter

**In ChiSurf:** [Tools → Photon data → Microtime Shifter](chisurf:tool/microtime_shifter) · [load the example](chisurf:example/microtime_shifter) · [guided tour](chisurf:guide/microtime_shifter)

Shift the micro times of each detector so that all of them start at the same channel. Cables and electronics delay the detectors differently; without a common start, one micro-time window cannot serve all of them.

## What goes in

Photon files (TTTR) from the **Input** table, all with the same number of micro-time channels. A stream of a container has to be unpacked first with [⇄ .pto](chisurf:tool/tttr_to_pto). [Load example](chisurf:example/microtime_shifter) brings a file with shifted detectors.

## Steps

1. Pick the files and press **Use selected**. The [histogram](chisurf:tool/microtime_shifter#histogram) shows the sum of the files for each routing channel.
2. Set the [Trigger level](chisurf:tool/microtime_shifter#trigger_level) (yellow line) to a count at which the rising edges are steep.
3. Set the [Target bin](chisurf:tool/microtime_shifter#trigger_position) (green line), the channel at which all edges shall lie.
4. Press [Auto align](chisurf:tool/microtime_shifter#auto_align). The [shifts](chisurf:tool/microtime_shifter#channel_shifts) appear in the table and can be changed by hand; **Global shift** moves all detectors.
5. Press [Save shifted…](chisurf:tool/microtime_shifter#save_dialog). With several files you choose a folder.

[Register shifts in MMFDB](chisurf:tool/microtime_shifter#register) stores the shifted files in the database together with their originals and the shifts.

## Results

A new file for each input, in which a photon in channel b lies in channel (b + global shift + shift of its detector) modulo the number of channels. Nothing is lost: photons that leave at one end come in at the other. The originals are not changed. After the shift the rising edges of all detectors lie on top of each other.

## Problems

- The edge is found at the first channel: the level is below the background. A level above the maximum of a detector finds the maximum instead of the edge.
- The edges coincide but not the peaks: the detectors have responses of different width. A shift cannot correct this; measure an IRF for each detector.
- Use the same shifts for sample, IRF and background.

## Learn more

- Introduction: [Introduction to fluorescence decays](/getting_started/intro_decays.md)
- Theory: [Micro-time shift: putting detectors on one time axis](/concepts/microtime_shift.md)
- Guide: [Aligning detectors in micro time (Micro-time Shifter)](/guides/88_microtime_shifter.md)
- Guide: [Handling TTTR files](/guides/12_handling_tttr_files.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `microtime_shifter` |
| Menu path | Tools → Photon data → **Microtime Shifter** |
| Categories | Tools, Photon data, TTTR, Editor |
| Version | 2.0.0 |
| Surfaces | cli, emtk, services |
| State namespace | `microtime_shifter` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Sample

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Sample name | `name` | str |  |  | Sample identity recorded with the shifted files' provenance. |
| Description | `description` | text |  |  | Free-text description of the sample and the experiment. |
| Buffer | `buffer_description` | text |  |  | Buffer composition recorded with the sample. |

### Entity

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Entity name | `entity_name` | str |  |  | Name of the labelled molecule. |
| Entity type | `entity_type` | str |  |  | Kind of molecule (protein, DNA, RNA ...). |
| Construct sequence | `sequence` | text |  |  | Sequence of the measured construct; compared with the reference to document mutations. |
| UniProt accession | `uniprot_accession` | str |  |  | UniProt entry the reference sequence is fetched from. |
| PDB ID | `pdb_id` | str |  |  | PDB entry of the structure. |
| PDB chain | `pdb_chain_id` | str |  |  | Chain of the PDB entry. |
| Organism | `organism` | str |  |  | Source organism. |
| Reference sequence | `reference_sequence` | text |  |  | Reference (wild-type) sequence, fetched from UniProt or typed. |

### Probes

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Donor dye | `donor` | str |  |  | Name of the donor probe on the first entity. |
| Acceptor dye | `acceptor` | str |  |  | Name of the acceptor probe on the first entity. |

### Alignment

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Show trigger lines | `show_trigger` | bool |  |  | Display the draggable count threshold (yellow) and target bin (green) on the histogram. |
| Log Y | `log_y` | bool |  |  | Display histogram photon counts on a logarithmic axis. |
| Trigger level | `trigger_level` | int |  | 1 … | Count threshold: auto-align finds, per detector, the first bin up to the peak at or above this level (the rising edge). |
| Target bin | `trigger_position` | int |  | 0 … | Auto-align shifts each detector's rising edge to this micro-time bin. |

### Shifts

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Global shift | `global_shift` | int |  |  | Added to every routing channel's shift; the micro-times wrap modulo the bin count. |

### Save

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Batch folder | `output_folder` | str |  |  | Directory for a batch of shifted files; the inputs stay unchanged. |

### MMFDB

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Sample ID | `sample_id` | text |  |  | The MMFDB sample that owns the registered shifted files; choose one from the list or enter its identifier. |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `microtime_shift.apply` | no | Apply micro-time shifts to TTTR files. |
| `microtime_shift.load_metadata` | no | Return routing channels and n_mt for a file. |
| `microtime_shift.identify` | no | Look up a file in the MMFDB object store. |
| `microtime_shift.contract.describe` | no | Return the Micro-time Shifter workflow contract. |

## Source

- Plugin package: `chisurf/plugins/tttr/tttr_microtime_shifter/`
- Manifest: {src}`chisurf/plugins/tttr/tttr_microtime_shifter/manifest.json`
- UI spec: {src}`chisurf/plugins/tttr/tttr_microtime_shifter/gui/sample.view.json`
- UI spec: {src}`chisurf/plugins/tttr/tttr_microtime_shifter/gui/shifter.view.json`
