---
type: Plugin Reference
title: Accurate FRET
description: 'Accurate FRET (Hellenkamp): automatic alpha/beta/gamma/delta from the burst populations, the optics prior of a saved light path and the static FRET line, with E-S and E-lifetime views.'
resource: chisurf/plugins/burst/accurate_fret/
tags: [reference, plugins, accurate-fret, spectroscopy, fret, single-molecule]
anchor: plugin-accurate_fret
generator: build_tools/docs/generate_plugin_docs.py
---

(plugin-accurate_fret)=
# Accurate FRET

**In ChiSurf:** [Open the tool](chisurf:tool/accurate_fret) · [load the example](chisurf:example/accurate_fret) · [guided tour](chisurf:guide/accurate_fret)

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
7. [Share in session](chisurf:tool/accurate_fret#Share%20in%20session) to use the factors in fits.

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

*Share in session* publishes the calibration so any fit can link its correction
parameters to it — one calibration, many datasets. *To ndX* writes the
factors into an open ndX window's MFD constants and recomputes its derived
columns. *Export CSV* writes the per-burst accurate values with the calibration
in the file header, so the numbers stay traceable to how they were produced.

The same from the command line or a script: `csc accurate-fret --help` for the CLI, or
`chisurf.core.fluorescence.fret.accurate.auto_calibrate` from Python.

## Problems

- *Origin* of a factor says *not identified; retained value* or *optics prior*: the data do not contain the bursts for it, and the line below **Calibrate** names it too. α needs donor-only bursts, δ acceptor-only bursts. A factor that stays at 0 shifts every *E*: measure a sample that has these bursts under the same conditions, and calibrate with it.
- *Background not determined*: the bursts are used without a background correction. Enter the count rates under **Background**, for example those of a buffer measurement.
- The doubly labelled bursts do not lie at *S* = 0.5 after the calibration: β or γ is wrong, or the populations overlap. Raise **Min bursts per population**.
- *E* is reliable, but the distance is not: near *E* = 0 and *E* = 1 a small error of *E* is a large error of the distance.

## Learn more

- Introduction: [Introduction to single-molecule burst analysis](/getting_started/intro_bursts.md)
- Theory: [Accurate FRET: correction factors, FRET lines, and where they come from](/concepts/accurate_fret.md)
- Guide: [Accurate FRET: automatic correction factors](/guides/41_accurate_fret.md)
- Guide: [Accurate FRET: calibration](/guides/fret_calibration.md)
- Guide: [Multi-parameter E–S histograms and correction factors](/guides/14_multiparameter_es.md)
- Guide: [RCM detection calibration from dye solutions](/guides/07_rcm_calibration.md)
- Guide: [RCM from FRET-labelled samples (PIE/ALEX)](/guides/25_rcm_from_fret_samples.md)

## Identity

| Field | Value |
| --- | --- |
| Plugin id | `accurate_fret` |
| Menu path | not in the menus (opened from a hub or another tool); display name Spectroscopy → FRET → **Accurate FRET** |
| Categories | Spectroscopy, FRET, Single-Molecule |
| Version | 1.0.0 |
| Surfaces | cli, emtk, services |
| State namespace | `accurate_fret` |

## Parameters

Editable parameters exposed by the plugin's declarative (AutoForm) interface, grouped by panel.

### Settings

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| setup_name | `setup_name` | setup_selector |  |  | Detector setup whose named detectors (G\|G, R\|G, R\|R, …) say which detection channels this measurement has. Picking one helps the channel columns below map themselves even when the table uses site-specific names, and it names the detectors when the optical model supplies the prior. |
| Burst table | `filename` | file |  |  | Per-burst table to calibrate: any delimited text file (.csv/.tsv/.txt/.bur) or an .npz archive, with one row per burst and one column per signal. Files can also be dropped on the window. Use the toolbar's ndX button instead to calibrate exactly the bursts currently open there. |

### Channels

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| I_DD (donor) | `column_i_dd` | choice |  | choices: `column_names` | Donor signal under donor excitation — G\|G. Auto-detected from the column names; counts and count rates both work as long as every channel uses the same unit. Type to filter the list. |
| I_DA (FRET) | `column_i_da` | choice |  | choices: `column_names` | Acceptor signal under donor excitation — the 'red' FRET channel. It still contains donor leakage and directly excited acceptor; removing those is what alpha and delta do. Type to filter the list. |
| I_AA (acceptor) | `column_i_aa` | choice |  | choices: `column_names` | Acceptor signal under acceptor excitation (ALEX/PIE) — the R\|R channel. Optional, but without it there is no stoichiometry: donor-only and acceptor-only bursts can then not be found automatically and every burst is assumed to be doubly labelled. Type to filter the list. |
| Donor lifetime | `column_tau_f` | choice |  | choices: `column_names` | Per-burst fluorescence-averaged donor lifetime in presence of the acceptor (ns). Optional, and powerful: it puts every burst on the E-tau plot, lets the static FRET line determine gamma from a single population, and turns the off-line offset into a dynamics test. Type to filter the list. |

### Dyes (database)

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Donor | `donor_dye` | choice |  | choices: `dye_names` | Donor dye, from the fluorophore database. Selecting a pair fills in the numbers that are properties of the dyes rather than of this measurement: the Förster radius computed from the stored emission and absorption spectra, both quantum yields, and the donor lifetime when it is curated. Anything the database does not have is left as you set it — the report says which is which. Type to filter the list. |
| Acceptor | `acceptor_dye` | choice |  | choices: `dye_names` | Acceptor dye. Its absorption spectrum and molar extinction coefficient are what the overlap integral — and therefore R0 — is computed from, so an acceptor without those cannot supply an R0. Type to filter the list. |
| κ² | `kappa2` | float |  | 0.0 … 4.0 (step 0.01) | Orientation factor. 2/3 is the isotropic average that free dye linkers justify; it enters R0 only as its sixth root, so even a factor-of-two error moves R0 by ~12 %. |
| Refractive index | `refractive_index` | float |  | 1.0 … 2.0 (step 0.01) | Refractive index of the medium between the dyes: 1.33 for water, ~1.4 inside a protein. R0 scales as n^(-2/3). |

### Photophysics

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| τ_D(0) (ns) | `donor_lifetime` | float |  | 0.01 … 100.0 (step 0.1) | Donor-only lifetime, measured on a donor-only sample. It anchors the FRET lines: the line ends at (tau_D(0), E = 0), so an error here tilts the whole lifetime-based calibration. |
| R_0 (Å) | `forster_radius` | float |  | 1.0 … 200.0 (step 0.5) | Förster radius of the dye pair. It converts the efficiency into a distance and shapes the FRET lines. It enters the efficiency only when gamma is taken from the lifetime, through the static line. |
| Linker width (Å) | `linker_sigma` | float |  | 0.0 … 30.0 (step 0.5) | Width of the donor-acceptor distance distribution caused by the dye linkers. It is what bends the static FRET line away from the straight E = 1 - tau/tau_D(0) diagonal; 6 Å is typical for common linkers. |
| Dynamic line | `show_dynamic_line` | bool |  |  | Also draw the dynamic FRET line between the two extreme populations found. Populations lying on it (rather than on the static line) exchange between two states faster than the burst duration. |

### Background

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Bg_G\|G (kHz) | `background_dd` | float |  |  | Bg_G\|G, the background rate of G\|G (I_DD), kHz. Uncorrected background biases low-efficiency populations most. |
| Bg_R\|G (kHz) | `background_da` | float |  |  | Background rate of the FRET detector R\|G (I_DA), kHz. |
| Bg_R\|R (kHz) | `background_aa` | float |  |  | Background rate of the acceptor-excitation detector R\|R (I_AA), kHz. |

### Optics prior (light path)

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Use the optics prior | `use_priors` | bool |  |  | Combine each data estimate with what the light path predicts. gamma, alpha and delta follow from computed excitation and emission probabilities; that prediction is the prior, the data moves it, and a factor the data cannot identify keeps the optical value together with the optical uncertainty. |
| Light path | `lightpath_name` | choice |  | choices: `lightpath_names` | A light path saved by the light-path simulator. Its excitation matrix (which laser excites which dye) and emission matrix (which fraction of each dye's emission reaches each detector) are turned into Gaussian priors for gamma, alpha and delta. Leave empty to calibrate from the data alone. Type to filter the list. |
| Phi_D | `quantum_yield_donor` | float |  | 0.0 … 1.0 (step 0.01) | Donor fluorescence quantum yield, for the predicted gamma = (g_R·Phi_A)/(g_G·Phi_D). 1: the yield the light path was simulated with; another value takes its place. |
| Phi_A | `quantum_yield_acceptor` | float |  | 0.0 … 1.0 (step 0.01) | Acceptor fluorescence quantum yield. 1: the yield the light path was simulated with; another value takes its place. |
| g_G | `detection_green` | float |  | 0.0 … 10.0 (step 0.01) | Detection efficiency of the donor (G\|G) channel, beyond what the light path already models. |
| g_R | `detection_red` | float |  | 0.0 … 10.0 (step 0.01) | Detection efficiency of the acceptor (R\|G) channel. |

### Procedure

| Parameter | Attribute | Type | Default | Range / options | Meaning |
| --- | --- | --- | --- | --- | --- |
| Gamma from | `gamma_source` | choice |  | choices: auto, es, lifetime, combined | Which route determines gamma. 'es' uses the 1/S versus E fit across FRET populations (needs at least two of different efficiency); 'lifetime' requires the population to lie on the static FRET line (works with a single population, and without ALEX); 'auto' takes the E-S fit and falls back to the lifetime; 'combined' averages both — their agreement is a good consistency check. |
| Max FRET populations | `max_fret_populations` | int |  | 1 … 6 | Largest number of FRET sub-populations the efficiency mixture may find. These sub-populations are what makes gamma identifiable from a single measurement. |
| Min bursts per population | `min_population` | int |  | 5 … 10000 | A population with fewer bursts is ignored rather than used for a factor. Raise it for noisy data so a handful of outliers cannot define a correction factor. |
| Bootstrap resamples | `n_bootstrap` | int |  | 0 … 2000 | Resamples used to estimate the uncertainty of each factor (0 skips it). The uncertainties matter twice: they weigh the data against the optics prior, and they propagate into the error bar of the accurate efficiency. |
| Plotted bursts | `max_points` | int |  | 200 … 200000 | Upper limit of bursts drawn in the scatter plots (the calibration always uses all of them). |

## Source

- Plugin package: `chisurf/plugins/burst/accurate_fret/`
- Manifest: {src}`chisurf/plugins/burst/accurate_fret/manifest.json`
- UI spec: {src}`chisurf/plugins/burst/accurate_fret/gui/accurate_fret.view.json`
