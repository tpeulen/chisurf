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
FCS hub, on the six subsets of the example). The table lists every subset's curve
with the count rate of both correlation channels (**Rate A (kHz)**, **Rate B (kHz)**) and its
**Duration (s)**; **Use** decides whether it enters the merge. The curves are drawn
top right, their merge (*Merge of 6*) below it.
```

Untick **Use** -- or double-click a row -- to leave a subset out (an aggregate,
a bleaching event); **Delete** removes it from the list. The merge is written
to **Target** (by default the `cr5` folder's name, as a Seidel Kristine `.cor`
file) with **💾 Save**; **🚀 Add to ChiSurf** saves it and loads it as an FCS
dataset for fitting. **📂 Open folder…** merges any folder of correlation
curves, not only the ones this pipeline just computed.
