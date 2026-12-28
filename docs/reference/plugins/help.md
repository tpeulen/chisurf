---
type: Plugin Reference
title: Documentation
description: Documentation browser and help resource viewer for ChiSurf.
resource: chisurf/plugins/core/help/
tags: [reference, plugins, help]
anchor: plugin-help
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-help)=
# Documentation

**In ChiSurf:** [Help → Documentation](chisurf:tool/help) · [guided tour](chisurf:guide/help)

Read the documentation of ChiSurf, find the tool for a task, and go from a page to the place in the program it describes.

## Steps

1. Type into the search field. Tools are listed first, with their place in the menu; then the pages. Words for the task work too: *anisotropy*, *convert ptu*, *E-S plot*.
2. Open a page. The line **In ChiSurf** above it has a button for each tool, panel or fit model the page is about.
3. A link inside a page opens another page, a paper in your web browser, or a tool.
4. **Ask Docs** answers questions from the documentation.

## Keyboard shortcuts

Ctrl is Command on a Mac.

| Shortcut | Action | Button |
|---|---|---|
| Ctrl+F | Move the keyboard to the search field | search field |
| Alt+Left | Back in the navigation history | Back |
| Alt+Right | Forward in the navigation history | Fwd |
| Alt+Home | Show the documentation start page | Home |
| Ctrl+Shift+A | Bring the Ask Docs pane to the front | Ask Docs tab |
| Ctrl+= or Ctrl++ | Larger document text | A+ |
| Ctrl+- | Smaller document text | A- |
| Ctrl+0 | Restore the application font size | Reset zoom |
| Ctrl+wheel or Shift+wheel | Zoom the document text (Shift+wheel for trackpads, where the system takes Ctrl+scroll) | A- / A+ |

## Reading a page

The text column is at most about 860 pixels wide and centred, so a line stays readable in a
maximised window; it narrows with the window. A figure narrower than the column is enlarged to
fill it (never past twice its own pixels). Click a figure to open it at full size: **Fit to window**
shows it whole, **Actual size** at its own pixels, **Zoom in** / **Zoom out** magnify.

## Ask Docs

The assistant reads the documentation only. It cannot load data or run a fit. Each answer ends with the pages it was read
from, as links; a page path the answer names becomes a link when the page exists. An answer for
which no page was opened says so: treat it as a suggestion. A failure (no provider, no key) is
shown with its reason.

## Problems

- A page is only a list of links or is missing: the documentation was not installed with the program. It is also on the web.
- A button of **In ChiSurf** opens a tool, but no control is marked: the control is on a page of the tool that is not open.

## Learn more

- Introduction: [Glossary](/getting_started/glossary.md), what the words of the program and of the pages mean
- Theory: [The application shell: settings, interface, account and help](/concepts/application_shell.md)
- Guide: [Asking the documentation](/guides/70_ask_the_documentation.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `help` |
| Menu path | Help → **Documentation** |
| Categories | Help |
| Version | 2.0.0 |
| Surfaces | cli, emtk, services |
| State namespace | `help` |

## Parameters

This plugin's window is an EMTK app without declarative parameter sections: its controls are described in the plugin's guide. Any fit/model parameter it edits is defined in the [parameter glossary](../parameters.md).

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `help.docs.list` | no | List all available documentation files with metadata. |
| `help.docs.read` | no | Read a documentation file and return its content. |
| `help.docs.save` | no | Save content to a documentation file. |
| `help.docs.search` | no | Search documentation files for matching text. |
| `help.docs.ask` | yes | Puts a question to ChiSurf's documentation and returns a grounded answer together with the pages it was taken from. Needs a language-model provider configured in Settings -> AI; the assistant can only browse, search and read documentation - it cannot load data, fit or run code. |
| `help.docs.contract` | no | Return the Help plugin workflow contract. |

## Source

- Plugin package: `chisurf/plugins/core/help/`
- Manifest: {src}`chisurf/plugins/core/help/manifest.json`
- UI spec: {src}`chisurf/plugins/core/help/gui/help_app.view.json`
