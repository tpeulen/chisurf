---
type: Manual Page
title: g-factor and depolarisation factors from two dyes
description: Worked example, a joint fit of a small fast-rotating dye and a large slow one gives the g-factor and the mixing factors l1 and l2 of a polarised set-up.
tags: [manual, anisotropy, calibration]
---

# g-factor and depolarisation factors from two dyes

A microscope changes the polarisation of the light in two ways, and both change the measured
anisotropy:

- The two detection channels differ in sensitivity: the **g-factor**.
- An objective of high numerical aperture mixes the polarisations: **l1** and **l2**
  {cite}`koshioka1995` {cite}`erdelyi2014`.

```{figure} _images/image_rId104.png
:width: 80%

(a) A focused beam (confocal) loses more polarisation than (b) a beam focused into the back focal plane
(widefield).
```

ChiSurf uses $G = S_\mathrm{VV}/S_\mathrm{VH}$, the ratio of the detection efficiencies
parallel/perpendicular; $I_\mathrm{VH}$ is multiplied by $G$. Some programs use the inverse. Either way
it should be close to 1. The model of the two decays is

$$
I_\mathrm{VV}(t) \propto I(t)\,\big[1 + (2 - 3 l_1)\, r(t)\big], \qquad
I_\mathrm{VH}(t) \propto \frac{I(t)}{G}\,\big[1 - (1 - 3 l_2)\, r(t)\big] .
$$

A single dye does not determine three corrections. A pair does: a small dye that rotates fast (its
late decay has no anisotropy left and fixes $G$) and a large one that rotates slowly (its anisotropy
stays and fixes $l_1$ and $l_2$). Both must rotate mono-exponentially. A dye on a flexible linker does
not.

If you only need $G$, tail matching is quicker: {doc}`/guides/91_vv_vh_g_factor`.

## 1. The fast dye

Set up the decays of the small dye, here Alexa 488, with the {doc}`anisotropy_wizard`. One lifetime and
one short rotation are a good start. Fit VV first, then VH.

```{figure} figures/anisotropy_step1_vv_fit.png
:width: 100%

After the two single fits, corrections still fixed: VV is described (χ²ᵣ ≈ 1.1), VH is not (χ²ᵣ ≈ 4),
because its anisotropy follows the VV fit.
```

Now free the corrections: untick **Fixed** of *g*, *l1* and *l2* in the *Anisotropy* section of the
**VV** fit. The VH fit follows through its links. Then fit *Global anisotropy*.

```{figure} figures/anisotropy_step2_corrections_free.png
:width: 50%

*g*, *l1* and *l2* free in the VV fit.
```

```{figure} figures/anisotropy_step2_global_fit.png
:width: 100%

After the joint fit: χ²ᵣ about 2, the residuals flat except under the peak of VH.
```

If the residuals still show structure at the start, add a second lifetime in both fits and link it.

The corrections are not reliable yet. On this recording *g* wanders between about 1 and 10 at the same
χ²ᵣ, and *l1* and *l2* with it.

## 2. The slow dye

Repeat the set-up with a fluorescent protein. For eGFP start with two lifetimes, 1.3 and 2.6 ns with
amplitudes 0.3 and 0.7, and one rotation of 15 ns. Six fit windows are now open.

## 3. The joint fit

1. In the VV fit of the protein, link *g*, *l1* and *l2* to the VV fit of the dye: right-click the
   parameter, **🔗 Link … to**. The VH fits already follow their VV fits.
2. In the **Datasets** dock select **Global Dataset**, choose the model **Global fit** and press
   **+ Analysis**.
3. In the **Analysis** dock of the new fit, **Add** the four polarised fits. Do not add the two *Global
   anisotropy* fits.

   ```{figure} _images/image_rId139.png
   :width: 50%

   The four fits under **Local fits**.
   ```

4. Press **Fit** and read *g*, *l1* and *l2* in the *Global parameters* table.

The original measurement, Alexa 488 and eGFP with a 40×/NA 1.2 water objective, gave $G$ = 1.01 and
$l_1$ = 0.044. For $l_2$ the notes give 0.349. Do not take that as an example: the collection cone of an
objective explains at most about 0.04, and above 1/3 the VH signal even grows with the anisotropy. Such
a value means that polarised light leaks into the VH channel or that the data do not determine $l_2$.
Check the polariser of the VH channel before you use such a value.

## 4. Use the values

Enter the three values in the *Corrections* step of the wizard; it keeps them. Then set up the samples.
For cytosolic eGFP in HEK293T cells the start values were lifetimes of 2.6 and 1.6 ns (0.7, 0.3) and one
rotation of 10 ns with amplitude 0.38. The fit gave a mean lifetime of 2.44 ns and a rotation of 17.8 ns.

Check that the scatter fraction *Sc* is not negative. Scatter is short-lived and easily mistaken for a
fast rotation.

```{note}
The pictures show the shipped recordings of `test/data/tcspc/Jordi` (a small dye, lifetime 2.9 ns, 80 MHz,
8 ps channels), not the original data. Their curves rise again in the last 100 channels, which no model
describes; the default fit range stops before that.
```

Next: {doc}`saving__exporting_the_results`.
