# Spot Finder

Find the objects in an image, such as molecules, beads or cells, and store them as regions for a later analysis.

## What goes in

A photon file (TTTR) of a scan, or an image. [Load example](chisurf:example/spot_finder) simulates a field with four objects.

## Steps

1. Select the images in the table at the top and press **Use selected**. Choose a [Workflow](chisurf:tool/spot_finder#workflow), a set of settings for one kind of object.
2. Press [Preview](chisurf:tool/spot_finder#Preview) and look at the [regions](chisurf:tool/spot_finder#Regions). Change **Threshold** and **Min area (px)** until they are the objects you see.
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
csc spot-finder workflows                       # what is shipped
csc spot-finder detect FILE …                   # the standard workflow
csc spot-finder detect --workflow camera_spots FILE …
csc spot-finder run recipe.json FILE …          # a recipe of your own
csc spot-finder detect --save-workflow mine.json FILE …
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

- Hundreds of tiny regions: noise. Raise **Smoothing σ** or **Min area (px)**.
- Two objects are one region: use the method `watershed`. One object is cut in two: use `threshold`.
- Thousands of regions on photon counts with `camera_spots`: its threshold of 0.05 is meant for images scaled to one. Raise **Threshold**.

## The example

**Load example** simulates a scan with four objects of known lifetimes (1.0, 3.6, 2.2 and 0.6 ns) on two detectors and the instrument response that belongs to it.

## Learn more

- Introduction: [Introduction to imaging](docs/getting_started/intro_imaging.md)
- Theory: [Single-particle tracking](docs/concepts/particle_tracking.md)
- Theory: [Regions and their properties](docs/concepts/region_properties.md)
- Guide: [Finding spots and objects in an image](docs/guides/84_spot_finder.md)
- Guide: [Regions: selecting pixels, measuring what you selected](docs/guides/48_regions.md)
