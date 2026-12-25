---
type: Manual Page
title: Model scores
description: Chi-square, reduced chi-square and how to read them.
tags: [manual, fitting, model, scores]
---

# Model scores

Fitting and sampling need one number that says how well the model describes the data. By default it is

$$
\chi^2 = \sum_i \left(\frac{d_i - m_i}{\sigma_i}\right)^2 ,
$$

with the data $d_i$, the model $m_i$ and the noise $\sigma_i$ of each point in the fit range. The fit
window shows the reduced value $\chi^2_r = \chi^2 / (n - p)$ for $n$ points and $p$ free parameters.

- $\chi^2_r \approx 1$: the model describes the data within their noise.
- well above 1: it does not, or the noise is underestimated.
- well below 1: the noise is usually overestimated.

Always look at the weighted residuals too. They must scatter around zero without structure.

For decays with few counts use the Poisson deviance instead of $\chi^2$: {doc}`/concepts/fitting_objectives`.

## From the console

```python
fit = api.list_fits(statistics=True)[0]
fit["chi2r"]           # reached by the last run, None before the first one
fit["chi2r_current"]   # of the parameters as they are now
```
