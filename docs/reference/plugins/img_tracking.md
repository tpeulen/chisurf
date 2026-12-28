---
type: Plugin Reference
title: Particle Tracking
description: 'Single-particle tracking: detect diffraction-limited particles in every frame, link them into trajectories by exact assignment with gap closing, and fit the diffusion coefficient and anomalous exponent from the mean squared displacement.'
resource: chisurf/plugins/microscopy/img_tracking/
tags: [reference, plugins, img-tracking, spectroscopy, imaging]
anchor: plugin-img_tracking
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-img_tracking)=
# Particle Tracking

**In ChiSurf:** [Spectroscopy → Imaging → Particle Tracking](chisurf:tool/img_tracking) · [load the example](chisurf:example/img_tracking) · [guided tour](chisurf:guide/img_tracking)

Follow single particles through a movie and determine from their paths how fast they move and how.

## What goes in

A movie (TIFF stack) with separate bright particles. [Load example](chisurf:example/img_tracking) brings one with a known answer; with [Simulate](chisurf:tool/img_tracking#use_simulation) you choose the answer yourself.

## Steps

1. Pick the movie.
2. Choose the [Detector](chisurf:tool/img_tracking#method) and its threshold.
3. Set the [Max step](chisurf:tool/img_tracking#max_distance) (pixels) between two frames.
4. Enter pixel size (µm) and frame interval (s).
5. Press [Track](chisurf:tool/img_tracking#computed) and check the marks in the [Movie](chisurf:tool/img_tracking#Movie).
6. Read *D* and the plot of the [mean squared displacement](chisurf:tool/img_tracking#MSD).

## Results

* How fast do the particles move — `D`, with an error bar.
* Is the motion ordinary diffusion, confined, or directed — the anomalous
  exponent `α`.
* How precisely is a single particle localised — `σ`, which comes out of the fit
  for free.

## The three stages

### 1. Detect

Particles are found in every frame independently. The **wavelet** detector is a
multiscale product: it suppresses the background and rejects single hot pixels
without any intensity threshold, and holds up at low signal-to-noise. The
**quantile** detector thresholds the raw frame and is cheaper, but needs bright,
well-separated spots on a flat background.

**Check the detections per frame** in the report against what you expect. This is
the cheapest diagnostic in the whole tool and it catches most problems:

| What you see | Cause |
| --- | --- |
| far more detections than particles | threshold too low; noise is being tracked |
| markers flicker on and off | threshold too high |
| detections on empty background | threshold too low, or `Min area` = 1 |

Scrub the **Z slice** slider on the **Movie** view (or press **Play**): markers that follow the particles
mean detection is working.

### 2. Link

Which detection in the next frame is the same particle? Solved as a global
assignment rather than nearest-neighbour, because when two particles approach
each other both can claim the same neighbour and the answer would depend on
iteration order.

**`Max step` is the whole safety margin.** Set it from the physics, never from what
makes the tracks look longest. The rms step of a Brownian particle is
`sqrt(4·D·dt)` per frame, and 37 % of the steps are longer. Use two to three times
the rms step: twice loses 2 % of the steps, three times about 0.01 %. Too large and
distinct particles get joined; too small and every trajectory shatters.

**Crowding is what breaks tracking**, not the algorithm. When particles come
within the linking distance of one another the assignment is genuinely
ambiguous. In simulations where 10 % of particles had a neighbour inside the
linking distance, up to a quarter of the tracks merged two different particles
and `D` scattered by a factor of two. On a sparse field the same code recovers
identity exactly. If you cannot make the field sparser, image faster: the linking
distance shrinks with the frame interval.

Look at the **Trajectories** view. A track that jumps abruptly across the field
is an identity swap, and each one invents a displacement that never happened.

### 3. Transport

The mean squared displacement is fitted with

```
MSD(τ) = 4·D·τ^α + 4·σ²
```

Three things about that formula are worth knowing:

**The offset is not optional.** `σ` is the localisation uncertainty and adds a
constant to every lag. Fit without it and that constant lands in `D`, inflating
it — badly for slow particles.

**Only short lags are used.** The MSD at lag *n* of a track of length *N*
averages just *N−n* overlapping displacements, so the tail is noisy and
correlated. A quarter of the lags is the default.

**`D` and `α` are nearly degenerate.** A fit too high in one is too low in the
other and the curve still passes through the points. Fitting both roughly
quadruples the spread of `D`. Leave **Fit anomalous exponent** off unless the
question genuinely is whether the motion is anomalous — and then read `α`'s error
bar before concluding anything from it.

## The error bars

They come from **resampling whole tracks**, not from the fit covariance. The covariance of a fit assumes independent residuals, and MSD
points at different lags are built from overlapping displacements of the same
trajectories. Measured against simulations with a known `D`, the covariance error
bar covered the truth in 4 runs out of 20. Resampling tracks gives 20 out of 20.

The report lists **"Read with care"** notes whenever the numbers should not be
taken at face value — too few tracks, a large relative error, an unresolved `α`.
They are worth reading before quoting anything.

## Simulate first

Tick **Simulate** and the tool generates a movie of Brownian particles with a `D`
you choose. Use this to find out what your frame rate, particle
density and signal level can actually resolve, and the only way to know the right
answer while you learn to read the output. If the tracker cannot recover a known
`D` from a simulation resembling your data, it will not recover an unknown one
from the real thing.

## Units

Leave **Pixel size** and **Frame interval** at 1 to work in pixels and frames.
Set them and `D` comes out in µm²/s and `σ` in µm. With a fitted `α` other than 1
the unit of `D` is µm²/s^α, and values with different `α` cannot be compared
directly.

## Problems

* Tracking runs on **one channel**. Combining channels first would blur the spots
  it has to localise; colocalisation between channels is a different question.
* **Track length and mobility are correlated.** Fast particles exceed `Max step` or
  leave the focal plane sooner, so short tracks over-represent fast motion and long
  tracks slow motion. `Min track length` lowers the noise per track but removes fast
  particles preferentially: check that `D` does not change with it.
* **Gap closing asserts that nothing else could have been there.** Keep
  `Max gap` small and check what changing it does to `D`.
* A **drifting sample** looks like directed motion. Correct drift first
  (Spectroscopy › Imaging › Drift Correction) — this tool cannot tell the two apart.

## Learn more

- Introduction: [Introduction to imaging](/getting_started/intro_imaging.md)
- Theory: [Single-particle tracking](/concepts/particle_tracking.md)
- Guide: [Particle tracking: from spots to a diffusion coefficient](/guides/50_particle_tracking.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `img_tracking` |
| Menu path | Spectroscopy → Imaging → **Particle Tracking** |
| Categories | Spectroscopy, Imaging |
| Version | 1.0.0 |
| Surfaces | cli, emtk, services |
| State namespace | `img_tracking` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Movie

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Image stack | `filename` | file |  |  | TIFF-like image stack or photon-stream file. Tracking runs on one channel at a time, because combining channels first would blur the very spots it has to localise. |
| Channel | `channel` | int |  | 0 … 63 | Which channel to track in. |
| Max frames | `max_frames` | int |  | 0 … 1000000 | Track at most this many frames; 0 uses all of them. Lower it for a first look at a long acquisition. |

### Simulate instead

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Simulate | `use_simulation` | bool |  |  | Track a simulated movie instead of the loaded file. |
| True D (px²/frame) | `sim_diffusion` | float |  | 1e-06 … 10000.0 | Diffusion coefficient of the simulated particles, in pixels squared per frame. |
| Particles | `sim_n_particles` | int |  | 1 … 2000 | How many particles. Crowding is what breaks tracking: when particles come within the linking distance of one another the assignment is genuinely ambiguous and identities get swapped. |
| Frames | `sim_n_frames` | int |  | 2 … 5000 | Number of simulated frames. |
| Field (px) | `sim_size` | int |  | 32 … 2048 | Width and height of the simulated frame. Memory grows as frames × size²; a very large request is refused rather than allowed to exhaust the machine. |
| Spot amplitude | `sim_amplitude` | float |  | 1.0 … 100000.0 | Peak counts of a particle above background. |
| Background | `sim_background` | float |  | 0.0 … 100000.0 | Background level; shot noise is applied on top. |
| Seed | `sim_seed` | int |  | 0 … 1000000 | Random seed, so a simulation can be reproduced. |

### 1. Detect

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Detector | `method` | choice |  | choices: `method_options` | Wavelet is the multiscale-product detector: it suppresses the background and rejects single hot pixels without any intensity threshold, and holds up at low signal. Quantile thresholds the raw frame and is cheaper, but needs bright, well-separated spots on a flat background. |
| Threshold (σ) | `threshold` | float |  | 0.5 … 50.0 | Detection threshold in robust standard deviations of the wavelet response. Check the detections per frame in the report against what you expect before lowering it — noise admitted here becomes short spurious tracks that bias everything downstream. |
| Min area (px) | `min_area` | int |  | 1 … 1000 | Smallest connected bright region that can be a particle. A diffraction-limited spot is always wider than one pixel; a dead or hot camera pixel is exactly one. |
| Min separation (px) | `min_separation` | float |  | 0.0 … 200.0 | Two particles closer than this in the same frame are collapsed to the brighter one. Spots nearer than the point-spread function cannot be told apart anyway, and admitting both invents a particle for the linker to mis-assign. |

### 2. Link

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Max step (px) | `max_distance` | float |  | 0.1 … 1000.0 | Largest displacement that may be called the same particle between consecutive frames. This is the whole safety margin — set it from the physics, never from what makes the tracks look longest. The rms step of a Brownian particle is sqrt(4·D·dt) per frame and 37 % of the steps are longer: use two to three times the rms step. |
| Max gap (frames) | `max_frame_gap` | int |  | 0 … 100 | How many missing frames a track may bridge; 0 disables gap closing. Every closed gap asserts that nothing else could have been there, so keep it small and check what changing it does to the answer. |

### 3. Transport

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Pixel size (µm) | `pixel_size` | float |  | 1e-05 … 1000.0 | Physical pixel size. Leave at 1 to report D in pixels squared per frame. |
| Frame interval (s) | `frame_interval` | float |  | 1e-06 … 10000.0 | Time between frames. Leave at 1 to report D per frame. |
| Min track length | `min_track_length` | int |  | 3 … 10000 | Shortest track admitted to the fit. A higher value lowers the noise per track but removes fast particles preferentially, because they exceed the max step or leave the focal plane sooner: check that D does not change with it. |
| Fit anomalous exponent | `fit_alpha` | bool |  |  | Fit α as well as D instead of holding it at 1. Do this only when the question actually is whether the motion is anomalous: α and D are nearly degenerate, and fitting both roughly quadruples the spread of D. |
| Bootstrap resamples | `n_bootstrap` | int |  | 0 … 5000 | Resamples of the track set behind the error bars. The fit covariance cannot be used here — MSD lags share displacements and are strongly correlated, so its error bar covers the truth about one run in five. |
| Tracks drawn | `max_drawn_tracks` | int |  | 1 … 2000 | Upper limit of trajectories drawn in the plot, longest first. The fit always uses all of them. |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `img_tracking.jobs.track` | yes | Detect, link and fit transport for an image stack. |
| `img_tracking.jobs.simulate` | yes | Track a simulated movie of Brownian particles with a known D. |

## Source

- Plugin package: `chisurf/plugins/microscopy/img_tracking/`
- Manifest: {src}`chisurf/plugins/microscopy/img_tracking/manifest.json`
- UI spec: {src}`chisurf/plugins/microscopy/img_tracking/gui/tracking.view.json`
- UI spec: {src}`chisurf/plugins/microscopy/img_tracking/gui/tracking_emtk.view.json`
