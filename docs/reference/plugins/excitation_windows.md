---
type: Plugin Reference
title: Excitation Windows
description: Detect the PIE pulses (micro time) or µs-ALEX alternation (macro time) of a measurement, propose prompt/delayed windows, and check a setup's windows against the data.
resource: chisurf/plugins/core/excitation_windows/
tags: [reference, plugins, excitation-windows, setup, tttr]
anchor: plugin-excitation_windows
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-excitation_windows)=
# Excitation Windows

**In ChiSurf:** [File → Setup → Excitation Windows](chisurf:tool/excitation_windows) · [load the example](chisurf:example/excitation_windows) · [guided tour](chisurf:guide/excitation_windows)

Find the laser pulses in a measurement, get the excitation windows that a PIE or µs-ALEX analysis needs, and check whether the windows of a detector setup fit the data.

## Steps

1. Pick a **Measurement**, or press [Load example](chisurf:example/excitation_windows). If you want to check a setup, pick it under [Setup to check](chisurf:tool/excitation_windows#setup_input).
2. Press **Detect**.
3. Compare the [detected windows with those of the setup](chisurf:tool/excitation_windows#window_rows) in the plot and in the table.
4. Press [Use detected windows](chisurf:tool/excitation_windows#accept) to save the setup with them, or **Keep current windows**.

## Results

* **PIE / nsALEX** (the lasers alternate within one sync period): every excitation pulse is a
  *rising edge* in the micro-time decays. Two pulses give the windows **prompt** (donor
  excitation) and **delayed** (acceptor excitation); the detectors tell which is which, because
  under the acceptor pulse G|G is dark. More pulses (a sync divider, three lasers)
  get one window per pulse.
* **µs-ALEX** (the lasers alternate over microseconds): the alternation period and phase from the
  macro times; the windows are phases of the period.
* **One pulse** -- a donor-only sample, or not a PIE measurement. Windows cannot be placed from
  it; the tool says so and changes nothing.
* **Unclear** -- too few photons, or a flat micro time (continuous-wave excitation).

## Controls

| Control | What it does |
|---|---|
| **Setup to check** | A detector setup of the workspace. Its windows are converted to the data's channel width (its *Microtime res.*) and checked. |
| **Measurement** | A photon stream of the workspace; drop a TTTR file on ChiSurf to add one. |
| **Detect** | Detects the windows of the picked measurement and checks the setup's. |
| **Load example** | A simulated PIE measurement whose answer is known. |
| **Use detected windows** | Saves the setup with the detected windows into the workspace. |
| **Keep current windows** | Changes nothing. |

## Problems

The check reports:

A window outside the data's channel range, a pulse no window holds, a window boundary inside a
pulse, a window holding two pulses, *prompt* and *delayed* swapped, a window without photons, and
windows defined at another channel width (converted, and said so).

The same check runs in the setup editor (**Auto-detect** under *PIE Windows*), during a run of the
[Acquisition](chisurf:tool/acq) tool, and before burst selection on PIE data.

## Command line

```
csc windows detect run.ptu
csc windows check run.ptu --setup my.setup.json --write fixed.setup.json
```

## Learn more

- Introduction: [Introduction to single-molecule burst analysis](/getting_started/intro_bursts.md)
- Theory: [Excitation windows](/concepts/excitation_windows.md)
- Guide: [Detecting and checking excitation windows](/guides/115_excitation_windows.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `excitation_windows` |
| Menu path | File → Setup → **Excitation Windows** |
| Categories | Setup, TTTR |
| Version | 1.0.0 |
| Surfaces | cli, emtk, services |

## Parameters

This plugin's window is an EMTK app without declarative parameter sections: its controls are described in the plugin's guide. Any fit/model parameter it edits is defined in the [parameter glossary](../parameters.md).

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `excitation_windows.detect` | no | Detect the excitation scheme of a measurement (pie / alex / single / unclear) and propose windows. |
| `excitation_windows.check` | no | Check a setup's windows against a measurement: issues with severity and a proposal. |

## Source

- Plugin package: `chisurf/plugins/core/excitation_windows/`
- Manifest: {src}`chisurf/plugins/core/excitation_windows/manifest.json`
- UI spec: {src}`chisurf/plugins/core/excitation_windows/gui/app.view.json`
