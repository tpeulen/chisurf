# PSF Calculator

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

- Introduction: [Introduction to imaging](docs/getting_started/intro_imaging.md)
- Theory: [The point-spread function: what a focused lens actually makes](docs/concepts/point_spread_function.md)
- Guide: [The PSF calculator: the focus your objective actually makes](docs/guides/72_psf_calculator.md)
- Literature: [10.1098/rspa.1959.0200](https://doi.org/10.1098/rspa.1959.0200); [10.1364/OPTICA.399600](https://doi.org/10.1364/OPTICA.399600); [10.1038/s41566-025-01695-0](https://doi.org/10.1038/s41566-025-01695-0)
