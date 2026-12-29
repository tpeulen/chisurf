---
type: Concept
title: Accessible-volume (AV) dye modeling
description: FRET reports a distance between two dyes, but structural modeling needs a distance between two atoms of the biomolecule.
tags: [concepts, fret, structure]
anchor: concept-accessible-volume
---

(concept-accessible-volume)=
# Accessible-volume (AV) dye modeling

FRET reports a distance between two **dyes**, but structural modeling needs a
distance between two **atoms** of the biomolecule. Bridging that gap is the job of
the dye and its linker: a fluorophore is coupled through a flexible spacer arm, so
it does not sit at a fixed point — it explores a cloud of positions around its
attachment atom. The **accessible-volume (AV)** model turns that cloud into a
computable object and, from a pair of AVs, into a *model distance* that can be
compared to a measured FRET distance and used as a **restraint** in structural
modeling.

This page explains what the AV *is*, why three different "distances" fall out of a
pair of AVs, and how they become restraints. For the step-by-step workflow and API
in ChiSurf, see the guide {doc}`/guides/23_accessible_volume`.

:::{admonition} Choosing where to label
:class: tip
Whether a site can be labelled at all is a question about the *protein* surface
rather than the dye: a buried cysteine will not react however good the linker.
{ref}`Solvent accessibility <concept-molecular-surfaces>` is how that is measured,
and it is worth checking before simulating an AV for a site.
:::

## Why a tethered dye samples a distribution

A dye on a flexible linker has two consequences, and the AV model uses the first
to justify the second:

- **Rotational freedom → $\kappa^2 = 2/3$.** On the fluorescence timescale the
  linker lets the dye reorient over nearly a full sphere, so the transition
  dipoles sample orientations almost isotropically. This is the physical basis of
  the standard orientation-factor assumption $\langle\kappa^2\rangle = 2/3$, which
  removes the unknown mutual dye orientation from the FRET rate.
- **Positional freedom → a spatial distribution.** The same flexibility makes the
  dye's *position* uncertain, so the inter-dye distance is a **distribution**
  $P(R_{DA})$, not a single number.

An explicit all-atom molecular-dynamics simulation would sample this cloud
rigorously but is expensive per site. The AV replaces it with a cheap **geometric**
search that captures the dominant, steric part of the distribution.

## The AV construction — a probe on a leash

The dye plus linker is coarse-grained into a simple probe swept around the
attachment atom:

- the **linker** is a flexible tube of contour length $L_\text{link}$ and steric
  width $W_\text{link}$;
- the **dye** is a soft body approximated by one radius $R_1$ (the `AV1` model) or
  three radii $R_1, R_2, R_3$ for a spheroid (the `AV3` model).

On a grid of spacing $\Delta$ (~0.5–1 Å) around the attachment atom, a point is
*accessible* if the dye centre can reach it via a linker path of length
$\le L_\text{link}$ that does not cut through the biomolecule, and the dye body
does not clash with any atom (each carrying its van-der-Waals radius).
Reachability is a shortest-path flood-fill from the attachment point, so the
cloud hugs the surface rather than filling a naïve sphere. Every
grid point within half a linker width of the attachment atom is a start, and out
of this start sphere the linker hops up to three grid steps along each axis at
once (a $7\times7\times7$ cube), landing on any free point at its straight-line
length. A hop can cross a wall thinner than three grid steps, which is what lets
a linker leave a crowded attachment site. From there the default search
(`link_search = "fast"`) steps to the 74 nearest neighbours. FPS's own search
{cite}`kalinin2012` makes the $7\times7\times7$ hop from *every* point it reaches
(`link_search = "fps"`, or the environment variable
`IMP_BFF_AV_LINK_SEARCH=fps`); the default returns ~7 % less volume than it.
The result is a **weighted point cloud** — the
allowed grid points $\mathbf{r}_i$ with weights $w_i$.

Two rules keep the attachment atom from walling in its own dye, both FPS's and both on
by default. The **attachment atom is not an obstacle**, and neither is the rest of the
labelled residue's side chain, which the dye replaces: the backbone (N, CA, C, O) stays.
FPS drops the attachment atom alone and leaves the side chain to whoever prepares the
structure file. A position's `strip_mask` in the fps.json replaces this default: it names
all atoms that are left out, and `"none"` leaves out no atom. And inside the **allowed sphere** (`allowed_sphere_radius`) the
linker ignores obstacles: FPS's `LinkerInitialSphere` of half a linker width, 2.25 Å at
the default 4.5 Å width. A position that does not set it gets half its own linker width;
the dye itself must still fit where it ends up.

**How big an atom is.** An obstacle's radius is the one IMP's structure reader
gives the atom — a CHARMM united-atom radius that carries implicit hydrogens
(carbon 1.80–2.275 Å) — times one factor, the **obstacle-radius scale**
(`radius_scale`, default 0.84). FPS uses element Bondi radii (carbon 1.70,
nitrogen 1.55, oxygen 1.52 Å), about 16 % smaller; rather than carry a second
radii table, the factor is fitted to them. Over the heavy atoms of T4 lysozyme
and HIV-1 RT the median FPS/IMP radius ratio is 0.838, and at 0.84 the median
CB-site volume of T4L (PDB 148L) agrees with FPS's own routine to 1 %
(0.91 with IMP's radii unscaled); against FPS's distances on T4L 3GUN the bias
falls from +1.2 to +0.9 Å at unchanged rmsd. The factor applies to the AV's
obstacles only; the clash term of a docking score keeps IMP's radii. 1.0 uses
IMP's radii as they are. It is **one radius set at every door**: the structure
AVs of the fitting models, the FRET docking and screening tools, QuEst and
ChiMOL's labelling editor all take IMP's radius for the atom's residue and name
(`IMP.bff.imp_atom_radius`, IMP's own CHARMM mapping, available without IMP
linked) times the same factor; none carries a radius table of its own. The
search starts from the grid point nearest the attachment atom, so a site whose
atom sits off-grid in a narrow pocket can come back empty at a fine grid where FPS, which centres its grid on the atom, finds
a volume (T4L N132 CB at 0.5 Å).

## The mean dye position

The first quantity read off the cloud is the **mean dye position**, the
weight-weighted centroid:

$$
\mathbf{R}_\text{mp} = \frac{\sum_i w_i\,\mathbf{r}_i}{\sum_i w_i}.
$$

It is the single effective point where the dye sits on average, and it anchors the
fast rigid-body restraints (a docking move only retranslates the mean positions).

(concept-accessible-volume-acv)=
## The accessible-contact volume (ACV)

The plain AV assumes the dye samples its whole envelope uniformly. Real dyes with
conjugated $\pi$-systems often **stick** to the surface (base-stacking on DNA,
hydrophobic patches on proteins), which shifts the mean position toward the
surface and shows up as an anisotropy decay that levels off at $r_\infty > 0$.

The **accessible-contact volume (ACV)** keeps the cloud and changes its
weights. The points close to the surface, the **contact volume**, together get
the fraction $w_\text{CV}$ of the weight, and the other points share the rest —
so the point weights $w_i$ are not uniform. The contact weight can be
estimated from the residual anisotropy $r_\infty$.

The program has two definitions of the contact volume, and they are not the
same thing:

- **In a labelling plan** a position has `contact_volume_thickness` and
  `contact_volume_trapped_fraction`. A point of the cloud is in contact when an
  obstacle lies within the thickness of it; the layer is counted in whole grid
  steps. A thickness of 0 or a negative fraction (0 and −1 at first) gives the
  plain AV. ChiMOL's labelling window and the FRET tools of ChiSurf (docking,
  screening, FRET check) apply what the plan declares. On T4 lysozyme (148L,
  CB of residues 44 and 150, $R_0$ = 52 Å) a thickness of 3 Å with a fraction
  of 0.6 shortens $R_\text{mp}$ from 50.79 to 48.13 Å and
  $\langle R_{DA}\rangle_E$ from 52.67 to 50.48 Å.
- **The class `ACV`** of the Python interface counts as contact every point
  within `slow_radius` (10 Å) of one of the `slow_centers` (the CB atoms), and
  gives these points `contact_volume_trapped_fraction` of the weight (0.8 at
  first). At residue 44 of 148L, 35.5 % of the points are in contact, so the
  plain AV is the fraction 0.355, not 0. A fraction of 0 removes the contact
  points from the cloud: 13 510 of 20 958 points remain.

## Three AV-to-distance measures

Two AVs (donor, acceptor) predict a weighted distribution of inter-dye distances:
draw weighted samples $\mathbf{r}_D, \mathbf{r}_A$ with combined weight
$w = w_i^D w_j^A$, each giving $R = \lVert\mathbf{r}_D - \mathbf{r}_A\rVert$. From
this $P(R_{DA})$ come **three distinct scalar distances** — confusing them is the
classic AV pitfall, since they differ by several Å and each answers a different
question.

**1. Distance between mean positions, $R_\text{mp}$:**

$$
R_\text{mp} = \lVert \mathbf{R}_\text{mp}^{D} - \mathbf{R}_\text{mp}^{A} \rVert .
$$

Cheap and geometric, but it ignores the cloud *widths* — a fast proxy (rigid-body
docking), never a direct model of an efficiency.

**2. Mean inter-dye distance, $\langle R_{DA}\rangle$:**

$$
\langle R_{DA}\rangle = \frac{\sum w\,R}{\sum w}.
$$

The true average separation. Because FRET is nonlinear in $R$, still not what a
measured efficiency reports.

**3. FRET-averaged distance, $\langle R_{DA}\rangle_E$:** an intensity measurement
 averages the *efficiency* over the dye positions, not the distance: a dye moves through
 its volume slowly compared with the transfer, so each position transfers with its own
 $E$. Average the efficiency first and invert only then:

$$
\langle E\rangle = \frac{\sum w\,E(R)}{\sum w},
\qquad E(R) = \frac{1}{1 + (R/R_0)^6},
$$

$$
\boxed{\;\langle R_{DA}\rangle_E \;=\; R_0\left(\frac{1}{\langle E\rangle} - 1\right)^{1/6}\;}
$$

with $R_0$ the Förster radius. **This is the measure to compare against an
intensity-based FRET-efficiency measurement**, because it uses the same $E\to R$
inversion the experiment does. (A time-resolved FRET-decay analysis resolves
$P(R_{DA})$ directly and is the way to handle fast dye averaging.)

**How far apart are 2 and 3, and in which direction?** The gap is a Jensen
effect, so its *sign* is set by the curvature of $E(R)$ — and that curvature
changes sign. Differentiating $E = 1/(1+(R/R_0)^6)$ twice gives a numerator
$\propto 42(R/R_0)^6 - 30$, so the inflection sits at

$$
R^{\ast} = \left(\tfrac{5}{7}\right)^{1/6} R_0 \approx 0.945\,R_0
\qquad (E \approx 0.58).
$$

Below $R^{\ast}$ the response is concave and $\langle R_{DA}\rangle_E >
\langle R_{DA}\rangle$; above it the response is convex and
$\langle R_{DA}\rangle_E < \langle R_{DA}\rangle$. For a Gaussian $P(R)$ of
width $\sigma$ with $R_0 = 52$ Å:

| $\langle R_{DA}\rangle$ | $\sigma = 3$ Å | $\sigma = 6$ Å | $\sigma = 10$ Å | $\sigma = 15$ Å |
|---|---|---|---|---|
| 40 Å (below $R^\ast$) | +0.3 Å | +1.1 Å | +2.3 Å | +3.6 Å |
| 50 Å (near $R^\ast$) | −0.0 Å | −0.1 Å | −0.0 Å | +0.0 Å |
| 65 Å (above $R^\ast$) | −0.3 Å | −1.1 Å | −2.7 Å | −4.6 Å |

(Entries are $\langle R_{DA}\rangle_E - \langle R_{DA}\rangle$, computed from a
Gaussian $P(R)$ sampled on a fine grid over $\pm 6\sigma$ and truncated below
$R = 1$ Å.)

Three things follow. To leading order the discrepancy is the Jensen term
$\tfrac{1}{2}\sigma^2 E''$, so it grows roughly with the **square of the cloud
width** for narrow clouds (tapering off once $\sigma$ becomes comparable to
$R_0$): negligible for a tight AV, several Å for the broad clouds typical of
long linkers. It **vanishes near $R^\ast \approx 0.945\,R_0$**,
which is also where FRET is most precise — so measurements in the sweet spot are
the least sensitive to which measure you quote. And the common shorthand that
"FRET averaging always pulls toward the short-distance conformers" is only true
for $R \gtrsim R_0$; below $R^\ast$ it pulls the other way. Quoting the wrong
measure therefore introduces a *signed*, distance-dependent bias, not a
harmless offset.

```{figure} figures/av_distances.png
:name: fig-av-distances
:width: 100%

**The FRET average is not the mean distance, and the difference changes sign.** *Left:* a Gaussian $P(R_{DA})$ of width 12 Å about 62 Å with both scalar distances marked, for $R_0 = 52$ Å. *Right:* the gap $\langle R_{DA}\rangle_E - \langle R_{DA}\rangle$ against the mean, for three cloud widths. It vanishes at $R^\ast \approx 0.945\,R_0 = 49$ Å, is positive below and negative above, and grows with the square of the width — so quoting the wrong measure is a signed, distance-dependent bias, not an offset.
```

## The κ² = 2/3 assumption

The Förster radius hides the orientation factor:

$$
R_0^6 \;\propto\; \kappa^2\, Q_D\, J(\lambda)\, n^{-4},
\qquad
\kappa^2 = \left(\cos\theta_{DA} - 3\cos\theta_D\cos\theta_A\right)^2,
$$

with $\theta_{DA}$, $\theta_D$, $\theta_A$ the angles between the two dipoles and
the donor–acceptor vector. $\kappa^2 \in [0, 4]$ and is not measurable per photon;
the dye's rotational freedom is what licenses the isotropic average
$\langle\kappa^2\rangle = 2/3$, making $R_0$ — and every AV distance — a function
of distance alone. When the dye sticks (large $r_\infty$, the ACV regime),
averaging is incomplete and $\kappa^2$ contributes a residual distance
uncertainty — a dominant systematic, and the reason anisotropy is checked
alongside FRET.

## From AV distances to structural restraints

A set of FRET measurements between labeled positions becomes a set of **distance
restraints**. A candidate structure (or ensemble) is scored by how well its model
AV distances match the measured ones, usually via an (often asymmetric) $\chi^2$,

$$
\chi^2 = \sum_\text{pairs}
\left(\frac{\langle R_{DA}\rangle_E^\text{model} - R^\text{exp}}{\sigma}\right)^2,
$$

evaluated with the measure appropriate to the experiment. This score drives
screening (rank candidates), rigid-body docking (move domains to minimise
$\chi^2$), and integrative modeling (add the FRET $\chi^2$ as one restraint among
excluded-volume and other data). Combined with the analytic
{doc}`/guides/03_polymer_distance_distributions` shapes, the same machinery
connects a measured efficiency to a structure or an ensemble.

In ChiSurf the labeling/scoring configuration lives in an `fps.json` file edited in
ChiMOL's labelling window (*ChiMOL → Tools → Labelling*); the AV grid
engine is the external Bayesian-fluorescence framework (`IMP.bff`, dye code `IMP.bff.cgdye`), and the FRET plugin
hands the network to an AV-restraint scoring function for docking and refinement.

(concept-accessible-volume-summary)=
## Model summary

This is what `BasicAV` of the Python interface, ChiMOL's labelling window and
the FRET tools compute. The cloud itself comes from IMP.bff.

**Assumptions.** The biomolecule is rigid. The dye is a sphere (AV1) or a body
with three radii (AV3) on a flexible linker. Every position that the linker can
reach without a clash is equally likely, unless a contact volume is given. The
dye moves through its cloud slowly compared with the transfer and fast compared
with the measurement, so the efficiency is averaged over the positions. The
dyes rotate freely: $\kappa^2 = 2/3$.

**Equations as computed.** The cloud is a set of grid points $\mathbf{r}_i$
with weights $w_i$ (sum 1). For a donor cloud and an acceptor cloud, with
$R_{ij} = \lVert\mathbf{r}_i^D - \mathbf{r}_j^A\rVert$:

$$
R_\text{mp} = \Big\lVert \sum_i w_i^D\mathbf{r}_i^D - \sum_j w_j^A\mathbf{r}_j^A \Big\rVert, \qquad
\langle R_{DA}\rangle = \sum_{i,j} w_i^D w_j^A R_{ij},
$$

$$
\langle E\rangle = \sum_{i,j} \frac{w_i^D w_j^A}{1 + (R_{ij}/R_0)^6}, \qquad
\langle R_{DA}\rangle_E = R_0\,\big(1/\langle E\rangle - 1\big)^{1/6}.
$$

$R_\text{mp}$ is computed from all points. The two sums over pairs are
estimated from 50 000 random pairs. $P(R_{DA})$ is the histogram of the pair
distances on the distance axis (96 points from 1 to 130 Å, logarithmic).

**Names in the program** (Python interface and labelling plan; the labelling
window shows the same quantities).

| Name | Unit | At first | Meaning |
|---|---|---|---|
| `simulation_type` | | `AV1` | `AV1`: one dye radius; `AV3`: three |
| `linker_length` | Å | 20 | longest path of the linker from the attachment atom to the dye centre |
| `linker_width` | Å | 4.5 | diameter of the linker tube |
| `radius1` (`radius2`, `radius3`) | Å | 3.5 (AV3: 5.0, 4.5, 1.5) | dye radius or radii |
| `simulation_grid_resolution` | Å | 0.9 | spacing $\Delta$ of the grid |
| `allowed_sphere_radius` | Å | half the linker width: 2.25 | sphere around the attachment atom in which the linker ignores obstacles |
| `link_search` | | `fast` | how the linker is routed: `fast` or `fps` |
| `radius_scale` | 1 | 0.84 | factor on the radii of the obstacle atoms |
| `contact_volume_thickness`, `contact_volume_trapped_fraction` | Å, 1 | 0, −1 | the contact volume of a plan; off at first |
| **Type** of a distance: `dRMP`, `dRDA`, `dRDAE`, `pRDA` | Å | | $R_\text{mp}$, $\langle R_{DA}\rangle$, $\langle R_{DA}\rangle_E$, $P(R_{DA})$; in Python `dRmp`, `dRDA`, `dRDAE`, `pRDA`; in the plan file `Rmp`, `RDAMean`, `RDAMeanE`, `pRDA` |

**Objective and uncertainty.** The AV has no fitted parameter. A structure is
scored by the $\chi^2$ of
[the section above](#from-av-distances-to-structural-restraints). A model
distance carries three numerical errors. The 50 000 pairs give
$\langle R_{DA}\rangle$ with a standard error of the width of $P(R_{DA})$
divided by 224: 0.05 Å for a width of 12 Å. The cloud is built on the grid
point nearest the attachment atom, so it is displaced by up to half a grid step
along each axis. The two link searches differ by less than 0.1 Å in all three
distances for the pair below. The error of the model itself is larger than
these: see {cite}`sindbert2011` and {cite}`kalinin2012`.

**Where it fails.** A dye that sticks to the surface: the plain AV puts its
mean position too far out (use a contact volume, and check the anisotropy). A
molecule that moves: one structure gives one cloud. A buried attachment atom:
the cloud is empty. An orientation of the dyes that is not averaged.

**Checked.** A dye on a single atom with nothing around it fills 0.973 of the
sphere of radius `linker_length` with the `fps` search and 0.932 with `fast`
(0.9 Å grid; 0.974 and 0.934 at 0.5 Å). All weights are equal and no point is
farther than the linker length. Two such dyes on atoms 50.00 Å apart give
$R_\text{mp}$ = 50.30 Å, the displacement by the grid. Their
$\langle R_{DA}\rangle$ = 53.43 Å equals the sum over all pairs (53.43 Å) and
the analytical value for two balls, $d + 2a^2/(5d)$ = 53.43 Å with $d$ = 50.30
and $a$ = 19.82 Å; $\langle R_{DA}\rangle_E$ = 52.49 Å against 52.49 Å from all
pairs. On T4 lysozyme (148L, CB of residues 44 and 150) the program gives
$R_\text{mp}$ = 50.78, $\langle R_{DA}\rangle$ = 53.08 and
$\langle R_{DA}\rangle_E$ = 52.62 Å; all pairs give 50.78, 53.11 and 52.65 Å.
There the `fast` search finds volumes of 15 278 and 5 386 Å³, the `fps` search
16 229 and 5 858 Å³.

## See also

- Guides: {doc}`/guides/23_accessible_volume` (AV workflow and API) ·
  {doc}`/guides/03_polymer_distance_distributions` (analytic $P(R)$ shapes).
- Code: the AV classes
  {src}`chisurf/core/structure/av/__init__.py#BasicAV`,
  {src}`chisurf/core/structure/av/__init__.py#ACV` and
  {src}`chisurf/core/structure/av/__init__.py#DynamicAV`; FRET plugin
  {src}`chisurf/plugins/modelling/fret/core/av.py` and
  {src}`chisurf/plugins/modelling/fret/core/distance.py`; editor
  `chimol.plugins.labelling` (ChiMOL **Tools → Labelling**; command line `chimol-fps`).
- Key literature: {cite}`sindbert2011` establishes the accessible-volume model in the
  form used here and measures what the linker does to a distance (dye volumes were first
  used for FRET positioning by
  {cite}`muschielok2008`); {cite}`kalinin2012` is
  the FPS toolkit and its benchmark; {cite}`dimura2016` reviews FRET-restrained
  integrative modelling.

