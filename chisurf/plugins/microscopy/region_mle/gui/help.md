# Region MLE

Fit one fluorescence lifetime for each cell, spot or other region of an image, using all photons of the region together.

## What goes in

- A photon file (TTTR) of a scan with a VV and a VH detector.
- The regions: from the [Spot Finder](chisurf:tool/spot_finder), or a label image.
- A measurement of the instrument response (IRF) with the same setup.

[Load example](chisurf:example/region_mle) simulates a field of four objects with known lifetimes.

## Steps

1. Select the scans in the table under **CLSM imaging files** and press **Use selected**. Click the row of the [IRF file](chisurf:tool/region_mle#IRF%20file).
2. Choose the [regions](chisurf:tool/region_mle#Regions) and look at the [Preview](chisurf:tool/region_mle#Preview). The regions you see are those that are fitted.
3. Set the start values and what is held in [Fit](chisurf:tool/region_mle#Fit%20%28Fit23%29).
4. Press **Run** and look at the [Decay](chisurf:tool/region_mle#Decay) of some regions.
5. **Export…** writes the table.

## What a region needs before it can be fitted

- **Two detection channels.** The fit needs VV and VH. **Detector channels**
  names the VV and the VH channel in turn. With a setup of several detectors, **Detector**
  selects the one that is fitted. The detectors are not summed: their photons together would
  have a mixture of the lifetimes of the dyes.
- **An IRF measurement**, on the same optics and detectors, with the same
  micro-time axis. It is what lets the fit deconvolve rather than assume. An
  analytic, noiseless IRF against noisy data hands the fit an advantage no
  measurement provides.
- **Enough photons.** A region below **Min photons** is not fitted and keeps a
  row with NaN parameters. It is never dropped: a missing row silently shifts
  every result after it when tables are merged by position.

## The parameters

`τ` is the lifetime, `γ` the scatter fraction, `r0` and `ρ` the anisotropy.
With a few thousand photons per region the data cannot support four free
parameters — **fix r0 and ρ** for a first look, and free them only when the
photon count justifies it. With everything free, τ becomes less certain.

`l1` and `l2` are the objective's polarisation mixing corrections and belong to
the detector setup rather than to the sample; the shared Setup panel supplies
them, along with the G factor.

## Results

The **Decay** tab draws the data, the fitted model, the IRF and the background
on a log axis, with the **weighted residuals** above sharing the time axis, so a
systematic deviation lines up with the channel that caused it.

For the display, a diverged model is cut off, IRF and background are scaled to the area of the data, and the axis follows the data.

## Problems

- A row has no values: the region has fewer photons than **Min photons**.
- **2I\*** is much larger than 1: the region holds more than one lifetime, or the IRF does not fit.
- τ changes a lot when you free r0 and ρ: there are too few photons for four parameters.

## The example

**Load example** simulates a field whose four objects have lifetimes of 1.0,
3.6, 2.2 and 0.6 ns, detects them with the standard workflow and fills this
panel in. The dyes have r0 = 0.38 and ρ = 1 ns, the values at which the fit holds them.
Fit it and compare: the fitted lifetimes are 1.01, 3.62, 2.21 and 0.60 ns, and 2I\* of the
regions lies between 0.9 and 1.25. The lifetimes come out up to 1 % too long, because the fit
leaves out the part of the IRF below 8 % of its maximum. As in a measurement
with pulsed excitation, a photon that arrives after the 8.2 ns period is counted in
the next one, and the fit expects it there.

## Learn more

- Introduction: [Introduction to imaging](docs/getting_started/intro_imaging.md)
- Theory: [Regions and their properties](docs/concepts/region_properties.md)
- Theory: [TCSPC: fluorescence-lifetime fitting](docs/concepts/tcspc_lifetime.md)
- Guide: [Regions: selecting pixels, measuring what you selected](docs/guides/48_regions.md)
