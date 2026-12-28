---
type: Reference
title: User-Defined Models in ChiSurf
description: Adding or changing fitting models without modifying the installed package.
tags: [reference, fitting, user, models]
---

# User-Defined Models in ChiSurf

This document explains how to add or change models **without modifying the
installed package**.

There are three ways, from the simplest to the most flexible:

| | What it does | Use it when |
|---|---|---|
| **{ref}`Typing an equation <user-models-equation>`** | Fits any formula you can write down | The model is an equation in *x* |
| **{ref}`Registering a model class <user-models-register>`** | Adds a *new* model to an experiment's model list | The model needs code |
| **{ref}`Override files <user-models-override>`** | Replaces the code of an *existing* module at startup | You want to tweak a built-in model |

(user-models-equation)=
## Typing an equation

No file and no code are needed for a model that is a formula. Choose **Parse-Model** (TCSPC, FCS,
PCF) as the model of the fit, pick the closest equation in **Model**, and
change it in the field **f(x)** of the *Equation* box. The syntax is Python; `x` is the axis of the
data, and every other name becomes a fit parameter in the table below when you leave the field. The
equation is stored with the fit and with the project, so a saved fit opens with it on any computer.
{doc}`/manual/equation_parsing` describes the syntax.

## The settings folder

Override files live in your **user settings folder**, which is `~/.chisurf` on Windows,
Linux and macOS. You can confirm the location from a running ChiSurf with:

```python
from chisurf.core.settings.path_utils import get_path
print(get_path('settings'))          # -> ~/.chisurf
```

---

(user-models-register)=
## 1. Registering a new model class

Every experiment keeps a list of model classes. The built-in ones come from
{src}`chisurf/core/registry/data_types.json`; your own class is added to the list
from the **Console** or from a macro, once per session.

### 1.1 Write the model

A model is a subclass of `chisurf.core.models.model.Model`. For an ordinary 1-D
curve model, subclass `ModelCurve`, which combines `Model` with ChiSurf's curve
type. The only **abstract** method you must implement is `_update_model`, which
computes the model from the current parameter values and the data on `self.fit`:

```python
import numpy as np
from chisurf.core.fitting.parameter import FittingParameter
from chisurf.core.models.model import ModelCurve


class MyScaledModel(ModelCurve):
    """A minimal user model: the data scaled by one fitted parameter."""

    # The label shown in the GUI model dropdown.
    name = "My scaled model"

    def __init__(self, fit, **kwargs):
        super().__init__(fit, **kwargs)
        self.scale = FittingParameter(
            value=1.0, name='scale', lb=0.0, ub=100.0, bounds_on=True
        )

    def _update_model(self, **kwargs):
        data = self.fit.data
        self.x = np.copy(data.x)
        self.y = self.scale.value * np.copy(data.y)
```

Fitting parameters are declared with
`chisurf.core.fitting.parameter.FittingParameter` and assigned to attributes;
they are discovered automatically because `Model` derives from
`FittingParameterGroup`, so nothing has to be registered by hand. `lb`/`ub` only
take effect when `bounds_on=True`.

The compute model and its editor are deliberately separate: models hold
no UI code and the editor is generated from a `.view.json` view spec (set `view_spec_file` on the
class). See {doc}`/development/index` for that framework.

### 1.2 Make it importable

The module must be on `sys.path`. Any of these work:

- install your package (`pip install -e .`) into the same environment;
- put the module inside an existing importable package;
- set `PYTHONPATH` to the directory containing it before launching ChiSurf.

Dropping a `.py` file into `~/.chisurf/models/` is **not** enough on its own —
that folder is scanned only for `__override__` files (section 4), not imported as
a package.

### 1.3 Add it to the experiment

In the **Console** (or in a macro, *Macro → Run Macro…*):

```python
import chisurf
from my_package.my_models import MyScaledModel

chisurf.experiment["TCSPC"].add_model_class(MyScaledModel)
```

*My scaled model* now appears in the **Model** list of every TCSPC dataset. The addition
lasts until ChiSurf closes; keep the lines in a macro and run it after the start.
A script does the same after `chisurf.core.experiments.bootstrap.ensure_experiments_registered()`,
which fills `chisurf.experiment`.

The keys of `chisurf.experiment` are the names shown in the **Experiment** list: `TCSPC`, `FCS`,
`PCF`, `Image correlation`, `PCH`, `PDA`, `MFD`, `DEER`, `Modelling`. Two more keys are not in the
list: `Global`, which holds the models that join several fits, and `Stopped flow`, which is not
offered in this release. Three more carry no models: `Single photon counting` (photon streams and their burst runs),
`Imaging` (photon and intensity images) and `Instrument setup`. Tools analyse those data, models do
not fit them.

:::{note}
Older versions read a file `experiment_configs.yaml` in the settings folder. It is ignored now, and the log
says so when the program starts; a model listed there has to be added as above.
:::

---

## 2. Turning a plain function into a model

For simple cases you do not need to write a class at all.
`chisurf.core.models.function_to_model_decorator` wraps a callable into a `Model`
subclass, deriving the fitting parameters from the function's arguments and results
(results become fixed parameters):

```python
from chisurf.core.models import function_to_model_decorator

@function_to_model_decorator()
def my_callback():
    ...

# my_callback is now a Model subclass and can be added with add_model_class
```

---

## 3. If the model does not appear

- `add_model_class` ignores a class that is already in the list; after changing the code, restart
  ChiSurf or use the Code face of section 4.
- A model can refuse a dataset (`supports_data`); the **Model** list shows only the models that
  accept the selected dataset.
- An error while the fit is created is shown in the status line and in the **Log** dock, for
  example *Can't instantiate abstract class … '_update_model'* when the method is missing.

---

(user-models-override)=
## 4. In-place model code editing (the Code face)

This is the third way: instead of adding a class, it **replaces the code
of an existing module** at startup.

### 4.1 Using the code view

**Code** in a fit window's title bar turns the window over: instead of the plots
it shows the source of the fit's model, with the model's `view.json` open in a
second tab. **Plots** turns it back. The face is drawn by emtk, like the plots:

| Control | What it does |
|---|---|
| 🤖 | Shows or hides the coding assistant beside the editor; it reads and edits the open files. |
| ← / → | Back to where the caret was before the last jump, and forward again. |
| **File:** | The model's source files and `*.view.json` specs in its folder; picking one opens it in a tab. |
| **Jump to:** | The classes and functions of the open Python file; picking one moves the caret there. |
| **Save/Apply** | Writes the file and applies it (below). Ctrl+S does the same. |

Ctrl+F opens a find bar; Ctrl/Cmd-click on a name, or F12 with the caret on it,
goes to its definition — in the open file, else in a module the file imports.

### 4.2 Saving and applying changes

**Save/Apply** handles the change according to your permissions:

1. **Writable installations** — with write access to the original source file
   (e.g. an editable install), the change is written back to that file.
2. **Read-only installations** — the change goes to `~/.chisurf/models/` as a
   versioned user override named for the fully-qualified module plus a
   timestamp, e.g. `chisurf.core.models.tcspc.fret__override__20260609_120000.py`,
   which is applied again at every start (4.3). A `view.json` is saved there as
   a timestamped copy and is not applied.

The status line under the editor says which file was written.

### 4.3 Instant application and startup injection

The edited code is injected into the running session immediately, updating the
active fit. At every launch, `inject_user_models()` scans `~/.chisurf/models/`
for files containing `__override__`, groups them by module name, keeps the
**latest timestamp** per module, imports the original module, and executes the
override source in that module's namespace.

Two consequences follow from it being an `exec` into an existing module:

- the override **patches** the module rather than replacing the file, so names
  you do not redefine keep their original values;
- the target module must be importable — an override for a module that no longer
  exists logs `Failed to inject model override for …` and is skipped.

Only files whose name contains `__override__` are considered; any other `.py`
file in that folder is ignored.

### 4.4 Reverting changes

- Go to `~/.chisurf/models/`.
- Delete or rename the relevant `__override__` files.
- Restart ChiSurf to get the built-in code back.

---

## 5. Quick checklist

**Adding a new model**

- [ ] If the model is an equation, type it into **f(x)** of *Parse-Model*; stop here.
- [ ] Write a `Model` / `ModelCurve` subclass implementing `_update_model`.
- [ ] Set a short, descriptive `name` — it is the dropdown label.
- [ ] Make the module importable (installed package or `PYTHONPATH`).
- [ ] Add it with `chisurf.experiment[…].add_model_class(…)`, in a macro if you need it often.

**Changing a built-in model**

- [ ] Open the fit, click **Code** in its title bar, edit, **Save/Apply**.
- [ ] Confirm an `__override__` file appeared in `~/.chisurf/models/`.
- [ ] To revert, delete that file and restart.
