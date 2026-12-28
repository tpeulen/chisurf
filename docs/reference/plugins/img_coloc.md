---
type: Plugin Reference
title: Colocalization
description: Two-channel colocalization (Pearson, Manders, Costes, Li ICQ) on TIFF stacks and photon-stream images, with an interactive intensity scatter gate.
resource: chisurf/plugins/microscopy/img_coloc/
tags: [reference, plugins, img-coloc, spectroscopy, imaging]
anchor: plugin-img_coloc
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-img_coloc)=
# Colocalization

**In ChiSurf:** [Open the tool](chisurf:tool/img_coloc) · [load the example](chisurf:example/img_coloc) · [guided tour](chisurf:guide/img_coloc)

Find out whether two labelled species are in the same places of an image, from the intensities of two channels.

## What goes in

An image with two channels: a TIFF file, or a photon file (TTTR) of a scan. [Load example](chisurf:example/img_coloc) brings one with a known answer.

## Steps

1. Pick the [image](chisurf:tool/img_coloc#file). Inside [Image Tools](chisurf:tool/imaging_tools) it comes from the step **Browser**.
2. Choose **Channel A** and **Channel B**.
3. Set background and [thresholds](chisurf:tool/img_coloc#auto_threshold) as described below, the same way for every image you compare.
4. Press [Run](chisurf:tool/img_coloc#run_coloc).
5. Check the [registration](chisurf:tool/img_coloc#Significance%20%2F%20profile.fold), then read the [coefficients](chisurf:tool/img_coloc#metric_rows).

## Background and thresholds

Every coefficient is computed on **background-subtracted** data, and most of them
only on pixels that are **above threshold** in both channels.

* **Background** is a per-channel offset (dark counts, out-of-cell signal).
  Leaving it in inflates Manders' overlap coefficient badly and shifts the
  thresholds, and with them M1 and M2. Pearson's coefficient over all pixels does
  not change with a constant offset, only with a background that varies over the
  image. *Auto background* takes the lower 5 % quantile of each channel; override
  it with a measured dark level if you have one.
* **Thresholds** decide what "present" means. Choosing them by hand is the single
  largest source of colocalization numbers that cannot be compared between
  images or between people. **Costes thresholds** derive them from the data: an
  orthogonal (total-least-squares) regression of the channel pair is walked
  downwards until the pixels *below* it are no longer positively correlated —
  everything below that point is indistinguishable from uncorrelated background.

## Results

| Coefficient | Question it answers | Range |
| --- | --- | --- |
| **Pearson PCC** | Do the two intensities *co-vary*? | −1 … +1 |
| **Manders MOC** | Do the two signals *co-occur* (no mean subtraction)? | 0 … 1 |
| **Manders M1** | What fraction of channel A's intensity sits where B is present? | 0 … 1 |
| **Manders M2** | The mirror question for channel B. | 0 … 1 |
| **Li ICQ** | Do both channels deviate from their means in the same direction? | −0.5 … +0.5 |
| **Spearman** | Is the relation monotonic (even if not linear, e.g. saturation)? | −1 … +1 |
| **Colocalized area fraction** | What share of the image is above both thresholds? | 0 … 1 |

M1 and M2 are the pair to report when the two species are present in very
different amounts — a protein can be 90 % colocalized with a marker while the
marker is only 10 % colocalized with the protein, and one Pearson number cannot
say that.

## Is it more than chance?

Two dense stainings correlate simply because both fill the cell. The **Costes
randomization test** measures that baseline: one channel is scrambled in
PSF-sized blocks (destroying the spatial relation while keeping the intensity
distribution and the local texture) many times, and the measured Pearson
coefficient is compared against the resulting null distribution.

* Report the **p-value**: the fraction of randomized images with a *lower*
  correlation than the real one. Colocalization is conventionally called
  significant at **p > 0.95**.
* Set **Block (px)** to the PSF width. Too small and the test destroys the
  image's own texture, making almost anything look significant.
* The **Seed** keeps a published number reproducible.

## First check: registration

The **van Steensel CCF** shifts channel B horizontally and recomputes Pearson's
coefficient at every offset.

* A peak at shift **0** — the channels are registered; the correlation is real.
* A peak **away from 0** — chromatic aberration or a misaligned detector. Fix the
  registration first; every coefficient above is meaningless until you do.
* A **flat** profile — no spatial relation at all.

## The intensity scatter and the gate

The *Intensity scatter* tab is the joint histogram: channel A horizontally,
channel B vertically, each pixel one entry. Colocalized structures form a
diagonal cloud; segregated ones sit along the axes.

Drag the blue rectangle to **gate** a population. The gated pixels light up in
the *Colocalized pixels* map and get their own Pearson/Manders values in the
table, which is how you check whether a subpopulation (say, only the brightest
puncta) behaves differently from the whole image.

## Where the correlation lives, and in which direction

* **PCC vs intensity** — PCC computed inside intensity bins (versus channel A,
  channel B and the A/B ratio). Correlation only in the bright bins means real
  structures on an uncorrelated background; correlation collapsing at the top of
  the range means a saturating detector.
* **CCF map (2-D)** — the full cross-correlation plane. Prefer it over the 1-D
  profile for registration: a purely *vertical* offset leaves the horizontal
  profile peaking at zero.

## Punctate signal: count objects, don't correlate pixels

For discrete spots (vesicles, foci) the coefficients above answer the wrong
question — sparse puncta sit mostly on empty background, so the correlation is
dominated by the co-occurrence of nothing. Tick **Object analysis** instead:

* both channels are segmented into particles;
* each object's distance to the nearest object of the other channel is measured;
* the tool reports how many have a partner within the **Tolerance (px)** — set it
  to the optical resolution — how many centres fall inside an object of the other
  channel, and the median distance, all in both directions.

The **Objects** tab shows 1 = A only, 2 = B only, 3 = both; **Object distances**
shows the nearest-neighbour distribution (a spike at short distance = real
coincidence, a broad one = chance).

## Analysing only part of the image

Open **Region of interest**, pick a brush size and paint on the *Channel A* map (**Channels** tab).
Background, thresholds, the null model, the profiles and every coefficient are
then computed inside that region only, and its area fraction is reported.
Switch on **Paint ROI** (and **Erase** to take pixels back), paint with the brush, and release the pointer to recompute. **Clear ROI** restores the whole image.

## Command line

```
img-coloc IMAGE.ptu -a green -b red --auto-background --costes-threshold \
          --costes-test --ccf-shift 12 --json
```

## Problems

- The coefficients are high for any two channels: the light of one dye reaches both detectors (crosstalk). Measure samples with one dye each.
- The values change between images of the same sample: thresholds were set by hand. Use **Costes thresholds**.
- Colocalized does not mean bound: the resolution of the microscope is about 200 nm. Use FRET for contact within 10 nm.

## Learn more

- Introduction: [Introduction to imaging](/getting_started/intro_imaging.md)
- Theory: [Colocalization: what the coefficients actually measure](/concepts/colocalization.md)
- Guide: [Two-channel colocalization](/guides/38_colocalization.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `img_coloc` |
| Menu path | not in the menus (opened from a hub or another tool); display name Spectroscopy → Imaging → **Colocalization** |
| Categories | Spectroscopy, Imaging |
| Version | 1.0.0 |
| Surfaces | cli, emtk |
| State namespace | `img_coloc` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Settings

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Setup | `setup_name` | setup_selector |  |  | Detector setup whose named windows (green, red, …) become the pickable image channels — the same vocabulary as the rest of ChiSurf. Setups are created in the Detector Def tool. Leave it empty to use the raw detector channels stored in the file; it does not apply to camera images. |
| Image | `filename` | data_source |  |  | The image to analyse: a TIFF stack, or a photon-stream file (PTU/HT3/…) reconstructed into a confocal-scan image — one channel per detector window of the setup above, or per raw routing channel when no setup is picked. Browse the disk, load a dataset registered in the database, or drop a file here. |
| Channel A | `channel_a` | choice |  | choices: `channel_names` | First channel of the pair. With a detector setup this lists its named windows (green, red, …); otherwise the channels found in the file (available after the first run). |
| Channel B | `channel_b` | choice |  | choices: `channel_names` | Second channel of the pair. Manders M1 answers 'how much of A sits with B', M2 the mirror question, so the A/B order matters for those two coefficients. |
| Frame | `frame` | int |  | -1 … 100000 (step 1) | Which frame of the stack to analyse. -1 (default) sums every frame, which maximises the signal-to-noise of the coefficients; pick a single frame to follow a time series. |
| Axis order | `channel_axis_mode` | choice |  | choices: auto, first axis | Only for images whose axes are unlabelled. 'auto' treats a short leading axis (≤ 4 planes) as the channels and anything longer as frames; 'first axis' forces the leading axis to be the channels. TIFFs written with ImageJ/OME metadata are read exactly as labelled and ignore this. |
| Setup | `setup_pick` | choice |  | choices: `setup_choices` | Detector setup whose named windows (green, red, …) become the pickable image channels — the same vocabulary as the rest of ChiSurf. Setups are saved in Setup: Channel Definition (inside Image Tools the hub's Setup supplies them). Keep the raw detector channels to use the routing channels stored in the file; it does not apply to camera images. |
| View | `view_tab` | choice |  | choices: `tab_titles` | Bring any result view forward, also when the row of tabs is wider than the window. |

### Background / thresholds

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Auto background | `auto_background` | bool |  |  | Estimate each channel's background as a low intensity quantile of that channel and subtract it. A constant offset does not change Pearson over all pixels, but it changes Manders' overlap coefficient and, through the thresholds, M1 and M2: subtract it before comparing numbers. |
| Quantile | `background_quantile` | float |  | 0.0 … 0.5 (step 0.01) | Quantile used by the automatic background estimate. 0.05 (the lower 5 %) is the conventional choice: low enough to sit in dark/out-of-cell pixels, high enough not to be a single outlier. |
| Background A | `background_a` | float |  |  | Intensity subtracted from channel A before anything else. Filled in by the estimate; type your own value (e.g. a measured dark level) to override it. |
| Background B | `background_b` | float |  |  | Intensity subtracted from channel B before anything else. |
| Costes thresholds | `auto_threshold` | bool |  |  | Derive both thresholds from the data instead of by hand: an orthogonal regression of the channel pair is walked downwards until the pixels below it are no longer positively correlated. Everything below that point is indistinguishable from uncorrelated background. Hand-picked thresholds are the single largest source of irreproducible colocalization numbers. |
| Threshold A | `threshold_a` | float |  |  | A pixel counts as 'channel A present' above this background-subtracted intensity. Filled in by the Costes search when that is enabled. |
| Threshold B | `threshold_b` | float |  |  | A pixel counts as 'channel B present' above this background-subtracted intensity. |

### Scatter gate

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Gate active | `gate_enabled` | bool |  |  | Restrict the gated coefficients to a rectangle in the intensity-vs-intensity plane. Drag the blue rectangle on the 'Intensity scatter' tab to set it, or type the bounds below; the gated pixels are highlighted in the 'Colocalized pixels' map. |
| A min | `gate_a_min` | float |  |  | Lower channel-A intensity of the gate rectangle. |
| A max | `gate_a_max` | float |  |  | Upper channel-A intensity of the gate rectangle. |
| B min | `gate_b_min` | float |  |  | Lower channel-B intensity of the gate rectangle. |
| B max | `gate_b_max` | float |  |  | Upper channel-B intensity of the gate rectangle. |
| Gate regions | `gates` | region_list |  |  | Every gate on the intensity scatter in one list: the typed box, a painted population, an ellipse or polygon drawn on the plane. Tick to include, ~ for everything outside, and pick how they combine — a cloud AND a threshold, not one overriding the other. |
| Paint gate | `paint_gate` | bool |  |  | Paint a population on the intensity scatter with the brush; it combines with the typed box and the drawn regions. Right-drag pans while painting. |

### Region of interest

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Brush (px) | `brush_size` | int |  | 1 … 64 | Edge length of the square brush used to paint the region of interest on the Channel A map. Painting restricts every coefficient — thresholds, the null model and the profiles — to that region, the way a hand-drawn cell outline should. |
| Paint ROI | `paint_roi` | bool |  |  | Paint an analysis region on the Channel A map with the brush; releasing the pointer recomputes with that region. (The Qt tool painted with a modifier key.) |
| Erase | `erase` | bool |  |  | Erase painted pixels (region or scatter gate) with the same brush instead of adding. |

### Objects (punctate signal)

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Object analysis | `object_analysis` | bool |  |  | Segment both channels into discrete particles and count how many coincide. This is the right question for puncta (vesicles, foci): on sparse spots the intensity coefficients are dominated by the empty background between them and report almost nothing. |
| Tolerance (px) | `object_distance` | float |  | 0.0 … 100.0 (step 0.5) | Centre-to-centre distance within which two objects count as coincident. Set it to the optical resolution — nothing can be localised better than the PSF, so demanding an identical centroid would only measure noise. |
| Min size (px) | `object_min_size` | int |  | 1 … 10000 | Objects smaller than this are discarded as noise. |
| Smoothing (σ px) | `object_smoothing` | float |  | 0.0 … 10.0 (step 0.5) | Gaussian smoothing applied before segmenting; use it when shot noise fragments single objects into several. |
| Split touching objects | `object_split` | bool |  |  | Separate objects that touch, with a distance-transform watershed. Helps dense puncta; over-segments irregular shapes. |

### Significance / profile

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Costes randomization test | `costes_test` | bool |  |  | Scramble one channel in PSF-sized blocks many times and compare the measured correlation against that null distribution. It answers the question the coefficients cannot: is this correlation more than what random co-occurrence of two dense stainings would give? Colocalization is conventionally called significant at p > 0.95. Costs one correlation per randomization. |
| Block (px) | `costes_block` | int |  | 1 … 64 | Edge length of the scrambled blocks. Use the PSF width in pixels: smaller blocks destroy the image's own texture and make almost anything look significant, larger ones throw away resolution. |
| Randomizations | `costes_randomizations` | int |  | 10 … 10000 | Size of the null distribution. 100–200 is enough for a p-value quoted to two decimals; more only sharpens the tail. |
| Seed | `costes_seed` | int |  | 0 … 1000000 | Seed of the random generator, so the same image and settings always give the same p-value (a reported number stays reproducible). |
| van Steensel shift (px) | `ccf_max_shift` | int |  | 0 … 200 | Largest horizontal shift of the cross-correlation profile; 0 disables it. The profile peaks at 0 for true colocalization and away from 0 when the channels are misregistered — the standard check for chromatic aberration before trusting any coefficient. |
| Profile bins | `profile_bins` | int |  | 4 … 200 | Number of intensity bins in the 'PCC vs intensity' profiles. Fewer bins average more pixels per point (smaller error bars), more bins resolve where in the brightness range the correlation changes. |
| Histogram bins | `bins` | int |  | 8 … 1024 | Bins per axis of the intensity scatter (joint histogram). More bins resolve fine structure in the cloud; fewer make sparse images look continuous. |
| Log histogram | `log_histogram` | bool |  |  | Show the intensity scatter on a logarithmic count scale, so the sparse bright tail stays visible next to the dense background cloud. |

## Source

- Plugin package: `chisurf/plugins/microscopy/img_coloc/`
- Manifest: {src}`chisurf/plugins/microscopy/img_coloc/manifest.json`
- UI spec: {src}`chisurf/plugins/microscopy/img_coloc/gui/coloc.view.json`
- UI spec: {src}`chisurf/plugins/microscopy/img_coloc/gui/coloc_emtk.view.json`
