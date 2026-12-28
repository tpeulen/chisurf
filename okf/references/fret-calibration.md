---
type: Reference
title: "smFRET calibration: light-path prior → data-optimized posterior"
description: How ChiSurf turns calibration factors (gamma, leakage, direct excitation, R0) into fittable parameters whose prior comes from the light-path calculator and whose posterior comes from optimizing against the data.
tags: [reference, fret, calibration, priors, bursts]
timestamp: '2026-09-23T00:00:00Z'
---

# smFRET calibration — light-path prior, data-optimized posterior

## Where to pick this up

1. Trap: the light path is asked by role (donor, acceptor; donor laser, acceptor laser), never by
   position. With names that did not match, the prior of Cy3B/ATTO 647N was gamma nan, alpha 0,
   delta 26.7 instead of 1.25, 0.075, 0.0375 and nothing said so (`lightpath_simulator/core/parameters.py`,
   `core/fluorescence/fret/calibration.py`; `test/fitting/test_fret_calibration.py`).
2. **Open: the tttrlib branch is not merged.** `accurate-fret` (worktree
   `~/dev/worktrees/tttrlib-accurate-fret`) carries `dev` merged in; the arm64
   env runs its wheel. Another session installing a wheel built from `dev`
   removes `tttrlib.auto_calibrate` and breaks every caller here with an
   ImportError -- merge the branch into `dev` before anyone rebuilds from it.
3. **Open: the multidimensional gating has no real-data validation.** On cal1
   with `dimensions=["S","E"]` it finds 4 FRET populations and gamma 0.731
   against 0.826 from the S-only gating (and takes 25 s for 44 270 bursts
   against 2.4 s). The ground-truth tests are synthetic. Validate on an MFD
   measurement with lifetimes before making it the default.
6. Open: **Inherited quirk kept for exactness:** the 1-D gate's EM weights squared
   residuals by the squared responsibility (the spherical estimator in
   `chisurf.core.ml` does the same); the port reproduces it. Fixing it changes
   the gates slightly -- do it in both places or neither.

Accurate single-molecule FRET requires calibration factors that turn raw
`G|G`/`R|G`/`R|R` photon counts into a true efficiency: the detection/quantum-yield
ratio `gamma`, the donor spectral leakage `alpha`, the direct acceptor excitation
`delta`, the channel backgrounds and the Förster radius `R0`. ChiSurf models these
as real **fitting parameters** with a Bayesian workflow:

The light-path value is only the prior; the data refines it. When the data is
informative the posterior follows the data; when it is scarce the posterior falls
back to the physically-motivated light-path prior.

### Resume history (moved out of Where to pick this up)

Moved here unchanged: notes that are history, done work or standing rules rather than the next step.

1. **The algorithms live in tttrlib now (2026-09-23).** Corrected E/S
   (`apparent_es`, `corrected_es`, `corrected_es_matrix`,
   `corrected_es_general`), the gating (`gaussian_mixture_1d`,
   `classify_es_populations`, `split_fret_subpopulations`, and the
   multidimensional `classify_populations_nd`), the estimators
   (`leakage_from_donor_only`, `direct_excitation_from_acceptor_only`,
   `global_es_correction`, `beta_from_stoichiometry`, `gamma_from_lifetime`,
   `refine_gamma`, `lightpath_correction_factors`, `rcm_from_dye_solutions`),
   `auto_calibrate`, `accurate_fret`, the uncertainties/distances and the
   species-specific gamma (`species_factors`) are C++ in tttrlib
   `modules/spectroscopy/corrections` (tttrlib PRD-042, branch `accurate-fret`,
   A/B-pinned against a numpy transcription of the deleted chisurf code in
   `test/python/corrections/afret_reference/`). ChiSurf keeps the plumbing:
   `CalibrationParameters` + priors, the light-path payload parsing,
   `fret/lines.py`, and `fret/accurate.py:auto_calibrate`, which reads the
   parameters/priors, builds the static line, calls `tttrlib.auto_calibrate`
   and writes the factors back. `burst/es.py` is deleted.

4. **ndX calibrates without ChiSurf (2026-09-24).** ndX's default backend is
   `ndxplorer.analysis.fret_backend.calibrate_columns` (tttrlib only; column
   roles via `tttrlib.guess_burst_columns`, ndX constants via
   `factors_from_constants`/`constants_from_factors`, backgrounds in
   `fret_background.py`). ChiSurf's `optimize_calibration_from_ndx` calls it
   and only adds the light-path priors and the Qt window writes. With ChiSurf
   absent, the lifetime route uses the no-linker line and the measured
   background is skipped, both stated in the report. Verified: on cal1 with
   default options both GUIs give gamma 0.7502 ± 0.0069, alpha 0.1570,
   beta 1.0599, delta 0.0674 (identical constants); a fresh process with
   `chisurf` and `IMP` blocked calibrates cal1 to the same factors
   (`ndxplorer/tests/test_fret_backend_without_chisurf.py`). Open: ndX still
   *reads* a `.pto` through ChiSurf's `Measurement` (`ndxplorer/io/pto_reader.py`),
   so without ChiSurf the FRET menu works on a loaded table but a `.pto`
   cannot be opened -- see known-issues.

5. **Why "gamma 0.8256" and "gamma 0.7502" are both right for cal1.** 0.8256 is
   `tttrlib.auto_calibrate` on the raw `Number of Photons (G|G)` / `(R|G)` / `(R|R)`
   with zero background; the FRET menu's default is `background="fit"`
   (per-burst background from the reference populations, two passes) on the
   gated photon columns, starting from the window's constants: 0.7502. With
   `background="none"` the menu gives 0.8243, with the window's constant
   backgrounds 0.8092. The background choice is the whole difference.
   **Since ndXplorer 3ce1eee and tttrlib 94c02a01e (2026-12-25)** the default gives gamma 0.782,
   alpha 0.141, beta 1.027, delta 0.037: the photons that are left after the background are no
   longer cut at 0. The cut raised the mean of a channel that is mostly background. A factor whose
   uncertainty was not determined has NaN there; ChiSurf stores and shows only finite ones.

- the **light-path calculator** supplies each factor's **prior** — a
  physically-motivated Gaussian centred on the value computed from the optics
  (spectra, filters, detector QE), width = model uncertainty;

- **optimizing against the measured data** yields the **posterior** — the
  factors actually used for accurate FRET.

## What is there (implemented)

- **Calibration parameter group** —
  `chisurf/core/fluorescence/fret/calibration.py::CalibrationParameters`, a
  Qt-free `FittingParameterGroup` of bounded `FittingParameter`s in the
  **Hellenkamp 2018** nomenclature (`alpha` leakage α, `beta` excitation-flux
  ratio β, `gamma` detection/QY γ, `delta` direct excitation δ; backgrounds
  `Bg_dd`/`Bg_da`/`Bg_aa`, `R0`, `PhiA`/`PhiD`). Because they are ordinary fitting
  parameters, ChiSurf's priors machinery (`chisurf/core/fitting/priors.py`,
  `Fit.set_parameter_prior`, `_prior_residuals` for MAP and `lnprob` for MCMC)
  regularizes them automatically. Channels use the general numeric convention
  `I_ij` = emission of chromophore `j` under excitation of `i` (donor 1,
  acceptor 2, second acceptor 3, …) with friendly `i_dd`/`i_da`/`i_aa`
  (≡ `I_11`/`I_12`/`I_22`) aliases in the user-facing API.
- **Light-path → prior bridge** — `lightpath_correction_factors(...)` computes
  `gamma = (gR·cRA·QYA)/(gG·cGD·QYD)`, `alpha = (gR·cRD)/(gG·cGD)` (leakage) and
  `delta = ex[green, A]/ex[red, A]` (direct excitation) from a light-path
  `get_crosstalk_matrices()` payload
  (reusing
  `crosstalk.matrix_from_payload` and the MFD algebra from `pda/nusiance.py`);
  `set_priors_from_lightpath(...)` attaches a `NormalPrior` on `gamma`/`R0` and a
  `TruncatedNormalPrior` on the bounded `alpha`/`delta`. The returned factors are in
  the Hellenkamp convention the consumers apply — in particular `alpha = I_DA/I_DD`,
  the leakage relative to the **donor detector `G|G` alone**, matching
  `leakage_from_donor_only`. It is *not* the legacy MFD fraction-of-all-donor-photons
  `R_D0/(G_D0 + R_D0)` (= `alpha/(1+alpha)`), which `pda/nusiance.py` keeps on purpose
  for the PDA models. Mixing the two biases every corrected `E`.
- **Per-burst E-S core** — `chisurf/core/fluorescence/burst/es.py`:
  `apparent_es` (raw proximity ratio + raw stoichiometry) and `corrected_es`
  (three-cube corrected `E` and `S`, reusing `crosstalk.correct_three_cube`).
  Stoichiometry `S` for ALEX/PIE was previously absent from the burst code.
- **General matrix correction (the non-special-case)** — the scalar
  `alpha`/`beta`/`gamma`/`delta` are only the *two-colour reduction*; the general
  problem is stated in terms of the light-path **excitation** (`X[l,k]`, laser→
  chromophore) and **emission** (`D[k,m]`, chromophore→detector) crosstalk
  matrices. `es.py::corrected_es_general(intensity, excitation, emission)`
  corrects straight from those two matrices in three steps: (1) un-mix emission
  `e[l,:] = I[l,:] @ D⁻¹` (removes *all* spectral crosstalk, including
  acceptor↔acceptor bleed, and folds `gamma` into the `D` diagonal so no explicit
  γ appears), (2) subtract direct excitation
  `F[l,k] = e[l,k] − (X[l,k]/X[k,k])·e[k,k]`, (3) coupled donor budget
  `E[l,k] = F[l,k] / (e[l,l] + Σ_a F[l,a])`. It reduces **algebraically** to
  `corrected_es` for the two-colour case (`D=[[1,α],[0,γ]]`, `X=[[1,δ],[0,1]]`)
  and recovers exact E for ≥3 chromophores with inter-acceptor leakage the scalar
  path cannot express. `calibration.py::crosstalk_matrices_from_lightpath` builds
  `X`,`D` (folding QY/detection efficiency into `D`) from a
  `get_crosstalk_matrices()` payload and `general_correction_from_lightpath`
  wraps the whole path. The emission un-mix (step 1) is selectable via
  `unmix="naive"` (fast vectorized pseudo-inverse; can return negative emissions
  and amplifies noise when `D` is ill-conditioned) vs `unmix="stable"`
  (**non-negative least squares** per burst — the physical `e≥0` constraint,
  robust to strong spectral overlap), plus an optional `ridge` (Tikhonov)
  damping; both share `crosstalk.invert_mixing(nonneg=…, ridge=…)`, which was
  extended with Tikhonov regularization (also serving the phasor-FLIM unmix).
- **Photon-statistics-preserving un-mixing (integer "shuffle")** —
  `crosstalk.photon_shuffle_unmix(counts, matrix, *, abundances=…, seed=…)`
  reassigns each detected photon to a source by a multinomial draw (`P(k|m) ∝
  a_k·B[k,m]`, `B` = row-normalised emission = spectral shape, `a_k` = NNLS
  abundance prior), yielding a non-negative **integer** per-source photon stream.
  It preserves the total photon count exactly, and because a multinomial thinning
  of a Poisson count is Poisson, it **preserves the shot-noise statistics** (for
  BVA / MLE / burst-variance downstream); its expectation equals the continuous
  Richardson–Lucy/EM unmix, so it is unbiased. Vectorised over bursts via a
  binomial chain. (`test_photon_shuffle.py`: integer + exact count preservation,
  identity-mixing lossless, mean == soft assignment, recovered stream is Poisson,
  seed-reproducible.)
- **ndxplorer stable/shuffle un-mixing injection** — ndx's native FRET pipeline is
  a scalar linear subtraction (string equations over columns, no matrix inverse /
  positivity); it has **no compute hook**, so
  `chisurf/plugins/ndxplorer/calibration_bridge.py::push_unmixed_columns_to_ndx`
  reads the measured per-channel photon-count columns from an open ndx window,
  un-mixes them (`unmix="stable"` NNLS default, or `"shuffle"` integer photons)
  with the light-path emission matrix, and injects the leakage-free per-source
  photon/rate columns back as **new** columns (ndx's native columns/equations
  untouched → no double-correction). Detector naming is **not hard-coded**: the
  caller supplies `emission`, `channel_columns` and `source_labels` (from the
  light-path calculator / `crosstalk_matrices_from_lightpath`), so it serves any
  N-colour setup. (`test_calibration_ndx_bridge.py`: stable injection with
  no-hardcoded-names, shuffle integer + total-count preservation, empty-when-absent.)
  **Headless real-engine coverage** — `test/fio/test_ndxplorer_unmix_headless.py`
  drives ndx's **actual** `DataSource` + real `mfd.equations.yaml`/
  `mfd.constants.json` (no Qt window, no display): it self-adds the in-tree
  `modules/ndxplorer` submodule to `sys.path`, forces `QT_QPA_PLATFORM=offscreen`,
  and `importorskip`s when absent. Asserts a pushed `gamma` genuinely changes the
  engine-computed `FRET efficiency` column, that injected unmixed columns are
  computable by ndx's own equation engine, and that the shuffle columns are
  integer + count-preserving through the real `DataSource`.
- **Per-pixel / FLIM imaging** — `chisurf/core/fluorescence/fret/pixel.py`:
  `corrected_es_image(intensity, excitation, emission, *, unmix, ridge, min_counts)`
  applies the general matrix correction to an `(n_laser, n_detector, H, W)` image
  tensor → per-pixel accurate FRET-efficiency maps, masking photon-starved pixels
  (`total < min_counts` → `NaN`); `pixel_source_photons(counts, emission, *,
  unmix="shuffle"|"stable", seed)` returns integer, Poisson-preserving (or NNLS)
  per-source photon images. Thin wrappers over the array-safe burst cores (which
  already broadcast over trailing axes). (`test_pixel_fret.py`: synthetic FLIM
  E-gradient recovered exactly, `min_counts` masks a starved border, stable
  un-mixing stays bounded on a noisy ill-conditioned image, shuffle per-pixel is
  integer + count-preserving.)
- **Scalar multi-chromophore (N-cube) correction** — `corrected_es_matrix(
  intensity, gamma, alpha, delta, ...)` generalises the three-cube to an N×N
  intensity matrix `I_ij` using the **coupled donor budget**
  `E_ij = (F_ij/γ_ij) / (F_ii + Σ_k F_ik/γ_ik)`, so each pairwise efficiency is
  recovered exactly when one donor is quenched by several acceptors (the naive
  pairwise formula would bias `E_ij → E_ij/(1−E_ik)`). Reduces exactly to
  `corrected_es` for two chromophores; when there is cross-leakage *between*
  acceptors use `corrected_es_general` (which un-mixes it) instead.
- **Layered calibration optimization** (`calibration.py`):
  - `global_es_correction(...)` — the data estimate of `gamma` from the E-S
    population linear fit `1/S = Ω + Σ·E` (Lee 2005 / Hellenkamp 2018;
    `gamma = (Ω−1)/(Ω+Σ−1)`), after leakage/direct-excitation correction.
  - `refine_calibration(...)` — the **posterior**: the precision-weighted
    (Bayesian) combination of that data estimate (uncertainty bootstrapped over
    bursts) and the light-path Gaussian prior. Strong data → posterior ≈ data;
    weak data → posterior ≈ prior.
  - `leakage_from_donor_only(...)` (α) and
    `direct_excitation_from_acceptor_only(...)` (δ) — the standard reference-sample
    estimators; `calibrate_from_samples(...)` orchestrates the full data-driven
    procedure (α from donor-only, δ from acceptor-only, γ/β from the FRET E-S fit,
    optional prior-regularized refine). Verified to recover known α/δ/γ.
- **Simulated ground truth** — `BurstWorkflow.simulate(..., gamma=…)` bakes a
  known detection factor into the tttrlib photon simulation (red-channel
  brightness scaled by `gamma`), recorded on `GroundTruth.gamma`, so calibration
  recovery is validated end-to-end (simulate → burst-select → correct → recover E).
- **Session-shared calibration for global analysis** —
  `CalibrationFit` + `register_calibration`/`unregister_calibration` expose the
  group as a dataset-free pseudo-fit in `cs.fits`, so it **already appears in the
  parameter-link UI** (verified: `ChiSurfAPI.list_fits()` serializes it with its
  factors — the same source the link menu reads, no extra GUI code) and any fit's
  correction parameter can `link_to_calibration` (chinet-port identity). Refining
  one calibration then updates every linked fit — calibration-shared global
  analysis.
- **The calibration belongs to the setup** — γ is fixed by the detection
  efficiencies and quantum yields, α by the filters, δ by the excitation: all
  properties of the instrument, not of one burst file. `calibration_to_setup` /
  `calibration_from_setup` reduce a group to a plain JSON payload (values plus
  the bootstrap σ) stored under `fret_calibration` in the detector setup, and
  `detector_setups.get_setup_calibration` / `set_setup_calibration` read and
  write it. The store rewrites only that field, so annotating a setup can never
  be what loses a channel definition, and refuses an unknown setup name rather
  than inventing one (a calibration on a typo'd setup is a calibration nothing
  ever finds). This is the hand-off to every other tool: they already ask the
  user to pick a setup, so they get the measured factors for free instead of
  defaults. The accurate-FRET tool writes it with **🔬 Store on setup** and seeds
  its own photophysics fields from it whenever a setup is selected.
  Tests: `test/fitting/test_setup_calibration.py` (10).
- **Two readers, because consumers differ** — `calibration_from_setup` fills a
  `CalibrationParameters` group; `setup_calibration_values` returns a flat
  `{name: float}` seed for the majority of tools, which keep plain scalar fields
  and only want a starting point. The flat reader returns the Förster radius
  under both `r0` (as stored) and `forster_radius` (as nearly every GUI field is
  named), so no consumer needs a rename table of its own, and it drops
  non-finite/unparsable entries rather than letting a corrupt file put NaN in a
  field. Legacy loose `calibration` / `crosstalk` dicts on a setup are still read
  — they may carry keys the calibration has no notion of (G-factor, laser
  period) — but the canonical field wins where both speak. First consumer: the
  fFCS filter calculator's **Instrument** dock, whose seeding read the legacy
  field only and had therefore never fired.
- **ndxplorer bridge** — `calibration_to_ndx_constants` maps the posterior
  factors onto ndx's MFD constants (inverting ndx's effective
  `gamma = (PhiA/PhiD)/(gG/gR)`), and
  `chisurf/plugins/ndxplorer/calibration_bridge.py::push_calibration_to_ndx`
  writes them into an in-process ndxplorer window and recomputes, so ndx's
  derived FRET uses the data-optimized calibration.
  The write goes to the **parameter table** (`parameter_control.apply_values`),
  not just to `ndx.constants`: ndx re-seeds that mapping from the table on every
  parameter event, so a calibration written only into the mapping is reverted as
  soon as the event loop turns — correct until anything happens, which is
  invisible to a head-less stub. And when the chisurf fitting table is in use
  `ndx.constants` is a live `ConstantsMapping` over the parameter group (a
  `Mapping`, not a `dict`); it is updated through its own `update` and never
  replaced, or the Global-View crosslinks are severed while the numbers still
  look right.
- Tests: `test/fitting/test_fret_calibration.py` (unit), `test_calibration_shared.py`
  (pseudo-fit registration + linking), `test_calibration_ndx_bridge.py` (mapping +
  push), `test_multi_chromophore.py` (scalar N-cube), `test_general_correction.py`
  (general matrix form: 2-colour reduction, 3-colour with inter-acceptor bleed,
  light-path-payload path, naive-vs-stable un-mixing under ill-conditioning +
  ridge), `test_crosstalk.py`, and
  `test/plugins/burst/test_calibration_simulation.py`
  (end-to-end on simulated bursts). Example notebook:
  `chisurf/plugins/burst/burst_analysis/examples/FRET_Calibration.ipynb`.

- **Accurate FRET with error bars, and automatic factors** —
  `chisurf/core/fluorescence/fret/accurate.py` closes the loop from "apply the
  factors" to "find the factors":
  - `classify_es_populations` fits a **Gaussian mixture** (dependency-free 1-D EM,
    `gaussian_mixture_1d`, BIC-selected) to the stoichiometry and assigns each
    *component* to donor-only / acceptor-only / FRET by its centre, placing the
    cuts where neighbouring components meet — no hand-drawn gates;
    `split_fret_subpopulations` does the same over the efficiency, which is what
    makes `gamma` identifiable from one measurement.
  - `auto_calibrate(...)` iterates classification → `alpha` (donor-only) →
    `delta` (acceptor-only) → `gamma`/`beta` (E-S fit) to self-consistency
    (the gates depend on the factors and vice versa; 2–3 passes in practice),
    bootstraps a σ per factor with the split held fixed, and returns an
    `AutoCalibration` with a printable `report()` naming the route each factor
    came from.
  - **The optics are the prior for every factor, not just gamma.**
    `_combine_with_optics_priors` precision-weights `gamma`, `alpha` *and*
    `delta` against the light-path priors (`lightpath=` seeds them via
    `set_priors_from_lightpath`), and reports the posterior σ. A factor the data
    cannot identify (no donor-only bursts) falls back to the optical value **with
    the optical uncertainty** instead of to a fitted illusion.
  - `beta_from_stoichiometry` is the documented single-population fallback
    (centre a 1:1 species at `S = 0.5`); it never touches `E`.
  - `accurate_fret(...)` returns per-burst E/S/distance plus propagated errors
    (`efficiency_uncertainty`: `∂E/∂γ = −E(1−E)/γ`, `∂E/∂α = −(1−E)²/γ`,
    `∂E/∂δ = −(1−E)²·F_AA/(γ·F_DD)` — the δ term was derived wrong first and is
    pinned by a finite-difference test; `distance_from_efficiency`:
    `σ_R/R = √((σ_R0/R0)² + (σ_E/(6E(1−E)))²)`).
- **Analytic FRET lines (the lifetime route)** —
  `chisurf/core/fluorescence/fret/lines.py` is a model-free, Qt-free generator of
  the E–τ lines: `static_fret_line` (Gaussian linker distribution swept over the
  mean distance), `dynamic_fret_line` (two-state fast exchange), `no_linker_line`
  (the `E = 1 − τ/τ_D0` diagonal), each a `FretLine` with `efficiency_at`,
  `lifetime_at`, `deviation` and the shared `as_overlay()` contract. It agrees
  with the model-driven `fret_line.py` generator to |ΔE| < 0.002 **at matched
  τ_f** (`test/models/test_fret_lines_analytic.py`) — compare at matched lifetime,
  not matched mean distance, because the model discretizes P(R) on its own
  logarithmic axis. `gamma_from_lifetime(...)` reads the line backwards
  (`γ = (F_DA/F_DD)·(1−E_line)/E_line`), which identifies `gamma` from a **single**
  population and **without ALEX**; populations outside `efficiency_window`
  (default 0.05…0.95) are refused because the line is flat there. Same comparison
  after calibration = the sub-burst-dynamics test.
- **`accurate_fret` plugin** (`chisurf/plugins/burst/accurate_fret/`) — AutoForm
  tool (`accurate_fret.view.json` + `AccurateFretViewModel`) over the core:
  reads a burst table (delimited text/`.npz`, columns auto-mapped from the
  ndX/`.bur`/API naming conventions via `COLUMN_HINTS`) **or the live columns of
  an open ndX window**, shows the factor/population tables and the E-S and
  E-τ scatter plots with the static and dynamic lines, and can share the
  calibration in the session (`register_calibration`) or push it to ndX. Headless
  `csc accurate-fret`, RPC `accurate_fret.calibrate{,_file}`. Light paths saved by
  the light-path simulator are listed as prior sources (`lightpath_prior` reads
  their stored `crosstalk_matrices` artifact).
- **Calibrating from inside ndX (the end of the workflow)** —
  `calibration_bridge.optimize_calibration_from_ndx(ndx)` is the one call that
  turns "ndX has a measurement open" into "ndX's constants follow from that
  measurement": it reads the burst columns out of the window, **seeds a
  `CalibrationParameters` from the window's own constants**
  (`calibration_from_ndx_constants`, the new inverse of
  `calibration_to_ndx_constants`, so backgrounds / QYs / R0 / `tauD0` stay the
  user's), runs `auto_calibrate`, pushes the posterior back and recomputes.
  Exposed as a **🎯 Optimize FRET calibration** toolbar action added to the ndX
  window by the ndxplorer plugin. It also injects the accurate per-burst columns
  (`FRET efficiency (accurate)`, `Stoichiometry (accurate)`, `R_DA (accurate)`,
  `Off static FRET line`, `Population`) — **not redundant**: ndX's own efficiency
  equation (then `Fr = Sr − Br − alpha·Sg`; since 2026-11-04 photons:
  `Fr = N(R|G) − Bg_R|G·Duration − alpha·Fg`, and `Fr(PIE)` carries `− beta·Fy(PIE)`)
  differs from the species model, so the accurate columns are kept beside it. `refresh_column_selectors`
  makes injected columns appear in ndX's axis pickers (they were plottable only
  after a reload before). **Naming**: ndX's `beta` is δ and its `r` is `1/beta`
  (the `r` mapping was missing and is now written too). Covered by
  `test_calibration_ndx_bridge.py` (stub) and `test_ndxplorer_unmix_headless.py`
  (ndX's **real** DataSource + real equation/constant files: the factors are
  recovered from simulated bursts and ndX's own `FRET efficiency` column changes).
- **The other route inside ndX: fit the constant through the overlay curve.**
  The photon-statistics route above estimates the factors jointly from the
  counts. The classical route is geometric — a factor is whatever puts the
  population on the static FRET line — and that is now the overlay curve fit
  (`modules/ndxplorer`, `analysis/curve_fit.py::DataParameters`): the fit dialog
  offers nDXplorer's constants beside the curve's own parameters, and a freed one
  joins the same least-squares vector. It does not reshape the curve — it is an
  input of the equations that build the plotted axes, so every step re-derives
  the derived columns (`data_source.compute_columns(changed_constants=…)`) and
  re-reduces them, on the bin edges and columns the fit started with. Two
  non-obvious constraints fall out and are the whole of the implementation:
  (a) the reduction must return the **same number of points** every step, so the
  populated columns are pinned at build time (`ridge_from_values(keep=…)`
  reports an emptied one as `nan` rather than dropping it); and (b) it must be
  **continuous** in the constant — a *binned* column mean moves in steps as
  bursts cross bin edges, so the finite-difference Jacobian reads exactly zero
  and the optimiser stops before it starts. `ridge_from_values` therefore
  averages the unbinned values per column, and a data-parameter fit uses a
  per-mille `diff_step` (the same failure mode, and the same fix, as the
  optimiser's `epsfcn` default). Only the constants an equation actually reads
  are offered: the rest are flat directions. Cost is the third constraint —
  a step recomputes only the columns the plotted axes need (`targets`, walked
  backwards through the equation graph), over a gate frozen for the life of the
  fit, reading two columns rather than rebuilding the whole value matrix
  (5.3× per step on 200k bursts); the rest of the derived columns and the
  histogram caches are brought up to date once, when the fit ends.
  **What the objective has to be, learned on a real measurement**
  (`bh_spc132_sm_dna`, 2.2k bursts, a FRET population at E≈0.55 with a
  donor-only cluster at E≈0): (i) reduce each column to its **population** (the
  local mode, mean-shifted from the smoothed density peak), not its mean — a
  burst plot is a mixture, and the mean of a mixture sits ~0.1 in E below the
  population the line is meant to describe; (ii) the residual of a *traced*
  curve is the **distance to it**, not the vertical offset where it happens to
  reach, or a point the curve does not span contributes nothing and the fit is
  rewarded for shortening the line until it covers only what already fits (seen:
  τ_D0 collapsing to 1 ns over a third of the columns, with a "better" χ²);
  (iii) **freeze the weights** — they are estimated from the same data, so a
  moving weight lets the fit lower χ² by blurring the population instead of by
  fitting it (seen: γ walked to a quarter of its value); and (iv) probe the
  Jacobian at a per-mille step, because both the reduction and the traced curve
  are discrete at 1e-8. With those, the line lands on the population and the
  same answer comes out with or without the pre-fit scan. (v) The reduction to
  one point per column had to go entirely: a population is a *blob*, which
  column by column becomes a horizontal streak, and no static line follows both
  that streak and the donor-only cluster. The curve is fitted to the **cloud** —
  every bin of the displayed distribution, weighted by its count, with a
  redescending distance (`log1p((d/2 bins)²)`), the point set being every bin so
  a moving population can arrive somewhere, and whatever leaves the plotted
  range charged for (an emptied cloud otherwise matches every curve, and a free
  γ arranges exactly that). Result on the measurement above: **τ_D0 = 3.10 ns,
  γ-factor 0.601**, the line through the FRET population and ending on the
  donor-only cluster.
- **Photon-level simulation with declared parameters** —
  `chisurf/core/fluorescence/burst/simulate.py` (`SmfretParameters`,
  `simulate_smfret`) builds an ALEX smFRET measurement with tttrlib's `SimEngine`:
  diffusing molecules, two excitation grids alternating in whole macro-windows,
  per-species micro-time decays. The correction factors *are* the declared
  per-stream brightnesses (`I_DD=(1−E)B`, `I_DA=γEB+αI_DD+δI_AA`, `I_AA=βγB`), so
  recovering them closes the loop. Details that took measurement to get right:
  the per-photon laser is recovered with the engine's **integer** window rule
  (`(window // windows_per_laser) % n_lasers`) — the float `fmod` version
  mis-assigns ~5 % of photons at window boundaries; `to_tttr` preserves photon
  order, which is asserted rather than assumed; and the exported routing channel
  encodes *laser × detector* so the stream is self-describing. A FRET
  population's donor decay is `fret_lifetime_spectrum` of the same
  Gaussian-broadened distance the static line integrates, so the simulated
  populations lie **on** the line (the mean micro-time of an IRF-free decay is
  ⟨τ⟩_F) and the lifetime route is testable. `SimulatedSmfret.burst_table()` runs
  a real registry burst search and returns per-burst channel counts, ⟨τ⟩_F and
  the ground-truth species. Reachable head-less via
  `csc accurate-fret --simulate <file>`.
- **What the photon-level test found** (`test/fitting/test_simulated_experiment.py`)
  — three defects invisible to count-level tests:
  1. **EM initialization collapse.** Quantile-spaced starts all land inside the
     dominant FRET cloud when the reference populations are small (~5 %), so one
     broad component swallowed the acceptor-only cluster and the derived cut
     landed at `S<0.34` instead of `S<0.08` → 18 % contamination → `delta`
     inflated by 37 %. `gaussian_mixture_1d` now tries **quantile- and
     range-spaced** starts and keeps the better likelihood.
  2. **Reference gates were cut at the midpoint.** The FRET class needs
     completeness, the reference classes need *purity* (they define α and δ);
     they are now cut to the core of their own component (`reference_sigma`,
     default 2σ).
  3. **Noise-born sub-populations biased gamma.** A mixture places an extra
     component in the valley between two shot-noise-smeared states; its centre is
     off the `1/S`-vs-`E` line. Sub-populations below `min_fraction` (10 %) are
     merged, and `global_es_correction` now weights each population centre by
     `sqrt(n_bursts)`.
  After the fixes, recovery across seeds: α 0.074–0.084 (0.080), δ 0.056–0.063
  (0.060), γ_ES 0.636–0.672 and γ_line 0.644–0.663 (0.650), β 1.389–1.404
  (1.400), E 0.289–0.309 / 0.738–0.758 (0.30 / 0.75).
- **Shared burst-table conventions** — `chisurf/core/fluorescence/burst/table.py`
  (`COLUMN_HINTS`, `guess_columns`, `read_burst_table`, `columns_from_data`) is
  the single source of truth for which column is which channel (ndX / `.bur` /
  API spellings); the plugin and the ndX bridge both use it instead of guessing
  separately.
- **Dye properties and spectra come from MMFDB, via dye selection** —
  `chisurf/core/fluorescence/fret/dyes.py` (`DyeProperties`, `FretPair`,
  `list_dyes`, `dye_properties`, `fret_pair`, `apply_to_calibration`) reads the
  curated fluorophore data and computes what follows: `R0` from the donor
  emission × acceptor absorption × ε_max overlap (`forster_radius_from_spectra`),
  plus `PhiD`/`PhiA` and `tauD0` when curated. Validated against the real
  database: EGFP→mCherry 52.4 Å, ATTO 550→ATTO 643 65.0 Å, matching the
  literature. Details that matter: the catalogue stores most shapes as
  **excitation** rather than absorption (same shape for a dye), so absorption
  falls back to it; the stored curve is a normalized shape and must be scaled by
  `ext_coeff` to be ε(λ); and **every quantity carries provenance**
  (`mmfdb:spectra` / `mmfdb:property` / `mmfdb:pair` / `missing`) with anything
  the catalogue cannot answer left at the user's value rather than defaulted.
  Coverage in the shipped DB: 2157 probes, 725 with `ext_coeff`, 672 with `qy`,
  825 absorption + 866 emission spectra, **0** stored Förster radii — so R0 has
  to be computed, not looked up. Exposed in the tool as a *Dyes (database)* panel
  (donor/acceptor + κ² + refractive index) whose selection fills R0, the quantum
  yields and τ_D(0); the *setup* selector supplies the detector windows, which
  both help map the burst-table columns (`guess_columns(..., extra_hints)`) and
  name the detectors for the optics prior. (`test/fitting/test_dye_properties.py`,
  including a round trip through the real `MFDatabase` write/read API.)
- **NumPy 2 fix, by shim not by rewrite** — `np.trapz` was removed; `forster.py`
  (every overlap integral), `tcspc/phasor.py` and the light-path `crosstalk.py`
  used it, so R0-from-spectra and the whole optical propagation raised
  `AttributeError`. Rewriting the call sites would fix neither dependencies nor
  submodules and would pin the tree to one NumPy, so
  [`chisurf/core/compat.py`](/architecture/index.md) restores the missing aliases
  **in both directions** (old name on NumPy 2, new name on NumPy 1) and the
  package root applies it before anything computes. Call sites keep their
  original spelling. Guardrail: `test/core/test_numpy_compat.py`.
- **Both sides of the calibration are fitting parameters in the Global View** —
  the ndX window's constants are nDXplorer's own parameter group
  (`modules/ndxplorer/ndxplorer/core/parameters.py`), and
  `ndxplorer/core/chisurf_binding.py` keeps the one ChiSurf mirror of it
  (`FittingParameter`s, pushed on write, pulled on read);
  `chisurf/plugins/ndxplorer/window.py::_bind_global_view` publishes that
  mirror in the owner slot `ndxplorer` and withdraws it when the window is
  destroyed. (The former `chisurf/plugins/ndxplorer/parameters.py::NdxConstants`
  built a second copy in the same slot and was removed, 2026-09-24.)
  `chisurf/plugins/core/lightpath_simulator/core/parameters.py::LightPathParameters`
  does the same for the simulated optics (excitation/emission probabilities,
  per-dye QY, per-detector efficiency, plus the derived γ/α/δ). Both publish
  themselves through `chisurf/core/registry/parameter_groups.py`, so they are
  enumerated beside the fits and are linkable by `unique_identifier` — a fit's
  `R0` can *follow* the window's `forster_radius`, a calibration's `PhiA` can
  follow the optical `QY[dye]`. `_publish_optical_parameters` re-registers after
  every light-path propagation (same `owner_id`, so links survive) and the tool
  unregisters on close.
  The optical parameters are created free, not fixed — a registered group is not
  part of any fit's model, so nothing optimizes them until something links to
  them (ndX's constants start fixed, as in ndX's own table). The three optical
  factors stay fixed because they are *derived* read-outs (`update_factors`
  overwrites them). `LightPathParameters.as_prior_arguments()` hands the group straight to `auto_calibrate(lightpath=…)`, so what the Global
  View shows and what regularizes the calibration are the same numbers.
  (`test/fitting/test_global_view_parameters.py`.)
- **ndX window locator** — `calibration_bridge.find_ndx_windows()` finds the
  in-process ndX windows among the top-level Qt widgets (empty head-less),
  which is what the tool's push/pull buttons use.
- **AutoForm plot ranges** — `PlotSection` gained `x_range`/`y_range`; without
  them one acceptor-only burst (no donor signal → unbounded "efficiency") squeezes
  an entire E-S plot into a pixel column.

## What is missing (later phases)

- **ndx toolbar push button** — resolved twice over: the `accurate_fret` tool's
  *📤 To ndX* action, and ndX's own *🎯 Optimize FRET calibration* toolbar
  button (`optimize_calibration_from_ndx`). Editor-tree sync inside the push stays
  best-effort (derived columns already update via `ndx.constants`).
- **Multi-acceptor cross-leakage** — resolved: `corrected_es_general` un-mixes
  the emission crosstalk matrix (including acceptor↔acceptor bleed) as the first
  step of the correction. `corrected_es_matrix` remains the scalar fast path for
  the no-inter-acceptor-bleed case.

## Pointers

- Algorithms: tttrlib `modules/spectroscopy/corrections/AccurateFret*`
  (Python: `tttrlib.auto_calibrate`, `tttrlib.accurate_fret`,
  `tttrlib.corrected_es`, ...; registry entry `corrections/accurate_fret`).
- ChiSurf plumbing: `chisurf/core/fluorescence/fret/accurate.py`
  (`auto_calibrate` on `CalibrationParameters`, `AutoCalibration.report`),
  `chisurf/core/fluorescence/fret/lines.py` (analytic E–τ lines),
  `chisurf/core/fluorescence/fret/calibration.py`,
  `chisurf/core/fluorescence/crosstalk.py`; ndX bridge
  `chisurf/plugins/ndxplorer/calibration_bridge.py` (species factors become
  ndX vector constants).
- Priors: `chisurf/core/fitting/priors.py`, `chisurf/core/fitting/fit.py`
  (`set_parameter_prior`, `_prior_residuals`, `lnprob`).
- Factor algebra reused from `chisurf/core/models/pda2c/nusiance.py::Pda2cFretNuisance`.
- Simulation: `chisurf/plugins/burst/burst_analysis/api/workflow.py`
  (`simulate`, `GroundTruth`, `select_bursts`).
- Plugin: `chisurf/plugins/burst/accurate_fret/` (GUI + CLI + RPC).
- User-facing: theory in `docs/concepts/accurate_fret.md`, workflow in
  `docs/guides/41_accurate_fret.md`, API how-to in
  `docs/guides/fret_calibration.md`; runnable notebook
  `chisurf/plugins/burst/burst_analysis/examples/FRET_Calibration.ipynb`.
