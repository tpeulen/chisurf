---
type: Guide
title: Distance distribution from a DEER trace
description: Read a four-pulse DEER (PELDOR) trace, fit it with a Gaussian model and with a model-free inversion, and compare the distance distributions; with a simulated trace whose answer is known.
tags: [guides, deer, epr, distances]
---

# Distance distribution from a DEER trace

:::{admonition} Theory
:class: seealso
The signal, the background, the four models and what limits them are in
{ref}`concept-deer`; the parameters as the program shows them in
{ref}`concept-deer-summary`.
:::

:::{admonition} At a glance
:class: tip
**Aim.** Get the distribution of distances $P(r)$ between two spin labels from a DEER trace, with
a model and without one.

**Data.** One DEER trace: a Bruker pair of `.DSC` and `.DTA` files, or a text file with the
columns time, real part and, if there, imaginary part. Without one: the simulated trace of step 1.

**Time.** About 15 minutes.

**Result.** Mean and width of $P(r)$, the modulation depth and the background rate. The numbers
of the simulated trace are in [Check your result](#check-your-result).
:::

## Steps

1. **Make the example trace** (skip this with a trace of your own). The script computes the trace
   of a Gaussian distribution at 40 Å with a standard deviation of 3 Å, a modulation depth of
   0.35 and a background rate of 0.08 µs⁻¹, 3 µs long in steps of 8 ns, and adds noise of 0.005:

   ```python
   import numpy as np
   from chisurf.core.models.deer import kernel

   t = np.arange(-0.1, 3.0001, 0.008)                    # time in µs
   r = np.linspace(10.0, 100.0, 2000)                    # distance in Å
   p = kernel.dd_gauss(r, 40.0, 3.0)                     # centre and standard deviation in Å
   v = kernel.deer_signal(t, r, p, 0.35, "hom3d", 0.08, 3.0, 1.0)
   v += np.random.default_rng(20261228).normal(0.0, 0.005, v.size)
   np.savetxt("deer_example.csv", np.c_[t, v], header="t [us], V", delimiter=",")
   ```

2. **Read the trace.** In the **Read data** dock choose **Experiment** *DEER*. The reader is
   *DEER (BES3T/CSV)*. Press **Add data…** and pick the file. The reader sets the zero time,
   normalises the trace and estimates the noise ({ref}`concept-deer`, *Reading a trace*). The
   trace is now in the **Datasets** dock.
3. **Fit a model.** Click the trace in the **Datasets** dock, choose the **Model**
   `DEER Gaussian(s)` and press **Add fit**. In the fit window press **Fit**. Read `r_1[Å]`,
   `σ_1[Å]`, `λ`, `k[µs^-1]` and χ²ᵣ.
4. **Fit without a model.** Add a second fit of the same trace with
   `DEER model-free (Tikhonov)` and leave `α` at 0, so that the program chooses it. Press
   **Fit**. The tab **L-Curve** shows the values of $\alpha$ that were tried, the tab
   **P(r) 95% CI** the distribution with its band.
5. **Compare.** If the model reaches the χ²ᵣ of the model-free fit and both distributions have
   the same mean, the trace does not ask for more than the model. A model-free distribution is
   broader than the true one: 3.6 Å and 3.9 Å below, for a true 3 Å.

## Check your result

For the trace of step 1 the reader finds a noise of 0.0046, and the fits give:

| Model | Result | χ²ᵣ |
|---|---|---|
| `DEER Gaussian(s)` | `r_1[Å]` = 40.08, `σ_1[Å]` = 3.06, `λ` = 0.351, `k[µs^-1]` = 0.080 | 1.14 |
| `DEER Rice` | `ν[Å]` = 39.85, `σ[Å]` = 3.07 (a mean of 40.08 Å) | 1.14 |
| `DEER model-free (Tikhonov)` | mean 40.03 Å, standard deviation 3.6 Å | 1.11 |
| `DEER model-free (MaxEnt)` | mean 39.95 Å, standard deviation 3.9 Å | 1.11 |

The simulated values are 40 Å, 3 Å, 0.35 and 0.08 µs⁻¹. At the maximum of $P(r)$ the 95 % band
of the Gaussian model is ±2 % wide.

## With your own trace

- A trace must be long enough for the distance. A trace of the length $t_\text{max}$ determines
  the mean up to $37\,(t_\text{max}/\text{µs})^{1/3}$ Å and the width up to
  $30\,(t_\text{max}/\text{µs})^{1/3}$ Å {cite}`schiemann2021`: 54 Å and 43 Å for 3 µs.
- The background is a parameter of the fit. The box **Background** offers the **Model** *hom3d*
  (an exponential decay) and *strexp* (a stretched exponential with the dimension `d`).
- Report the modulation depth, the background and the 95 % band with the distribution
  {cite}`schiemann2021`.

## See also

- {ref}`concept-deer`, {ref}`concept-maximum-entropy`, {ref}`concept-parameter-uncertainty`.
- The same question asked of a fluorescence decay: {doc}`03_polymer_distance_distributions`.
- The models of every experiment: {doc}`/manual/fit_models`.
