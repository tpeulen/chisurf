# Batch-Analysis

Apply one **pre-optimised template fit** to many datasets or files in a single
pass and export the consolidated results.

Before batch processing, load a representative dataset, create a fit for it and
**manually optimise its parameters** — those parameter values seed every run, so
good starting values are what make the batch results reliable.

## Workflow (GUI wizard)

1. **Welcome** — overview.
2. **Loaded data** *(optional)* — tick datasets already loaded in ChiSurf.
3. **Files & fit** — drop files (or a folder) and pick the template fit.
4. **Run** — choose a results CSV path and run. Each item is restored to the
   template parameters, fitted, and its parameters + reduced χ² recorded.
5. **Results** — a per-parameter results table.

Alongside the CSV the tool writes a **DOCX report** (per-item screenshots +
consolidated table) and a **ZIP** of the per-run numeric exports.

## Architecture (new plugin standard)

```
batch_analysis/
  manifest.json           plugin metadata, window and command line
  core/runner.py          GUI-free batch runner + CSV/DOCX/ZIP exporters
  gui/app.py              the window (emtk)
  gui/model.py            its model: selection, steps, the run on a worker thread
  gui/batch.view.json     the pages of the steps (AutoForm spec)
  cli/main.py             `batch-analysis run` / `batch-analysis report`
  test/                   tests without a session (fakes.py)
```

The numeric work lives entirely in `core/runner.py` (no GUI toolkit), so it is exercised
by headless tests and reused by both the GUI and the CLI.

## CLI

```bash
# from a ChiSurf session (csc), fit a set of files with template fit 0
csc batch-analysis run --list-fits
csc batch-analysis run --file a.sm --file b.sm --fit-index 0 -o results.csv

# regenerate a DOCX report from an existing results CSV (fully headless)
csc batch-analysis report results.csv --docx report.docx
```
