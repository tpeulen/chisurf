---
type: Plugin Reference
title: Channel Definition
description: Detector Channel and PIE-window definition wizard
resource: chisurf/plugins/core/setup_channel_definition/
tags: [reference, plugins, setup-channel-definition, setup]
anchor: plugin-setup_channel_definition
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-setup_channel_definition)=
# Channel Definition

**In ChiSurf:** [Open the tool](chisurf:tool/setup_channel_definition) · [guided tour](chisurf:guide/setup_channel_definition)

Describe how the photons of an instrument are routed: which routing channels belong to which
detector, which micro-time windows are the PIE excitation windows, how the TTTR files are read,
which TAC linearization tables apply, and what the optical path looks like. A saved **setup**
keeps all of it under one name, so the analysis tools only have to be told which setup to use.

## Steps

1. Read a measurement: [File Type](chisurf:tool/setup_channel_definition#section_detectors) *Auto*, then **Read**. This takes the time resolution from the file.
2. Enter the detectors with their routing channels, for example donor `0, 8` and acceptor `1, 9`. With *Polarization resolved*, the first of a pair is parallel, the second perpendicular.
3. For PIE or ALEX data, find the excitation windows with **Auto-detect**.
4. Look at **Plot**: every detector must have counts, and each window must hold one excitation pulse.
5. [Save](chisurf:tool/setup_channel_definition#save) the setup under a name.

## The Setup row

| Control | What it does |
|---|---|
| **Setup** | Choose a saved setup. Its detectors, PIE windows, reading routine, LUTs and optical setup replace the working definition. *Unsaved* is the working definition with no name. The setup used last is opened when the tool starts. |
| **Save** | Asks for a name and stores the working definition. An existing name is overwritten. |
| **Rename** | Gives the selected saved setup another name; a name already in use asks before it overwrites. |
| **Delete** | Deletes the selected saved setup after asking. The tables keep showing the definition. |
| **Public** | Makes a saved setup visible to every user of the MMFDB when you press Save. Only the owner of a saved setup can change it. |
| **Calibration** | Applies a stored calibration snapshot of the selected setup (G factor, l1, l2) to the detectors. *Latest* leaves the factors as they are. |

## The page: one scroll, four sections

Click a section header to fold it; which sections are open is remembered. Drop a measurement on the
window to read it, a `.json` file to switch to that setups library.

* **TTTR Reading routine**: *File Type* (Auto detects the container; all formats of the reader
  are listed), *Read* (takes the timing from a measurement), *Macrotime res. (ns)*, *Microtime res.
  (ps)*, *Microtime binning* and the read-only *Eff. microtime (ps)*. *Plot* opens the decay of every
  routing channel with the PIE windows and detector gates on top; drag the lines to move them.
* **PIE Windows** (folded at first): the excitation windows in TAC channels, one row each; *Add*
  appends a window. *Auto-detect* finds the excitation pulses in the measurement you read (or one
  picked from the workspace), shows the detected windows against these, and writes them -- with
  the channel width they are in, as *Microtime res.* -- only when you press *Use detected windows*.
  A donor-only measurement shows one pulse and changes nothing. Method:
  [Excitation windows](/concepts/excitation_windows.md).
* **Detectors**: one row per detector with its routing channels, micro-time ranges, G factor, l1,
  l2 and the channel range the G factor is calculated from; *Calc G* calculates it from the loaded
  decays, *Delete* removes the detector, *Add* appends one. *Polarization resolved* says that
  paired routing channels are parallel and perpendicular. Double-click a cell, type, and press
  Enter (or click elsewhere) to change it. Ranges are `start:end`, several separated by `,` or
  `;` (`0:10;20:30`); a reversed range (`20:10`) is swapped.
* **LUT handling (TAC linearization)**: *Apply TAC linearization (LUT) when reading* switches the
  linearization on for every read (adding a LUT switches it on for you). The table lists each
  routing channel with its LUT and a micro-time shift. *Assign LUT...* assigns a file to the
  selected channel, *Configure LUTs...* computes, exports or removes one, *Adjust shifts...*
  aligns the channels on the decay.

*Optical Setup...* at the bottom right opens the light-path editor for lasers, filters,
fluorophores and detectors.

## Units of the micro-time ranges

PIE windows (*Start*, *End*) and detector *Micro-time ranges* are in **raw micro-time channels** of
the TTTR file, the same units as the plot. They are not divided by the micro-time binning. A range
such as 0:256 on data that spans 0:4095 selects almost no photons.

## Problems

- A tool finds no photons: the routing channels of the setup are not those of the file. See which ones it has in the [Photon Table](chisurf:tool/photon_table).
- *E* is above 0.5 for a donor-only sample: donor and acceptor are exchanged.
- **Public** cannot be changed: the setup belongs to somebody else. Save it under a new name.

## Learn more

- Introduction: [Introduction to single-molecule burst analysis](/getting_started/intro_bursts.md)
- Theory: [Detector setups: routing, windows, timing and calibration](/concepts/detector_setup.md)
- Guide: [Detector setup: channels, PIE windows, timing and LUTs](/guides/87_channel_definition.md)
- Guide: [TAC linearization: microtime LUTs](/guides/37_tttr_microtime_lut.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `setup_channel_definition` |
| Menu path | not in the menus (opened from a hub or another tool); display name Setup → **Channel Definition** |
| Categories | Setup |
| Version | 1.0.0 |
| Surfaces | emtk |

## Parameters

This plugin's window is an EMTK app without declarative parameter sections: its controls are described in the plugin's guide. Any fit/model parameter it edits is defined in the [parameter glossary](../parameters.md).

## Source

- Plugin package: `chisurf/plugins/core/setup_channel_definition/`
- Manifest: {src}`chisurf/plugins/core/setup_channel_definition/manifest.json`
- UI spec: {src}`chisurf/plugins/core/setup_channel_definition/gui/app.view.json`
