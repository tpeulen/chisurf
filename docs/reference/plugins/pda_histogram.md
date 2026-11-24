---
type: Plugin Reference
title: PDA histograms
description: 'Build PDA S1S2 histograms for fitting from photon streams and exported Burst IDs: colours, detectors, segmentation (burst search or time bins), photon-number window and time windows are set here, each time window becomes a dataset of the PDA experiment.'
resource: chisurf/plugins/burst/pda_histogram/
tags: [reference, plugins, pda-histogram, spectroscopy, single-molecule]
anchor: plugin-pda_histogram
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-pda_histogram)=
# PDA histograms

Build PDA S1S2 histograms for fitting from photon streams and exported Burst IDs: colours, detectors, segmentation (burst search or time bins), photon-number window and time windows are set here, each time window becomes a dataset of the PDA experiment.

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `pda_histogram` |
| Menu path | Spectroscopy → Single-Molecule → **PDA histograms** |
| Categories | Spectroscopy, Single-Molecule |
| Version | 1.0.0 |
| Surfaces | emtk |
| State namespace | `pda_histogram` |

## Parameters

This plugin's window is an EMTK app without declarative parameter sections: its controls are described in the plugin's guide. Any fit/model parameter it edits is defined in the [parameter glossary](../parameters.md).

## Source

- Plugin package: `chisurf/plugins/burst/pda_histogram/`
- Manifest: {src}`chisurf/plugins/burst/pda_histogram/manifest.json`
