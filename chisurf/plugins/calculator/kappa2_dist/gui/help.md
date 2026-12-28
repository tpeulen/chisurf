# Kappa2 Distribution

Estimate how uncertain a FRET distance is because the orientation factor κ² is not known. The tool computes the values of κ² that agree with the measured residual anisotropies of the dyes, and the spread of the distance that follows. The number to quote is **SD R_DA/R_app**, the relative error of the distance.

## Steps

1. Enter the residual anisotropies [r_D∞ and the others](chisurf:tool/kappa2_dist#r_Dinf), or press [Load example](chisurf:example/kappa2_dist).
2. Choose the [model](chisurf:tool/kappa2_dist#model_type). Use *WIC (Cone)* for dyes on flexible linkers.
3. Press [Compute](chisurf:tool/kappa2_dist#compute).
4. Read **SD R_DA/R_app** and [save](chisurf:tool/kappa2_dist#save) the result.

## What goes in

| Input | Where it comes from |
|---|---|
| **r₀** | Fundamental anisotropy of the dye, at your excitation wavelength |
| **r_D∞** | Residual anisotropy of the **donor**, donor-only sample |
| **r_A∞** | Residual anisotropy of the **directly excited acceptor** |
| **r_AD∞** | Residual anisotropy of the **FRET-sensitized acceptor** |

The first three come from ordinary time-resolved anisotropy fits. The fourth is
the difficult one: it needs sensitized acceptor emission separated from directly
excited acceptor emission and from donor leakage. **If you do not have it,
leave `r_AD known` unchecked**: the tool then drops the δ angle and returns the
wider limit instead of one that is too narrow.

The order parameters S follow from S² = r_∞/r₀: zero for a freely reorienting
dye, ±1 for a rigidly fixed one. The donor gets the negative sign up to
r_∞/r₀ = 1/4; an order parameter below −1/2 does not exist, so above it S is
positive for both dyes.

## The three models

**WIC (Cone)** — each dye reorients freely inside a cone whose half-angle
follows from its order parameter, with the two cone axes separated by δ. This is
the right model when the dyes are on flexible linkers and simply restricted.
Setting both order parameters to zero returns κ² = 2/3 exactly, which is the
sanity check to run when a number looks wrong.

**DWT (Diffusion)** — a fraction of molecules has the dye *trapped* in a fixed
orientation while the rest reorients freely; the trapped fraction is
S² = r_∞/r₀. Four sub-populations result (both free, donor trapped, acceptor
trapped, both trapped), each with its own transfer rate. Use it when you suspect
dye sticking rather than uniform restriction.

DWT is the only model that needs **FRET E**, because it averages *efficiencies*
rather than rates, and efficiency is non-linear in distance — so it has to know
where on the E(R) curve you are. Leaving E at its default while using DWT gives
a meaningless answer.

**Isotropic** — dipoles randomly but rigidly oriented, no reorientation at all.
Its mean is exactly 2/3 but its distribution is broad and peaked near zero. It
is the worst-case reference, not a model of a real sample.

## Results

* **Mean κ²** near 2/3 does **not** mean the assumption is safe. A broad
  distribution with the right mean still spreads distances.
* **SD R_DA/R_app** is the number to quote. Under ~0.10 is the usual outcome for
  long flexible linkers, and it is why κ² = 2/3 has survived as a convention.
* **Direction of the ratio.** R_DA/R_app = (κ²/κ²_assumed)^(1/6) is the factor that
  takes the apparent distance to the true one: a κ² above the assumed value means
  that the true distance is longer than the apparent one.
* **δ (deg)** near 0 with large order parameters is the bad case: both dyes
  restricted *and* mutually aligned.

## Problems

* Changing **Bins** must not change the reported mean. If it does, the result is
  a binning artefact.

## Learn more

- Introduction: [Introduction to structure and modelling](docs/getting_started/intro_structure.md)
- Theory: [The orientation factor κ² and what it costs](docs/concepts/kappa2_orientation.md)
- Theory: [Resonance energy transfer](docs/fundamentals/energy_transfer.md)
- Theory: [Photoselection, depolarization, and rotation](docs/fundamentals/polarization_and_rotation.md)
- Theory: [Time-resolved fluorescence anisotropy](docs/concepts/anisotropy.md)
- Guide: [κ² distributions: how much is the orientation assumption costing?](docs/guides/61_kappa2_distribution.md)
- Literature: {cite}`dale1979`; {cite}`sindbert2011`; {cite}`peulen2017`
