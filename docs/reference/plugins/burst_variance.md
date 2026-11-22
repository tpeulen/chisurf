---
type: Plugin Reference
title: Burst Variance
description: 'Burst variance analysis: FRET (BVA) and stoichiometry (SVA) variance of every burst on one slicing engine, with SD(Proximity Ratio), BVA Class, SD(Sapp) and SVA Class stored beside the bursts.'
resource: chisurf/plugins/burst/burst_variance/
tags: [reference, plugins, burst-variance, spectroscopy, single-molecule]
anchor: plugin-burst_variance
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-burst_variance)=
# Burst Variance

Burst variance analysis: FRET (BVA) and stoichiometry (SVA) variance of every burst on one slicing engine, with SD(Proximity Ratio), BVA Class, SD(Sapp) and SVA Class stored beside the bursts.

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `burst_variance` |
| Menu path | Spectroscopy → Single-Molecule → **Burst Variance** |
| Categories | Spectroscopy, Single-Molecule |
| Version | 1.0.0 |
| Surfaces | cli, emtk |
| State namespace | `burst_variance` |

## Parameters

This plugin's window is an EMTK app without declarative parameter sections: its controls are described in the plugin's guide. Any fit/model parameter it edits is defined in the [parameter glossary](../parameters.md).

## Theory and workflow

- **Theory** — [Burst variance analysis: one engine for BVA and SVA](/concepts/burst_variance.md)
- **Workflow** — [Burst variance: BVA and SVA in one tool](/guides/119_burst_variance.md)

## Source

- Plugin package: `chisurf/plugins/burst/burst_variance/`
- Manifest: {src}`chisurf/plugins/burst/burst_variance/manifest.json`
