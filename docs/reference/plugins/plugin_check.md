---
type: Plugin Reference
title: Plugin-Check
description: Tests all ChiSurf plugins for startup errors and reports successes, failures, and skipped checks.
resource: chisurf/plugins/core/plugin_check/
tags: [reference, plugins, plugin-check, tools, miscellaneous]
anchor: plugin-plugin_check
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-plugin_check)=
# Plugin-Check

**In ChiSurf:** [Open the tool](chisurf:tool/plugin_check) · [guided tour](chisurf:guide/plugin_check)

Find out which tools fail to start on this computer, and why.

## Steps

1. Press [Test safe plugins only](chisurf:tool/plugin_check#test_safe) for a first look (ten tools), or **Test all plugins**. [Stop](chisurf:tool/plugin_check#stop) ends the run.
2. Sort the [table](chisurf:tool/plugin_check#check_rows) by **Status** and select a row with *fail*.
3. Read or copy the [details](chisurf:tool/plugin_check#plugin_details) and send them with a report.

## Results

A check builds the plugin's native window in a separate process, on throw-away settings, draws it at two window sizes and closes it. pass means that worked without an error; fail means it raised, logged an error or did not finish in time (30 s, 5 s in a safe sweep). A check says the window opens, not that the analysis behind it is right. Nothing a check does reaches your own settings or your home folder.

## The table

One row per discovered plugin, built-in and your own. It sorts on any column (click a header, again to reverse), filters from the box above it and lets the header's right-click menu choose the columns.

- Plugin: the plugin's menu path.
- Status: pass, fail, skipped (blacklisted), Qt only (no native window yet), no GUI, or pending (no sweep has reached it yet).
- Source: built-in, or user for a plugin in your own plugin directory.
- Depends on: plugins that must load first; optional ones are counted.
- Error: the first line of the startup error.

A failure that names a missing module usually means that an optional package is not installed: see [Packages](chisurf:settings/packages).

Select a row to read the plugin's details on the right: module, version, dependencies and any dependency problem, the description, and for a failed check the whole error and traceback, which you can select with the mouse and copy.

## The buttons

Test all plugins checks every plugin; Test safe plugins only the first ten, with a short timeout. Stop ends the sweep and terminates the plugin being checked. Refresh rescans the plugin folders and clears the results. Clear blacklist takes every plugin off the blacklist.

Delay between plugins is the pause between two checks (0 to 5 s). Skip blacklisted leaves out the plugins that failed five checks in a row.

## Learn more

- Theory: [The application shell: settings, interface, account and help](/concepts/application_shell.md)
- Guide: [Checking that every plugin starts (Plugin Check)](/guides/96_plugin_check.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `plugin_check` |
| Menu path | not in the menus (opened from a hub or another tool); display name Tools → Miscellaneous → **Plugin-Check** |
| Categories | Tools, Miscellaneous |
| Version | 2.1.0 |
| Surfaces | emtk |
| State namespace | `plugin_check` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Delay between plugins | `delay` | float |  | 0.0 … 5.0 (step 0.1) | Pause between two plugin checks so the machine is not overloaded; Stop stays responsive during the pause. |
| Skip blacklisted | `skip_blacklisted` | bool |  |  | Do not check plugins that failed five times in a row; they show as skipped. |

## Source

- Plugin package: `chisurf/plugins/core/plugin_check/`
- Manifest: {src}`chisurf/plugins/core/plugin_check/manifest.json`
- UI spec: {src}`chisurf/plugins/core/plugin_check/gui/plugin_check_emtk.view.json`
