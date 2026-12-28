---
type: Plugin Reference
title: Burst Browser
description: Inspect burstwise analysis tables and plots.
resource: chisurf/plugins/burst/burst_browser/
tags: [reference, plugins, burst-browser, spectroscopy, single-molecule]
anchor: plugin-burst_browser
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-burst_browser)=
# Burst Browser

**In ChiSurf:** [Open the tool](chisurf:tool/burst_browser) · [load the example](chisurf:example/burst_browser) · [guided tour](chisurf:guide/burst_browser)

Look at the bursts of one run as a table and as histograms, keep the bursts inside a range of *E*, *S* and size, and write them to a file.

## What goes in

A burst run of the Datasets, picked in the **Input** section: the result of Burst Selection, with the values other steps have added to it (lifetimes, 2CDE, H2MM). [Load example](chisurf:example/burst_browser) makes a run of simulated bursts at two FRET levels.

## Steps

1. Pick a run in the [Input section](chisurf:tool/burst_browser#workspace_input_rows) and press **Use selected**.
2. Choose the [Detector](chisurf:tool/burst_browser#detector) the columns refer to. **All** takes the columns of the whole burst.
3. Choose the [Histogram column](chisurf:tool/burst_browser#hist_column).
4. Set the gates: [E Range](chisurf:tool/burst_browser#e_range), **S Range** and **Photon Size Range**. A [region preset](chisurf:tool/burst_browser#region_presets) sets the *E* gate in one press. With *E* or *S* in the histogram, drag the edges of the shaded band.
5. Press [Export gated bursts](chisurf:tool/burst_browser#export_gated) to write the bursts that pass as CSV, or **Export selected bursts** for the rows you clicked.

## Results

- **Bursts table**: one row per burst that passes every gate.
- **Histogram**: the chosen column of these bursts. With **Use table selection for hist**, only the rows you clicked.
- The line below the gates counts the bursts that pass.

*E* is the FRET efficiency and *S* the stoichiometry of the run. In *S*, donor-only bursts lie near 1, acceptor-only bursts near 0 and doubly labelled bursts between them. These bursts are what the gates are for: remove donor-only and acceptor-only bursts before you read a FRET population.

## Problems

- *S Range (not available)*: the run has no acceptor excitation, so *S* cannot be computed.
- *E* and *S* are uncorrected unless Accurate FRET has written corrected values to the run. Do not turn uncorrected values into distances.
- A gate changes nothing in the run. To use a selection in the next analysis, export it, or gate in [ndX](chisurf:tool/ndxplorer).

## Learn more

- Introduction: [Introduction to single-molecule burst analysis](/getting_started/intro_bursts.md)
- Theory: [Single-molecule FRET: burst analysis (E, S, corrections)](/concepts/smfret_bursts.md)
- Guide: [Multi-parameter E–S histograms and correction factors](/guides/14_multiparameter_es.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `burst_browser` |
| Menu path | not in the menus (opened from a hub or another tool); display name Spectroscopy → Single-Molecule → **Burst Browser** |
| Categories | Spectroscopy, Single-Molecule |
| Version | 1.0.0 |
| Surfaces | emtk |
| State namespace | `burst_browser` |

## Parameters

This plugin's window is an EMTK app without declarative parameter sections: its controls are described in the plugin's guide. Any fit/model parameter it edits is defined in the [parameter glossary](../parameters.md).

## Source

- Plugin package: `chisurf/plugins/burst/burst_browser/`
- Manifest: {src}`chisurf/plugins/burst/burst_browser/manifest.json`
- UI spec: {src}`chisurf/plugins/burst/burst_browser/gui/burst_browser.view.json`
- UI spec: {src}`chisurf/plugins/burst/burst_browser/gui/burst_table.view.json`
