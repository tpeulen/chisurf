---
type: Plugin Reference
title: Spot Finder
description: Detect spots and regions in imaging data and persist them, with their pixels, into the measurement's container.
resource: chisurf/plugins/microscopy/spot_finder/
tags: [reference, plugins, spot-finder, spectroscopy, imaging, detection]
anchor: plugin-spot_finder
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-spot_finder)=
# Spot Finder

**In ChiSurf:** [Open the tool](chisurf:tool/spot_finder) · [load the example](chisurf:example/spot_finder) · [guided tour](chisurf:guide/spot_finder)

Find the objects in an image, such as molecules, beads or cells, and store them as regions for a later analysis.

## What goes in

A photon file (TTTR) of a scan, or an image. [Load example](chisurf:example/spot_finder) simulates a field with four objects.

## Steps

1. Pick the image and choose a [Workflow](chisurf:tool/spot_finder#workflow), a set of settings for one kind of object.
2. Press [Preview](chisurf:tool/spot_finder#Preview) and look at the [regions](chisurf:tool/spot_finder#Regions). Change **Threshold** and **Min area** until they are the objects you see.
3. For an object that was missed, tick [Pick by clicking](chisurf:tool/spot_finder#Pick%20by%20clicking), click on it and press **Add picks**.
4. Press [Detect](chisurf:tool/spot_finder#Detect). The regions are written.
5. Fit the lifetime of each region with [Region MLE](chisurf:tool/region_mle).

## The detectors

| Method | What it does | When |
|---|---|---|
| `watershed` | smooth, threshold, split objects that touch by a distance transform | objects that touch — the default |
| `threshold` | connected components of the thresholded image, no splitting | well-separated objects; a watershed can only ever *over*-split a lone spot |
| `log` | Laplacian-of-Gaussian scale space | spots of unknown width — it reports each spot's own σ |
| `dog` | difference-of-Gaussians; the cheaper approximation of `log` | as above, faster, slightly less accurate about the width |

For `log` and `dog` the **Threshold** is a minimum of the scale-normalised
response −σ²∇²(G_σ ∗ I), which is linear in the image: it is
in image units, and an image ten times brighter needs a threshold ten times
higher. The `camera_spots` default of 0.05 suits images scaled to about one;
on photon counts, scan it (Preview, watch the region count).

`log` and `dog` answer *where and how wide*, and the file needs *which pixels*,
so each spot becomes a disc of radius `√2·σ` — the width the detector measured,
not one chosen in advance. Overlapping discs are arbitrated by distance, so a
contested pixel goes to the nearer centre and no photon is counted twice.

## Workflows

A **Workflow** is a set of settings with a name. Choosing one replaces every setting.

Shipped: **single_molecule** (the standard one, and the pipeline the lifetime
fit has always been run on), **camera_spots** (a LoG scale space, `min_area` 2
to reject hot pixels), **objects** (connected components, no splitting).

The same workflows are available on the command line:

```
spot-finder workflows                       # what is shipped
spot-finder detect FILE …                   # the standard workflow
spot-finder detect --workflow camera_spots FILE …
spot-finder run recipe.json FILE …          # a recipe of your own
spot-finder detect --save-workflow mine.json FILE …
```

An option you do not type does not override the workflow; an unknown setting in
a document is **refused**, never ignored, because a misspelled key that runs at
the default records a parameter that never took effect.

## Picking by hand

A threshold finds every object or none. Click the image on the **Regions** tab
and a 2-D Gaussian is fitted to what is under the cursor: the click seeds it and
the fit decides, so a click two pixels off still lands on the object, and the
region gets the width the fit measured. A fit that does not converge is refused
with a reason rather than leaving an ellipse where nothing was found. **Add
picks** makes them part of the detection — only where nothing was found already,
since a pick is an object the detector missed, not a second claim on one it got.

## Results

Each detection is a **pair** in the measurement's container: an `image_data`
label raster and a `region_table` measuring it, joined by the `label` column.
Both are needed — a table of centroids and areas is readable and cannot be
fitted, because a fit reaches a region's photons through its *pixels*.

One row per region, always, including regions a later analysis skips. Name the
detection and two attempts on one field can be compared instead of replacing
each other.

## Batch

Every input gets a row in the **Run** tab — `ok`, `empty`, `failed` or
`skipped` — with the reason beside it.  A file in which nothing was found stays in the list.

## Problems

- Hundreds of tiny regions: noise. Raise **Smoothing σ** or **Min area**.
- Two objects are one region: use the method `watershed`. One object is cut in two: use `threshold`.
- Nothing is found on photon counts with `camera_spots`: its threshold is meant for images scaled to one.

## The example

**Load example** simulates a scan with four objects of known lifetimes (1.0, 3.6, 2.2 and 0.6 ns) on two detectors and the instrument response that belongs to it.

## Learn more

- Introduction: [Introduction to imaging](/getting_started/intro_imaging.md)
- Theory: [Single-particle tracking](/concepts/particle_tracking.md)
- Theory: [Regions and their properties](/concepts/region_properties.md)
- Guide: [Finding spots and objects in an image](/guides/84_spot_finder.md)
- Guide: [Regions: selecting pixels, measuring what you selected](/guides/48_regions.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `spot_finder` |
| Menu path | not in the menus (opened from a hub or another tool); display name Spectroscopy → Imaging → **Spot Finder** |
| Categories | Spectroscopy, Imaging, Detection |
| Version | 1.0.0 |
| Surfaces | cli, emtk, services |
| State namespace | `spot_finder` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Detection

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Imaging files | `files` | path_list |  |  | Photon or camera image file(s) to detect in. Drag-drop to add. |
| Workflow | `workflow` | choice |  | choices: `workflow_choices` | The recipe. single_molecule is the standard one — the pipeline the Region MLE has always been fitted on. Picking a workflow replaces every setting below with that recipe's; edit them afterwards to deviate from it. |
| Detection name | `name` | str |  |  | Stem the regions are stored under, so two detections of the same field can be compared instead of one replacing the other. |
| Analysis region | `regions` | region_list |  |  | Confines the search. The threshold is computed from these pixels alone, so the rest of the frame does not set it — which is the point of restricting an analysis to one cell or one illuminated patch. Empty = the whole frame. |

### Detector

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Method | `method` | choice |  | choices: `method_choices` | watershed splits objects that touch; threshold does not, which is right when they do not; log and dog measure each spot's own width. |
| Threshold | `threshold` | float |  | -1.0 … 1000000.0 | Intensity level; below 0 computes an Otsu level. For log/dog it is the smallest response of a spot, in image units: an image ten times brighter needs a threshold ten times higher. Below 0 is then 0.2 (log) or 0.5 (dog), for an image scaled to one. |
| Smoothing σ | `sigma` | float |  | 0.0 … 100.0 | Gaussian smoothing before thresholding. Smoothing is what stops a single noisy pixel becoming an object. |
| Peak footprint | `peak_footprint_size` | int |  | 1 … 100 | Square footprint side for the watershed's local-maxima seeds. Larger merges nearby seeds, which is how over-splitting is cured. |

### Spot width (log / dog)

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Smallest σ (px) | `min_sigma` | float |  | 0.1 … 100.0 | Smallest spot width to look for, in pixels. A diffraction-limited spot has σ ≈ 0.21 λ / NA. |
| Largest σ (px) | `max_sigma` | float |  | 0.1 … 100.0 | Largest spot width to look for, in pixels. |
| Scales | `num_sigma` | int |  | 2 … 100 | Number of scales between them (log only). |
| Overlap | `overlap` | float |  | 0.0 … 1.0 | Spots overlapping by more than this fraction are merged, the larger kept. |

### Filters

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Min area (px) | `min_area` | int |  | 1 … 100000 | Smaller regions are dropped. 2 is what separates an object from a hot camera pixel: a spot covers several pixels, a defect covers exactly one. |
| Max area (px) | `max_area` | int |  | 0 … 10000000 | Larger regions are dropped; 0 disables. An aggregate is not a molecule, and it is the one that dominates a brightness histogram. |
| Clear border | `clear_border` | bool |  |  | Drop regions touching the frame edge. A partly-imaged object has a truncated area and a biased centroid — but on a crowded field this can remove most of the data. |

### Pick by clicking

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Fit window (px) | `pick_window` | int |  | 5 … 99 | Side of the square the fit sees. Wide enough to hold background as well as the spot — a window cropped to the spot has no baseline — and narrow enough not to contain the neighbouring spot, which is what pulls a fit sideways. |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `spot_finder.detect.run` | yes | Detect regions in one or more images and write them to their containers. |
| `spot_finder.workflow.list` | no | Return the shipped detection workflows, the standard one first. |
| `spot_finder.workflow.prepare` | no | Resolve detection inputs from a cross-plugin workflow context, without running. |
| `spot_finder.contract.describe` | no | Return the RPC contract. |

## Source

- Plugin package: `chisurf/plugins/microscopy/spot_finder/`
- Manifest: {src}`chisurf/plugins/microscopy/spot_finder/manifest.json`
- UI spec: {src}`chisurf/plugins/microscopy/spot_finder/gui/spot_finder.view.json`
