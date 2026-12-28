---
type: Manual Page
title: 'Correlator: overview'
description: The five steps of the FCS tool, from photon files to a merged correlation curve.
tags: [manual, plugins, photons, correlation]
---

# Correlator: overview

The **FCS** tool turns photon files into correlation curves. Open it with **Spectroscopy → Correlation →
FCS**. The rail on the left lists the steps; **Back**, **Next** and **Run remaining** at the bottom walk
them. **Load example** at the top left adds a simulated measurement whose answer is known.

```{figure} figures/fcs_hub_files.png
:width: 100%

Step 2 with the tool's simulated example.
```

1. **Channel Definitions**: the detectors and the pairs of channels to correlate.
2. **Files & Steps**: the photon files, and which of the optional steps run
   ({doc}`loading__plotting_data`).
3. **Photon / Burst Filter** (optional): removes photons you do not want, such as those of an aggregate
   ({doc}`photon_filter`).
4. **Correlator**: splits the measurement into pieces and correlates each, if you like with a micro-time
   filter ({doc}`correlator`).
5. **FCS Merger** (optional): drops bad pieces and averages the rest into one curve with uncertainties
   ({doc}`correlation_merging`).

The photons are processed by [tttrlib](https://github.com/fluorescence-tools/tttrlib).
