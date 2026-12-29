---
type: Development Note
title: The rate matrix in a form
description: How the rate_matrix section of a model form reads and writes the rates of a kinetic model, and what an edit of one cell must and must not do.
tags: [development, autoform, matrix, contract]
audience: developer
---

# The rate matrix in a form

The `rate_matrix` section of a model form shows the rates of a kinetic model
as a table: the row is the state a rate leaves, the column the state it
enters. The table is an editor of the model. The model owns the matrix, the
number of states, the fitting parameters and their links.

## The parts

| Part | File | What it does |
|---|---|---|
| The declaration | the model's `view.json` | `target`: dotted path of the matrix in the model; `size_attr`: where the number of states is read |
| `RateMatrixBinding` | `chisurf/core/dataspec/rate_binding.py` | reads the matrix, writes one cell, finds the fitting parameter of a cell |
| The service | `chisurf/server/services/model_sections.py` | gives the table to the window and takes an edit (`model.section.call` with `set_cell`) |
| The window | `chisurf/emtk/model_sections.py` | draws the table; **Fixed** and the link menu are on the context menu of a cell |

The binding is made for one request. It is not saved with a project.

## What an edit does

- An edit of a cell reads the matrix of the model as it is at that moment,
  puts the new value at (source, target) and writes the matrix back through
  the property of the model. The matrix is never built from the numbers the
  table shows: another parameter may have changed since the last draw, and a
  shown number is rounded.
- A value that is not finite, a cell outside the matrix and a matrix of the
  wrong size are refused before anything is written. The limits of the science
  stay with the model.
- The fitting parameter of a cell is the one of the model (`k1_2` of the rate
  group for the rate from state 1 to state 2). It keeps its object, UID,
  bounds, fixed flag and link. No parameter is made for the table.
- The fit the model belongs to is told about the change, not the fit that is
  selected in the window.
- Only the edited cell changes. Every other cell keeps the value the model
  has.

## What is saved

The matrix and its parameters are saved with the model in the project
(`.cs.pto`). The binding, the table and the selection of the window are not.

## Tests

- `test/core/test_rate_matrix_binding.py`: an edit uses the matrix of the
  model, the parameter of a cell is the model's own, the right fit is told
  once, refused edits change nothing.
- `test/server/test_model_sections_service.py`: the service gives and takes
  the sections of a model form.
- `test/native_emtk/test_emtk_shell_model_sections.py`: the sections in the
  window.
