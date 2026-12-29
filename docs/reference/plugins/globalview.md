---
type: Plugin Reference
title: Global View
description: Interactive network graph for visualizing and managing parameter relationships across fits in global analysis.
resource: chisurf/plugins/core/globalview/
tags: [reference, plugins, globalview, tools, views]
anchor: plugin-globalview
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-globalview)=
# Global View

**In ChiSurf:** [Tools → Views → Global View](chisurf:tool/globalview) · [guided tour](chisurf:guide/globalview)

See how the parameters of all open fits depend on each other, and link them to make a global fit.

## Steps

1. Open at least two fits, then this window. The [network](chisurf:tool/globalview#Network) shows fits and parameters.
2. Drag from one parameter onto another: the first now takes the value of the second. [Link](chisurf:tool/globalview#link_selected) does the same for two selected ones.
3. Check in the [factor graph](chisurf:tool/globalview#representation) which parameters are shared.
4. Fit them together in the main window: select **Global Dataset** in **Datasets**, add a fit with the model `Global fit`, add the fits to its **Local fits** and press **Fit**. A single fit run alone only takes the values it follows.
5. [Save](chisurf:tool/globalview#save_network) the links to use them for other datasets.

## The network

Global View draws every open fit, every parameter in it, and every **link**
between parameters. A link makes one parameter *follow* another: the follower is
no longer estimated, it takes the master's value. That is what makes a fit
global — two datasets sharing one lifetime are two fits whose `tau` parameters
are linked.

## Results

| Node | Meaning |
| --- | --- |
| **fit** (blue, large) | one dataset being fitted |
| **plugin group** (orange, large) | a registered out-of-fit parameter group — a plugin's working model |
| **free parameter** (purple) | estimated by the fit |
| **linked parameter** (green) | follows another parameter |
| **fixed parameter** (grey) | held at its value; shown only with **Include fixed** |

Thin grey lines are *ownership*: they join a parameter to the fit or group it
belongs to, and mean nothing else. The bright cyan arrows are the links, and
they point **at the master**. **Connect base** adds dim lines between the
owners themselves — every fit *and* every plugin group — which is how a
plugin's working model is shown sitting with the fits it can be linked to
rather than off on its own.

## The factor graph

**Show ▸ Factor graph** draws the same fits as the posterior a global fit
estimates. Each dataset is a **square**: its likelihood. It is joined to the
**variables** it depends on, *links resolved*: a follower is no variable of
its own, since its value is its master's, so a lifetime two datasets share is
**one** variable joined to both squares, drawn gold (*shared*). The follower
hangs off it by its link arrow, and a held parameter, shown with **Include
fixed**, is *evidence* on the square that reads it.

| Node | Meaning |
| --- | --- |
| **likelihood** (blue square) | one dataset: the data and the model that predicts it |
| **shared variable** (gold) | read by two or more likelihoods: what makes the fit global |
| **variable** (purple) | read by one likelihood only |
| **linked parameter** (green) | a follower, beside the variable it takes its value from |
| **fixed parameter** (grey) | evidence: held, read by one likelihood |

The status line counts the likelihoods, the variables, the shared ones by name,
and the **independent blocks**. Two blocks mean two groups of datasets with no
variable in common: however many links were drawn, they are two separate fits
in one window.

## Links and values

- **Link two parameters** — drag from one parameter onto another. The one you
  dragged from becomes the follower, and the arrow you drew is the arrow that
  stays: it points at the master. Or click both (the first is the master) and
  press **Link**.
- **Break a link** — break the arrow in the network, or select the follower and
  press **Unlink**. Tick **all** to unlink every parameter in every fit.
- **Move things** — drag a node to move it. Drag the background with the middle
  button to pan, wheel to zoom, **Fit view** to fit the graph back into the panel.
- **Edit a parameter** — click its node; it appears in **Selection** with the fit
  it belongs to and its role. Double-click a value to type a new one; a
  follower's value is its master's and does not open, and a bound opens only
  while **Bounds** is ticked.
- **Everything at once** — the **Parameters** panel is a table of every
  parameter in every fit and every registered group, filterable, with value,
  bounds, fixed state and the row it follows. Type a row number into
  **Link row** to link, clear it to unlink. Right-click the header to pick the
  columns, **Shade values** to colour values by size, **Export…** to write the
  table to CSV. Clicking a row selects its node.
- **Arrange the panels** — every panel is a dock: drag its tab to float it, drop
  it onto another region to dock it there. The arrangement is remembered.

A link that would make a cycle (A follows B follows A) is refused, with the
parameters named.

## Staying in step with the fits

**Refresh** rebuilds the network from the current fits and lays it out again;
use it whenever the picture and the fits disagree.

With **auto** ticked (the default) that happens by itself when a fit or a link
changes — cheaply. Change events are coalesced into one wake-up, and the layout
only re-runs when the network's *shape* changed: a parameter appearing,
disappearing, or becoming fixed / linked / free. A fit running for a thousand
iterations changes values, not shape, so it costs nothing here. Untick **auto**
to refresh only by hand; the status line then says when the picture has gone
stale.

## Layouts

The layout algorithm only decides where nodes go; it never changes the fit.
`kamada_kawai` and `spring` pull linked parameters together, which makes shared
parameters visible at a glance; `shell` and `spectral` expose structure in a
large network. **Spread** grows the network past the panel edges when it is too
crowded to read — pan and zoom to explore it.

## Saving

**Save** writes the network as GraphML (`.graphml`): values, fixed flags, and which parameter follows which.
**Load…** gives the open fits exactly that state: a link the file does not have is
broken, and computed values are left alone. This is how a linking scheme is reused
on a new set of datasets; open them in the same order as when the file was saved.

A file of an earlier version (`.gml`, or `.graphml` saved before 26.1) does not say which
parameter follows which. Its values and fixed flags are applied, the links stay as
they are, and a message says so.

## Problems

- The picture does not show the current fits: press **Refresh**.
- Two datasets still give different values: the link is missing, or it was drawn the other way round. The arrow points at the parameter that keeps its value.
- Link only what is physically the same: the lifetime of the same dye in the same buffer, not the background of two detectors.

## Learn more

- Theory: [Global analysis: one value fitted against all the data](/concepts/global_analysis.md)
- Theory: [Factor graphs: the structure ChiSurf fits through](/concepts/factor_graphs.md)
- Theory: [Parameter uncertainty: priors, posteriors and sampling](/concepts/parameter_uncertainty.md)
- Guide: [Global analysis: linking parameters across fits](/guides/60_global_analysis.md)
- Manual: [Global view: overview](/manual/overview_3.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `globalview` |
| Menu path | Tools → Views → **Global View** |
| Categories | Tools, Views |
| Version | 2.0.0 |
| Surfaces | cli, emtk, services |
| State namespace | `globalview` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Toolbar

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| auto | `auto_refresh` | bool |  | Redraw when a fit or a link changes. Changes are coalesced and the layout only re-runs when the network's shape changed, so a running fit costs nothing here. Untick to refresh by hand. |
| all | `unlink_all` | bool |  | Unlink applies to EVERY parameter in every fit, not just the selection. |

### View

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Show | `representation` | choice | choices: Parameter network (`network`), Factor graph (`factor graph`) | Parameter network: every fit with the parameters it owns, and an arrow from each linked parameter to the one it follows. Factor graph: each dataset's likelihood (a square) over the variables it depends on, links resolved -- a parameter shared by two datasets is one variable joined to both, drawn gold, and a follower hangs off its master. |
| Layout | `graph_layout` | choice | choices: kamada_kawai, spring, shell, arf, spectral | Algorithm that places the nodes: kamada_kawai and spring keep linked parameters near each other, shell and spectral expose structure. |
| Node size (px) | `node_size` | float | 4 … 40 (step 1) | Radius of a parameter node, in pixels; fits and factors are drawn larger. |
| Spread | `graph_scale` | float | 0.2 … 8 (step 0.1) | Spread the network beyond the panel (pan and zoom to read it): how a crowded graph is pulled apart without changing its layout. |
| Connect base | `connect_owners` | bool |  | Draw a line between every pair of owners -- every fit AND every registered parameter group (ndX, a calculator) -- so a plugin's working model sits with the fits it can be linked to. Visual only: it links nothing. |
| Include fixed | `include_fixed` | bool |  | Show parameters held fixed; they cannot be fitted but can still be linked. In the factor graph they are evidence: a grey node on the likelihood that reads them. |

### Parameters

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Shade values | `shade_values` | bool |  | Colour Value and Error cells by their magnitude, each column over its own range. |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `globalview.graph.build` | no | Build a parameter relationship graph from fit objects. |
| `globalview.parameters.list` | no | List all parameters across fits with their values, bounds, and link status. |
| `globalview.parameters.link` | no | Link two parameters by name across fits. |
| `globalview.parameters.unlink` | no | Unlink a parameter. |

## Source

- Plugin package: `chisurf/plugins/core/globalview/`
- Manifest: {src}`chisurf/plugins/core/globalview/manifest.json`
- UI spec: {src}`chisurf/plugins/core/globalview/gui/globalview.view.json`
