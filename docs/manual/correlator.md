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

1. Pick **Detector A:** and **Detector B:**, the logical detectors of step 1, or type detector numbers into
   **Channels A** and **Channels B** (empty: all detectors). The same channel twice gives an
   autocorrelation. **Micro times A** and **Micro times B** restrict each to micro-time windows, for
   example `0:100;200:300`; the end of a range is not in it.
2. Set the lag times: **Bins per cascade** and the number of **Cascades**. Each cascade doubles the width of
   the bins.
3. Set **Splits**, the number of pieces. Each piece must be much longer than the longest lag time you want
   to use.
4. Press **Correlate**.

**FCS Preset:** fills the channels and the lag times from a pair saved in step 1. **Method** chooses how the
curve is computed and normalized: *Laurence* (at the start), *Wahl* or *Felekyan*. **Use the micro times**
correlates with the resolution of the micro time, on the grid set by **Micro-time binning**. The tab
**Lifetime filters** takes lifetime filters from Datasets ({doc}`/guides/17_filtered_fcs`).

The lag time is in ms. The mean of the pieces is added to **Datasets** as `FCS · <file>`, ready to fit. The
pieces go on to step 5 ({doc}`correlation_merging`), where you can leave pieces out before the mean is
saved.
