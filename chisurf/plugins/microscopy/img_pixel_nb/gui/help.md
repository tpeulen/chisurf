# Number & Brightness

Find out where in an image molecules form dimers or larger complexes: Number & Brightness (N&B) measures, pixel by pixel, **how many molecules** are in
the observation volume and **how bright each one is**, from the frame-to-frame
fluctuations of an image stack (Digman et al. 2008).

## What goes in

At least 50, better 100 or more, frames of the same field: a photon file (TTTR) of a scan or a TIFF stack. [Load example](chisurf:example/img_pixel_nb) brings one with a known answer. The pixel dwell must be short compared with the time a molecule stays
in the focus, so that the fluctuation is not averaged out within one dwell. The
frame time must be long compared with it, so that the molecules have exchanged when
the same pixel is measured again.

## What is computed

For every pixel, over the frames, the mean ⟨k⟩ and variance σ² give

| Map | Formula | Meaning |
| --- | --- | --- |
| B | σ²/⟨k⟩ | apparent brightness; 1 for immobile or Poisson-only pixels |
| N | ⟨k⟩²/σ² | apparent number |
| ε | (B − 1)/γ | molecular brightness, counts per pixel dwell per molecule |
| n | γ⟨k⟩/(B − 1) | molecule number |

An **analog** detector with gain S, offset k₀ and read-noise variance σ₀² uses
I = ⟨k⟩ − k₀ and V = σ² − σ₀²: B = V/I, ε = (V − S·I)/(S·I)/γ, n = γ·I²/(V − S·I).
γ is the observation-volume shape factor: 1 reports the values as Digman et al.
define them, 1/√8 = 0.3536 (3-D Gaussian) gives the γ-corrected values.

**Cross N&B** between two detector windows uses the covariance C:
B_cross = C/√(⟨a⟩⟨b⟩) — without −1, because shot noise does not correlate
between detectors — and N_cross = ⟨a⟩⟨b⟩/C.

## Steps

1. Click the row of the scan in the table at the top. The detector windows come from the detector setup, inside [Image Tools](chisurf:tool/imaging_tools) from its step **Setup**.
2. **Correct the stack.** Bleaching and immobile structure add variance that is
   not number fluctuation: use *Detrend segments* for bleaching, *Subtract* /
   *Add back* for immobile structure and drifts. Always add a mean back after
   subtracting one — B divides by it.
3. **Set the detector.** Dead time (with the pixel dwell) for bright samples; for
   an analog detector, image a static gradient, Run, and press
   **Calibrate analog**.
4. **Run**, then read the ε and n maps.
5. **Gate.** Under *Analysis regions* add a rectangle, ellipse or polygon on the *Parameter plane* (default intensity versus B) and drag its handles;
   *Gated pixels* shows where that population is in the image.
6. **Add N&B to HDF5** to keep the maps beside other per-pixel results.

## Results

- **ε**: brightness of one molecule in counts per dwell time. Compare it with the brightness of a monomer measured with the same laser power and dwell time: twice the value means dimers.
- **n**: number of molecules in the focus.
- **B** = 1 means that the pixel fluctuates by photon noise only: nothing moves there.

## Problems

- Everything is brighter than expected, and the edges of cells most: the sample moved or bleached. Correct the stack.
- ε has a large spread: average over an area of pixels; the values of single pixels are very uncertain with few frames.
- ε is close to zero: too few counts per dwell time. Use more laser power or a longer dwell time.

## Settings

* **Background**: counts per dwell time that come from no molecule, for example measured in a
  buffer. They are taken off the mean, and their shot noise off the variance.
* **Dead time** (ns): after a photon the detector is blind for this time. The mean and the variance
  are corrected for the lost photons, so light that does not fluctuate has ε = 0. 0 switches the
  correction off.
* **Moment smoothing** smooths the mean and standard-deviation maps before the
  ratios are formed (box, disk or Gaussian of the given radius). It trades
  resolution for precision.
* **Detrending** divides the variance by K − 2·segments rather than K − 1: each
  fitted line removes two degrees of freedom, and ignoring it biases B low.
* The variance is the unbiased sample variance (K − 1); the population variance
  would bias B low by (K − 1)/K.

## Learn more

- Introduction: [Introduction to imaging](docs/getting_started/intro_imaging.md)
- Theory: [Number & Brightness: molecule number and oligomeric state from pixel fluctuations](docs/concepts/number_and_brightness.md)
- Guide: [Number & Brightness](docs/guides/67_number_and_brightness.md)
- Literature: {cite}`digman2008b`; {cite}`dalal2008`
