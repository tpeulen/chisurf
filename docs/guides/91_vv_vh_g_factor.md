---
type: Guide
title: The G-factor of a polarised setup (VV/VH G-Factor Calculator)
description: Measuring the detection-efficiency ratio G of two polarisation channels by tail matching on a fast-rotating dye, estimating the polarisation mixing from a slow protein, and applying both to a batch of decays.
tags: [guides, fret, calibration]
---

# The G-factor of a polarised setup (VV/VH G-Factor Calculator)

The two polarisation channels of an instrument do not have the same sensitivity. This tool
measures their ratio $G$ with a reference dye, estimates the polarisation mixing of the
objective with a second reference, and applies both to your samples.

You need the VV and VH decays of

- a small dye that rotates much faster than it decays, for $G$,
- a large, slowly rotating fluorophore of known rotation time and lifetime, for the mixing
  (optional).

## Theory

$G = S_\mathrm{VV}/S_\mathrm{VH}$ is the ratio of the detection efficiencies. It multiplies
$I_\mathrm{VH}$:

$$
r(t) = \frac{I_\mathrm{VV} - G\, I_\mathrm{VH}}{I_\mathrm{VV} + 2 G\, I_\mathrm{VH}} .
$$

An error in $G$ shifts every anisotropy by nearly the same amount: 10 % too large a $G$
lowers $r$ by about 0.035. That is a tenth of $r_0$ but most of a small residual anisotropy.

**Tail matching.** After a few rotation times the light of the small dye is unpolarised. In
this tail $I_\mathrm{VV}/I_\mathrm{VH} = G$.

**Mixing.** An objective of high aperture mixes the polarisations, described by $l_1$ and
$l_2$. The steady-state anisotropy of the slow reference is known from the Perrin equation,
$r = r_0/(1+\tau/\rho)$. One such reference gives one number, so the tool assumes
$l_1 = l_2$. More: {ref}`concept-anisotropy`.

## 1. Load the references

Open **Spectroscopy → Decay → VV/VH G-Factor Calculator**. **Load example** fills the window
with simulated decays of known $G$ = 1.2.

For your own data, drop the VV/VH files on the ChiSurf window. They appear in the lists of
the tab **Calibration (References)**: select the dye under **Reference standard**, the slow
one under **Slow reference**, and press **Use selected** each time.

```{figure} figures/vv_vh_g_factor_native_reference.png
:name: fig-vv-vh-g-factor
:width: 100%

After **Load example**. $G$ = 1.201 ± 0.004 (SE; simulated 1.2). Yellow lines: the tail; blue
lines: the background. The corrected anisotropy of the fast dye lies on zero in the tail.
```

Then check the table *Reference parameters*. Double-click to edit the rotation time
**rho**, the lifetime **tau** and **r0** of each reference; **Tail match** marks the one used
for $G$. Enter the lifetime of the slow reference when it is known. Otherwise the tool estimates it
from the mean time after the maximum of the decay, corrected for the end of the window: 3.96 ns for
4 ns in the example. That is right for one lifetime only. In *Instrumental parameters* set **dt**, the width of a channel in ns.

## 2. Match the tails

Drag the yellow lines, or type **Tail start** and **Tail stop**, so that they enclose a
stretch where

- the dye no longer has any anisotropy (the corrected $r(t)$ is flat at zero), and
- the counts are still well above the background.

With **BG sub** the mean of the region between the blue lines is subtracted from each
channel. Put them where there is no signal. **Shift** moves VH against VV by fractions of a
channel. **Flip** exchanges the channels of a file that has VH first.

$G$ is the ratio of the summed counts in the tail. The column **Error** gives first the
scatter of the ratio from channel to channel (SD, 0.054 in the example), then the uncertainty of
$G$ itself (SE, 0.004, from the counted photons; in twelve repeats of the simulation $G$ was
1.201 ± 0.006).

## 3. Mixing factors

With a slow reference the table shows **l1** and **l2**. Values outside 0 to 0.5 are not
applied. To use your own, type them and tick **Fixed**; type 0 for an objective of low
aperture.

```{warning}
The example solves $l_1$ and $l_2$ separately from three slow references. That does not work
well: the table shows $l_1$ = 0.024 ± 0.028 and $l_2$ = 0.039 ± 0.012, simulated were 0.020
and 0.045. One common value is determined much better: 0.034 ± 0.002, where the true mean is 0.033.
When a separate solution falls outside 0 to 0.5, the common value is used. The errors include the counts
and the error of $G$, not those of the lifetimes, rotation times and $r_0$ you enter.
```

## 4. Apply it to samples

Change to the tab **Unknown Samples (Batch)** (**Batch ->**). Add decays from the workspace
with **Use selected**, or with **Add files** or **Database**, and press **Process all**.

```{figure} figures/vv_vh_g_factor_native_batch.png
:name: fig-vv-vh-g-factor-native-batch
:width: 100%

The two simulated samples with rotation times of 8 and 30 ns. Green: the region of $r_\infty$
of the selected sample.
```

The table gives the steady-state anisotropy **r(SS)**, the mean anisotropy **r(inf)** in the
chosen region, and the calibration used. Set the region of the selected sample with
**r-inf start** and **r-inf stop** or with the green lines. **r(inf)** is a residual
anisotropy only if $r(t)$ has become flat there. In the example it has not: the decays
still rotate.

If you know the backgrounds of the samples, tick **Typed background** and enter **BG VV** and
**BG VH** in counts per channel; the region between the blue lines then applies to the
references only. With a known $G$ you need no reference: type it in *Instrumental parameters*.

## 5. Save

**Export…** writes the calibration as JSON, **Archive** stores it with the reference decay in
MMFDB. In the batch tab, **Save table...** writes the results, the **Export** buttons the decays,
$r(t)$ and the VV/VH ratio as CSV. **Save sample...** writes three files of the selected sample: the
background-corrected VV decay with the shifted VH decay (a VV/VH file), $r(t)$, and $r_\infty$ with
the settings.

## From the channel definition

**Calc G** in the {doc}`channel definition <87_channel_definition>` opens this calculator for a
photon file of the reference dye. **Apply calibration and close** writes $G$, $l_1$, $l_2$ and
the tail into the detector set-up; **Discard calibration** leaves it as it was. The tail of the
set-up is counted in raw TAC channels, the calculator uses the binned ones; the
conversion is automatic. **Preview G** only estimates $G$ from the measurement that is
loaded. See [independent reference
calibration](87_channel_definition.md#6-independent-reference-calibration).

## From a script and the command line

```python
from chisurf.plugins.vv_vh_g_factor.gui.model import GFactorModel

m = GFactorModel()
m.load("fast.dat")
m.load("slow.dat", slow=True)
m.fp_dt_ns = 0.05                          # width of a channel, ns
m.fp_rho_ns, m.fp_r0 = 16.0, 0.38          # the slow reference
m.manual_tau, m.tau_override = True, 4.0   # its lifetime, ns
m.background = True
m.region = [200, 350]                      # the tail, channels
m.compute()
print(m.g_factor, m.result["g_factor_stddev_corrected"], m.fp_result.get("l1"))
```

`fast.dat` and `slow.dat` are your VV/VH files; `m.load_example()` loads the simulated ones,
which the numbers belong to: $G$ = 1.201, $l_1 = l_2$ = 0.034. A missing mixing estimate is `None`.

On the command line:

```bash
csc vv-vh-g-factor calculate fast.dat --region-min 200 --region-max 350 --use-bg --bg-min 25 --bg-max 76
```

The bounds are channels; choose them for your decay. The command prints $G$, the standard deviations and
the backgrounds as JSON.

## See also

- Concept: {ref}`concept-anisotropy`; workflow: [Fluorescence lifetime and anisotropy
  decay fitting](10_lifetime_anisotropy_fitting.md).
- The G-factor and l1/l2 enter the [Anisotropy Wizard](10_lifetime_anisotropy_fitting.md).
