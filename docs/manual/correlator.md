---
type: Manual Page
title: Correlator
description: Split a measurement into pieces and compute a correlation curve for each.
tags: [manual, photons, correlation]
---

# Correlator

Step **4. Correlator** of the **FCS** tool correlates the selected photons. The measurement is cut into
pieces, and each piece gives one curve. The scatter between the pieces later gives the uncertainty.

```{figure} figures/fcs_correlator_step.png
:width: 100%

The two-channel example, cut into six pieces.
```

1. Pick the two channels **A** and **B** from the channel definitions, or type detector numbers into
   **Channels A** and **Channels B**. The same channel twice gives an autocorrelation. **Micro times A**
   and **Micro times B** restrict each to micro-time windows, for example `0:100;200:300`; the end of a
   range is not in it.
2. Set the lag times: **Bins per cascade** and the number of **Cascades**. Each cascade doubles the width of
   the bins.
3. Set **Splits**, the number of pieces. Each piece must be much longer than the longest lag time you want
   to use.
4. Press **Correlate**.

**Use the micro times** correlates with the resolution of the micro-time, **Method** chooses the algorithm of tttrlib,
**FCS Preset** and **Load filters…** take saved channels and photon filters.

The curves are written to the folder `cr5` beside the data, one file per piece with the settings used.
