# VV/VH G-Factor Calculator

Determine from reference dyes how your setup treats the two polarizations: the ratio G of the detection efficiencies, and the factors l₁ and l₂ by which the objective mixes the polarizations. You need them for every anisotropy.

## What goes in

- **Reference standard**: the VV/VH decay of a small, freely rotating dye (for example Rhodamine 110 in water).
- **Slow reference** (for l₁ and l₂): the VV/VH decay of a protein or dye that rotates slowly and whose fundamental anisotropy and rotation time you know.
- Samples to correct with the result.

[Load example](chisurf:example/vv_vh_g_factor) loads simulated references with G = 1.2, l₁ = 0.020 and l₂ = 0.045.

## Steps

1. Pick the [fast reference](chisurf:tool/vv_vh_g_factor#reference.workspace_input_rows) and press **Use selected**.
2. Set the range of the [tail](chisurf:tool/vv_vh_g_factor#parameter_rows) and of the background, in micro-time channels. The tail must start when the dye has lost its orientation, 5 to 10 times its rotation time after the pulse.
3. Move VH with **Shift** until both rising edges coincide.
4. Pick the [slow reference](chisurf:tool/vv_vh_g_factor#slow.workspace_input_rows) and enter **rho** (ns), **tau** (ns) and **r0**.
5. [Export](chisurf:tool/vv_vh_g_factor#export) the calibration, or apply it to a list of samples and save the table of anisotropies. For samples with known backgrounds tick **Typed background** there and enter the counts per channel.

## Results

- **G** is the ratio of the two channels in the tail, where the anisotropy is zero. The two curves must lie on each other there.
- **l₁** and **l₂** follow from the steady-state anisotropy of the slow reference, which is known from r₀, lifetime and rotation time (Perrin equation). One number cannot give two unknowns: the tool determines one common value l₁ = l₂. The example has three slow references and solves the two separately: l₁ = 0.024 ± 0.028 and l₂ = 0.039 ± 0.012. One common value would be 0.034 ± 0.002; the mean of the simulated two is 0.033.

Errors come from the number of photons and, for l₁ and l₂, from the error of G.

## Problems

- G changes when you move the start of the tail: the dye still has an orientation there, or the background is wrong.
- A value of l₁ outside 0 to 0.5 is shown but not used. Check r₀ and the rotation time of the reference.
- G belongs to one setup: a new filter, dichroic mirror or alignment needs a new measurement.

## Learn more

- Introduction: [Introduction to fluorescence decays](docs/getting_started/intro_decays.md)
- Theory: [Time-resolved fluorescence anisotropy](docs/concepts/anisotropy.md)
- Guide: [The G-factor of a polarised setup (VV/VH G-Factor Calculator)](docs/guides/91_vv_vh_g_factor.md)
- Guide: [Fluorescence lifetime and anisotropy decay fitting](docs/guides/10_lifetime_anisotropy_fitting.md)
- Manual: [g-factor and depolarisation factors from two dyes](docs/manual/anisotropy_g_factor.md)
