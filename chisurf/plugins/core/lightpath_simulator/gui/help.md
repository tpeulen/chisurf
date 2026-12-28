# Light Path Simulator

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

- Introduction: [Introduction to simulation](docs/getting_started/intro_simulation.md)
- Theory: [Accurate FRET: correction factors, FRET lines, and where they come from](docs/concepts/accurate_fret.md)
- Guide: [Light path simulator: crosstalk and R0 of an optical setup](docs/guides/104_lightpath_simulator.md)
- Literature: [Light path crosstalk and R0](okf/usecases/lightpath-crosstalk-r0.md)
