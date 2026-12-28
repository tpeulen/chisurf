# Models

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

- Theory: [The application shell: settings, interface, account and help](docs/concepts/application_shell.md)
- Guide: [The Settings window: one list, every settings panel](docs/guides/97_settings_hub.md)
- Manual: [ChiSurf Global Settings](docs/reference/settings.md)
