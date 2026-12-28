---
type: Manual Page
title: Model scoring range
description: Choose which channels of a curve count for the score.
tags: [manual, model, scoring, range]
---

# Model scoring range

Only the points inside the fit range count for the score. Set it in one of three ways:

- **First point** and **Last point** (indices of the data points, counted from 0) in the **Fit** section of the **Analysis** dock,
- drag the edges of the shaded region in the *Fit* plot,
- **Auto range**, which picks the range from the data.

**Last point** is the end of the range: the index after the last data point that is
used. The point at this index itself is not used. With **First point** 61 and **Last
point** 649 the points 61 to 648 count, which are 588 points.

```{figure} figures/manual_scoring_range.png
:width: 100%

**First point** and **Last point** (left) and the shaded region of the plot (right) follow each other. The box in the
plot reports the range and the resulting χ²ᵣ.
```

From the console:

```python
uid = api.list_fits()[0]["uid"]
api.set_fit_range(61, 649, fit_uid=uid)
```
