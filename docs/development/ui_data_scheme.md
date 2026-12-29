---
type: Development Note
title: 'The UI data scheme: view specs and guided tours'
description: The two hand-written UI formats - the view spec that declares a panel and the guide that tours it.
tags: [development, file-formats, data, scheme]
audience: developer
---

# The UI data scheme: view specs and guided tours

Two file formats of ChiSurf are written by hand in every plugin:

- the **view spec** (`*.view.json`): the form of a tool, written as data and
  drawn by emtk;
- the **guided tour** (`gui/guide.json`): the steps that point at the controls
  of that form and wait for the user to press them.

Both have a scheme, and a test checks every shipped file against it.

## Why a scheme

A reader of a form takes the keys it knows and leaves the rest. A key with a
spelling fault is therefore no error: it is a control that is not shown, or a
step of a tour that points at nothing. The scheme turns such a key into a
message that names the file and the place.

## Where it is

```text
chisurf/core/dataspec/schema.py                   makes and checks the schemes
chisurf/core/dataspec/schemas/view.schema.json    the scheme of a view spec
chisurf/core/dataspec/schemas/guide.schema.json   the scheme of a guided tour
test/test_ui_schemas.py                           checks every shipped file
```

```python
import json
import pathlib

from chisurf.core.dataspec.schema import validate_guide, validate_view_spec

path = pathlib.Path("my_tool.view.json")
problems = validate_view_spec(json.loads(path.read_text()))  # empty list: no fault
```

`validate_guide` does the same for a tour. A message names the place in the
document: `sections/0/sections/2: Additional properties are not allowed
('rebuild_on_change' was unexpected)`.

## The scheme is made from the code

`build_view_schema()` makes the scheme of a view spec from two sources: the
section types of `chisurf.core.dataspec` (each type gives the keys its
dataclass declares) and the keys emtk reads (`COMMON_KEYS`, `SECTION_KEYS`,
`TABLE_KEYS` and `VIEW_KEYS` of `emtk.view_form`). A key that a reader takes
is allowed as soon as the reader has it; a key no reader takes is refused.

The `.schema.json` files are what editors and the tests use. A test fails when
they differ from what the code makes. Write them again with:

```bash
pixi run -e test python -m chisurf.core.dataspec.schema
```

`build_guide_schema()` holds the scheme of a tour as written text, because a
tour is read as a plain dictionary.

## What is allowed beyond the declared keys

`additionalProperties` is **false** at every level. Two things are let through
on purpose:

- `_comment` at any level: the place to say what a file is and what reads it;
- `options` of a `custom` section: passed as they are to the factory that is
  registered for the section.

For the custom sections `help`, `embed`, `scalar_table`, `background_run`,
`rate_matrix`, `path_list`, `lcurve` and `fitting_parameter` the names of the
options are checked too.

A form may hold several named parts (toolbar, files, results) in place of one
list of sections. Each part is checked as a form.

Two keys at the top of a form are for the window: `title` (its name) and
`model` (which object the form edits). `window` gives the first size
([Rules](ui_contracts.md)).

## Support in an editor

A view spec, a tour and a manifest may carry a `$schema` key with the `$id` of
its scheme (`https://chisurf.org/schemas/view.schema.json`,
`https://chisurf.org/schemas/guide.schema.json`). Editors that know JSON
Schema then mark a wrong key while you type.

## The scheme of a manifest

`manifest.json` has a scheme of the same kind. `build_manifest_schema()` in
`chisurf/core/plugin/manifest.py` makes it from the `PluginManifest`
dataclasses, and a test checks every shipped manifest. Write it again with:

```python
from chisurf.core.plugin.manifest import write_manifest_schema

write_manifest_schema()
```

## A first view spec for a model

`generate_starter_view_spec(model)` reads the parameter groups of a model and
returns a valid view spec: one `parameter_group_table` for each group and the
usual plots.

```python
from chisurf.core.dataspec.schema import generate_starter_view_spec

spec = generate_starter_view_spec(my_model)
```

The result passes `validate_view_spec`. Change it into the form you want.

(rebuild-on-change)=
## `rebuild_on_change` is a key of `choice` only

A form is built again when a `choice` with `rebuild_on_change` gets a new
value. That is safe for a choice between a few modes. A number field or a
slider does not have the key: the form would be built again in the middle of a
drag. When a number decides which parameters exist, use `call` and let the
host refresh the form.

## Height: tables and editors take what is left

A table or a `code_editor` with `"stretch": <weight>` takes the height its
dock or window has left. `"expand": true` is weight 1. Several stretching
items share the height by their weights. The rows after such an item (fields,
a row of buttons, a status line) keep their own height. `"min_height"`
(default 60) is the least height (px) a stretching item gets. Hand-written
emtk code says the same with `im.stretch_height(id, weight, minimum)`.

Give the height to what the panel is for: a list of datasets, a plot. A
status line needs one line of text.

## Test

```bash
pixi run -e test python -m pytest test/test_ui_schemas.py -q
```
