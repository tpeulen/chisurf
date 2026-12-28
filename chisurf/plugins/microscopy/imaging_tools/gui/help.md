# Image Tools

Analyse a photon image (TTTR scan) step by step in one window: all steps use the same file, the same detector setup and the same table of pixels.

## What goes in

A photon file with frame and line markers from the Datasets. A stack of images (TIFF) can be used by the steps that need no photons: Resolution, Flow and Colocalization.

## Steps

1. [Setup](chisurf:tool/imaging_tools#entry:setup): define detectors and excitation windows once. Every step uses them and follows a change.
2. [Browser](chisurf:tool/imaging_tools#entry:browser): choose the image. It becomes the source of all steps.
3. Work through the numbered steps with [Next](chisurf:tool/imaging_tools#next), or press **Run remaining** to compute them one after the other:
   - **1. Intensity** counts the photons of each pixel and creates the imaging file (HDF5),
   - **Number & Brightness**, **Mean Micro-Time** and **Phasor-FLIM** add their maps to it,
   - **IRF & BG** gives each detector its instrument response and background,
   - **6. Pixel-wise MLE** fits a lifetime in every pixel.
4. The tools below the line are for one question each: **Resolution**, **Flow**, **Colocalization**, **CLSM Draw**, **Spot Finder**, **Region MLE**. **Run remaining** leaves them out.

The [search](chisurf:tool/imaging_tools#search) shortens the list. **Step help** and **Step guide** beside the name of a step explain that step.

## Results

The line at the top names the image and the file with the maps. Each step shows its own maps and keeps its settings, regions and results while you look at another one.

## Problems

- A step says that it has no image: go back to the **Browser** and choose one.
- A map does not change after a new detector setup: go through the step again with **Next**.
- Correct a moving sample first with [Drift Correction](chisurf:tool/img_drift). It is a tool of its own, as are [Particle Tracking](chisurf:tool/img_tracking), [PSF Determination](chisurf:tool/psf_determination) and the [CLSM Simulator](chisurf:tool/clsm_generator).

## Learn more

- Introduction: [Introduction to imaging](docs/getting_started/intro_imaging.md)
- Theory: [Regions and their properties](docs/concepts/region_properties.md)
- Guide: [The imaging pipeline in one window (Image Tools)](docs/guides/98_imaging_tools.md)
- Guide: [Regions: selecting pixels, measuring what you selected](docs/guides/48_regions.md)
