# Anisotropy Wizard

Set up a fit of two polarized decays (VV and VH) that gives the fluorescence lifetimes and the rotation times of the molecule together.

## What goes in

Four curves of the same setup: the VV and the VH decay of the sample, and the instrument response (IRF) of both detectors. In addition the G factor, and l₁ and l₂ of the objective; determine them with the [VV/VH G-Factor Calculator](chisurf:tool/vv_vh_g_factor). [Load example](chisurf:example/tr_anisotropy) brings a set with known values.

## Steps

1. Choose the [files](chisurf:tool/tr_anisotropy#data_vv_path) and read them. Check time step and repetition rate.
2. In **Normalize IRF**, set the [background](chisurf:tool/tr_anisotropy#load_data) to a range without signal.
3. Enter the [G factor](chisurf:tool/tr_anisotropy#g_factor), l1 and l2.
4. Enter start values for the [lifetimes](chisurf:tool/tr_anisotropy#lifetime.add) and rotation times. Begin with one of each.
5. Press [Create fits](chisurf:tool/tr_anisotropy#create_fits) and fit in the main window.

## What is measured, and what is fitted

Excite with vertically polarised light and detect through a polariser: **VV**
(parallel) and **VH** (perpendicular). Immediately after the pulse the excited
molecules are photoselected along the excitation axis, so VV exceeds VH; as they
rotate, the two converge. The anisotropy

**r(t) = (I_VV − G·I_VH) / (I_VV + 2·G·I_VH)**

decays from the fundamental anisotropy r₀ with the rotational correlation
time(s).

**ChiSurf does not fit r(t).** It fits VV and VH *themselves*, linked — because
forming the ratio first propagates noise in a way that is difficult to weight
correctly, and destroys the Poisson statistics the fit relies on. The shared
parameters are the lifetime spectrum and the rotational spectrum; the two decays
differ only through the polarisation algebra.

## The corrections

**g = S_VV/S_VH** is the instrument's *detection* bias between the two
polarisations — gratings and detectors are not polarisation-neutral. It
multiplies I_VH in the numerator and in the denominator, so an error in g **shifts
r(t) by a nearly constant offset**: a g that is 10 % too large lowers every
anisotropy by about 0.035. That is about 10 % of r₀, but most of a small residual
anisotropy. The shift does not decay and is easily mistaken for r∞. Measure g
(tail-matching on a fast-rotating dye, or horizontal excitation), do not assume
1.0.

**l1 and l2** are the channel-mixing (depolarisation) factors of a
high-aperture objective. A large collection angle mixes the two polarisations
geometrically, which **compresses** the measured anisotropy toward zero. Leaving
them at 0 on a high-NA setup reports a smaller r₀ and a smaller amplitude than
the sample has. The mixing model is that of Koshioka, Sasaki and Masuhara
(1995); Schaffer et al. (1999) use it with the g convention above for
single-molecule MFD, and Erdelyi et al. (2014) for TIRF anisotropy imaging.

**Background** matters more here than in a fit of the lifetime alone. It is
unpolarised, so it enters VV and VH equally and pulls their *ratio* toward 1 —
i.e. toward zero anisotropy — and it does so most severely in the tail, exactly
where the slow rotation lives. The *Normalize IRF* step subtracts a background
region you pick and intensity-matches the two IRFs, which is why it is a step of
its own rather than a checkbox. With two separate detectors (as on a
microscope) the IRFs must be normalized to the same total photon number after
background removal. The model is convolved with the IRF, so changing the IRF
also changes the number of photons in the model. *Create fits* restricts each
IRF to the channels its pulse occupies (*IRF start* / *IRF stop* in the model
editor); outside that window the model would clip the subtracted noise at zero
and keep a positive pedestal that lifts the whole model decay.

## Results

**r₀** should come out near the theoretical 0.4 for a collinear absorption and
emission dipole, and below it for a real dye. A fitted r₀ **well above 0.4** means
that G or the background is wrong.

**Rotational correlation times** relate to volume through the Stokes–Einstein–
Debye relation ρ = ηV/kT. A protein of 30 kDa in water at 20 °C rotates in
roughly 10 ns, so a rotation much slower than the fluorescence lifetime is
**invisible** — the molecules have not turned appreciably before they stop
emitting, and the fit reports it as a constant offset rather than a decay.

The lifetime sets the range of rotation times that can be measured. Slower rotations need a dye with a longer lifetime.

## Problems

- **Was g measured, or left at 1?** An error in g shifts the whole r(t).
- **Are l1/l2 appropriate to the objective?** Zero is right only for a low-NA
  setup.
- **Was the background region picked in a genuinely dark part of the record?**
  A region containing signal subtracts signal.
- **Is r₀ physically possible?** Above 0.4 means a correction is wrong.
- **Is the slow component slower than the lifetime?** If so it is not measured,
  it is extrapolated.
- **Do VV and VH share the same IRF timing?** A shift between the two channels
  mimics a fast rotational component.

## Learn more

- Introduction: [Introduction to fluorescence decays](docs/getting_started/intro_decays.md)
- Theory: [Time-resolved fluorescence anisotropy](docs/concepts/anisotropy.md)
- Theory: [TCSPC: fluorescence-lifetime fitting](docs/concepts/tcspc_lifetime.md)
- Guide: [Fluorescence lifetime and anisotropy decay fitting](docs/guides/10_lifetime_anisotropy_fitting.md)
- Guide: [Background rates](docs/guides/15_background_rates.md)
- Manual: [Anisotropy Wizard](docs/manual/anisotropy_wizard.md)
- Manual: [Files of decays, VV/VH pairs](docs/reference/file_formats/tcspc_files.md#tcspc-txtcsv)
- Literature: {cite}`koshioka1995`; {cite}`erdelyi2014`; {cite}`schaffer1999`
