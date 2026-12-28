---
type: Manual Page
title: Saving and loading networks
description: By default, the Global view plugin displays all models / fits in the current ChiSurf instance.
tags: [manual, fitting, global-analysis, plugins]
---

# Saving and loading networks

The Global View displays all fits of the current ChiSurf session. **Save** in its toolbar writes the network -- every parameter with its value and fixed flag, and which parameter follows which -- to a GraphML file. The file starts like this:

```xml
<?xml version='1.0' encoding='utf-8'?>
<graphml xmlns="http://graphml.graphdrawing.org/xmlns">
  <key id="d0" for="node" attr.name="node.idx" attr.type="long" />
  <key id="d1" for="node" attr.name="node.type" attr.type="string" />
  <key id="d2" for="node" attr.name="node.name" attr.type="string" />
  <key id="d3" for="node" attr.name="fit.idx" attr.type="long" />
  <key id="d4" for="node" attr.name="local.idx" attr.type="long" />
  <key id="d5" for="node" attr.name="fixed" attr.type="boolean" />
  <key id="d6" for="node" attr.name="name" attr.type="string" />
  <key id="d7" for="node" attr.name="param.uid" attr.type="string" />
  <key id="d8" for="node" attr.name="owner.uid" attr.type="string" />
  <key id="d9" for="node" attr.name="owner.id" attr.type="string" />
  <key id="d10" for="node" attr.name="value" attr.type="double" />
  <key id="d11" for="edge" attr.name="kind" attr.type="string" />
  <graph edgedefault="directed">
    <node id="0">
```

The file has one node per fit and per parameter, with the attributes listed in the `key` elements. An edge of the kind `link` runs from the parameter that follows (`source`) to the one it follows (`target`); an edge of the kind `ownership` joins a parameter to its fit.

**Load…** gives the matched parameters the state of the file: values, fixed flags and links. A link that the file does not have is broken; computed values are left alone. A parameter is matched by its unique identifier, or -- for a file from another session -- by the position of its fit and its name, so the fits must then be open in the same order as when the file was saved. The status line says how many parameters and links were applied.

Files saved before version 26.1 (`edgedefault="undirected"`) do not say which parameter follows which. Their values and fixed flags are applied; the links stay as they are, and a message says so. Set the links and save the network again.

```{image} figures/globalview_before_load.png
:align: center
```

```{figure} figures/globalview_after_load.png
:width: 100%

The two IBH sample fits of the [overview](overview.md) after their link was removed (top, "0 linked") and after **Load…** of the network saved before (bottom): the lifetime `t0` of the second fit follows the first again ("1 linked").
```
