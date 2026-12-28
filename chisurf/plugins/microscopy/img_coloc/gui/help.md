# Colocalization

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
csc img-coloc IMAGE.ptu -a ch0 -b ch1 --auto-background --costes-threshold \
              --costes-test --ccf-shift 12 --json
```

The command reads the raw detector channels: `ch0`, `ch1`, … are the routing channels of the file; an index (`-a 0 -b 1`) counts them in this order.

## Problems

- The coefficients are high for any two channels: the light of one dye reaches both detectors (crosstalk). Measure samples with one dye each.
- The values change between images of the same sample: thresholds were set by hand. Use **Costes thresholds**.
- Colocalized does not mean bound: the resolution of the microscope is about 200 nm. Use FRET for contact within 10 nm.

## Learn more

- Introduction: [Introduction to imaging](docs/getting_started/intro_imaging.md)
- Theory: [Colocalization: what the coefficients actually measure](docs/concepts/colocalization.md)
- Guide: [Two-channel colocalization](docs/guides/38_colocalization.md)
