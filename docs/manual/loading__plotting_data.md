---
type: Manual Page
title: Loading the photon files
description: Add photon files to the FCS tool and choose the optional steps.
tags: [manual, photons, loading, plotting, data]
---

# Loading the photon files

The **FCS** tool takes its photon files from the **Datasets** workspace. Drop the files on the ChiSurf
window (or use **Add data…**). In step **2. Files & Steps** the **Input** section lists the photon
streams of the workspace: select the ones to correlate and press **Use selected**. They appear under
**Files to correlate**. **Load example** at the top left of the tool adds a simulated measurement
instead.

Ticked files are processed; **All** and **None** tick or untick every file. **Remove** and **Clear**
take the highlighted or all files out of the list. No file is deleted.

The file type belongs to the detector set-up of step 1. Left empty, it is recognised from each file.

Under **Steps** choose the optional ones: *Photon / Burst Filter* ({doc}`photon_filter`) and *FCS
Merger* ({doc}`correlation_merging`). An unticked step is skipped.
