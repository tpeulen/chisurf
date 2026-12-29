# Image Browser

Look through a folder of photon images (TTTR scans), see what each detector recorded, and rate the images to find the good ones again.

## What goes in

Scans from the [Input table](chisurf:tool/tttr_image_browser#workspace_input_rows). The browser lists them and keeps ratings and notes in their folder. [Load example](chisurf:example/tttr_image_browser) brings one. The detectors and excitation windows come from the detector setup; inside [Image Tools](chisurf:tool/imaging_tools) from its step **Setup**. Without a setup there is one picture with all channels.

## Steps

1. Select the scans and press **Use selected**. **Include subfolders** lists every scan of their folder and of the folders below it.
2. Click a [file](chisurf:tool/tttr_image_browser#rows). The [image](chisurf:tool/tttr_image_browser#image) has one part for each detector. The mouse wheel zooms, dragging moves it.
3. Set the brightness with **Gamma** and the [levels](chisurf:tool/tttr_image_browser#levels), or drag the two lines in the histogram. This changes the picture, never the data.
4. Give 0 to 3 [stars](chisurf:tool/tttr_image_browser#current_rating) and write a note. **Rating filter** shortens the list to the good ones.
5. With [Multiple selection](chisurf:tool/tttr_image_browser#multi_select), choose several files to export them.

## Results

- **TIFF** writes the photon counts of all frames for each detector window.
- **DOCX** writes a report with the picture, rating and note of every file in the list.
- **Copy raw files** copies the selected scans into a folder.

Stars and notes are saved at once in a file in the opened folder, so that others who open it see them. **Clear caches** deletes stored pictures only.

## Problems

- The image is black: a few very bright pixels set the scale. Switch **Auto levels** off and lower **Max**.
- A file is not in the list: its type is not the one the setup reads, or a filter is set.
- A detector has no photons: its routing channel or micro-time window does not fit the file.

## Learn more

- Introduction: [Introduction to imaging](docs/getting_started/intro_imaging.md)
- Theory: [FLIM and the phasor approach](docs/concepts/imaging_flim_phasor.md)
- Guide: [Browsing a folder of scan images (Image Browser)](docs/guides/86_image_browser.md)
