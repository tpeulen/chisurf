---
type: Plugin Reference
title: MFD Prepare
description: 'Prepare a burst folder for multiparameter-fluorescence (MFD) analysis: resolve photon sources, verify channel counts, compute mean micro times, and inspect the preparation report.'
resource: chisurf/plugins/burst/mfd_prepare/
tags: [reference, plugins, mfd-prepare, file, data]
anchor: plugin-mfd_prepare
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-mfd_prepare)=
# MFD Prepare

**In ChiSurf:** [File → Data → MFD Prepare](chisurf:tool/mfd_prepare) · [load the example](chisurf:example/mfd_prepare) · [guided tour](chisurf:guide/mfd_prepare)

Check whether a burst analysis can be used for a fit of two-dimensional MFD histograms, and see the reason if not. Nothing is fitted, moved or changed.

## What goes in

A burst run from the [Input section](chisurf:tool/mfd_prepare#workspace_input_rows). [Load example](chisurf:example/mfd_prepare) brings one.

## Steps

1. Pick the run and press **Use selected**.
2. Press [Prepare](chisurf:tool/mfd_prepare#prepare). The photons are read, which takes some seconds.
3. Read the [Detectors](chisurf:tool/mfd_prepare#detector_rows), **Photon sources** and **Folder summary** tables.

## Results

- **count agreement**: the part of the bursts for which the number of photons, counted again with the detector definition, equals the number in the table. **ok** needs 0.98. **UNVERIFIED** means that photons would be counted for the wrong colour; the MFD fit refuses such a detector.
- **photon index**: whether the last photon belongs to the burst (*Last − First + 1* photons) or not (*Last − First*, in old files). Both are recognized and treated correctly.
- **bursts**: the number of bursts, and of the empty rows of the old format that were left out.
- **mean micro time from**: whether it was read from the table or computed from the photons.
- **bursts with no photons**: for each detector.
- **Photon sources**: where the photon file of each measurement was found.

## Problems

- A photon file is missing: put it beside the analysis or read it into ChiSurf, then press **Prepare** again.
- **UNVERIFIED**: the detector definition is not the one the bursts were made with. The definition is taken from the analysis; if it has none, it is guessed from the numbers of photons.
- `R|R` uses the same detector as `R|G` in another micro-time window. If both agree badly, check the excitation windows with [Excitation Windows](chisurf:tool/excitation_windows).

## Learn more

- Introduction: [Introduction to single-molecule burst analysis](/getting_started/intro_bursts.md)
- Theory: [Fitting the 2D MFD histogram](/concepts/mfd_fitting.md)
- Guide: [Checking a burst folder before an MFD fit](/guides/85_mfd_prepare.md)
- Guide: [Fitting an MFD burst histogram](/guides/57_mfd_fitting.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `mfd_prepare` |
| Menu path | File → Data → **MFD Prepare** |
| Categories | File, Data |
| Version | 1.0.0 |
| Surfaces | cli, emtk, services |
| State namespace | `mfd_prepare` |

## Parameters

This plugin's window is an EMTK app without declarative parameter sections: its controls are described in the plugin's guide. Any fit/model parameter it edits is defined in the [parameter glossary](../parameters.md).

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `mfd_prepare.prepare` | yes | Prepare a burst folder for MFD analysis. |
| `mfd_prepare.describe` | no | Return the plugin contract descriptor. |

## Source

- Plugin package: `chisurf/plugins/burst/mfd_prepare/`
- Manifest: {src}`chisurf/plugins/burst/mfd_prepare/manifest.json`
- UI spec: {src}`chisurf/plugins/burst/mfd_prepare/gui/mfd_prepare.view.json`
