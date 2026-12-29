---
type: Development Note
title: Parameter registry and helper scripts
description: The file that holds one description for every fitting parameter, and the three scripts that add parameters of the code and of the FCS models to it.
tags: [development, parameter, registry, tools]
audience: developer
---

# Parameter registry and helper scripts

The **parameter registry** holds one description for every fitting parameter.
The program reads the description of a parameter from it
(`chisurf.core.settings`), and `build_tools/docs/generate_plugin_docs.py`
makes the parameter glossary of the documentation from it. So a parameter is
described the same everywhere.

## The file

```text
chisurf/core/settings/constants/parameter_registry.json
```

```text
{
  "version": 1,
  "parameters": {
    "<key>": {
      "description": "...",
      "keywords": ["..."],
      "aliases": ["..."],
      "label_texts": ["..."],
      "symbol": "...",
      "sources": [{"module": "...", "file": "...", "line": N}]
    }
  },
  "by_qualified_id": {...}
}
```

A key is one of two kinds:

- a **key with a family**, `fcs.N` or `tcspc.tau1`: a parameter of a model
  definition file (YAML or JSON);
- a **plain key**, `sc`, `bg`, `n0`: the name of a
  `FittingParameter(name="...")` in the Python code.

`sources` says where a parameter is defined. The scripts below add entries
and fill empty fields. They never write over a `description` that has text.

## The scripts

Run them from the project folder, as modules, with the package folder as
`--root` and the registry as `--output`:

```bash
REG=chisurf/core/settings/constants/parameter_registry.json
python -m build_tools.dev_utils.export_fitting_parameters --root chisurf --output $REG
python -m build_tools.dev_utils.export_fcs_parameters     --root chisurf --output $REG
python -m build_tools.dev_utils.fill_fcs_descriptions     --root chisurf --output $REG
```

| Script | What it does |
|---|---|
| `export_fitting_parameters` | finds every `FittingParameter(...)` call in the code and adds its name, place, bounds, `description` and `label_text` under the plain name |
| `export_fcs_parameters` | reads `chisurf/core/models/fcs/models.yaml` and makes sure every parameter of the `initial` block of a model has an entry `fcs.<symbol>` with `symbol` and `aliases` |
| `fill_fcs_descriptions` | fills empty descriptions and keywords of `fcs.*` entries with standard texts for the usual FCS parameters (`N`, `td1`, triplet fractions, ...) |

A name that is built while the program runs (`"R(%s,%i)" % (...)`) is taken
as its written text.

## When to run which

| After | Run |
|---|---|
| a `FittingParameter` was added or changed in the code | `export_fitting_parameters` |
| `chisurf/core/models/fcs/models.yaml` was edited | `export_fcs_parameters`, then `fill_fcs_descriptions` |

## Edits by hand

Texts, aliases and keywords of the registry may be edited by hand. The scripts
keep them: they add what is missing and append keywords that are not there
yet. Read the difference (`git diff`) after a run before you commit it.
