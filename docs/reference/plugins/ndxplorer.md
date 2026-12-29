---
type: Plugin Reference
title: ndX
description: Multidimensional fluorescence data analysis and visualization tool. Supports burst analysis, multiparameter fluorescence detection (MFD), FRET calculations, and interactive selection/filtering of burst events for both single-molecule and image spectroscopy data.
resource: chisurf/plugins/ndxplorer/
tags: [reference, plugins, ndxplorer, tools, views]
anchor: plugin-ndxplorer
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-ndxplorer)=
# ndX

**In ChiSurf:** [Tools → Views → ndX](chisurf:tool/ndxplorer) · [load the example](chisurf:example/ndxplorer) · [guided tour](chisurf:guide/ndxplorer)

Show a table of bursts or image pixels as a two-dimensional histogram of any two columns, select populations and pass the selection on.

## What goes in

A burst run or a table of the Datasets, or a file opened in ndX itself: burst folders, tables such as CSV, sampling results. [Load example](chisurf:example/ndxplorer) opens simulated bursts of five populations with known FRET efficiency and stoichiometry.

## Steps

1. Open the data: *Open in… → ndX* on a burst run of the Datasets, or ndX's **File → Import** (**Analysis-Folder** for a burst folder, **Import Text files (\*.csv,\*.dat)** for a table).
2. Choose the [x and y column](chisurf:tool/ndxplorer#x_name). **1D bins** sets the bins of the histogram beside the map, **2D bins** those of the map. **Weight** counts each burst with the value of a third column instead of once.
3. Press [Contrast](chisurf:tool/ndxplorer#auto_contrast) so that weak populations become visible beside strong ones.
4. Drag a rectangle on the [map](chisurf:tool/ndxplorer#map) to select a population. The histograms at the margins then show the selected bursts only.
5. Keep it under [Selection](chisurf:tool/ndxplorer#Selection.fold): **Save…** writes the gates to a file and **Load…** reads them again, **Burst IDs…** writes the numbers of the selected bursts, **Clear** removes every gate. To analyse only these bursts, right-click the map and choose **Send selection to**: FCS, decay, PDA or PCH.

## Results

Each dense spot of the map is a population. Its place is a property of the molecules, its width comes from photon statistics and from real heterogeneity; a stretched or curved shape along a FRET line can mean exchange during the burst. **Overlays** draws such lines, **Equations** adds a column computed from others, **Parameters** holds the constants used by both.

## Problems

- The number of bins decides what you see: with too many bins one population falls into several spots. Repeat with half the bins.
- A gate on one axis also cuts the values of the other. State every gate with the result.
- Compare numbers of bursts only between runs made with the same burst search.

## Learn more

- Introduction: [Introduction to single-molecule burst analysis](/getting_started/intro_bursts.md)
- Theory: [Interactive multidimensional exploration](/concepts/multidimensional_exploration.md)
- Theory: [Density-based clustering](/concepts/density_clustering.md)
- Guide: [Exploring & fitting multidimensional data (ndX)](/guides/46_ndxplorer.md)
- Guide: [Sending a gated burst population to FCS, TCSPC, PDA or PCH](/guides/52_send_bursts_to_analysis.md)
- Guide: [From a selection to a fit: the ndX analysis bridges](/guides/47_ndxplorer_bridges.md)
- Guide: [2-D peak fitting](/guides/26_2d_peak_fitting.md)
- Guide: [FRET-efficiency histogram fitting](/guides/29_fret_histogram_fitting.md)
- Guide: [Selecting and comparing FRET populations](/guides/28_selecting_fret_populations.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `ndxplorer` |
| Menu path | Tools → Views → **ndX** |
| Categories | Tools, Views |
| Version | 1.0.0 |
| Surfaces | cli, emtk |
| State namespace | `ndxplorer` |

## Parameters

This plugin's window is an EMTK app without declarative parameter sections: its controls are described in the plugin's guide. Any fit/model parameter it edits is defined in the [parameter glossary](../parameters.md).

## Source

- Plugin package: `chisurf/plugins/ndxplorer/`
- Manifest: {src}`chisurf/plugins/ndxplorer/manifest.json`
