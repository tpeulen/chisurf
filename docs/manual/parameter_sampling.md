---
type: Manual Page
title: Parameter sampling
description: Optimisation returns the best parameter values.
tags: [manual, sampling, parameter]
---

# Parameter sampling

```{seealso}
What an error bar from sampling actually means, which sampler suits which
posterior, and how to tell a converged run from a stuck one:
{ref}`concept-parameter-uncertainty` and
{doc}`/guides/39_parameter_uncertainty`.

```

Optimisation returns the *best* parameter values. Sampling returns the
**distribution** of values compatible with the data, which is what an
uncertainty is — and, unlike the curvature at the optimum, it shows the
correlations between parameters and survives a posterior that is not a
paraboloid.

Sampling is started with the **Sample…** button beside **Fit** in the **Fit**
section of the **Analysis** dock; **Settings…** beside it holds the sampler, the
chain length and format.

```{figure} figures/manual_sampling.png
:width: 100%

**A sampled lifetime fit.** **Sample…** (**Fit** section, left) samples the free
parameters and writes the chains to an output folder. The fit window then shows
them: here the *Chain diagnostics* page, whose rank plot of the lifetime `t0`
compares the four runs (flat = converged) and says whether the chains cover the
same distribution; *Posterior graph* and *What-if* show the correlations. The
chains can also be opened in ndX (*Tools → Views → ndX*) to look at the
distributions and their correlations.
```

Defaults for the number of steps, the number of independent runs and the chain
format live in the `optimization.sampling` section of the {doc}`settings file </reference/settings>`.

## From the console

```python
uid = api.list_fits()[0]["uid"]
job = api.start_sampling("/output/directory", fit_uid=uid, n_steps=1000, n_runs=4, method="blocked")
api.sampling_status(job["job_id"])     # status, progress, then converged, warnings, diagnostics
```

A time-stamped sub-directory of the output directory gets the chains, a `diagnostics.json` and the project.
`diagnostics` holds mean, standard deviation, quantiles, effective sample size, split R-hat and
autocorrelation time of every parameter. **Read the warnings before the numbers**: a chain that has not
converged still gives a confident-looking standard deviation.

In a script without the window, {src}`sample_fit <chisurf/core/fitting/fit.py#sample_fit>` does the same for
a fit object and returns the report. It uses the sampler chosen in the settings (`blocked` when never
changed) unless you name a method:

```python
from chisurf.core.fitting.fit import sample_fit

report = sample_fit(fit, "/output/directory", method="blocked", steps=1000, n_runs=4)
```

The sampler is chosen with `method`:

| `method` | When to use it |
| --- | --- |
| `ensemble` | An affine-invariant ensemble whose walkers take their scale from each other. It needs no prior knowledge of the posterior: the fallback when nothing is known about it. |
| `slice` | The same ensemble idea without an accept/reject step: every walker moves every step, at the cost of several model evaluations per step. |
| `blocked` | The default of the program. Proposes from a per-block covariance seeded by the curvature at the optimum; good for *correlated* parameters. Fit first. |
| `de` | Proposes from the differences within a population of chains: no gradient, no covariance, and so it cannot be misled by a covariance taken at the wrong point. Strong on curved posteriors started away from the optimum. |
| `collapsed` | For a **linked global fit**: each data set's private parameters are integrated out analytically and only the shared parameters are sampled. |
| `mcmc` | The historical diagonal random walk, kept for reproducing old analyses. |

Other useful arguments: `steps` and `thin` (chain length and thinning),
`n_runs` (independent runs, which is what makes the R-hat diagnostic
meaningful), `chi2max` (reject moves above a score), and `chain_format` —
`er4`, tab-separated text that any tool reads, or `hdf5`, about a quarter of
the size, which is what a long run needs. Both open in ndX.

```{note}
For a trustworthy analysis the sampling has to be *complete*. A
high-dimensional or strongly correlated model needs more steps than the
default, and the diagnostics — not the appearance of the histogram — are how
you know whether it got there.

```
