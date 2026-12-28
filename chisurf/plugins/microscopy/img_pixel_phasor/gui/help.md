# Phasor-FLIM

Compute the phasor of every pixel of a scan, to see and select areas with different fluorescence lifetimes without fitting.

## What goes in

A photon file (TTTR) of a scan with line and frame markers, from the **Input** section, and if possible a measurement of the instrument response (IRF) for each detector.

## Steps

1. Pick the scan in the [Input section](chisurf:tool/img_pixel_phasor#workspace_input_rows) and press **Use selected**.
2. Set **Min photons**. Pixels with fewer photons get no phasor: they are empty in the maps and in the table and do not count in a mean.
3. Set the [Frequency](chisurf:tool/img_pixel_phasor#frequency) in MHz; −1 takes the repetition rate from the file.
4. Choose the **IRF reference** of each detector window.
5. Press [Run](chisurf:tool/img_pixel_phasor#run).
6. In the [Phasor plot](chisurf:tool/img_pixel_phasor#Phasor%20plot), add a region under **Analysis regions** (rectangle, ellipse or polygon) and drag it onto a group of pixels. **Invert** selects everything outside it; several regions are combined by *or*, *and* or *xor*.
7. [Selected](chisurf:tool/img_pixel_phasor#Selected) shows where these pixels are in the image.
8. **Add phasor to HDF5** adds the maps to the imaging file, **Save container** writes them beside the photon file, **ndX** opens them as a table.

## Results

The phasor has two coordinates, g and s: the cosine and sine transform of the decay at the chosen frequency.

- A decay with one lifetime lies on the semicircle, short lifetimes at the right (g = 1), long ones at the left (g = 0).
- A mixture lies inside, on the straight line between its components, closer to the one with more photons.
- FRET moves the donor along a curve from its lifetime without acceptor towards the right.

The more photons a pixel has, the smaller the cloud: its width falls with the square root of the number of photons.

## Problems

- Points outside the semicircle, or a dye with one lifetime inside it: the IRF is missing or wrong, or the frequency is not the repetition rate.
- All points are drawn towards g = s = 0: background without time structure. Raise **Min photons** or correct the background in [IRF & BG](chisurf:tool/img_calibration).
- Where a lifetime should lie can be looked up in the [Phasor Calculator](chisurf:tool/phasor_calculator).

## Learn more

- Introduction: [Introduction to imaging](docs/getting_started/intro_imaging.md)
- Theory: [FLIM and the phasor approach](docs/concepts/imaging_flim_phasor.md)
- Guide: [The phasor calculator: where a lifetime lands before you measure it](docs/guides/77_phasor_calculator.md)
- Guide: [Confocal scan images (CLSM)](docs/guides/24_scan_images.md)
