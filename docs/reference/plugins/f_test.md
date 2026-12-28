---
type: Plugin Reference
title: F-Test
description: 'F-test calculator: compare two nested model fits (confidence <-> chi2 threshold) and compute the chi2-max upper limit of a single fit at a confidence level. Declarative AutoForm view; values load from open fits.'
resource: chisurf/plugins/core/f_test/
tags: [reference, plugins, f-test, tools, calculators, statistics]
anchor: plugin-f_test
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-f_test)=
# F-Test

**In ChiSurf:** [Tools → Calculators → F-Test](chisurf:tool/f_test) · [load the example](chisurf:example/f_test) · [guided tour](chisurf:guide/f_test)

Decide whether a model with more parameters fits significantly better, and how far χ² may rise above its minimum before a value of a parameter is excluded.

## What goes in

The reduced χ² (χ²ᵣ) of two fits of the same data and their degrees of freedom ν, the number of points minus the number of free parameters. **From fit** takes both from an open fit. [Load example](chisurf:example/f_test) enters a case whose answer is known.

## Steps

**Compare two models**

1. Load the simpler fit as model 1 and the one with more parameters as model 2.
2. Read the [Confidence level](chisurf:tool/f_test#conf_level).
3. Or enter a confidence level: [χ²(2)](chisurf:tool/f_test#chi2_2) then shows the value that the second model has to reach.

**Limit for the error of a parameter**

1. Enter the χ² of the minimum, ν and the number of [Parameters](chisurf:tool/f_test#npars) that are varied together. For the interval of one parameter this is 1.
2. Read [χ² max](chisurf:tool/f_test#chi2_max).

## Results

- **Confidence level** is the probability with which a ratio χ²ᵣ(1) / χ²ᵣ(2) as large as this one would not arise from noise alone (F distribution with ν₁ and ν₂). Above about 0.95 the additional parameters are justified; 0.5 means that neither model is preferred.
- **χ² max** = χ² min · (1 + p/ν · F(p, ν; confidence level)). Values of the parameter with a smaller χ² are inside the confidence interval.

This test treats the two χ² as independent, which they are not for two fits of the same data. It is therefore cautious: a real improvement can be missed. For two nested models the sharper test is F = ((χ²₁ − χ²₂) / (ν₁ − ν₂)) / (χ²₂ / ν₂), compared with F(ν₁ − ν₂, ν₂), where χ² is not reduced.

## Problems

- χ²ᵣ of the better model is far from 1: the model is wrong or the noise is not that of counting. No test on χ² is valid then.
- The models must be nested (the simple one is a special case of the other) and fitted to the same range with the same weights.
- A lifetime at its limit or an amplitude near zero is not a resolved component, whatever the confidence level says.

## Learn more

- Theory: [Parameter uncertainty: priors, posteriors and sampling](/concepts/parameter_uncertainty.md)
- Theory: [Fitting objectives: which statistic a fit minimises](/concepts/fitting_objectives.md)
- Guide: [Model comparison and batch fits](/guides/78_model_comparison_and_batch.md)
- Manual: [Model scores](/manual/model_scores.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `f_test` |
| Menu path | Tools → Calculators → **F-Test** |
| Categories | Tools, Calculators, Statistics |
| Version | 2.0.0 |
| Surfaces | emtk |
| State namespace | `f_test` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### F-test — compare two nested models

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| χ²(1) | `chi2_1` | float |  | 0.0 … 1000000.0 (step 0.001) | Reduced χ² of the first (simpler) model. |
| n₁ | `n1` | int |  | 1 … 1000000 (step 1) | Degrees of freedom of the first model. |
| χ²(2) | `chi2_2` | float |  | 0.0 … 1000000.0 (step 0.001) | Reduced χ² of the second (more complex) model; recomputed when the confidence changes. |
| n₂ | `n2` | int |  | 1 … 1000000 (step 1) | Degrees of freedom of the second model (points minus free parameters). |
| Confidence level | `conf_level` | float |  | 0.0 … 1.0 (step 0.001) | F-test confidence level; recomputed from the χ² ratio, or drives the χ²(2) threshold when edited. |

### χ²-max — upper limit from one fit

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| χ² min | `chi2_min` | float |  | 0.0 … 10000.0 (step 0.01) | Reduced χ² (minimum) of the fit. |
| Parameters | `npars` | int |  | 0 … 1000000 (step 1) | Number of free parameters of the model. |
| ν (dof) | `dof` | int |  | 0 … 1000000 (step 1) | Degrees of freedom (observations minus parameters). |
| Confidence level | `conf_level_2` | float |  | 0.0 … 1.0 (step 0.01) | Confidence level for the χ² upper limit. |
| χ² max | `chi2_max` | float |  |  | Resulting χ² upper limit at the chosen confidence level. |

## Source

- Plugin package: `chisurf/plugins/core/f_test/`
- Manifest: {src}`chisurf/plugins/core/f_test/manifest.json`
- UI spec: {src}`chisurf/plugins/core/f_test/gui/ftest.view.json`
