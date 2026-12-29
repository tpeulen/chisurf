---
type: Concept
title: Homo-transfer and energy migration
description: Förster transfer between two chemically identical fluorophores is called homo-transfer, or energy migration.
tags: [concepts, fret, energy, migration]
anchor: concept-energy-migration
---

(concept-energy-migration)=
# Homo-transfer and energy migration

Förster transfer between two *chemically identical* fluorophores is called
homo-transfer, or energy migration. It obeys the same $1/R^6$ physics as
donor–acceptor FRET ({ref}`fundamentals-energy-transfer`) but is almost invisible
to the observable everyone reaches for first — because donor and acceptor are the
same species, the excitation moves without the emission spectrum or the total
intensity changing at all.

This page covers how to detect it, when it is a nuisance and when it is the
measurement, and what ChiSurf's PDDEM model extracts from a decay.

## Why it hides

Consider what each observable sees when excitation hops from one dye to an
identical neighbour:

| Observable | Effect of homo-transfer |
|---|---|
| Emission spectrum | none — the acceptor emits where the donor would |
| Total intensity | none, unless the two positions have different quantum yields |
| Fluorescence lifetime | none, for identical dyes in identical environments |
| **Anisotropy** | **large** — each hop re-randomizes the emission dipole |

Depolarization is therefore the primary signature, and it was historically the
first one observed: fluorophore solutions lose anisotropy as concentration rises,
long before any of them are close enough to interact chemically
({ref}`fundamentals-polarization`).

The condition for homo-transfer is a **small Stokes shift**, which is what makes
a dye's own emission overlap its own absorption. Fluorescein and the BODIPY dyes
are the standard examples; quinine, with a large shift, does not migrate. A dye
chosen for a large Stokes shift to simplify filtering is, for the same reason,
unlikely to migrate.

## Two situations, opposite intentions

**As a nuisance.** Labelling a biomolecule with several copies of the same dye
does not make it proportionally brighter. Past a handful of labels the intensity
*falls*, because migration delivers excitation to whichever copy is most quenched
and because contact between dyes opens non-radiative routes — self-quenching
({ref}`fundamentals-quenching`). The practical rule is that a labelling density
optimized by eye is usually past the optimum, and that anisotropy is the cheap
diagnostic: a labelled construct with a lower anisotropy than the free dye at the
same viscosity has migration, not faster rotation.

It also biases anything read off the anisotropy. A rotational correlation time
fitted on a multiply labelled sample is contaminated by a depolarization
mechanism that has nothing to do with rotation, and the fitted $\rho$ comes out
too short.

**As the measurement.** Because the transfer still goes as $1/R^6$, migration
between two identical dyes is a ruler over the same distance range as ordinary
FRET — with the practical advantage that only one labelling chemistry is needed
and no correction factors for leakage, direct excitation or detection efficiency
apply ({ref}`concept-accurate-fret`). What it costs is that the signal has to be
extracted from a decay or an anisotropy rather than read as a photon ratio.

## PDDEM: what the model does

Two identical dyes at two *non-equivalent* sites are not one species. They differ
in local quenching, in orientation, and therefore in decay. Excitation migrating
between them produces a decay that is not the decay of either.

ChiSurf's **partial donor–donor energy migration** model
(`PDDEM: partial donor-donor energy migration`, {cite}`kalinin2004`) describes exactly this: two
chromophores $A$ and $B$, each carrying its own multi-exponential lifetime
spectrum (panels **Fluorophore A decay** and **Fluorophore B decay**), coupled
by transfer rates in **both** directions. The parameters that matter, beyond
the two decays, are in the panel **PDDEM**:

- **`AtB`, `BtA`** ($f_{AB}$, $f_{BA}$) — factors on the transfer rate in each
  direction, $k_{A\to B} = f_{AB}\,k(R)$ and $k_{B\to A} = f_{BA}\,k(R)$, with
  $k(R) = \tfrac{3}{2}\kappa^2\,\tau_0^{-1}(R_0/R)^6$ from the distance
  distribution. $\tau_0$ is the parameter `tau0`, the lifetime that $R_0$ was
  determined for, not the lifetime of $A$ or $B$. The two factors are
  independent and may take any value from 0 to 10: 1 and 0 is one-way
  transfer, 1 and 1 symmetric migration back and forth, unequal values
  describe sites that are not equivalent.
- **Excitation probabilities $p_x^A$, $p_x^B$** (`xA`, `xB`) — how the initial excitation is
  divided between the sites, set by the two absorption cross-sections at the
  excitation wavelength.
- **Emission probabilities $p_m^A$, $p_m^B$** (`mA`, `mB`) — how much of each site's emission
  reaches the detector, set by the detection band. The program shows their
  shares as results: **share of A in the emission** $= m_A/(m_A+m_B)$ and
  **share of B in the emission** $= m_B/(m_A+m_B)$.
- **Incomplete labelling** (`pureA`, `pureB`) — `pureA` is the probability that
  site $B$ carries no dye, `pureB` that site $A$ carries none. Molecules with
  one dye decay without transfer; molecules without a dye are not seen. The
  share of molecules with only $A$ is therefore
  $\pi_A = p_A(1 - p_B)/(1 - p_A p_B)$, which equals `pureA` only when `pureB`
  is zero.

The names are easy to confuse: `xA0`, `tA0` are the amplitude and the lifetime
of the first decay component of $A$, `xD0`, `tD0` those of $B$, and `xA`
without a number is the excitation probability.

The transfer rate is taken from a **distance distribution** rather than a single
distance, using the same Gaussian machinery as the other FRET models, so a spread
of separations gives a spread of migration rates
({ref}`concept-distance-distributions`).

The two directions being separate parameters is the point of the model. A
symmetric treatment would be a single migration rate and would fit a
back-and-forth exchange between two identical environments; the asymmetry is what
carries the information that the two sites are different.

## Beyond a pair: many acceptors and dimensionality

The single-distance expression assumes one donor and one acceptor. When
acceptors are distributed rather than placed — dyes in a membrane, on a surface,
or free in solution — the donor decay takes a different functional form
altogether, and its shape depends on the **dimensionality** of the distribution:
one, two or three dimensions each give a distinct decay law.

Two consequences worth knowing before fitting such a sample:

- The observable is a **surface or volume density of acceptors**, not a distance.
  Fitting a distance to a randomly distributed acceptor population returns a
  number with no physical referent.
- The decay is strongly non-exponential by construction, so a multi-exponential
  fit will describe it with components that are not species. This is the same
  trap as in {ref}`concept-maximum-entropy`, arriving from a different direction.

For acceptors distributed at random in three dimensions there is a characteristic concentration at
which transfer becomes efficient, $C_0 = (\tfrac{4}{3}\pi R_0^3)^{-1} = 396/R_0^3$ M with $R_0$ in Å
({ref}`concept-distributed-acceptors`) — for $R_0 = 25$ Å about 25 mM, which is why homo-transfer between
freely diffusing dyes needs concentrations far above those used in single-molecule work and is a
non-issue there.

## Reading a result

- **Check the anisotropy first.** If a construct's anisotropy is not depressed
  relative to the free dye, there is no migration to model, and a PDDEM fit will
  find transfer efficiencies that are fitting something else.
- **Do not read $f_{AB} \ne f_{BA}$ as an error.** Asymmetric rates are the
  expected result for non-equivalent sites; symmetric ones are the special case.
- **Fix what you can measure.** The excitation and emission probabilities follow
  from the spectra and the filter set. Releasing all of them alongside two
  lifetime spectra and a distance distribution over-parameterizes the fit badly
  ({ref}`concept-parameter-uncertainty`).
- **Rule out simple heterogeneity.** Two non-interacting populations with
  different decays also give a non-exponential decay. What distinguishes
  migration is that the *anisotropy* decays faster than rotation alone accounts
  for.

(concept-energy-migration-summary)=
## Model summary

This is what the fit model `PDDEM: partial donor-donor energy migration`
computes. The kinetics runs in IMP.bff.

**Assumptions.** A molecule carries two chromophores $A$ and $B$ at a distance
$R$ that does not change while a dye is excited. Each has its own decay without
transfer. A molecule has one lifetime of $A$ and one of $B$: components of the
two spectra are combined in pairs, each pair with the product of the two
amplitudes. At first the orientation factor is one number for all molecules
(**dynamic κ²**, `kappa2` = 2/3); **static κ²** and **time-resolved κ²** act as
in the other FRET models ({ref}`concept-kappa2-orientation`). Singly labelled molecules decay as the
free chromophore.

**Fitted equation.** For one distance and one pair of lifetimes $\tau_A$,
$\tau_B$, with $k_{AB} = f_{AB}\,k(R)$ and $k_{BA} = f_{BA}\,k(R)$:

$$
\begin{aligned}
\frac{dA}{dt} &= -\Big(\frac{1}{\tau_A} + k_{AB}\Big)A + k_{BA}\,B, &\quad A(0) &= p_x^A,\\
\frac{dB}{dt} &= k_{AB}\,A - \Big(\frac{1}{\tau_B} + k_{BA}\Big)B, &\quad B(0) &= p_x^B,
\end{aligned}
\qquad f(t) = p_m^A A(t) + p_m^B B(t).
$$

The solution is a sum of two exponentials with the rates

$$
\lambda_{1,2} = \tfrac{1}{2}\Big(\frac{1}{\tau_A} + \frac{1}{\tau_B} + k_{AB} + k_{BA} \mp \Delta\Big),
\qquad
\Delta = \sqrt{\Big(\frac{1}{\tau_A} - \frac{1}{\tau_B} + k_{AB} - k_{BA}\Big)^2 + 4\,k_{AB}k_{BA}} ;
$$

one of the two amplitudes can be negative, which is the rise of the chromophore
that receives the energy. The decay of the sample is

$$
F(t) = \pi_{AB}\sum_R w(R)\sum_{i,j} a_i b_j\, f_{ij}(t; R) +
     \pi_A\,p_x^A p_m^A\sum_i a_i e^{-t/\tau_{A,i}} +
     \pi_B\,p_x^B p_m^B\sum_j b_j e^{-t/\tau_{B,j}},
$$

with the amplitudes $a_i$, $b_j$ normalised to a sum of one, the weights
$w(R)$ of the distance distribution on the distance axis of the model, and
$\pi_B = p_B(1 - p_A)/(1 - p_A p_B)$, $\pi_{AB} = 1 - \pi_A - \pi_B$. $F(t)$ is
then convolved with the IRF, and scatter and background are added, as in every
lifetime model ({ref}`concept-tcspc-lifetime`).

**Names in the program.**

| Name | Panel | Unit | At first | Meaning |
|---|---|---|---|---|
| `xA0`, `tA0`, … | **Fluorophore A decay** | 1, ns | 1, 4 | $a_i$, $\tau_{A,i}$ |
| `xD0`, `tD0`, … | **Fluorophore B decay** | 1, ns | 1, 4 | $b_j$, $\tau_{B,j}$ |
| `AtB`, `BtA` | **PDDEM** | 1 | 1, 0 | $f_{AB}$, $f_{BA}$ |
| `xA`, `xB` | **PDDEM** | 1 | 0.98, 0.02 | $p_x^A$, $p_x^B$ |
| `mA`, `mB` | **PDDEM** | 1 | 0.02, 0.98 | $p_m^A$, $p_m^B$ |
| `pureA`, `pureB` | **PDDEM** | 1 | 0, 0 | $p_A$, $p_B$ |
| `RDA0`, `s0`, `x0`, … | **Gaussian distances** | Å, Å, 1 | 50, 6, 1 | mean, width and share of a distance component |
| `R0`, `tau0`, `kappa2` | **FRET parameters** | Å, ns, 1 | 52, 4, 2/3 | $R_0$, $\tau_0$, $\kappa^2$ |
| **share of A in the emission**, **share of B in the emission** | results | 1 | | $m_A/(m_A+m_B)$, $m_B/(m_A+m_B)$ |

These are the names of the parameter table and of scripts. The rows of the
panels carry the symbols: $x_{L,1}$, $\tau_{L,1}$ in both decay panels,
$R_{DA,1}$, $w_1$, $x_1$ for the distances, $\tau_0$, $R_0$, $\kappa^2$ in
**FRET parameters**. The panel **PDDEM** has the columns **A** and **B** and
the rows **transfer**, **pure**, **excitation**, **emission** and **α**; the
row **α** shows the two shares in the emission.

At first the model is one-way transfer from $A$ to $B$ with $A$ excited and
$B$ detected, the case of a donor and an acceptor.

**Objective and uncertainty.** As for every decay fit: $\chi^2$ over the
channels of the fit range, errors from the covariance at the minimum or from
sampling ({ref}`concept-parameter-uncertainty`). The decay depends on `xA`,
`xB` only through their ratio and on `mA`, `mB` only through theirs; a common
factor changes the amplitude `n0` and nothing else. Fix one of each pair.

**Where it fails.** More than two chromophores. Distances that change within
the excited-state lifetime. Dyes whose orientation does not average while they
are excited: one $\kappa^2$ for all molecules (**dynamic κ²**) is then wrong,
and for homo-transfer between slowly rotating dyes it usually is; choose
**static κ²** or **time-resolved κ²** there. Polarised decays:
the model has no term for the anisotropy that the transfer removes; its
rotation terms act on the whole decay as in the other lifetime models. A wide
distance distribution on the logarithmic distance axis that the model uses at
first: for `RDA0` = 45 Å the mean of the distribution is 44.2 Å at a width of
6 Å and 41.0 Å at 12 Å ({ref}`concept-distance-distributions`).

**Checked.** The lifetime spectrum of the model was compared with the two rate
equations solved by a matrix exponential written for this page, on the model's
own distances. The largest difference relative to the maximum of the decay is
$3\times10^{-7}$ or less for widths of 0.01, 3, 6 and 12 Å, for
$f_{AB}, f_{BA}$ = (1, 0.5), (0.3, 0), (2, 0.5), (0, 1) and (0, 0), for
$R_0$ = 60 Å, for `tau0` = 2.5 ns with lifetimes of 2 and 4 ns (taking the
lifetime of $A$ or $B$ in its place differs by 1 to 2 %), for `kappa2` = 1
(the rate is 1.5 times larger), for `pureA`, `pureB` = (0.3, 0), (0, 0.4),
(0.3, 0.2) and (0.9, 0.9) (taking the two numbers as the shares differs by
6 % in the third case), and for two lifetimes per chromophore (a single pair
with averaged rates differs by 4 %). $F(0)$ equals
$p_x^A p_m^A + p_x^B p_m^B$, and amplitudes that do not sum to one give the
same decay. For one-way transfer at $R = R_0$ with lifetimes of 4 ns, $A$
excited and detected, the mean lifetime is 2.00 ns with **dynamic κ²**,
2.49 ns with **static κ²** and 2.08 ns with **time-resolved κ²** at its start
values.

## See also

- Fundamentals: {ref}`fundamentals-energy-transfer` (the mechanism, and why
  homo-transfer does not change the lifetime) ·
  {ref}`fundamentals-polarization` (depolarization as the detection route) ·
  {ref}`fundamentals-quenching` (self-quenching at high labelling density).
- Guide: {doc}`/guides/10_lifetime_anisotropy_fitting` — migration is detected
  in the anisotropy, so that is where a suspected case starts.
- Manual: {doc}`/manual/partial_donordonor_energy_migration` — the parameters as
  they appear in the model editor.
- Related concepts: {ref}`concept-fret` · {ref}`concept-anisotropy` ·
  {ref}`concept-distance-distributions` · {ref}`concept-maximum-entropy`.
- Implementation: the IMP.bff description `tcspc_pddem` (IMP.bff's
  `data/model_search/tcspc_pddem.json`); ChiSurf's editor is generated from it
  by `chisurf.core.models.description`.
- Literature: {cite}`kalinin2004` for the PDDEM treatment;
  {cite}`lakowicz2006`, the energy-transfer chapters, for homo-transfer and for
  transfer to acceptors distributed in one, two or three dimensions.
