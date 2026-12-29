# Accurate FRET

Determine the correction factors of your setup from the bursts themselves, and get FRET efficiencies and distances that can be compared with those of other laboratories.

## What goes in

- A table of bursts with the photon counts of donor, FRET and acceptor. The acceptor counts need PIE or ALEX.
- The lifetime of the donor without acceptor, τ_D(0), and the background rates (kHz).
- Useful: a sample with two or more FRET populations, or a donor lifetime for each burst; without either, γ cannot be determined.

[Load example](chisurf:example/accurate_fret) brings simulated bursts with known factors.

## Steps

1. Pick the [bursts](chisurf:tool/accurate_fret#workspace_input_rows) and check the [columns](chisurf:tool/accurate_fret#Channels).
2. Enter the [background](chisurf:tool/accurate_fret#Background) and τ_D(0).
3. If the light path of your setup is stored, use it as [prior](chisurf:tool/accurate_fret#use_priors).
4. Choose [Gamma from](chisurf:tool/accurate_fret#gamma_source): the *E*–*S* fit, the lifetime, or both.
5. Press [Calibrate](chisurf:tool/accurate_fret#Calibrate).
6. Read the [factors](chisurf:tool/accurate_fret#Correction%20factors) and look at the [E–S plot](chisurf:tool/accurate_fret#es_plot).
7. [Share calibration in session](chisurf:tool/accurate_fret#Share%20in%20session) to use the factors in fits.

## The corrections

The photon counts are corrected for four factors:

| Factor | Symbol | What it removes |
|---|---|---|
| leakage | α | donor emission detected on R\|G |
| direct excitation | δ | acceptor excited by the donor laser |
| detection | γ | different detection efficiency **and** quantum yield of the two dyes |
| excitation | β | different excitation rates of the two dyes, acceptor over donor: laser intensities **and** absorption cross-sections, β = (σ_A\|R/σ_D\|G)·(I_Aex/I_Dex) (stoichiometry only) |

With them the accurate efficiency and stoichiometry are

```
F_DD = I_DD − Bg_G|G·T                  F_AA = I_AA − Bg_R|R·T
F_DA = (I_DA − Bg_R|G·T) − α·F_DD − δ·F_AA
E    = F_DA / (F_DA + γ·F_DD)
S    = (γ·F_DD + F_DA) / (γ·F_DD + F_DA + F_AA/β)
```

(Hellenkamp *et al.*, Nat. Methods **15**, 669, 2018 — the multi-laboratory
benchmark that showed these systematics, not counting statistics, are what makes
FRET values differ between laboratories.)

## How the factors are found

*Calibrate*

1. fits a Gaussian mixture to the stoichiometry and labels every burst
   donor-only (S ≈ 1), acceptor-only (S ≈ 0) or doubly labelled;
2. takes **α** from the donor-only bursts and **δ** from the acceptor-only
   bursts;
3. splits the doubly labelled bursts into efficiency sub-populations and takes
   **γ** and **β** from the `1/S = Ω + Σ·E` fit across them;
4. repeats the whole thing, because the classification depends on the factors it
   is trying to find. It normally converges in two or three passes.

**The optics are the prior.** γ, α and δ are not free — they follow from the
excitation and emission probabilities of your light path. Pick a saved light
path and its computed probabilities become Gaussian priors: the data moves the
factors away from the optical prediction only as far as it is informative, and a
factor the data cannot identify at all (no donor-only bursts in the file, say)
keeps the value and the uncertainty of the optics.

**The lifetime does what the E–S fit cannot.** The `1/S`-vs-`E` route needs at
least two populations of different efficiency. A single-species sample does not
identify γ that way — but if you map a donor-lifetime column it does: a static
population has to lie on the **static FRET line**, so

```
γ = (F_DA / F_DD) · (1 − E_line) / E_line ,   E_line = line(⟨τ_D(A)⟩_F)
```

This also works without any acceptor-excitation (ALEX) data. When both routes
are available they should agree — running **Gamma from** = *combined* and comparing
the two numbers in the report is a quick check.

## Results

The *static* line is where a structurally homogeneous population must lie: every
molecule at the same mean distance, blurred only by the dye linkers. It is not
the straight `E = 1 − τ/τ_D(0)` diagonal: averaging over the linker
distribution lowers the species-averaged lifetime, which sets the efficiency,
more than the measured fluorescence-averaged lifetime. *E* is therefore higher
than the diagonal, and the line bends upwards. The *dynamic* line connects two limiting distances the molecule
interconverts between during the burst.

Read the E–lifetime plot like this:

* **on the static line** — static population, calibration consistent;
* **bowed towards the dynamic line** — sub-burst dynamics (the classic
  signature; confirm with BVA or 2CDE);
* **systematically below the static line** — γ is too large (the intensity-based
  efficiency falls as γ grows), or τ_D(0) is wrong.

The *Off static line* column in the population table is exactly that vertical
offset.

## Settings

* **τ_D(0)** — measure it on a donor-only sample. It anchors the line at
  `E = 0`; an error here tilts the entire lifetime-based calibration.
* **Linker width** — sets the curvature of the static line. 6 Å is typical.
* **R0** — converts *E* into a distance. It does not enter the intensity-based *E*,
  but together with the linker width (in Å) it shapes the static FRET line, and
  through the line it enters the lifetime-route γ: 70 Å instead of 52 Å changes that γ
  by about 10 % at τ = 2 ns and 23 % at 1 ns (τ_D(0) = 4 ns, 6 Å linker width).
* **Background** — `Bg_G|G`, `Bg_R|G`, `Bg_R|R`: the rate (kHz) of each detector, taken off
  every burst as rate × its duration *T*. Burst Analysis fills them with the background it
  estimated for the measurement. If the measurement is too short for an estimate, nothing is
  subtracted. Uncorrected background biases the low-efficiency
  populations most.
* **Bootstrap resamples** — they produce the factor uncertainties, which are
  used twice: to weigh the data against the optics prior, and to propagate into
  the error bar of every reported efficiency and distance.

## Uncertainties

The reported efficiency error combines the burst statistics with the calibration
systematics, propagated as

```
∂E/∂γ = −E(1−E)/γ,  ∂E/∂α = −(1−E)²/γ,  ∂E/∂δ = −(1−E)²·F_AA/(γ·F_DD)
```

and the distance error follows from `R = R0 (1/E − 1)^{1/6}`:

```
σ_R/R = sqrt( (σ_R0/R0)² + (σ_E / (6·E·(1−E)))² )
```

which is why distances are reliable near `R ≈ R0` and get soft at both ends of
the dynamic range.

## Afterwards

*Share calibration in session* publishes the calibration so any fit can link its correction
parameters to it — one calibration, many datasets. *To ndX* writes the
factors into an open ndX window's MFD constants and recomputes its derived
columns. *Export per-burst CSV* writes the per-burst accurate values with the calibration
in the file header, so the numbers stay traceable to how they were produced.

The same from the command line or a script: `csc accurate-fret --help` for the CLI, or
`chisurf.core.fluorescence.fret.accurate.auto_calibrate` from Python.

## Problems

- The column *Determined by* says *not identified; retained value* or *optics prior* for a factor: the data do not contain the bursts for it, and the line below **Calibrate** names it too. α needs donor-only bursts, δ acceptor-only bursts. A factor that stays at 0 shifts every *E*: measure a sample that has these bursts under the same conditions, and calibrate with it.
- *Background not determined*: the bursts are used without a background correction. Enter the count rates under **Background**, for example those of a buffer measurement.
- The doubly labelled bursts do not lie at *S* = 0.5 after the calibration: β or γ is wrong, or the populations overlap. Raise **Min bursts per population**.
- *E* is reliable, but the distance is not: near *E* = 0 and *E* = 1 a small error of *E* is a large error of the distance.

## Learn more

- Introduction: [Introduction to single-molecule burst analysis](docs/getting_started/intro_bursts.md)
- Theory: [Accurate FRET: correction factors, FRET lines, and where they come from](docs/concepts/accurate_fret.md)
- Guide: [Accurate FRET: automatic correction factors](docs/guides/41_accurate_fret.md)
- Guide: [Accurate FRET: calibration](docs/guides/fret_calibration.md)
- Guide: [Multi-parameter E–S histograms and correction factors](docs/guides/14_multiparameter_es.md)
- Guide: [RCM detection calibration from dye solutions](docs/guides/07_rcm_calibration.md)
- Guide: [RCM from FRET-labelled samples (PIE/ALEX)](docs/guides/25_rcm_from_fret_samples.md)
