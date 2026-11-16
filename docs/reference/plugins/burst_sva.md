---
type: Plugin Reference
title: SVA
description: 'Stoichiometry variance analysis: bursts whose stoichiometry changes inside the burst (two molecules, acceptor bleaching), against a quasi-binomial null.'
resource: chisurf/plugins/burst/burst_sva/
tags: [reference, plugins, burst-sva, spectroscopy, single-molecule]
anchor: plugin-burst_sva
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-burst_sva)=
# SVA

Stoichiometry variance analysis: bursts whose stoichiometry changes inside the burst (two molecules, acceptor bleaching), against a quasi-binomial null.

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `burst_sva` |
| Menu path | not in the menus (opened from a hub or another tool); display name Spectroscopy → Single-Molecule → **SVA** |
| Categories | Spectroscopy, Single-Molecule |
| Version | 1.0.0 |
| Surfaces | cli, emtk |
| State namespace | `burst_sva` |

## Parameters

This plugin's window is an EMTK app without declarative parameter sections: its controls are described in the plugin's guide. Any fit/model parameter it edits is defined in the [parameter glossary](../parameters.md).

## Source

- Plugin package: `chisurf/plugins/burst/burst_sva/`
- Manifest: {src}`chisurf/plugins/burst/burst_sva/manifest.json`
