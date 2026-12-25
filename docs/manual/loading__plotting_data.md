---
type: Manual Page
title: Loading the photon files
description: Add photon files to the FCS tool and choose the optional steps.
tags: [manual, photons, loading, plotting, data]
---

# Loading the photon files

In the **FCS** tool, add the photon files in step **2. Files & Steps**: with **Files…**, **Folder…** or
**Database**, or by dropping them on the window. **Load example** adds a simulated measurement.

Ticked files are processed. **Remove** and **Clear** drop the selected or all files.

The file type belongs to the detector set-up of step 1. Left empty, it is recognised from each file.

Under **Steps** choose the optional ones: *Count rate/burst filter* ({doc}`photon_filter`) and *FCS
merger* ({doc}`correlation_merging`). An unticked step is skipped.
