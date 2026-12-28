# CLSM Simulator

Simulate the photons of a confocal scan from an image of the intensity and an image of the lifetime, to test an imaging analysis on data whose answer you know.

## What goes in

- [Intensity map](chisurf:tool/clsm_generator#Intensity%20image): the relative brightness of each pixel.
- [Lifetime maps](chisurf:tool/clsm_generator#Add%20lifetime%20maps): one image in ns for each detector, in the order of the detectors.

Both are TIFF, NPY or NPZ files of the Datasets, all with the same number of pixels. [Load example](chisurf:example/clsm_generator) brings a set.

## Steps

1. Pick the maps and press **Use selected** in each section.
2. Under **Simulation** set the pixel size (µm), the dwell time, the number and width (ns) of the micro-time channels, the instrument response and the brightness. The time between two pulses is the number of channels times their width.
3. Press [Generate](chisurf:tool/clsm_generator#Generate).
4. Compare the [maps](chisurf:tool/clsm_generator#Maps): the brightness and lifetimes that went in and the intensity that came out.
5. [Save photon stream](chisurf:tool/clsm_generator#Save%20photon%20stream) writes a container (`.pto`), PTU, SPC, HT3 or NPZ, and a TIFF of the intensity beside it.

**Save settings** writes paths, order and numbers to a file that you can pick again under **Load settings**.

## Results

The number of photons in a pixel scatters around the given brightness as in a real measurement (Poisson), and their micro times follow the lifetime convolved with the instrument response. Lifetimes and intensities are rounded to a fixed number of levels (**τ levels**, **Intensity levels**); more levels take longer.

## Problems

- *Different sizes*: all maps need the same shape. A stack of images is reduced to one image.
- The decay does not end within the period: choose channels times width at least five times the longest lifetime.
- **Cancel generation** waits for the running step and then drops the result. An earlier result stays.

## Learn more

- Introduction: [Introduction to simulation](docs/getting_started/intro_simulation.md)
- Theory: [Simulating single-molecule photon streams](docs/concepts/photophysics_simulation.md)
- Guide: [CLSM Simulator: a scan whose answer is known](docs/guides/98_clsm_generator.md)
