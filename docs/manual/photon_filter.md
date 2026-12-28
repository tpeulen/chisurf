---
type: Manual Page
title: Photon filter
description: Choose the photons that are correlated, by channel, micro-time range, and high or low count rate.
tags: [manual, photons, photon, filter]
---

# Photon filter

Step **3. Photon / Burst Filter** of the **FCS** tool chooses the photons that are correlated. It is there
only while **Photon / Burst Filter** is ticked in step 2.

```{figure} figures/fcs_hub_filter.png
:width: 100%

The filter on the example. The plots show the time between photons and the count rate, for all and for the
selected photons; the line below the settings counts the photons kept.
```

**Channel selection.** *Channels* keeps the listed detector channels (empty: all). *Micro-time range* keeps
micro-time ranges, for example `0:2048;3000:4095`; the end of a range is not in it. This is how one excitation window of a pulsed interleaved
measurement is cut out. Text that is not a list of channels or ranges keeps nothing, and the line below the settings
says what is wrong.

**Macro time interval.** Keeps photons whose time since the previous photon (*dMT*) lies between *Min dMT (ms)* and
*Max dMT (ms)*. Each limit works only while its box (**Use min**, **Use max**) is ticked. At the start only the upper limit is on,
at 1.5 ms.

**Filter.** Works while **Apply the filter** is ticked.

| Mode | What it keeps |
| --- | --- |
| *burst* (default) | Regions of **high** count rate: at least *Min photons* photons, with *Photon window* consecutive photons within *Max dMT*. Use it for single molecules. |
| *count_rate* | Regions of **low** count rate: at most *Min photons* photons within *Max dMT*. Use it to remove aggregates from an FCS measurement. |
| *bocpd*, *kalman*, *cusum* | Regions found by a change-point search in the count rate. |

**Keep the rejected photons** keeps the photons the filter rejects instead. Channel, micro-time and *dMT* still select: to get all
photons between the bursts, untick **Use max**, which otherwise drops those that arrive alone.

```{warning}
The default mode is made for diluted molecules. In a normal FCS measurement with many molecules in the
focus, a burst filter selects fluctuations and distorts the curve. Skip the step, or use *count_rate* with
a limit well above the mean count rate.
```

How a selection changes a correlation curve: {doc}`/guides/16_fret_fcs`.
