# ChiSurf plugins

Every tool of ChiSurf is a plugin: a folder with a `manifest.json`. ChiSurf reads the manifests and
builds the menu, the ribbon, the command line `csc` and the RPC methods from them. A plugin is imported
when it is opened, not before.

## Where plugins live

- the program's own plugins: this folder;
- your plugins: `~/.chisurf/plugins/`. They stay when ChiSurf is updated. Restart ChiSurf after you add
  one. The Plugin Manager marks them with "[user]".

## Make a plugin

```bash
pip install cookiecutter
cookiecutter chisurf/plugins/cookiecutter-chisurf-plugin
```

Answer the prompts, then copy the new folder to `~/.chisurf/plugins/`. The template's
[README](cookiecutter-chisurf-plugin/README.md) names each file it makes.

## The folder of a plugin

| File | What it holds |
| --- | --- |
| `manifest.json` | id, name and place in the menu, icon, entry points, RPC methods |
| `gui/<name>.view.json` | the window: its fields, buttons and tables, each with a tooltip |
| `gui/view_model.py` | the state the window shows and edits; draws nothing |
| `gui/app.py` | the emtk window; draws the view spec and what a spec cannot express (plots, images) |
| `gui/help.md`, `gui/guide.json` | the `?` page and the guided tour |
| `core/`, `api/` | the computation and its data classes, without a window |
| `backend/services.py` | the RPC methods |
| `cli/` | the `csc` command |
| `test/` | the tests |

A plugin has the parts it needs: a command without a window has no `gui/`, a calculator may have no
`backend/`.

`display_name` in the manifest is the path in the menu, for example `Tools:Photon data:Audifier`.
`icon` is one emoji, a short text or the name of a picture in the folder. Take the emoji of a common
action from `chisurf.core.glyphs.Glyphs` (`Glyphs.SAVE`, `Glyphs.DELETE`, ...), so that one action has
one picture everywhere.

The full description is in `docs/development/plugin_architecture.md`; the fields of a view spec are in
`docs/development/ui_data_scheme.md`.
