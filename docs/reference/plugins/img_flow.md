---
type: Plugin Reference
title: Flow Maps
description: 'Map the velocity field of a sample from its own correlations — one arrow per tile, over the image. No model and no fit: the velocity is read off where a correlation peak is. Ships a simulated demo whose flow profile is known, so the arrows can be checked.'
resource: chisurf/plugins/microscopy/img_flow/
tags: [reference, plugins, img-flow, spectroscopy, imaging]
anchor: plugin-img_flow
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-img_flow)=
# Flow Maps

**In ChiSurf:** [Open the tool](chisurf:tool/img_flow) · [load the example](chisurf:example/img_flow) · [guided tour](chisurf:guide/img_flow)

Measure in which direction and how fast the content of an image moves, for each area of the image. The tool finds the movement from the shift of a correlation peak between frames and needs no model of the movement.

## What goes in

An image series: a photon file (TTTR) of a scan with many frames, or a TIFF stack. [Load example](chisurf:example/img_flow) simulates a scan with a known flow.

## Steps

1. Click the row of the [image series](chisurf:tool/img_flow#filename) in the table at the top.
2. Enter the pixel size and check the times of the scan under [Scanner](chisurf:tool/img_flow#Scanner.fold).
3. Set the [tile size](chisurf:tool/img_flow#tile) (pixels) and the number of [frame lags](chisurf:tool/img_flow#n_lags).
4. Press [Map flow](chisurf:tool/img_flow#computed).
5. Read the [arrows](chisurf:tool/img_flow#Flow%20field), then raise [Min. quality](chisurf:tool/img_flow#min_quality) until areas without movement have none.

## The two estimators

**STICS** correlates each tile against itself a few frames later. Directed
transport carries the correlation peak away from zero lag by the distance the
sample travelled, so a straight line through the tracked peaks is the velocity
vector. Two-dimensional, direct, and blind to a flow too slow to shift the peak
at all.

**Pair correlation** asks a different question: correlate a position with the
position δ away and see *when* molecules arrive. The peak time is a transit
time, so the speed is δ/τ. One-dimensional along the fast scan axis, but
resolved down to the pixel — and it is the only one that can report **no
transport** rather than slow transport, which is what a barrier looks like.

They share no kernel. Agreement between them is real evidence.

## Settings

**Tile (px)** is the spatial resolution of the map. Smaller localizes the flow
but holds fewer molecules and leaves the peak less room to travel; larger
averages distinct flows into one arrow. Several focus waists across is the usual
compromise.

**The lag range must keep the peak inside the tile.** Its displacement is
`v × lag × frame_time ÷ pixel_size` pixels. Overshoot and the correlation map,
being periodic, wraps the peak round to the opposite side — where the tracker
follows it happily and fits a straight line through a displacement that has
*changed sign*. Measured on a phantom flowing at 2 pixels per frame through a
16-pixel tile: the right magnitude, the wrong direction, and a respectable
R² of 0.7. Tiles where that happened are refused and counted; the summary says
how many.

**The scanner clock is the measurement.** The frame time and the pixel size are
what turn a peak displacement into µm/s. A wrong one scales every arrow by the
same factor with nothing looking wrong.

* A photon file fills in **Pixel dwell (µs)**, **Line time (ms)** and **Frame time (ms)**. They are
  measured from the scanner's markers, so the way back of the beam is included.
* An image file has no times: enter them. Times that you entered, or that the detector setup gave,
  stay when the next file is opened; the times of a photon file do not, because they belong to that
  file. A line or frame time of 0 is derived from the dwell, without the way back of the beam. For a
  scan of 256 × 256 pixels of 20 µs with a frame time of 1.66 s this makes every velocity 27 % too
  high.
* The lines at the top of **Scanner** say which three times are used and where each comes from. If
  the image has no times and nobody gave any, a line below them says so. The report of a map names the times
  it was made with.
* The pixel size is never filled in from the file. Take it from the acquisition software.

## Results

| Number | Meaning |
| --- | --- |
| mean speed | over the tiles that passed the quality threshold |
| coherence | 1 = one direction everywhere, 0 = arrows at random |
| quality | goodness of the straight line fitted through the tracked peaks |
| refused tiles | the peak left the tile; shorten the lag range |

A **low coherence with a high mean speed** is a structured flow — a channel
profile, counter-rotating cells — not a failed measurement. Both low together
means there is no flow.

## Accuracy

**Where the flow shears inside a tile, the magnitude reads low.** Measured on a
simulated cellular flow: direction correct to ±3°, correlation r = 0.996, and
the speed **20 % low**. On a uniform flow the same estimator is accurate to a
few percent, and shrinking the tile does *not* remove the bias — the correlation
peak of a deforming pattern is smeared as well as displaced.

Read a flow map as a reliable picture of **where the sample is going** and a
conservative estimate of **how fast**. The demo makes this concrete: its
simulated channel has a peak speed of 2 µm/s and the tool reports about 1.5.

**Sub-pixel drift needs the Gaussian estimator**, which is the default. A centre
of mass over a window narrower than the peak locks to whole pixels and
overstated the velocity by 19 % at 0.2 pixels per frame.

## Problems

1. **Did any tile escape?** The summary says so. Shorten the lag range.
2. **Does a region you know is static go blank** when you raise the quality
   threshold? Peak jitter fitted to a line is always *some* velocity, so an
   unfiltered map paints a convincing flow field onto a sample that has none.
3. **Does the other estimator agree?** They share no kernel.
4. **Does reversing the flow reverse the arrows?** Nothing else catches a
   mirrored axis, and a mirrored axis inverts the physics while every number
   stays plausible.

## Scripts

```bash
csc img-flow demo                       # simulate a scan with a known flow profile
csc img-flow map scan.ptu --tile 24 --lags 5 --pixel-size 100 --json
csc img-flow methods                    # what each estimator can and cannot see
```

## Learn more

- Introduction: [Introduction to imaging](/getting_started/intro_imaging.md)
- Theory: [Pair correlation and flow maps: where molecules go](/concepts/pair_correlation.md)
- Theory: [Image correlation: one correlation array, four methods](/concepts/image_correlation.md)
- Guide: [Pair correlation and flow maps: measuring where molecules go](/guides/55_pair_correlation.md)
- Guide: [Planning a scan: which dwell time measures D best?](/guides/45_scan_precision.md)
- Literature: {cite}`hebert2005`; {cite}`digman2009`

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `img_flow` |
| Menu path | not in the menus (opened from a hub or another tool); display name Spectroscopy → Imaging → **Flow Maps** |
| Categories | Spectroscopy, Imaging |
| Version | 1.0.0 |
| Surfaces | cli, emtk, services |
| State namespace | `img_flow` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Settings

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Image | `filename` | data_source |  | The acquisition to map: a TIFF stack, or a photon stream (PTU/HT3/…) reconstructed into a confocal scan. It needs at least three frames — a flow map measures what moved *between* frames, so a single image carries no velocity at all. If you have never run one, press Load example: it simulates a scan whose flow profile is known, so the arrows can be checked against a number. |
| Channel | `channel` | choice | choices: `channel_names` | Image channel to map. Pick the one whose molecules are moving; a structural channel that never changes has no correlation peak to track. |
| Estimator | `method` | choice | choices: STICS — where the peak moves (`stics`), Pair correlation — when it arrives (`pcf`) | How a velocity is read. STICS tracks how far the correlation peak travels between frame lags: two-dimensional and direct, but blind to a flow too slow to shift the peak at all. Pair correlation asks *when* molecules arrive a distance away: one-dimensional along the fast scan axis, resolved per pixel, and the only one that can report no transport rather than slow transport — which is what a barrier looks like. Neither fits a transport model, so there is nothing to initialise. |
| Tile (px) | `tile` | int | 4 … 512 | Side of the sub-region each arrow is computed from — the spatial resolution of the map, and the setting that decides the whole result. Smaller localizes the flow but holds fewer molecules and leaves the peak less room to travel; larger averages distinct flows into one arrow. Several focus waists across is the usual compromise. |
| Frame lags | `n_lags` | int | 2 … 64 | STICS only: correlate frame i against frames i+0 … i+N-1. The peak has to stay inside its tile over that whole range — its displacement is v × lag × frame time ÷ pixel size. Overshoot and the correlation map, being periodic, wraps the peak round to the other side, where a straight line fits a confident velocity pointing the wrong way; such tiles are refused and counted rather than reported. |
| Pair distance (px) | `distance` | int | 1 … 128 | Pair correlation only: how far apart the two correlated points are. Too small and the transit time falls below the line period; too large and molecules do not survive the trip, so the peak drowns. Run two distances and check the scaling: a flow peak moves as δ, a diffusive one as δ². |
| Min. quality | `min_quality` | float | 0.0 … 1.0 | Arrows below this are not drawn. It is not cosmetic: peak jitter fitted to a straight line always yields a slope, and a slope is a speed, so an unfiltered map paints a convincing flow field onto a sample that has none. Raise it until a region you know is static goes blank. |

### Scanner

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Pixel dwell (µs) | `pixel_duration_us` | float | 0.001 … 1000000.0 | Time the beam spends on each pixel. A photon file fills it in from the scanner's markers; an image file has none, so enter it. Line and frame times left at zero are derived from it, without the way back of the beam. |
| Frame time (ms) | `frame_duration_ms` | float | 0.0 … 1000000.0 | Time from the start of one frame to the start of the next. This is the clock a STICS velocity is measured against: an error scales every arrow. A photon file fills it in from the scanner's markers. Zero derives it from the line time, without the way back of the beam. |
| Line time (ms) | `line_duration_ms` | float | 0.0 … 1000000.0 | Time from the start of one line to the start of the next, the way back included; the clock the pair-correlation lags are measured against. A photon file fills it in from the scanner's markers. Zero derives it from the dwell, without the way back. |
| Pixel size (nm) | `pixel_size_nm` | float | 0.01 … 100000.0 | Physical pixel size. Every velocity scales linearly with it, so an uncertain pixel size is an equally uncertain µm/s. |

### Display and estimator

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Arrow scale | `arrow_scale` | float | 0.05 … 50.0 | Multiplies the drawn arrow length. Display only — it never touches the numbers, and the caption under the field says what scale was used. |
| Tile step (px) | `step` | int | 0 … 512 | Distance between neighbouring tile origins. Zero uses half a tile, so tiles overlap — which smooths the field without adding information. Set it equal to the tile size for independent tiles. |
| Background | `subtract_average` | choice | choices: Each frame's own mean (`frame`), Also the time-average (immobile) (`stack`) | 'Each frame's own mean' removes the offset. 'Also the time-average' additionally removes whatever never moves — the immobile fraction — which otherwise adds a correlation peak fixed at zero lag and drags every velocity towards zero. On a sample with genuinely stuck material the difference is large. |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `img_flow.map.compute` | yes | Map the velocity field of an image stack or photon stream. |
| `img_flow.methods.list` | no | List the estimators and what each of them can and cannot see. |
| `img_flow.demo.create` | yes | Simulate a photon stream with a known flow profile and write it as PTU. |
| `img_flow.contract.describe` | no | Return the RPC contract descriptor. |

## Source

- Plugin package: `chisurf/plugins/microscopy/img_flow/`
- Manifest: {src}`chisurf/plugins/microscopy/img_flow/manifest.json`
- UI spec: {src}`chisurf/plugins/microscopy/img_flow/gui/flow.view.json`
- UI spec: {src}`chisurf/plugins/microscopy/img_flow/gui/flow_emtk.view.json`
