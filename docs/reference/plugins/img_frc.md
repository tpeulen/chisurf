---
type: Plugin Reference
title: FRC Resolution
description: Measure the resolution an image actually achieved by Fourier ring correlation — of a TIFF stack or a photon stream — and read it against the 1/7, ½-bit or 2σ criterion.
resource: chisurf/plugins/microscopy/img_frc/
tags: [reference, plugins, img-frc, spectroscopy, imaging]
anchor: plugin-img_frc
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-img_frc)=
# FRC Resolution

**In ChiSurf:** [Open the tool](chisurf:tool/img_frc) · [load the example](chisurf:example/img_frc) · [guided tour](chisurf:guide/img_frc)

Measure how fine a detail an image resolves, from the photons that were collected, not from the pixel size or the objective.

## What goes in

A stack of images (TIFF) or a photon file of a scan, or two images of the same field. [Load example](chisurf:example/img_frc) brings a stack with a known answer.

## Steps

1. Pick the [image](chisurf:tool/img_frc#filename) and enter the **Pixel size** in nm.
2. Choose how it is [split into halves](chisurf:tool/img_frc#split).
3. Choose the [Criterion](chisurf:tool/img_frc#criterion).
4. Press [Measure](chisurf:tool/img_frc#computed).
5. Read the resolution where the [curve](chisurf:tool/img_frc#FRC) falls below the line of the criterion.

## How it works

Split one acquisition into two halves that are statistically independent, and
compare them ring by ring in Fourier space. Low spatial frequencies — the coarse
structure — are reproducible, so the two halves agree and the correlation is
near 1. High frequencies are dominated by shot noise, which is different in the
two halves, so the correlation falls to 0. The frequency at which it falls
through a threshold is the finest detail the measurement supports; its inverse
is the resolution.

## The split is the measurement

Everything depends on the two halves being **independent measurements of the
same object**. Correlating an image with itself gives 1 everywhere and no
resolution at all; correlating it with a smoothed copy measures the smoothing.

* **Even / odd frames** — the default. Both halves span the whole acquisition,
  so slow drift affects them equally.
* **First / second half** — for detectors whose consecutive frames are *not*
  independent, or when you want to see whether the second half degraded.
* **Two channels** — two detectors that saw the same structure. Not two labels
  on *different* structures: those correlate nowhere, and the tool will report
  the field of view as the resolution.
* **Two files** — two repeated acquisitions of the same field of view.

## Results

* The **criterion** belongs with the number. Fixed 1/7 (Nieuwenhuizen et al.
  2013) is the usual convention for fluorescence images. ½-bit (van Heel &
  Schatz 2005) and 2σ depend on how many Fourier pixels each ring holds, so they
  also depend on the image size; on the same data the three disagree by tens of
  per cent.
* Without a **pixel size** the answer is in pixels. The conversion is linear, so
  an uncertain pixel size makes an equally uncertain resolution.
* **No crossing** is a real answer, not an error. Either the halves agree at
  every frequency the sampling can show — the image is undersampled relative to
  its resolution, and finer pixels are needed to see the limit — or they agree
  nowhere, which means too few photons or a split whose halves were not independent.

## Problems

* The resolution is far too good, or there is no crossing with a correlation near 1: the halves are not independent. The same image was used twice, or it was smoothed before.
* The resolution is a property of *this acquisition*, not of the microscope.
  More frames, a brighter label or a longer dwell all move it.

## Learn more

- Introduction: [Introduction to imaging](/getting_started/intro_imaging.md)
- Theory: [Image resolution: what the photons actually resolved](/concepts/frc_resolution.md)
- Guide: [Image resolution: measuring it from the image itself](/guides/51_frc_resolution.md)
- Literature: R. P. J. Nieuwenhuizen et al., *Measuring image resolution in optical nanoscopy*, Nature Methods **10** (2013) 557–562; M. van Heel, M. Schatz, *Fourier shell correlation threshold criteria*, J. Struct. Biol. **151** (2005) 250–262

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `img_frc` |
| Menu path | not in the menus (opened from a hub or another tool); display name Spectroscopy → Imaging → **FRC Resolution** |
| Categories | Spectroscopy, Imaging |
| Version | 1.0.0 |
| Surfaces | cli, emtk, services |
| State namespace | `img_frc` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Settings

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Image | `filename` | data_source |  | The acquisition to measure: a TIFF stack, or a photon-stream file (PTU/HT3/…) reconstructed into a confocal-scan image. A single-frame image cannot be split into halves by frame — use a channel split or a second file. |
| Split into halves by | `split` | choice | choices: Even / odd frames (`even_odd`), First / second half (`halves`), Two channels (`channels`), Two files (`two_files`) | How the one measurement is cut into two statistically independent halves. This is the choice the whole method rests on: correlating an image with itself, or with a filtered copy of itself, measures the filter and not the resolution. Even/odd is the default and is insensitive to slow drift because both halves span the whole acquisition; first/second half is for detectors whose consecutive frames are not independent; two channels correlates two detectors that saw the same object; two files correlates two repeated acquisitions. |
| Channel | `channel` | choice | choices: `channel_names` | Channel to measure. Pick the brightest, most structured one — a flat channel has no fine detail to correlate and reports the field of view as its resolution. |
| Second channel | `channel_2` | choice | choices: `channel_names` | Only for a two-channel split: the detector the first is correlated against. Both must have seen the same structure; two spectrally distinct labels on different structures correlate nowhere. |
| Second file | `second_filename` | data_source |  | Only for a two-file split: a second acquisition of the same field of view. It must be independent of the first — the same file twice returns a correlation of 1 at every frequency and no resolution at all. |
| Pixel size (nm) | `pixel_size_nm` | float | 0.0 … 100000.0 | Physical pixel size, which converts the answer from pixels into nanometres. Zero leaves it in pixels — still a resolution, just not one to quote in a figure. It scales the result linearly, so an uncertain pixel size is an uncertain resolution. |
| Criterion | `criterion` | choice | choices: Fixed 1/7 (`fixed_1/7`), ½-bit (`half_bit`), 2σ (`two_sigma`) | The threshold the correlation has to fall through. Fixed 1/7 (Nieuwenhuizen 2013) is the usual choice for fluorescence images and the only one independent of how the rings were binned. ½-bit (van Heel & Schatz 2005) is the frequency at which the accumulated information suffices to interpret the structure. 2σ is twice the correlation expected from pure noise. They disagree by tens of per cent on the same data, so the criterion belongs beside any number you quote. |

### Estimator

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| TIFF axis order | `axis_order` | choice | choices: Auto (`auto`), All planes are frames (`frames`), Leading axis is channels (`channels`) | How to read the leading axis of a 3-D TIFF. 'Auto' takes a short axis (up to four planes) as channels and a longer one as frames, which is right for an RGB image and wrong for a four-frame time series — and a frame split then finds a single frame. Set it explicitly when the file is short and the guess went the wrong way. Photon streams are unaffected: their frames and detector channels are declared in the file. |
| Ring width (cyc/px) | `bin_width` | float | 0.0 … 0.5 | Width of the Fourier rings. Zero means one Fourier pixel of the longer axis, the finest binning the sampling supports. Wider rings average more pixels and give a smoother curve at the cost of frequency resolution. |
| Smoothing (rings) | `smooth` | int | 1 … 51 | Rings averaged before the threshold crossing is read. The raw curve is noisy ring to ring, and an unsmoothed crossing can land early on a single dip. One disables it. |

## JSON-RPC methods

| Method | Long-running | Summary |
| --- | --- | --- |
| `img_frc.resolution.compute` | yes | Measure image resolution by Fourier ring correlation. |
| `img_frc.criteria.list` | no | List the threshold criteria and the available splits. |
| `img_frc.contract.describe` | no | Return the RPC contract descriptor. |

## Source

- Plugin package: `chisurf/plugins/microscopy/img_frc/`
- Manifest: {src}`chisurf/plugins/microscopy/img_frc/manifest.json`
- UI spec: {src}`chisurf/plugins/microscopy/img_frc/gui/frc.view.json`
- UI spec: {src}`chisurf/plugins/microscopy/img_frc/gui/frc_emtk.view.json`
