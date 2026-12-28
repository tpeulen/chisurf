# Mean Micro-Time

Compute for every pixel the mean arrival time of its photons after the laser pulse, as a quick picture of where the lifetime differs.

## What goes in

A photon file (TTTR) of a scan with line and frame markers, from the **Input** section. The detector setup gives the detector windows; without one, channel 0 is used.

## Steps

1. Pick the scan in the [Input section](chisurf:tool/img_pixel_micro_time#workspace_input_rows) and press **Use selected**.
2. Set [Min. photons](chisurf:tool/img_pixel_micro_time#n_ph_min). Pixels with fewer photons are set to 0.
3. Check the windows in **Detectors**.
4. Press [Run](chisurf:tool/img_pixel_micro_time#run). **Cancel** drops an unfinished result.
5. Choose the **Detector window** and look at **Intensity**, **Mean micro-time (ns)** and **Mean micro-time movie**.
6. **Add mean micro-time to HDF5** adds the maps to the imaging file, **Save container** writes them beside the photon file, and **ndX** opens them as a table of pixels.

## Results

The map is in ns: the mean of the micro times of all photons of a pixel. It is not a fluorescence lifetime. It contains the delay of the electronics, the width of the instrument response and the background, which are the same for all pixels of a detector; differences between pixels are therefore meaningful, the absolute value is not. The error of a pixel is about the lifetime divided by the square root of its number of photons: with 100 photons and 4 ns, 0.4 ns.

## Problems

- The whole map looks alike: the range of the colours is set by a few bright or empty pixels. Raise **Min. photons**.
- Values drift from frame to frame in the movie: the sample bleaches or moves, or the count rate changes.
- For a lifetime use [Phasor-FLIM](chisurf:tool/img_pixel_phasor) or [Pixel-wise MLE](chisurf:tool/img_pixel_mle).

## Learn more

- Introduction: [Introduction to imaging](docs/getting_started/intro_imaging.md)
- Theory: [FLIM and the phasor approach](docs/concepts/imaging_flim_phasor.md)
- Guide: [Confocal scan images (CLSM)](docs/guides/24_scan_images.md)
