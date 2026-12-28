---
type: Plugin Reference
title: Updates & Packages
description: Update checker/installer and conda package manager. Surfaced as panels inside the unified Settings dialog.
resource: chisurf/plugins/core/updater/
tags: [reference, plugins, updater, setup]
anchor: plugin-updater
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-updater)=
# Updates & Packages

**In ChiSurf:** [Open the tool](chisurf:tool/updater) · [guided tour](chisurf:guide/updater)

Check whether there is a newer ChiSurf, read what changed, and install it.

## Steps

1. Press [Check for Updates](chisurf:tool/updater#check_for_updates). The window does this once by itself when it opens.
2. Pick a [version](chisurf:tool/updater#selected_version) and read [what changed](chisurf:tool/updater#changelog) since the version before it.
3. Save your project.
4. Press [Update Now](chisurf:tool/updater#ask_update). It asks first, then **closes all windows of ChiSurf** and continues in a window of its own. Start ChiSurf again when it has finished.

[Startup behavior](chisurf:tool/updater#check_on_startup): **Check for updates on startup** looks for a version at each start, **Ignore updates** stops the question about it. Both are saved at once.

## Results

The installed version is shown at the top. The status line says whether a newer one was found. [Package Manager](chisurf:tool/updater#open_package_manager) shows the packages of this installation.

## Problems

- No version is listed: there is no connection to the update server. ChiSurf works without it.
- The update stops with an error: read the text in the update window. The old version stays usable if no package was changed yet.
- Results differ after an update: the list of changes names corrected computations. Write the version with every result.

## Learn more

- Theory: [The application shell: settings, interface, account and help](/concepts/application_shell.md)
- Guide: [Updating ChiSurf (Updater)](/guides/90_updater.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `updater` |
| Menu path | not in the menus (opened from a hub or another tool); display name Setup → **Updates & Packages** |
| Categories | Setup |
| Version | 1.0.0 |
| Surfaces | emtk |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Installed Packages

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Filter | `installed_filter` | str |  |  | Show only the installed packages whose name contains this text (case-insensitive). |

### Search & Install

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Package | `search_query` | str |  |  | The package name to search for. Enter starts the search. |

### ChiSurf Package Manager

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Value | `dialog_input` | str |  |  | The text the question asks for. |

### Installed version

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Development | `development` | bool |  |  | ChiSurf currently has no stable release; updates check the development branch. The switch is on and cannot be changed. |

### Startup behavior

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Check for updates on startup | `check_on_startup` | bool |  |  | When enabled, ChiSurf will check for updates during startup. |
| Ignore updates (do not prompt on startup) | `ignore_updates_on_startup` | bool |  |  | If enabled, ChiSurf will not prompt about updates during startup. |

### Update

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Available versions | `selected_version` | choice |  | choices: `version_labels` | The versions the update server lists, newest first. Picking one shows the changes up to it. Empty until Check for Updates has found some. |

### ChiSurf Updater

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Value | `dialog_input` | str |  |  | The text the question asks for. |

## Source

- Plugin package: `chisurf/plugins/core/updater/`
- Manifest: {src}`chisurf/plugins/core/updater/manifest.json`
- UI spec: {src}`chisurf/plugins/core/updater/gui/packages.view.json`
- UI spec: {src}`chisurf/plugins/core/updater/gui/updater.view.json`
