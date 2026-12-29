# Pixel-wise MLE

Fit a fluorescence decay in every pixel of a scan and show the lifetime as a map. The fit is a maximum likelihood fit for counted photons, which works with few photons.

## What goes in

- Photon files (TTTR) of scans, with VV and VH detectors.
- A measurement of the instrument response (IRF).
- Optional: regions from [CLSM Draw](chisurf:tool/clsm), a label image or a mask, to fit only a part of the image.

[Load example](chisurf:example/img_pixel_mle) brings a scan with known lifetimes. Inside [Image Tools](chisurf:tool/imaging_tools), channels, G factor, IRF and background come from the steps **Setup** and **IRF & BG**.

## Steps

1. On the **Data** tab select the [scans](chisurf:tool/img_pixel_mle#files) and press **Use selected**; do the same for the **IRF file**.
2. Enter the [VV and VH channels](chisurf:tool/img_pixel_mle#channels_parallel_text) and the range **Fit start** to **Fit stop**, in channels after the binning.
3. Set [Min photons](chisurf:tool/img_pixel_mle#min_photons). Pixels with fewer photons are not fitted. A scan of several frames is fitted frame by frame; tick **Sum frames** to add the frames up and fit one image.
4. Choose the [Fit model](chisurf:tool/img_pixel_mle#fit_model): **fit23** has one lifetime and the anisotropy, **fit24** two lifetimes, **fit25** picks the best of four given lifetimes.
5. Press [Run](chisurf:tool/img_pixel_mle#run). **Cancel** stops after the current file and keeps the finished ones.

## Results

The [Lifetime map](chisurf:tool/img_pixel_mle#Lifetime%20map) shows τ in ns. A table `<name>_pixel_mle.csv` beside each scan holds all parameters and the quality **2I\*** of each pixel. 2I\* near 1 means that the model describes the pixel.

The error of a lifetime from N photons is about τ/√N at best: 100 photons give 10 %, 1000 give 3 %.

## Problems

- Noise like salt and pepper: too few photons. Tick **Sum frames** if the sample did not move, raise **Min photons**, use a coarser **Micro-time binning**, or sum neighbouring pixels.
- All lifetimes are too short or lie at a limit: the IRF is shifted against the data. Use **IRF preparation**, **Shift VV** and **Shift VH**.
- Dark areas have a long lifetime: the background is missing in the fit.
- To fit whole cells or spots with all their photons, use [Region MLE](chisurf:tool/region_mle).

## Learn more

- Introduction: [Introduction to imaging](docs/getting_started/intro_imaging.md)
- Theory: [FLIM and the phasor approach](docs/concepts/imaging_flim_phasor.md)
- Guide: [Confocal scan images (CLSM)](docs/guides/24_scan_images.md)
