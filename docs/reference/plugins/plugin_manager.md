---
type: Plugin Reference
title: Plugins
description: 'List the installed plugins: switch them off, pin them to the toolbar, rename their menu entry, set their icon and whether their window remembers its state.'
resource: chisurf/plugins/core/plugin_manager/
tags: [reference, plugins, plugin-manager, setup]
anchor: plugin-plugin_manager
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-plugin_manager)=
# Plugins

**In ChiSurf:** [Open the tool](chisurf:tool/plugin_manager) · [guided tour](chisurf:guide/plugin_manager)

See which tools are installed, switch off those you do not need, and install new ones.

## Steps

1. Find the tool in the [table](chisurf:tool/plugin_manager#plugin_rows) and select it.
2. Tick or untick [Disabled](chisurf:tool/plugin_manager#selected_disabled), or [Show in main toolbar](chisurf:tool/plugin_manager#selected_in_toolbar).
3. Press [Save](chisurf:tool/plugin_manager#save). Menus change at the next start of ChiSurf.

[Install…](chisurf:tool/plugin_manager#ask_install) adds a tool from a `.zip` file or a folder.

## The table

One row per plugin ChiSurf discovered, from the shipped tree and from your own
plugin directory. It sorts on any column, searches from the box above it, and
starts with six columns visible; the header's right-click menu adds the rest —
**Id**, **Source**, **Optional**, **Toolbar** and **Window state**. **Copy** puts the shown rows
on the clipboard and **Export CSV** writes them to a file.

| Column | Meaning |
|---|---|
| **Plugin** | The name as it appears in the menus. |
| **Status** | `enabled`, `disabled`, `library`, `cli only`, or a maturity flag (`experimental`, `deprecated`). |
| **Category** | Top-level menu section. |
| **Version** | From the plugin's manifest. |
| **Requires** | Plugins that must load *before* this one. |
| **Required by** | Plugins that break if this one is switched off. |

## The buttons

**Save** writes the settings and **Revert** discards unsaved edits (it asks first).
**Rescan** walks the plugin folders again. **Install…**, **Uninstall**, **Move up**,
**Move down**, **Rename…**, **Icon…** and **Open folder** are described below.

## Dependencies

A plugin declares what it needs in its `manifest.json`, split by *when* the need
arises:

- **`requires`** — imported when the module is imported. The target must be
  present, and it fixes load order: ChiSurf starts the dependency first.
- **`optional_requires`** — reached only later, from a button press or a
  guarded import. Real coupling, but it constrains nothing.

The **Dependencies** table shows every edge touching the selected plugin in both
directions, with the version bound (`any` unless the plugin asked for more) and
whether the plugin at the other end is installed. A row reading `missing` is a
dependency that is declared but not present — that plugin will not work.

## Switching plugins off

**Disabled** removes a plugin from the menus without deleting it. Before the
change sticks you are told which *other* plugins hard-require it, because those
are what stop working. Built-in plugins can only be disabled; **Uninstall**
deletes, and works only for plugins in your own directory.

## Installing

**Install…** accepts a `.zip` (cancel the file chooser and it asks for a plugin folder
instead). Before anything is copied the
manifest is read and validated, so a malformed plugin is refused with the reason
rather than installed and then silently skipped by discovery. Archives are
checked for entries that would escape the destination, and you are asked before
anything is copied or replaced. **Uninstall** and **Revert** ask first too.

Plugins install into `~/.chisurf/plugins`, which is already on ChiSurf's plugin
path and needs no administrator rights.

## Order, name, icon

**Move up** and **Move down** change where the selected plugin sits in the menus.
**Rename…** edits the `display_name` in the plugin's manifest and keeps the menu
path. **Icon…** opens the icon panel: choose an image (a PNG is copied as is, other
formats are put on a square canvas), generate one with the AI provider set in AI
Settings, open it in your image editor, or clear it. **Open folder** shows the
plugin's directory in your file browser.

## Window state

Whether a plugin's window reopens at the size and position you left it.
**Remember window state** overrides it for the selected plugin and
**Window state (all plugins)** sets the policy for everything; a manifest can
declare its own default, which `Plugin default` respects. **GUI runtime** chooses
whether plugins open in their emtk or their Qt interface, or whichever they prefer.

## Problems

- A plugin runs code on your computer with your rights. Install only plugins from people you trust.
- A tool does not start: [Plugin-Check](chisurf:tool/plugin_check) says why.

## Saving

Edits live in a working copy until **Save**. **Revert** discards them, and
the status line says *unsaved changes* until you save. Menu and toolbar changes
appear the next time ChiSurf starts.

## Learn more

- Theory: [The application shell: settings, interface, account and help](/concepts/application_shell.md)
- Guide: [Checking that every plugin starts (Plugin Check)](/guides/96_plugin_check.md)
- Guide: [The Settings window: one list, every settings panel](/guides/97_settings_hub.md)
- Manual: [ChiSurf Plugin Architecture & Migration Plan](/development/plugin_architecture.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `plugin_manager` |
| Menu path | not in the menus (opened from a hub or another tool); display name Setup → **Plugins** |
| Categories | Setup |
| Version | 1.0.0 |
| Surfaces | emtk |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Installed plugins

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Show disabled plugins | `show_disabled` | bool |  |  | Include switched-off plugins in the table. Off, they are hidden entirely. |

### Selected plugin

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Disabled | `selected_disabled` | bool |  |  | Switch this plugin off. If other plugins require it, you are told which before the change sticks. |
| Show in main toolbar | `selected_in_toolbar` | bool |  |  | Pin this plugin to the main window toolbar. |
| Remember window state | `selected_statefulness` | choice |  | choices: `selected_statefulness_labels` | Whether this one plugin's window reopens where you left it. 'Plugin default' defers to its manifest and the global setting below. |
| Window state (all plugins) | `statefulness_mode` | choice |  | choices: `statefulness_mode_labels` | Whether plugin windows remember their size and position. 'Plugin default' lets each manifest decide. |
| GUI runtime | `gui_runtime` | choice |  | choices: `gui_mode_labels` | Which interface plugins open in: the emtk version, the Qt version, or whichever the plugin prefers (Automatic). |

### Plugin Manager

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Menu name | `dialog_input` | str |  |  | The new leaf name of the plugin's menu entry; the menu path is kept. |

### Icon

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Image | `icon_path_text` | str |  |  | Path to an image to use as this plugin's icon. PNG is copied as is; other formats are rendered onto a square canvas. |
| Provider | `icon_provider_label` | choice |  | choices: `icon_provider_labels` | Which image provider to ask. The API key is taken from AI Settings. |
| Endpoint | `icon_endpoint` | str |  |  | Base URL of the provider's API. |
| Image model | `icon_model` | str |  |  | Image model to request. |

## Source

- Plugin package: `chisurf/plugins/core/plugin_manager/`
- Manifest: {src}`chisurf/plugins/core/plugin_manager/manifest.json`
- UI spec: {src}`chisurf/plugins/core/plugin_manager/gui/plugins.view.json`
- UI spec: {src}`chisurf/plugins/core/plugin_manager/gui/plugins_emtk.view.json`
