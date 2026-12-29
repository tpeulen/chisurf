# Intensity

Turn the photons of a scan into images: the number of photons and the count rate in each pixel, for every detector window. This step creates the file to which the other steps of the Image Tools add their maps.

## What goes in

A photon file (TTTR) of a scan with line and frame markers, from the [Input section](chisurf:tool/img_pixel_intensity#workspace_input_rows). The detector windows come from the detector setup, inside [Image Tools](chisurf:tool/imaging_tools) from its step **Setup**; without one, channel 0 is used.

## Steps

1. Click the row of the scan in the table at the top.
2. Press [Run](chisurf:tool/img_pixel_intensity#run). **Cancel** drops an unfinished result.
3. Choose the [Detector window](chisurf:tool/img_pixel_intensity#display_window) that is shown.
4. Look at **Intensity**, [Count rate (kHz)](chisurf:tool/img_pixel_intensity#Count%20rate%20%28kHz%29) and [Frames (movie)](chisurf:tool/img_pixel_intensity#Frames%20%28movie%29).
5. Press **Create imaging HDF5** to write the table of pixels for the next steps, or **Save container** to store it beside the photon file. [ndX](chisurf:tool/img_pixel_intensity#open_ndx) opens it as a table.

## Results

- **Intensity**: photons per pixel, summed over all frames, not corrected.
- **Count rate (kHz)**: photons divided by the time the laser spent on the pixel, minus the background of the detector if one was set in [IRF & BG](chisurf:tool/img_calibration). Negative values are set to zero.
- **Frames (movie)**: the single frames. Bleaching, drift and moving cells show here first.

Colours, gamma and levels change the picture only.

## Problems

- No image or a sheared one: the file has no markers, or the setup reads them wrongly. Check the reading routine in the setup.
- The count rate is high (more than a few percent of the laser repetition rate): pile-up distorts the lifetimes.
- The sample moves between the frames: correct it with [Drift Correction](chisurf:tool/img_drift) first.

## Learn more

- Introduction: [Introduction to imaging](docs/getting_started/intro_imaging.md)
- Theory: [FLIM and the phasor approach](docs/concepts/imaging_flim_phasor.md)
- Guide: [Confocal scan images (CLSM)](docs/guides/24_scan_images.md)
