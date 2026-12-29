# Batch Analysis

Repeat one fit for many datasets with the same model, start values and fixed parameters, and get all results in one table.

## What goes in

A fit that is open in ChiSurf and describes one typical dataset well (the template), and the datasets or files to fit. [Load example](chisurf:example/batch_analysis) makes a small session.

## Before you start

1. Load a representative dataset and create the fit you want to use.
2. **Optimise it by hand** — its values seed every run. Values far from those of a sample can end in a wrong minimum without a warning.
3. Keep to one experiment type per batch; one template cannot fit both TCSPC
   decays and FCS curves.

## Steps

The list on the left shows the five steps; a check mark means the step needs
nothing more from you. Click a step, or use **Back** and **Next**; **Finish**
(last step) closes the window.

- **Loaded data** — tick datasets already loaded in ChiSurf (optional). Hover a
  row for its file; **Refresh** re-scans the loaded datasets.
- **Files & fit** — pick measurements from the Datasets workspace (drop
  them on ChiSurf first) to add them;
  select a row and press **Remove** (or Delete) to drop it, **Clear** empties
  the list. Choose the **Template fit**. Loaded datasets run first, then files.
- **Run** — choose **Results CSV** (type a path or **Browse...**) and press
  **Run batch**. Each item is restored to the template, fitted and its curves
  exported; the bar shows `i/total: name`. Without a CSV path, **Run batch** asks
  for one first.
- **Results** — one row per item and parameter: Run, Filename, Parameter, Fixed,
  Value, Chi2r. Sort by a header, type in the filter box to narrow the rows.

## Results

Beside `results.csv`: `results.docx` (the table, and a picture of each fit when
the host can capture one; needs python-docx, the window says when it is missing) and `results_fit_results.zip` (each run's curve export). Pivot the
CSV on **Parameter** for one row per sample, and filter **Fixed = No** for the
free parameters. Look at **Chi2r** first: a much larger value than for the others marks a sample that the model does not describe.

## Problems

- The fit of one sample is poor although the model should fit: its values are far from those of the template, and the search stopped at another minimum. Fit this sample by hand from other start values.
- The errors of a parameter are not in the table. Get them for single fits with **Sample…** in the **Analysis** dock.

## Learn more

- Theory: [Parameter uncertainty: priors, posteriors and sampling](docs/concepts/parameter_uncertainty.md)
- Guide: [Model comparison and batch fits](docs/guides/78_model_comparison_and_batch.md)
- Guide: [Parameter uncertainty: priors, sampling and convergence](docs/guides/39_parameter_uncertainty.md)
- Manual: [Creating fits](docs/manual/creating_fits.md)
