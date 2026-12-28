---
type: Plugin Reference
title: Light Path Simulator
description: Optical light path simulator to calculate crosstalk and R0 overlap integrals.
resource: chisurf/plugins/core/lightpath_simulator/
tags: [reference, plugins, lightpath-simulator, tools, calculators]
anchor: plugin-lightpath_simulator
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-lightpath_simulator)=
# Light Path Simulator

**In ChiSurf:** [Tools → Calculators → Light Path Simulator](chisurf:tool/lightpath_simulator) · [guided tour](chisurf:guide/lightpath_simulator)

Follow the light of your microscope from the laser through the sample and the filters to the detectors, to choose filters and dyes and to estimate crosstalk before you measure. The tool reports the detected signal of every fluorophore, the crosstalk between laser lines, dyes and detector channels, and the Förster
radius of every donor and acceptor pair. The spectra come from the spectra of the database.

## Steps

1. In **Easy Mode**, choose lasers, dichroics, filters, detectors and dyes, or build the path as a graph under **Optical Path**.
2. Press **Calculate Emission Intensity**.
3. Read the tables under **Emission Probability**.

## Windows

* **Optical Path**: the graph. Drag nodes, drag from a pin to connect, scroll to zoom, right-click a node (rename, duplicate,
  delete) or the background (add a component, arrange, fit). The toolbar above it saves and loads graphs.
* **Optical Components**: the list of components to add, Reset to Default, the graph view buttons, the backend settings and a
  numeric form to connect two ports.
* **Easy Mode**: the same path as a form, in four sections: Optical components (lasers, excitation dichroic, emission
  splitters), Detectors (bandpass and quantum efficiency of each), Fluorophores and Simulation (κ², n, Auto recalculate,
  Simulate optical setup and the Förster radius and crosstalk matrices). Editing a value changes the graph's nodes; adding or
  removing a splitter, detector or bandpass, or choosing a template from the list, rebuilds the path. κ² and n are kept as
  your FRET settings, and every simulation keeps its configuration as the default light path of the PDA models.
* **Emission Probability**: Calculate Emission Intensity and the result tables.

## Results

With Auto update on (Backend), every edit queues a new simulation. Stop appears while a
backend call runs. The tables are Signals (detected intensity per laser, detector and dye), Excitation, Emission, Detected and
the Förster radius.

## Files

Save Graph and Load Graph use JSON files (a dropped `.json` file loads too). Save Preset stores the graph under a name for Easy
Mode. Save to MMFDB and Load from MMFDB keep simulations in the database. Export Instrument writes the simulated instrument
setting once a simulation exists.

## Learn more

- Introduction: [Introduction to simulation](/getting_started/intro_simulation.md)
- Theory: [Accurate FRET: correction factors, FRET lines, and where they come from](/concepts/accurate_fret.md)
- Guide: [Light path simulator: crosstalk and R0 of an optical setup](/guides/104_lightpath_simulator.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `lightpath_simulator` |
| Menu path | Tools → Calculators → **Light Path Simulator** |
| Categories | Tools, Calculators |
| Version | 1.0.0 |
| Surfaces | cli, emtk, services |
| State namespace | `lightpath_simulator` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Graph view

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Show minimap | `show_minimap` | bool |  |  | Show a small overview of the graph for navigating a large optical network. |

### Backend

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Spectra database | `db_path` | str |  |  | Path of the MMFDB spectra database; empty uses the configured database. |

### MMFDB

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Name | `operation_name` | str |  |  | Name stored with the simulation and its MMFDB artifacts when you press Save to MMFDB. |

### Connections

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| From | `source_node` | choice |  | choices: `node_options` | The node producing the optical spectrum or scalar parameter. |
| Out port | `source_port` | int |  | 0 … 99 | Zero-based output-port index on the source node. |
| To | `target_node` | choice |  | choices: `node_options` | The node that consumes the selected source output. |
| In port | `target_port` | int |  | 0 … 99 | Zero-based input-port index on the target node. |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `lightpath.simulate` | no | Run a light-path simulation for a JSON graph. |
| `lightpath.save` | no | Persist a light-path graph and simulated outputs as MMFDB artifacts. |
| `lightpath.list` | no | List saved light-path simulations from MMFDB. |
| `lightpath.get` | no | Load one saved light-path simulation from MMFDB. |
| `lightpath.get_probes_info` | no | Return probe metadata used by the light-path simulator palette. |
| `lightpath.contract.describe` | no | Return the light-path simulator workflow contract. |

## Source

- Plugin package: `chisurf/plugins/core/lightpath_simulator/`
- Manifest: {src}`chisurf/plugins/core/lightpath_simulator/manifest.json`
- UI spec: {src}`chisurf/plugins/core/lightpath_simulator/gui/lightpath.view.json`
