---
type: Guide
title: FIDA — photon-counting histograms
description: The photon-counting histogram — how often a time bin contains $k$ photons — carries the molecular brightness and concentration, which an intensity trace alone does not.
tags: [guides, photons, fida]
---

# FIDA — photon-counting histograms

:::{admonition} Theory
:class: seealso
How the photon-count amplitude distribution separates molecular brightness
$\epsilon$ from the number of molecules $N$ (independently of diffusion), the
single- and multi-species PCH, and FIDA's generating-function formulation are in
the concept page {ref}`concept-pch-fida`.
:::

## What it does

The **photon-counting histogram** — how often a time bin contains $k$ photons —
carries the molecular **brightness** and **concentration**, which an intensity
trace alone does not. A single bright species gives a *super-Poissonian*
histogram (broader than Poisson at the same mean); mixtures broaden further.

**FIDA** (fluorescence-intensity distribution analysis; {cite}`kask1999`) fits the histogram through the probability **generating function** with an
explicit spatial brightness profile $w(x)$ (the `dV/dx`):

$$G(\xi) = \exp\!\Big\{\sum_i N_i\!\int_0^1\! w(x)\big[e^{(\xi-1)q_i x}-1\big]dx
          + (\xi-1)\lambda_\text{bg}\Big\},$$

and $P(k)$ is recovered as the Taylor coefficients of $G$ (evaluate on the
complex unit circle, inverse-FFT). This handles arbitrary (non-Gaussian)
detection volumes and multiple species cleanly, recovering each species'
brightness $q$ and mean number $N$ (in the volume the profile covers, see [below](#which-number-is-n)).

:::{admonition} At a glance
:class: tip
**Aim.** The brightness of a molecule (counts per bin) and the mean number of
molecules in the focus, for one or more species, from the histogram of the
photon counts per time bin.

**Data.** A photon file of a solution measurement and the routing channels of
the detector. Without a file of your own: **Load example** in the PCH tool
writes a simulated photon stream of one species.

**Time.** About 10 minutes.

**Result.** For the example the numbers are given in
[Check your result](#check-your-result).
:::

## In ChiSurf

There are two GUI routes, and only one of them is FIDA.

### The PCH tool (classical PCH, not FIDA)

**Spectroscopy → Correlation → PCH** (`chisurf/plugins/pch/`) bins a photon
stream and fits the multi-species PCH of {cite}`chen1999` — a 3-D Gaussian
volume, no brightness profile. Drop a photon file on the ChiSurf window and pick
it in the **Input** section of the tool, or press **Load example**. Set
**Channels**, **Bin time** and the **Micro time** … **to** gate. **Compute PCH**
draws the intensity trace (top)
and the histogram (bottom); **Components** and the ε/⟨N⟩ start values (one
table row per species, double click a cell to edit) set the fit, the two
vertical lines on the histogram the fit range, and **Fit Model** runs it. In
the tool's window, **Help** explains the settings, **Guide** walks through
load, compute and fit, and a photon file dropped on the window is loaded.

```{figure} figures/04_pch_tool.png
:name: fig-pch-tool
:width: 100%

The PCH tool on `test/data/tttr/BH/132/BH_SPC132.spc`, the `G|G` detector
(channels 0, 8), 50 µs bins: 1 246 577 bins, counts 0–24 per bin. The long tail
is single-molecule bursts on a nearly empty focus.
```

The default **Channels** is `0,2` and **Bin time** 100 µs; set the channels to
your detectors. The fit weights each bin by the Poisson error of its count
(√counts) over the populated bins of the range, so χ²ᵣ reads as usual: on the
data of {numref}`fig-pch-tool` one component gives ε = 0.308, ⟨N⟩ = 1.92 and
χ²ᵣ = 196 — a single species does not describe a burst-rich histogram — and two
components (starting values ε = 2, ⟨N⟩ = 3 per species) give ε = 9.57 and
0.084, ⟨N⟩ = 0.0185 and 6.18, χ²ᵣ = 3.6. Components may come back in either order; a
pair (ε, ⟨N⟩) stays together. What ⟨N⟩ counts is [below](#which-number-is-n). **Save Results** writes `<base>.npz`, `.csv` and
`.txt` plus `<base>_histogram.png` (P(k) with its fit) and `<base>_window.png`
(the intensity trace above it).

### FIDA in the PCH experiment

FIDA is the **FIDA** model (`FidaModel`) of ChiSurf's **PCH** experiment,
beside the multi-component PCH model; the **PCH (TTTR)** reader builds the
histogram from a TTTR intensity trace, so it plugs into the standard
experiment → model → fit workflow like TCSPC or PDA. The editor pairs each
species' brightness `q` and number `N` in one row; a zero in either switches the
species off. **Add component** switches on the next species (at most three),
**Remove** switches off the last one. The parameters of a species that is off
are fixed, so that they cost no degrees of freedom. **Background & totals** holds `bg` and the computed mean count per
bin.

```{figure} figures/04_fida_editor.png
:name: fig-fida-editor
:width: 80%

FIDA fitted to the PCH in {numref}`fig-pch-tool` (y = P(k)): two species,
species 3 fixed at 0, bounds on. χ²ᵣ = 1.45 with a dim species
(`q` = 1.72, `N` = 0.92), a bright one (`q` = 10.3, `N` = 0.35) and
`bg` = 0.073 counts/bin; the computed mean, 0.1088, equals the data's.
```

Every `q`, `N` and `bg` starts with **Bounds** on at zero: unbounded, the same
fit drives both `N` negative, which silently switches both species off and
leaves a pure background (χ²ᵣ = 407).

### From a script

```python
import numpy as np
from chisurf.core.models.pch import fida

# Forward model: P(k) for one or several (brightness q, number N) species
p1 = fida.fida_pch(k_max=40, species=[(3.0, 2.0)])
p2 = fida.fida_pch(40, species=[(1.0, 4.0), (6.0, 0.3)], background=0.2)

# Fit a measured histogram (Levenberg-Marquardt on the multinomial residuals)
res = fida.fit_fida(counts, species_guess=[(1.5, 1.0)])
res["species"], res["chi2r"]      # recovered (q, N) and reduced chi^2

# Another detection volume: any (x, w) on a uniform x grid, w normalised to 1
x = np.linspace(0.05, 1.0, 128)
w = np.full_like(x, 1.0 / (x.size * (x[1] - x[0])))
p3 = fida.fida_pch(40, species=[(3.0, 2.0)], profile=(x, w), oversample=16)
```

`profile` defaults to the 3-D Gaussian `fida.dvdx_gaussian()`; `oversample`
sets the FFT length, `oversample · (k_max + 1)`, and raising it removes the
aliasing of a tail that extends beyond `k_max`.

`counts` is the number of bins with $k = 0, 1, \dots$ photons. On the
histogram above, one species gives χ²ᵣ = 8.4 × 10⁶; two species
(`species_guess=[(0.5, 0.2), (5.0, 0.01)]`) give χ²ᵣ = 7.47 with
(q, N) = (0.098, 120) and (10.8, 0.38) — the bright species agrees with the
editor fit, the dim one trades `q` against `N`.

### Which number is N

The brightness does not depend on conventions, the number does. Each method counts the molecules in
another reference volume:

| Method | Reference volume | Mean count per bin | Number an FCS amplitude gives, $1/G(0)$ |
| --- | --- | --- | --- |
| PCH tool | $4\pi w^3$ of the spherical Gaussian | $0.157\,\varepsilon\langle N\rangle$ | $0.443\,\langle N\rangle$ |
| FIDA, default profile | everything brighter than $10^{-4}$ of the centre | $0.0069\,\sum_i q_i N_i + \lambda_\text{bg}$ | $N/51$ |

{cite}`chen1999` count in the volume of the PSF, for which the mean count is simply $\varepsilon\bar N$: their
$\bar N$ is $0.157\,\langle N\rangle$. The FIDA number also changes with the grid of the profile. For a
concentration, use FCS or calibrate with a solution of known concentration.

## Result

The FIDA forward model for a single bright species (blue) and a two-species
mixture (red), against a Poisson distribution of the same mean (dashed). The
extra width beyond Poisson is exactly the brightness information FIDA extracts.

```{figure} figures/fida.png
:name: fig-fida
:width: 90%

FIDA photon-counting histograms.
```

## Check your result

In the PCH tool press **Load example**. It writes a photon stream of 200,000
photons of one species that diffuses through a Gaussian focus, and sets
**Channels** to 0 and **Bin time** to 20 µs. A molecule at the centre of the
focus gives 150 photons per millisecond, that is $\varepsilon$ = 3.0 counts per
bin. Press **Compute PCH** (1,037,727 bins, counts 0 to 11 per bin), then
**Fit Model**:

| **Components** | Result | $\chi^2_r$ |
|---|---|---|
| 1 | ε = 2.87, ⟨N⟩ = 0.428 | 1.81 |
| 2 | ε = 2.92 (92 %) and 2.09 (8 %), ⟨N⟩ = 0.397 and 0.034 | 2.22 |

One component returns 2.87 for the simulated 3.0, 4 % low. A second component
does not improve the fit: $\chi^2$ falls from 18.1 to 17.8 for two more
parameters, so $\chi^2_r$ rises. That is how a histogram of one species reads.

## See also

- {src}`chisurf/core/models/pch/fida.py` (`fida_pch`, `fit_fida`, `dvdx_gaussian`, `fida_residuals`)
- Model: {src}`chisurf/core/models/pch/fida_model.py` (`FidaModel`, editor `fida.view.json`).
- Tool: **PCH** (`chisurf/plugins/pch/`) — classical multi-species PCH.
