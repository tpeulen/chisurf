---
title: The node editor
status: current
group: subsystems
updated: 2026-09-03
type: Subsystem
description: 'One graph control, drawn by emtk, for the light path, Global View, the provenance
  graph of MMFDB and the PTO inspector: the document, the control, the port numbers and the zoom.'
tags:
- subsystems
timestamp: '2026-10-06T22:45:08+02:00'
---

# The node editor

ChiSurf shows graphs in the light path simulator, in Global View, in MMFDB Admin (where a record comes
from) and in the PTO inspector. All of them are drawn by one control on [emtk](../plugins/chimol-emtk.md),
in `chisurf/emtk/node_editor/`:

* **Document** (`document.py`): the graph as a plain object, written as schema v1.
* **Node types** (`registry.py`, `model.py`) and the check of a graph (`validation.py`).
* **Control** (`control.py`): `GraphControl` draws the document through `emtk.nodes` and turns what the user
  does into edits; `NodeContentRenderer` draws what stands inside a node.
* **Look** (`style_settings.py`): what *Settings ▸ Plots* says about graphs.

| window | adds |
|---|---|
| Light path simulator | a double click in the palette makes a node; the beam path inside the nodes |
| Global View | `on_link` / `on_unlink`: the fit model decides whether a link is allowed; discs and squares (`MARK_SHAPES`) |
| MMFDB Admin, PTO inspector | nothing: they only show |

## Port numbers count per direction

An edge's `source_port` counts through the `outputs` of its source node, its `target_port` through the
`inputs` of its target. A flat number over all ports of a node (inputs first) decodes as another pin and the
edge is dropped or lands wrong; `test_easy_mode.py` of the light path simulator pins this. A graph file with
flat numbers is not translated: `GraphDocument.from_dict` drops an edge out of range and says so. Make such a
graph again with Easy Mode or *Reset to Default*.

## Zoom

Zoom scales the nodes. emtk's canvas zoom always moved positions, pins, links
and the grid; since 2026-09-03 it scales node *contents* too: while a node
submits, the painter re-shapes its glyphs at the zoom (Qt re-renders the face
crisp) and the non-font layout metrics scale with it — and since a node's body
*is* its laid-out content, the node itself shrinks and grows. `fit_to_content`
now solves the ordinary fit equation, so a dense graph — the beam path is the
standing example — frames its whole extent in the panel instead of being
panned at 1:1. An editor that wants the old canvas-only zoom sets
`EditorContext.scale_content = False`; a host scales the pixel sizes *it*
passes into the layout (item widths, plot sizes) by `nodes.content_scale()`.

## Related

* [lightpath-emtk-editor](../handover/lightpath-emtk-editor.md) — the beam-path
  port, and the screenshot harness run it introduced.
* [chimol-emtk](../plugins/chimol-emtk.md) — the toolkit underneath.

## Where to pick this up — release-readiness zoom (2026-10-06)

The emtk wheel root is fixed (`c429d3b`, included in `a1398e0`): the canvas
child is not scrollable, exponential zoom factors are symmetric, and handled
wheel input is consumed once. Equal opposite notches restore both scale and
panning within 1e-12 even with overflow; idle redraws do not repeat zoom.
65 targeted emtk/ChiSurf node tests passed.
No graph work remains in W5; W7 is the next programme front.
