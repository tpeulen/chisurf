# CLSM-Draw

Build images from a confocal scan recorded photon by photon, paint pixels on an image, and get the fluorescence decay of exactly those pixels.

## What goes in

A photon file (TTTR) of a laser scan with frame and line markers, or an imaging file that names its photon file. [Load example](chisurf:example/clsm) simulates a small scan of a laminar flow.

## Steps

1. Click the row of the scan in the table at the top. The markers and the pixels per line are read from the header and shown under **Acquisition**.
2. Choose the [detector channels](chisurf:tool/clsm#channels_text) that are added up.
3. Press **Build CLSM**.
4. Press **Add representation**: intensity, mean micro time, or mean micro time weighted by the intensity. **Frames** shows the sum, the average or single frames.
5. Paint on the image with the left mouse button. The middle button moves the image, the wheel zooms. **Brush size (px)** and **Brush width (px)** set the brush; the brush also erases.
6. With **Live update** the decay of the painted pixels follows the brush.
7. **Add decay → ChiSurf** puts the decay into the Datasets, where you can fit it. The decay, the image (TIFF) and the regions can also be written to files.

Under **Analysis regions** you can keep a painted area under a name, draw rectangles, ellipses and polygons, and combine regions; an inverted region selects everything outside it.

## Results

The decay holds the photons of the selected pixels in all frames, with the time axis in ns from the header. Its noise is that of counting: a region needs some thousand photons for one lifetime, and many more to tell two lifetimes apart.

## Problems

- The image is empty or sheared: the frame or line markers are wrong. Compare **Frame markers**, **Line start** and **Line stop** with the settings of the microscope.
- The mean micro time is not a lifetime: it contains the delay of the electronics and the instrument response. Compare pixels with it, and fit the decay for a lifetime.

## Learn more

- Introduction: [Introduction to imaging](docs/getting_started/intro_imaging.md)
- Theory: [FLIM and the phasor approach](docs/concepts/imaging_flim_phasor.md)
- Guide: [Confocal scan images (CLSM)](docs/guides/24_scan_images.md)
