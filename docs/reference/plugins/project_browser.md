---
type: Plugin Reference
title: Open Project
description: Browse, save, restore, export, and import ChiSurf projects using the MMFDB database with version control.
resource: chisurf/plugins/core/project_browser/
tags: [reference, plugins, project-browser, tools, project]
anchor: plugin-project_browser
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-project_browser)=
# Open Project

**In ChiSurf:** [Open the tool](chisurf:tool/project_browser) · [guided tour](chisurf:guide/project_browser)

Save the whole session (datasets, fits, parameters and their links) as a version in the project database, find it again and restore it.

## Steps

1. Press [Refresh](chisurf:tool/project_browser#refresh) to list the projects you may see. **Show public** adds those that others have shared.
2. Find a project: the [search](chisurf:tool/project_browser#search) compares names, IDs, owners and notes.
3. Open a project row to see its [versions](chisurf:tool/project_browser#versions). The project row itself stands for the newest one.
4. [Inspect Stored Version](chisurf:tool/project_browser#inspect) lists datasets, fits, parameter values and the version it was made from, without touching your session.
5. [Open / Restore](chisurf:tool/project_browser#open) replaces the current session by this version.
6. [Save Current Project](chisurf:tool/project_browser#save) stores the session as a new version. A new project needs a name.

**Export .cs.pto** writes one version to a file; **Import Project** reads such a file into the database, shows its contents first and gives new IDs to records that are already there.

## Results

Every save adds a version; older ones are never changed. The notes you write with a version are what tells them apart later: say what changed.

## Problems

- Restoring replaces the session. Save it first.
- **Delete Version** hides one version after a question. The other versions stay.
- A grey button: you may read the project but not change it. Only its owner and administrators can.

## Learn more

- Theory: [The measurement database: records, provenance and who may change them](/concepts/measurement_database.md)
- Guide: [Saving and reopening projects](/guides/saving_projects.md)
- Manual: [Saving & exporting the results](/manual/saving__exporting_the_results.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `project_browser` |
| Menu path | not in the menus (opened from a hub or another tool); display name Tools → **Open Project** |
| Categories | Tools, Project |
| Version | 1.0.0 |
| Surfaces | emtk |
| State namespace | `project_browser` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Search | `search` | str |  |  | Search stored project names, identifiers, owners and version notes. The list reloads when you press Enter or click away. |
| Show public | `show_public` | bool |  |  | Include projects made readable to other authenticated users. |
| Show ID | `show_id` | bool |  |  | Show or hide the ID column (the project or version identifier). Undecided, it shows when the list is wide enough. |
| Show status | `show_status` | bool |  |  | Show or hide the Status column (the state of a version's last operation). Undecided, it shows when the list is wide enough. |
| Project name | `name` | str |  |  | Name a new project; a new version of an existing project keeps its project name. |
| Visibility | `visibility_name` | choice |  | choices: Private, Public | Private is visible to its owner; public is readable by any authenticated user. |
| notes | `notes` | code_editor |  |  | Optional notes recorded with the new version. |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `project_browser.list` | no | List the readable project versions, grouped by project. |
| `project_browser.save` | no | Save the current session as a new version of a project. |
| `project_browser.restore` | no | Restore the exact session snapshot stored with a project version. |
| `project_browser.export_csp` | no | Export a project version as a .pto file. |
| `project_browser.import_preview` | no | Check a project file against the database before importing it. |
| `project_browser.import_csp` | no | Import a project file as new project versions. |
| `project_browser.delete_version` | no | Delete one project version. |
| `project_browser.create_branch` | no | Start a branch from a project version. |
| `project_browser.list_branches` | no | List the branches of the readable project versions. |
| `project_browser.version_graph` | no | Return the version history of a project as a graph. |
| `project_browser.artifacts` | no | List the artifacts stored with a project version. |
| `project_browser.parameters` | no | List the parameters stored with a project version. |

## Source

- Plugin package: `chisurf/plugins/core/project_browser/`
- Manifest: {src}`chisurf/plugins/core/project_browser/manifest.json`
- UI spec: {src}`chisurf/plugins/core/project_browser/gui/project_browser_emtk.view.json`
