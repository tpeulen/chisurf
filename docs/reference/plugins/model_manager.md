---
type: Plugin Reference
title: Models
description: List the registered fitting models and switch models off so they leave the model drop-down.
resource: chisurf/plugins/core/model_manager/
tags: [reference, plugins, model-manager, setup]
anchor: plugin-model_manager
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-model_manager)=
# Models

**In ChiSurf:** [Open the tool](chisurf:tool/model_manager) · [guided tour](chisurf:guide/model_manager)

Choose which fit models the list of models offers for each kind of data.

## Steps

1. Find the model in the [table](chisurf:tool/model_manager#model_rows); the box above it filters.
2. Select it and tick or untick **Disabled**.
3. Press [Save](chisurf:tool/model_manager#save). The change is used when you select the next dataset.

## The table

One row per model **class** registered by an experiment. Click a column header to
sort (again to reverse), type in the filter box above the rows to keep the rows
that contain the text in any column, and right click the header to choose which
columns are shown.

| Column | Meaning |
|---|---|
| **Model** | The name shown in the model drop-down. |
| **Experiment** | Which experiment offers it — TCSPC, FCS, PDA and so on. |
| **Status** | `enabled` or `disabled`. |
| **Spec** | `ok` when the model declares a view spec that resolves, `missing file` when it declares one that is not there, `none` when it declares none. |
| **Parameter UI** | `spec-driven` when the parameter panel is built from that spec, `Qt class` when the model still carries its own widget code. |
| **Shared** | Other experiments offering a model of the same name. |

Under the table, **Show disabled models** hides or shows the switched-off rows,
and the status line counts the models, the disabled ones and the disabled names
that match no model. **Copy** puts the rows the table shows (with their headers)
on the clipboard and **Export CSV** writes them to a file; both follow the filter,
the sort and the chosen columns.

## Results

A disabled model is not offered in the list of models. It is not deleted: projects and macros that use it still work.

**Disabling matches on the display name.** That matters when the *Shared* column
is not empty: `Parse-Model` exists under TCSPC, FCS and PCF, so switching one
off switches off all three. The details pane says so for any model in that
position.

## Problems

- *Disabled names that match no model*: your settings name a model that no longer exists. **Drop stale** removes these names.
- A model is missing in the list for your data although it is enabled: it belongs to another kind of data, see the column **Experiment**. **Rescan** reads the experiment
registry again.

**Revert** drops changes that are not saved.

## Learn more

- Theory: [The application shell: settings, interface, account and help](/concepts/application_shell.md)
- Guide: [The Settings window: one list, every settings panel](/guides/97_settings_hub.md)
- Manual: [ChiSurf Global Settings](/reference/settings.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `model_manager` |
| Menu path | not in the menus (opened from a hub or another tool); display name Setup → **Models** |
| Categories | Setup |
| Version | 1.0.0 |
| Surfaces | emtk |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Registered models

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Show disabled models | `show_disabled` | bool |  |  | Include switched-off models in the table. |

### Selected model

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Disabled | `selected_disabled` | bool |  |  | Keep this model out of the model drop-down. It is not removed; nothing else changes. |

## Source

- Plugin package: `chisurf/plugins/core/model_manager/`
- Manifest: {src}`chisurf/plugins/core/model_manager/manifest.json`
- UI spec: {src}`chisurf/plugins/core/model_manager/gui/models.view.json`
- UI spec: {src}`chisurf/plugins/core/model_manager/gui/models_emtk.view.json`
