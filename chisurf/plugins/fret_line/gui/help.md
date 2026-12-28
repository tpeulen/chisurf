# FRET Line Generator

Compute the line on which molecules lie in a plot of the FRET efficiency *E* against the donor lifetime, to tell static from dynamic populations.

## Steps

1. Choose the [dye pair](chisurf:tool/fret_line#dye_pair), or enter donor lifetime (ns) and Förster radius (Å) and press **Apply dye pair**.
2. Press [Add FRET line](chisurf:tool/fret_line#add_line). This is the static line.
3. For a dynamic line, open [Advanced](chisurf:tool/fret_line#Advanced.fold), take two components with the distances of the two states, and vary the fraction of the first from 0 to 1.
4. [Save CSV](chisurf:tool/fret_line#save_csv), or **Push to ndX** to draw the lines over your bursts.

## Results

A FRET line is the curve a burst population should follow in the plane of
efficiency *E* against the fluorescence-averaged donor lifetime τ_F, under a
stated model. A static species sits on the **static line**. A molecule
exchanging between two states within the burst sits on the **dynamic line**
between them. Along every line E = 1 − τ_X/τ_D0, and the model sets how
τ_X and τ_F are related.

## Controls

The Components, Sweep and FRET lines tabs are on the left, the live model editor of the selected component on the right, the two plots below, the actions at the bottom.

- Components: the table lists the models whose lifetime spectra are mixed (C0, C1, ...). Select a row to edit that component. Add appends a component of the selected one's model, Remove deletes the selected one (one stays). Model replaces the selected component: FD (Gaussian) for distance distributions (the width s0 is the linker width), FD (Discrete) for sharp distances, FD (Worm-like chain) for a chain, Lifetime for plain exponentials. Weight is the mixing weight.
- Live model editor: the Model parameters table lists every parameter the model uses (double-click a Value, Lower or Upper cell to type a number; click a Fixed or Bounds box). Only the donor, FRET parameters and distances matter: the IRF and background have no effect, because no decay is convolved. Orientation factor κ²: dynamic κ² gives every pair the model's one scalar κ² (fast reorientation); static κ² gives every molecule its own κ² from the isotropic distribution of frozen orientations, a spread of rates even at one distance. The two give different lines (up to ΔE = 0.17 for the standard Gaussian line). show κ², compute κ² and calc R0 are the fit editor's κ² tools. See [The orientation factor κ²](docs/concepts/kappa2_orientation.md).
- Sweep: Vary a parameter (C<i> [model] name) or a mixing fraction (fraction of C<i>) from Min to Max over Points (optionally log). Filter keeps the targets that contain the text; All parameters lists the nuisance parameters too. tau_D0 is the reference lifetime; 0 takes it from the first FRET component's donor. A line made only of Lifetime components needs it set explicitly.
- Add FRET line computes the current sweep as a new, coloured line. Earlier lines stay, and the sweep puts the parameters you edited back where they were.
- FRET lines tab: tick Show to show a line on the plots; Show all, Hide all, Remove (the selected line) and Clear all.
- Save CSV writes all lines. Push to ndX draws them (E vs τ_F) in every open ndX window, as data curves of its Overlays tab: named "FRET line — <line> · <sweep>", in the line's colour, removable there and kept in ndX's session. Pushing again updates them.

## Recipes

- static: one FD (Gaussian), w = 6 Å; vary RDA0, 20-120 Å.
- no-linker diagonal: one FD (Discrete); vary RDA0.
- dynamic: two FD (Gaussian) at the two state distances; vary fraction of C0, 0-1.

With τ_D0 = 4 ns and R0 = 52 Å, the static line passes E = 0.559 at
τ_F = 2.0 ns, where the diagonal gives 0.500. The 40 ↔ 70 Å dynamic line reaches
τ_F = 2.96 ns at E = 0.493. The closed-form functions named below give 0.557 and
0.481: they sample the Gaussian evenly in the distance, while FD (Gaussian) samples it
on a logarithmic distance axis, which weights it by 1/R.

## Problems

- A population lies beside the static line although it is static: the donor lifetime without acceptor, the background or γ is wrong. Check the donor-only bursts: they must lie at *E* = 0 and at the donor lifetime.
- The width of the distances (6 Å for the usual linkers) moves the line. State it with the figure.
- A point to the right of the static line means exchange within the burst, not which states exchange. More than one pair of states can give the same point.

## Scripts

```bash
python -m chisurf.plugins.fret_line --params spec.json
```

The spec holds the arguments of
`chisurf.plugins.fret_line.core.algorithms.compute_fret_line`, with parameters
given by canonical id (`distance.mean.0`, `distance.sigma.0`, …). The
closed-form lines are in `chisurf.core.fluorescence.fret.lines`
(`static_fret_line`, `dynamic_fret_line`).

## Learn more

- Introduction: [Introduction to single-molecule burst analysis](docs/getting_started/intro_bursts.md)
- Theory: [Accurate FRET: correction factors, FRET lines, and where they come from](docs/concepts/accurate_fret.md)
- Guide: [FRET lines: static, dynamic and model lines for the E–lifetime plot](docs/guides/82_fret_lines.md)
- Guide: [Accurate FRET: automatic correction factors](docs/guides/41_accurate_fret.md)
- Manual: [FRET Lines](docs/manual/fret_lines.md)
- Literature: {cite}`barth2022`; {cite}`sisamakis2010`; {cite}`kalinin2010b`

## Start with Your dyes

Use your measured single-exponential donor lifetime and Förster radius, or press
Load example for an explicitly illustrative pair. Apply dye pair updates donor,
rate-reference and efficiency-normalization lifetimes together. Linked or
multiexponential donors require Advanced; validation is shown before any change.

Advanced reveals the original Components, Sweep, FRET lines and full model editor.
Load example resets the mixture and clears lines; Add FRET line is a separate
user action. The example is not a vendor calibration. See the
[FRET-line workflow](docs/guides/82_fret_lines.md) and
[FRET theory](docs/concepts/fret.md).
