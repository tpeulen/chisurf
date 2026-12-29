# Flow Maps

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

- Introduction: [Introduction to imaging](docs/getting_started/intro_imaging.md)
- Theory: [Pair correlation and flow maps: where molecules go](docs/concepts/pair_correlation.md)
- Theory: [Image correlation: one correlation array, four methods](docs/concepts/image_correlation.md)
- Guide: [Pair correlation and flow maps: measuring where molecules go](docs/guides/55_pair_correlation.md)
- Guide: [Planning a scan: which dwell time measures D best?](docs/guides/45_scan_precision.md)
- Literature: {cite}`hebert2005`; {cite}`digman2009`
