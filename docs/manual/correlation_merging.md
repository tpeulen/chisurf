---
type: Manual Page
title: Correlation merging
description: Look at the correlation curves of the pieces, drop the bad ones and average the rest.
tags: [manual, correlation, merging]
---

# Correlation merging

Step **5. FCS Merger** averages the curves of the pieces into one curve with uncertainties. Look at them first and leave out those disturbed by an aggregate or by bleaching.
Keep at least five pieces: a fit of the merged curve then takes the errors of its parameters from the scatter of the pieces, and says so under its result ({ref}`concept-fcs-parameter-errors`).

```{figure} figures/fcs_merger_step.png
:width: 100%

**Selecting and merging correlation curves** (step *5. FCS Merger* of the
**FCS** tool, on the six pieces of the example). The table lists the curve of every piece
with the count rate of both correlation channels (**Rate A (kHz)**, **Rate B (kHz)**) and its
**Duration (s)**; **Use** decides whether it enters the merge. The curves are drawn
top right, their merge (*Merge of 6*) below it.
```

Click on **Use** or double-click a row to leave a piece out; the Delete key takes the selected row
out of the list. **💾 Save** writes the merge to the file named in **Target**, at the start `cr5.cor`
beside the data (a Seidel Kristine `.cor` file), and the settings used to `cr5.cor.json` beside it.
**🚀 Add to ChiSurf** saves it and loads it as an FCS dataset for fitting.

Curves you already have are merged in the same table: select them in **Datasets**, right-click and
choose **Open in… → FCS-Merger** ({doc}`/guides/75_fcs_toolbox`).
