---
type: Plugin Reference
title: Code Editor
description: Shared multi-document code/text editor with project navigation, symbols, diagnostics, and optional Python LSP integration.
resource: chisurf/plugins/core/code_editor/
tags: [reference, plugins, code-editor, tools, system]
anchor: plugin-code_editor
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-code_editor)=
# Code Editor

**In ChiSurf:** [Tools → System → Code Editor](chisurf:tool/code_editor) · [guided tour](chisurf:guide/code_editor)

Write and run Python scripts and notebooks that use ChiSurf.

## Steps

1. Press [New](chisurf:tool/code_editor#new), open a file, or choose **File → Open Notebook…** for an example.
2. Write in the [text area](chisurf:tool/code_editor#editor_text).
3. Press [Run](chisurf:tool/code_editor#run). [Where it runs](chisurf:tool/code_editor#run_endpoint) is chosen beside it: in the running ChiSurf, with your data and fits, or in a program of its own.
4. Read the text it prints in the dock **Output**.

[Lint](chisurf:tool/code_editor#check) looks for errors without running the script.

## Problems

- A script that runs in ChiSurf can change your data and fits. Save the project first.
- *Def* and *Hint* do nothing: switch **Enable Python LSP** on under **Settings**.

Ctrl is Command on a Mac.

## Keyboard shortcuts

Every shortcut calls what the matching button or menu item calls; tooltips name them.

| Shortcut | Action | Button |
|---|---|---|
| Ctrl+S / Ctrl+Shift+S | Save / Save As | File menu |
| Ctrl+O / Ctrl+N / Ctrl+W | Open / New / Close the document | File menu |
| Ctrl+F | Show the find bar | Edit → Find |
| F3 | Select the next match (wraps) | Next |
| Shift+F3 | Select the previous match (wraps) | Prev |
| Esc | Hide the find bar | Close find |
| F12 | Go to the Python definition (needs the Python LSP) | Def / Navigate → Go to definition |
| Ctrl+Space | Ask for completions (needs the Python LSP) | Hint / Edit → Hint |
| Alt+Left / Alt+Right | Back / forward through caret positions | Back / Fwd |

On a Mac, Option+arrow moves by word, so Back and Forward are Cmd+[ and Cmd+].

## Navigation history

A jump records where the caret was and where it landed: Go to definition, a
find match on another line, an outline or diagnostic entry, and a click ten or
more lines from the previous caret. Back returns to the earlier position and
Forward goes on again; a new jump after going back drops the forward positions.

## Menus and docks

- **File**: New, Open…, **Folder…** (the project folder the Project dock shows), Save, Save As…,
  **Reload** (the file from disk), **Open Notebook…** (the example notebooks ChiSurf ships, by
  group), Close.
- **Edit**: Find, Find next / previous, Hint. The find bar matches case, whole words or a
  **Regex** (Python syntax; the replacement is inserted as typed).
- **Settings**: Settings…, Show Line Numbers, Show Whitespace (also the **¶** toggle on the
  toolbar), Enable Python LSP (Def, Hint and the status line's LSP state need it).
- **Navigate**: Back, Forward, Go to definition.
- **View**: show or hide each dock: Project, Symbols, Diagnostics, Output, Kernel, Agent.
- **Run**: Run Script (Stop while it runs), Lint (Ruff check), Ruff Fix.

The **Project** dock is a table of the project folder (Name, Size, Kind, Date Modified; in a
narrow pane the last three give way to the name, and a row's tooltip lists them): click a file
to open it, expand a folder with its triangle, right-click a row to copy its path or name or
make it the project root. **Symbols** lists the classes, functions and methods of the active
Python document; click one to jump to it. **Kernel** is the terminal of the active notebook's
shell, with **Restart**; it says so when no notebook is open.

The **Agent** dock holds the AI assistant: choose the provider and what it may do, type a request,
press Enter. Its settings are in *File → Setup → Settings → AI Settings*.

## Learn more

- Theory: [Code Editor: scripts and notebooks inside the analysis session](/concepts/code_editor.md)
- Guide: [Notebooks that run inside ChiSurf](/guides/64_notebooks.md)
- Guide: [Driving ChiSurf from its console](/guides/59_console.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `code_editor` |
| Menu path | Tools → System → **Code Editor** |
| Categories | Tools, System |
| Version | 2.1.0 |
| Surfaces | emtk |
| State namespace | `code_editor` |

## Parameters

This plugin's window is an EMTK app without declarative parameter sections: its controls are described in the plugin's guide. Any fit/model parameter it edits is defined in the [parameter glossary](../parameters.md).

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `editor.document.list` | no | List open editor documents. |
| `editor.document.get` | no | Get an open editor document. |
| `editor.document.set` | no | Replace an open editor document. |
| `editor.document.apply_edits` | no | Apply text edits to an open editor document. |
| `editor.document.ruff_check` | no | Run Ruff on an open editor document. |
| `editor.document.ruff_fix` | no | Run Ruff fixes on an open editor document. |

## Source

- Plugin package: `chisurf/plugins/core/code_editor/`
- Manifest: {src}`chisurf/plugins/core/code_editor/manifest.json`
- UI spec: {src}`chisurf/plugins/core/code_editor/gui/editor_app.view.json`
