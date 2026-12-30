---
type: Plugin Reference
title: Image Browser
description: Browse TTTR files in a folder and preview intensity images for all DetectorWizard-defined detector windows.
resource: chisurf/plugins/tttr/tttr_image_browser/
tags: [reference, plugins, tttr-image-browser, spectroscopy, imaging, tools]
anchor: plugin-tttr_image_browser
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-tttr_image_browser)=
# Image Browser

**In ChiSurf:** [Open the tool](chisurf:tool/tttr_image_browser) · [load the example](chisurf:example/tttr_image_browser) · [guided tour](chisurf:guide/tttr_image_browser)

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

- Introduction: [Introduction to imaging](/getting_started/intro_imaging.md)
- Theory: [FLIM and the phasor approach](/concepts/imaging_flim_phasor.md)
- Guide: [Browsing a folder of scan images (Image Browser)](/guides/86_image_browser.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `tttr_image_browser` |
| Menu path | not in the menus (opened from a hub or another tool); display name Spectroscopy → Imaging → Tools → **Image Browser** |
| Categories | Spectroscopy, Imaging, Tools |
| Version | 2.0.0 |
| Surfaces | cli, emtk, services |
| State namespace | `tttr_image_browser` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Toolbar

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Include subfolders | `recursive` | bool |  | Also list the files of the sub-folders of the opened folder. Switching it lists the folder again. |

### Files

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Folder | `folder_text` | str |  | The folder whose files are listed. It follows from the files chosen in the Input section. |
| Rating filter | `rating_filter` | choice | choices: All, ≥ 1  ★ (`≥ 1★`), ≥ 2  ★★ (`≥ 2★★`), ≥ 3  ★★★ (`≥ 3★★★`), Only 0  ★ (`Only 0★`) | Show all files, the files with at least 1, 2 or 3 stars, or only the unrated files. |
| Multiple selection | `multi_select` | bool |  | A click on a row adds it to the selection or removes it. Copy raw files and TIFF act on the selection. |
| Rating | `current_rating` | choice | choices: 0, 1, 2, 3 | Stars for the file shown (0 clears the rating). Saved at once beside the data in .image_browser_meta.json; the filter above uses it. |

### Display

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Colormap | `colormap` | choice | choices: `colormap_options` | Colour scale of the mosaic. |
| Gamma | `gamma` | float | 0.1 … 5.0 (step 0.1) | Lift dim structures with a gamma above one. Display only: the pixel values and the exports are unchanged. |
| Auto levels | `auto_levels` | bool |  | Map the lowest and the highest pixel value of the mosaic to the ends of the colour scale. Switch it off to set the levels, or drag the two lines in the histogram. |
| Min | `level_low` | float | 0.0 … 254.0 (step 1.0) | Lower display level (0 to 254). Needs Auto levels off. |
| Max | `level_high` | float | 1.0 … 255.0 (step 1.0) | Upper display level (1 to 255). Needs Auto levels off. |
| Tile labels | `show_labels` | bool |  | Write each tile's detector, micro-time range and routing channels on the mosaic. |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `tttr_image_browser.files.list` | no | List TTTR image files and metadata for a folder. |
| `tttr_image_browser.metadata.get` | no | Load TTTR Image Browser ratings and annotations. |
| `tttr_image_browser.metadata.set` | no | Save TTTR Image Browser ratings and annotations. |
| `tttr_image_browser.images.load` | no | Load binned image mosaic for preview. |
| `tttr_image_browser.export.tiff` | yes | Export intensity images (per combo) as TIFF stacks. |
| `tttr_image_browser.contract.describe` | no | Return the TTTR Image Browser RPC contract. |

## Source

- Plugin package: `chisurf/plugins/tttr/tttr_image_browser/`
- Manifest: {src}`chisurf/plugins/tttr/tttr_image_browser/manifest.json`
- UI spec: {src}`chisurf/plugins/tttr/tttr_image_browser/gui/browser.view.json`
