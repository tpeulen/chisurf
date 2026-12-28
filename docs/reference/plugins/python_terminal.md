---
type: Plugin Reference
title: Python Terminal
description: 'ChiSurf''s built-in Python console as a terminal pane: tmux-style tabs, splits and floating windows around the console engine.'
resource: chisurf/plugins/core/python_terminal/
tags: [reference, plugins, python-terminal, tools, system]
anchor: plugin-python_terminal
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-python_terminal)=
# Python Terminal

**In ChiSurf:** [Tools → System → Python Terminal](chisurf:tool/python_terminal) · [guided tour](chisurf:guide/python_terminal)

Type Python commands that work with the data and fits of the running ChiSurf, or use a shell of your computer.

## Steps

1. [New](chisurf:tool/python_terminal#new) opens a pane, [Python](chisurf:tool/python_terminal#python) one with the Python prompt.
2. Type `api.list_fits(statistics=True)` and press Enter: you see your fits with their χ²ᵣ.
3. Type `api.` and press Tab for everything else.

## Panes

The window can be divided into tabs and parts. A pane is a shell (`▮`) or the Python console of ChiSurf (`🐍`). The **Console** dock of the main window is this tool on
the window's own console.

- **New** (Ctrl+T) opens a pane of the active pane's kind.
- **Python** opens a Python pane; **Terminal** (Python Terminal, Console dock) opens a shell pane.
- **Split ⇥** / **Split ⇣** divide the active pane side by side or stacked.
- **Close** (Ctrl+W) ends the active pane; Ctrl+Tab cycles panes. Drag a tab out to float it.

Shell panes work on macOS and Linux only; on Windows use Python panes. In a shell pane
Ctrl+C with a selection copies it, Ctrl+V pastes, the wheel scrolls back.

Both kinds run code **as you**: nothing is sandboxed.

## The Python pane

A Python prompt inside the running application: the objects at the prompt are the objects the
windows show. Type an expression and press Enter; the value comes back under `Out[n]:`.

| Name | What it is |
| --- | --- |
| `cs` | the `chisurf` package |
| `gui` | the main window |
| `api` | the session's `ChiSurfAPI` (fits, datasets, parameters) |
| `np`, `os` | numpy, os |
| `_`, `__`, `___` | the last three results |
| `In`, `Out` | every input, every result |

`api.list_fits(statistics=True)` lists the fits with their χ²ᵣ; a command that changes a fit is one
**Undo** step.

## Editing

- Enter runs a complete statement, or opens an indented continuation line (`for i in range(3):`);
  a **blank line** ends the block. Shift+Enter always adds a line.
- **Tab** completes against the live objects; **Shift+Tab** or `(` shows the call signature.
- **Up / Down** walk the history, filtered by what you typed; **Ctrl+R** searches it.
- Ctrl+K / Ctrl+U cut to the end / start of the line, Ctrl+Y puts it back, **Ctrl+L** clears.
- **Ctrl+C** without a selection interrupts the running cell (and drops the cells queued behind
  it); with no cell running it abandons the input. With a selection it copies.
- Pasted `>>>` and `In [1]:` prompts are stripped.

## Magics and help

`%lsmagic` lists the `%` commands, `%quickref` is a one-page summary. `%run -i script.py` runs a
file in this namespace; `%time`, `%timeit`, `%prun` time and profile; `%who`, `%whos`, `%history`;
`%edit thing` prints where its source is (`file:line`); `!ls` runs a shell command, `files = !ls`
captures it. `obj?` shows type, signature and docstring in a pane below the transcript, `obj??`
the source; **Esc** closes it.

## Plots and images

A matplotlib figure appears under the cell that drew it (`plt.show()` at once); anything with
`_repr_png_` / `_repr_svg_` shows as its picture; `display(array)` draws a numpy image.
Right-click an image for **Copy image** / **Save image as…**.

## Macros and long commands

**Macro ▸ Record** collects what runs in the main window's console; click again to save a `.cm.py`,
replayed with **Macro ▸ Run Macro…** or `%run -i`.

A cell runs beside the window, not in it: the window keeps drawing, `print` output appears as it
is written, and a strip over the input shows **Running…** with the elapsed time, how many cells
wait behind it and an **Interrupt** button. Enter while a cell runs queues the next one.
**Ctrl+C** or **Interrupt** stops the cell with `KeyboardInterrupt` at its next Python line; a cell
inside one long C call (`time.sleep(60)`, a large numpy operation) stops when that call returns.
`gui.…` calls are made by the window between two frames, so a cell can open tools and focus docks
safely; `api` talks to the session directly. The transcript keeps the last `gui.console.max_blocks`
lines.

## Problems

- An error names a line of your command: read its last line first. The window and your data are not affected by it.
- *name … is not defined*: import the module first, for example `import numpy as np`.
- A command changed a fit by mistake: press **Undo** in the main window.

## Learn more

- Theory: [Terminal and Python console: shells and Python inside the session](/concepts/terminal.md)
- Guide: [Terminal panes: shells and Python side by side](/guides/110_terminal.md)
- Guide: [Driving ChiSurf from its console](/guides/59_console.md)
- Manual: [ChiSurf Global Settings](/reference/settings.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `python_terminal` |
| Menu path | Tools → System → **Python Terminal** |
| Categories | Tools, System |
| Version | 1.0.0 |
| Surfaces | emtk |

## Parameters

This plugin's window is an EMTK app without declarative parameter sections: its controls are described in the plugin's guide. Any fit/model parameter it edits is defined in the [parameter glossary](../parameters.md).

## Source

- Plugin package: `chisurf/plugins/core/python_terminal/`
- Manifest: {src}`chisurf/plugins/core/python_terminal/manifest.json`
