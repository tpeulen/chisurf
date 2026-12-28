---
type: Manual Page
title: Creating fits
description: Combine a dataset with a model in the Datasets dock, or from the console.
tags: [manual, fitting, creating, fits]
---

# Creating fits

A **fit** is a dataset together with a model. You make it in the **Datasets** dock:

1. Click a dataset in the upper list. Hold Shift or Ctrl to select several of one kind.
2. Choose the **Model** below the list.
3. Press **Add fit**. The fit gets its own window and a row in the lower list. With several datasets
   selected, each gets a fit.

```{figure} figures/main_datasets_fits.png
:width: 100%

The **Datasets** dock: the four datasets of the IBH sample in the upper list, two fits in the lower
one, **Model** and **Add fit** below both. The fit windows are on the right.
```

A dataset group gives one fit with a member for each dataset. Click a row of the fit list to bring its
window to the front.

## From the console

```python
api.add_fit([1], model_name="Lifetime")        # indices of the dataset list; 0 is the Global Dataset
[(f["index"], f["name"]) for f in api.list_fits()]
```

`model_name` is the name shown in the selector. The answer of `add_fit` holds the fit's `uid`, which
every other call accepts as `fit_uid`.
