---
type: Plugin Reference
title: PSF Calculator
description: 'Compute and view a 3-D point-spread function: scalar, Airy or vectorial Richards-Wolf, with the input polarization at the objective pupil.'
resource: chisurf/plugins/calculator/psf_calculator/
tags: [reference, plugins, psf-calculator, tools, calculators, optics]
anchor: plugin-psf_calculator
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-psf_calculator)=
# PSF Calculator

**In ChiSurf:** [Tools → Calculators → PSF Calculator](chisurf:tool/psf_calculator) · [guided tour](chisurf:guide/psf_calculator)

Compute how large and what shape the focus of a microscope objective is (point-spread function, PSF), for a given aperture, wavelength and polarization.

## Steps

1. Enter the [NA](chisurf:tool/psf_calculator#na) of the objective, the [refractive index](chisurf:tool/psf_calculator#n_immersion) of the immersion medium and the wavelength (nm).
2. Choose the [optical model](chisurf:tool/psf_calculator#model). Use *Vectorial* above NA 1.0.
3. Choose the [polarization](chisurf:tool/psf_calculator#polarization).
4. Turn the [volume](chisurf:tool/psf_calculator#volume_view) with the mouse and read the widths.
5. Set [Quality](chisurf:tool/psf_calculator#quality) to *Full* before you use a number, and [export](chisurf:tool/psf_calculator#Export) the volume.

## Which optical model?

**Vectorial (Richards–Wolf)** is the one to use above about NA 1.0. Strong
focusing by an aplanatic lens tips the electric field out of the transverse
plane, and the longitudinal component that creates is not small. At NA 1.4 and
520 nm the consequences are measurable:

* with **linear** illumination the focus is elongated *along the polarization
  axis* — 250 nm across x against 179 nm across y, 40% longer in one
  direction. No scalar or Gaussian model can produce that asymmetry at all.
* even with **circular** illumination the scalar answer is optimistic by about
  11%: 210 nm actual against the 189 nm that 0.51 λ/NA predicts.

**Airy (scalar)** is the exact scalar in-focus result — correct at low NA,
and the right reference when you want the textbook number. It is repeated
unchanged in every plane, so it has no axial width.

**Gaussian** is the usual approximation. It tracks the core closely but has no
wings: beyond the Airy first zero it holds 1.6% of its energy against the Airy
pattern's 16%, about ten times less. That is exactly where out-of-focus
background and crosstalk between detector elements live, so anything judged on
a Gaussian-simulated background inherits that error. Its axial envelope is
currently about four times too short (117 nm at NA 1.4, where the vectorial
focus is 510 nm), so use it for the lateral profile only.

## Polarization entering the pupil

| State | What it does to the focus |
| --- | --- |
| Linear (x, y, or at an angle) | elongates the spot along its own axis |
| Circular / left / unpolarized | radially symmetric; identical in intensity |
| Radial | a strong longitudinal lobe on axis inside a transverse ring; over the full aperture the total focus is *wider* than circular — it beats linear only with an annular aperture. The calculator currently over-weights the longitudinal field and shows it tighter (181 nm against 210 nm); a correct integral gives about 241 nm, so do not use the radial width yet |
| Azimuthal | a doughnut, with an exact zero on the optical axis |

The **Polarization vectors** toggle draws the state as strokes on a ring above
the focus, because a lateral asymmetry is hard to see in a translucent render
even though it is really there.

Polarization is ignored by the Airy and Gaussian models, and the strokes are
hidden accordingly rather than showing a state that is not in use.

## Quality

The vectorial integral is evaluated over the aperture angle: 60 points on
**Preview**, 300 on **Full**. Preview takes a few seconds for a 21 × 48 × 48
volume and is what live editing runs on; Full takes about five times longer.
At the defaults the two agree on the widths to within 1 nm; switch to Full once
the parameters are settled and before exporting.

## Results

The **3-D PSF** window draws the volume as isosurfaces (marching cubes in
chimol) at three fractions of the peak: the **threshold** shell, the
half-maximum shell and a bright core. **Threshold** sets the outer shell and
crops the view to it, **Gamma** and the **Colormap** colour the shells — they
change only the picture, never the computation.

**Left-drag** rotates the volume, the **wheel** zooms and **Ctrl + left-drag**
(or middle-drag) pans, with chimol's trackball camera. Changing a parameter
or the Threshold builds a new picture and frames it again; Gamma and Colormap
keep the camera where you left it.

The summary reports the lateral (along x) and axial widths measured from the
computed volume, next to the scalar prediction 0.51 λ/NA for comparison; the
number in brackets is lateral ÷ scalar.

## Exporting

The **Export .npy** and **Export .tif** buttons write the computed volume in either of two formats:

| Format | What it carries | Use it for |
| --- | --- | --- |
| `.npy` | the raw `(nz, ny, nx)` float array | deconvolution, simulation, any further NumPy work |
| `.tif` | a 32-bit ImageJ stack plus the voxel size | opening in ImageJ or Fiji already scaled in micrometres |

The TIFF records the lateral pixel size in the resolution tags and the z step as
the ImageJ `spacing`, so a line profile reads out in nanometres rather than
pixels. Both write what is computed at the moment; set **Quality** to **Full** first.

The same from a script:

```python
from chisurf.plugins.calculator.psf_calculator.core import PSFModel

model = PSFModel()
model.na, model.quality = 1.45, "full"
model.compute()
model.save(f"{model.export_basename()}.tif")
```

## Problems

- The width in the experiment is larger than computed: normal by 10 to 30 %. The beam does not fill the back aperture evenly, and the refractive index of the sample differs from that of the immersion medium. Measure it with [PSF Determination](chisurf:tool/psf_determination).
- The computed PSF is that of the excitation. The detection volume of a confocal microscope also depends on the pinhole.

## Learn more

- Introduction: [Introduction to imaging](/getting_started/intro_imaging.md)
- Theory: [The point-spread function: what a focused lens actually makes](/concepts/point_spread_function.md)
- Guide: [The PSF calculator: the focus your objective actually makes](/guides/72_psf_calculator.md)
- Literature: {cite}`richards1959`; {cite}`sroda2020`; {cite}`zunino2025`

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `psf_calculator` |
| Menu path | Tools → Calculators → **PSF Calculator** |
| Categories | Tools, Calculators, Optics |
| Version | 1.0.0 |
| Surfaces | emtk |
| State namespace | `psf_calculator` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Objective

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| NA | `na` | float | 0.05 … 1.7 (step 0.05) | Numerical aperture. Above about 1.0 the scalar models stop being trustworthy and the vectorial one should be used. |
| n (immersion) | `n_immersion` | float | 1.0 … 2.0 (step 0.01) | Refractive index of the immersion medium: 1.518 oil, 1.33 water, 1.0 air. The NA cannot exceed it. |
| λ (nm) | `wavelength_nm` | float | 300.0 … 1200.0 (step 10.0) | Emission or excitation wavelength in nanometres. |

### Model

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Optical model | `model` | choice | choices: Vectorial (Richards-Wolf) (`vectorial`), Airy (scalar, 2-D) (`airy`), Gaussian (`gaussian`) | Vectorial accounts for the longitudinal field and the input polarization; Airy is the exact scalar focal-plane result and is repeated unchanged along z, so it shows no defocus; Gaussian adds a paraxial axial envelope but has no wings. |

### Polarization

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Polarization | `polarization` | choice | choices: Circular (`circular`), Linear x (`x`), Linear y (`y`), Linear at angle (`linear`), Left circular (`left`), Unpolarized (`unpolarized`), Radial (`radial`), Azimuthal (`azimuthal`) | State of the light entering the pupil. Linear elongates the focus along its own axis; radial has a strong longitudinal core (tighter than linear only with an annular aperture); azimuthal is a doughnut with a zero on axis. |
| Angle (°) | `angle_deg` | float | 0.0 … 180.0 (step 5.0) | Orientation of the linear state, measured from the x axis. Used only when Polarization is 'Linear at angle'. |

### Sampling

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Lateral size (px) | `nxy` | int | 16 … 192 (step 8) | Pixels per lateral side of the volume. |
| Planes | `nz` | int | 3 … 81 (step 2) | Number of axial planes, centred on focus. |
| Pixel (nm) | `pixel_size_nm` | float | 1.0 … 200.0 (step 5.0) | Lateral sampling in nanometres. |
| z step (nm) | `z_step_nm` | float | 5.0 … 1000.0 (step 25.0) | Axial spacing between planes. |
| Quality | `quality` | choice | choices: Preview (fast) (`preview`), Full (`full`) | Preview uses a coarser aperture quadrature. The vectorial model is expensive, so live editing stays on preview and the full calculation is worth waiting for only once the parameters are settled. |

### Display

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Threshold | `threshold` | float | 0.0 … 0.9 (step 0.01) | Hide voxels below this fraction of the peak. A diffraction-limited focus is mostly empty space and renders as fog without it. |
| Gamma | `gamma` | float | 0.1 … 3.0 (step 0.1) | Shapes the opacity ramp. Below 1 lifts the faint wings into view. |
| Colormap | `colormap` | choice | choices: magma, inferno, viridis, gray | Colormap of the rendered volume. |
| Polarization vectors | `show_polarization` | bool |  | Draw the pupil polarization state as strokes on a ring above the focus. Vectorial model only, since the scalar models ignore polarization. |

### General

| Parameter | Attribute | Type | Range / options | Meaning |
| --- | --- | --- | --- | --- |
| Slice plane | `slice_plane` | choice | choices: XY, XZ, YZ | The central section of the volume to show: XY lateral, XZ or YZ axial. |

## Source

- Plugin package: `chisurf/plugins/calculator/psf_calculator/`
- Manifest: {src}`chisurf/plugins/calculator/psf_calculator/manifest.json`
- UI spec: {src}`chisurf/plugins/calculator/psf_calculator/gui/psf_emtk.view.json`
