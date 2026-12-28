---
type: Plugin Reference
title: PSF Determination
description: 3D Gaussian PSF fitting and bead detection for confocal microscopy.
resource: chisurf/plugins/microscopy/psf_determination/
tags: [reference, plugins, psf-determination, spectroscopy, imaging, optics]
anchor: plugin-psf_determination
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-psf_determination)=
# PSF Determination

**In ChiSurf:** [Spectroscopy → Imaging → PSF Determination](chisurf:tool/psf_determination) · [load the example](chisurf:example/psf_determination) · [guided tour](chisurf:guide/psf_determination)

Measure the size of the focus of your microscope from an image stack of small fluorescent beads.

A point-spread function is the image a microscope makes of a point. Sub-resolution fluorescent beads are such
points: a z-stack of beads is a direct measurement of the PSF of *this* objective, in *this* sample medium, with
*this* alignment. The tool finds the beads in the stack, fits a three-dimensional Gaussian to each and reports the
widths in nanometres.

## What goes in

A stack of images (3-D TIFF) of beads that are smaller than the resolution (100 nm), and the size of a pixel and of a z step.

## Steps

1. Pick the stack in the **Data** tab, or press [Load example](chisurf:example/psf_determination) for a computed stack with a known answer.
   Browse the slices with the z slider; the colormap, gamma and levels change only the display.
2. Set [Pixel (nm)](chisurf:tool/psf_determination#pixel_size_nm) and **Z step (nm)** from your acquisition: they turn the fitted sigmas (in pixels and slices)
   into physical widths. A wrong z step scales the axial width by the same factor, and nothing in the fit will object.
3. [Detect](chisurf:tool/psf_determination#detect_beads) finds beads with an adaptive quantile threshold (*Bright pixels per slice*), a minimum separation (*Min. distance (px)*) and a
   minimum area (*Min. area (px)*; a single bright pixel is a hot camera pixel, not a bead). Green squares mark the beads on
   the current slice.
4. **Fit selected** fits the bead you clicked in the image (or the one chosen with *Bead index*); [Fit all](chisurf:tool/psf_determination#fit_all) fits
   every detected bead and reports failures too; **Export CSV** writes the batch.

## Results

* **The x, y and z profile tabs**: the data points should follow the red Gaussian. A flat top or a shoulder means a
  bead cluster, a saturated bead or a bead that is not sub-resolution.
* **The axial ratio** sigma-z over sigma-xy is a property of the objective and the medium (about 2.5 to 3 for a
  high-NA oil or water objective, larger at low NA; the generated example has 5). A ratio far from that means a wrong z step, or a refractive-index mismatch that stretches z.
* **The spread over beads**: Fit all gives one value per bead; their scatter is the error of the width.
  One bead is not enough.
* **Bead size**: the fitted width is the convolution of bead and PSF. A 100 nm bead widens a 200 nm PSF by about 3 %,
  a 200 nm bead by about 13 %.

## Problems

* No bead is found: raise *Bright pixels per slice* or lower *Min. area (px)*.
* The width of a focus from beads is not the size of the FCS detection volume. Determine that with a dye of known diffusion coefficient.

## Settings

The region of interest (*ROI xy (px)*, *ROI z (slices)*) is the box cut around a bead for the fit: large enough for the tails,
small enough to exclude neighbours. **Save settings** writes calibration, ROI, detection and display settings to JSON
and picking a saved file in the **Data** tab (**Load settings**) restores them and reopens the stored stack when it still exists.

## Learn more

- Introduction: [Introduction to imaging](/getting_started/intro_imaging.md)
- Theory: [The point-spread function: what a focused lens actually makes](/concepts/point_spread_function.md)
- Guide: [The PSF measured on beads (PSF Determination)](/guides/93_psf_determination.md)
- Guide: [The PSF calculator: the focus your objective actually makes](/guides/72_psf_calculator.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `psf_determination` |
| Menu path | Spectroscopy → Imaging → **PSF Determination** |
| Categories | Spectroscopy, Imaging, Optics |
| Version | 2.0.0 |
| Surfaces | cli, emtk, services |
| State namespace | `psf_determination` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### PSF parameters

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Pixel (nm) | `pixel_size_nm` | float |  | 1.0 … 1000.0 (step 1.0) | Lateral camera/scanner pixel size in nm; scales σx/σy to physical FWHM. |
| Z step (nm) | `z_step_nm` | float |  | 1.0 … 10000.0 (step 10.0) | Axial distance between z-slices in nm; scales σz to physical FWHM. |
| ROI xy (px) | `roi_xy` | int |  | 3 … 200 | Lateral ROI size (pixels) cut around a bead for the 3D Gaussian fit. |
| ROI z (slices) | `roi_z` | int |  | 3 … 200 | Axial ROI size (slices) cut around a bead for the 3D Gaussian fit. |

### Detection

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Bright pixels per slice | `pixels_per_frame` | int |  | 1 … 100000 | Expected bright pixels per frame; sets the adaptive quantile threshold for bead detection. |
| Min. distance (px) | `min_distance` | float |  | 1.0 … 1000.0 (step 1.0) | Minimum lateral distance between accepted beads (pixels); rejects clustered candidates. |
| Min. area (px) | `min_area` | int |  | 1 … 10000 | Smallest connected bright region that can be a bead. A bead covers several pixels; a single one is a hot camera pixel. Set to 1 to keep every speck. |

### Fit Results

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| results_text | `results_text` | text |  |  | Latest single-bead fit report or batch summary. |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `psf_determination.fit.run` | yes | Fit 3D Gaussian PSF to a bead stack. |
| `psf_determination.contract.describe` | no | Return the RPC contract. |

## Source

- Plugin package: `chisurf/plugins/microscopy/psf_determination/`
- Manifest: {src}`chisurf/plugins/microscopy/psf_determination/manifest.json`
- UI spec: {src}`chisurf/plugins/microscopy/psf_determination/gui/psf.view.json`
