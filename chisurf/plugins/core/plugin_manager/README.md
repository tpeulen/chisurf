# Plugin Manager

Lists the installed plugins, switches them off, renames and orders their menu entries, sets their icons and
installs plugins from a `.zip` file or a folder. The help page of the window (`gui/help.md`) says how.

| Folder | Holds |
|---|---|
| `api/records.py` | one row per plugin, from its manifest and the dependency graph |
| `api/settings_io.py` | the `plugins:` block of the settings, keyed by plugin id |
| `api/install.py` | checks and copies a plugin into the user's plugin folder |
| `api/icons.py` | the icon file and the AI icon provider |
| `gui/` | the window (`app.py`), its model (`model.py`, `view_model.py`) and its form (`plugins.view.json`) |

A plugin is a folder with an `__init__.py` and a `manifest.json`. ChiSurf finds the plugins at its start: a change of
the menus shows after a restart.
