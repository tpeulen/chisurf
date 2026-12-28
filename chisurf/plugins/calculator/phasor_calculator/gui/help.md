# Phasor Calculator

See where a lifetime, a mixture or a donor with FRET lies on the phasor plot at the frequency of your laser, before you measure or while you read a measurement. Nothing is loaded and nothing is written.

## Steps

1. Set the [Frequency](chisurf:tool/phasor_calculator#frequency) to the repetition rate of the laser. The [Harmonic](chisurf:tool/phasor_calculator#harmonic) multiplies it.
2. Enter the [lifetimes](chisurf:tool/phasor_calculator#taus) you expect, in ns.
3. Add what you want to compare: the [FRET trajectory](chisurf:tool/phasor_calculator#show_fret), or two components and the [fraction](chisurf:tool/phasor_calculator#frac1) of photons of the first.
4. Change the frequency or the harmonic until the points you want to tell apart are far from each other.

## Results

- A **single exponential** of lifetime τ sits on the semicircle at
  g = 1/(1+(ωτ)²), s = ωτ/(1+(ωτ)²), with ω = 2π · frequency · harmonic. Short
  lifetimes are on the right, long ones on the left; the apex is ωτ = 1.
- A **mixture** lies inside, on the chord between its components, at the
  position set by the **photon fractions** (the lever rule).
- Two apparent lifetimes are read from any point: τφ = s/(gω) along the
  **iso-phase** ray, τM = √(1/(g²+s²) − 1)/ω along the **iso-modulation** arc.
  They are equal on the circle; inside it τφ < τM.

## Settings

- **Frequency**, **Harmonic** — use the laser repetition rate; the harmonic
  multiplies it. Lifetimes near τ = 1/(2π · frequency · harmonic) are separated best: 4 ns at 40 MHz.
- **Lifetimes (ns)** — reference points; their g, s are listed in the **Reference lifetimes** table.
- **Iso-lifetime grid**, **Lifetime ticks**, **Polar grid** — reading aids.
- **FRET trajectory**, **Donor τ0** — a mono-exponential donor quenched as
  τDA = τD0(1 − E). Real samples with a donor-only fraction fall off it, towards
  the donor-only point.
- **Two-component line**, **g1 s1 g2 s2**, **Mixing region**, **Fraction c1** —
  two component phasors, their chord and the mixture at a photon fraction.
- **Cursor** — a circular gate outline, as used for selecting pixels in
  [Phasor-FLIM](chisurf:tool/img_pixel_phasor).

## Problems

- A measured point does not lie where the calculator puts it: a measurement needs the correction with its instrument response first, and the same frequency.
- The fraction is a fraction of photons, not of molecules: a component with half the lifetime at the same number of molecules gives half the photons.

## Learn more

- Introduction: [Introduction to imaging](docs/getting_started/intro_imaging.md)
- Theory: [FLIM and the phasor approach](docs/concepts/imaging_flim_phasor.md)
- Guide: [The phasor calculator: where a lifetime lands before you measure it](docs/guides/77_phasor_calculator.md)
- Literature: {cite}`digman2008`
