---
name: global-fitting
description: >-
  Analyse several measurements together by sharing parameters between their
  fits, so one value is determined by all the data. Use when the user talks
  about global or simultaneous analysis, linking or sharing parameters, or
  fitting a series with something in common.
triggers:
  - global
  - globally
  - simultaneous
  - simultaneously
  - link
  - linked
  - linking
  - share
  - shared
  - together
  - common
  - constrain
  - titration series
  - titration
  - keep the same
  - same in both
  - both of these
  - across all
tools:
  - link_parameters
  - unlink_parameters
  - list_links
  - create_fit
  - run_fit
  - get_fit
  - fit_report
  - run_python
---

# Global analysis

Fitting measurements one at a time lets every fit invent its own value for
every parameter — including quantities that are physically the same in all of
them. Global analysis ties those together: **one value, fitted against all the
data at once**.

This is what ChiSurf is built for, and it is usually the only way to pin a
parameter that a single dataset cannot constrain on its own.

## The procedure

1. **Fit each dataset separately first.** You need to know that each model
   describes its own data before tying them together; otherwise a global fit
   just spreads one bad fit across the whole series.
2. **Decide what is genuinely shared.** Link only what physics says is
   identical across the measurements.
3. `link_parameters` with the exact names, naming the fit whose value the
   others should follow.
4. **Run every fit again.** The linked value is now determined by all of them,
   so the individual results are stale.
5. `list_links` before interpreting anything — a number means something
   different depending on what was tied to what.

## What to link, and what not to

Link a parameter when it is a property of the *system or instrument* rather
than of the individual measurement:

* donor lifetimes across a FRET series measured on the same dye,
* an instrument time-shift or colour-shift within one session,
* a background or correction factor for one detector,
* a distance or rate that the experiment is designed to hold constant.

* the **rotational correlation time of a complex** across a titration. It is
  one tumbling time for the whole series, and only its amplitude follows the
  bound fraction. Fitted freely per point, the "slow rotation" switched
  meaning (0.7 ns free, 13 ns bound) and its amplitude was uninterpretable.
  Linked, it came out at 8 ns, and its amplitude (0.003 → 0.046) traced a
  binding curve that matched the K_d from FCS.

* the **lifetime of a species** (a quenched state, a FRET state) across a
  titration, when only the populations change. Fitted freely per point, a
  short lifetime and its fraction trade off. Measured: τ 0.41–1.0 ns with
  fraction 0.11–0.36, worst on the low-photon points (1.3–1.8 M photons), so
  the fraction rose and fell through a titration that is monotonic.
  χ²r stayed at 1.2–1.3 throughout, so the fit gives no warning. Link the
  lifetime; keep a lifetime local only if it really moves with the variable
  and is well determined (a long lifetime shifting 3.64 → 3.78 ns is).
  **Sign of the problem:** a fitted lifetime that wanders from point to point
  while its amplitude moves the other way.

Do **not** link what the experiment is varying — the concentration in a
titration, the efficiency you are trying to measure per sample, an amplitude
that reflects how much of each species is present. Linking those manufactures
the answer.

## Linking versus fixing

Both remove a degree of freedom, and they mean different things:

* **Fixing** (`set_parameter` with `fixed=true`) asserts a value you already
  know — from a calibration, or from a reference measurement you trust.
* **Linking** asserts only that the value is *the same everywhere*, and lets
  the data decide what it is.

When the reference measurement is itself part of the analysis, prefer
linking: fixing throws away the reference's own uncertainty.

## Reading the result

`list_links` reports the free-parameter count per fit; it must drop when a
link takes effect. Reduced chi-square usually rises slightly for the
individual datasets — that is expected and is the price of the constraint. A
*large* rise means the parameter is not actually shared, and the honest
conclusion is that the measurements disagree.

Look at that rise **per dataset**, not only in the total. A shared parameter
can fit one end of a series well and push the other end's model to its limit.
In the titration above, free DNA got worse (χ²r 2.0 → 2.6): its own fast
dynamics needed a second local rotation once the slow one was held global.
Add the local term that end needs rather than unlinking.

### Scripted: a profile over the shared value

Outside the GUI (a `run_python` script over `fit_polarized` or
`fit_lifetime_model`), one shared parameter with everything else local is
exact and simple. Given the shared value the fits are independent, so the
global optimum minimises the **summed** objective over all datasets. Scan a
coarse grid first, then refine (`minimize_scalar(fun, bounds=(lo, hi))` from
`chisurf.core.math.numerics`; scipy is not installed with ChiSurf).
Two cautions:

* The summed objective scatters from fit to fit (local optima, evaluation
  limits). Measured: ±50 deviance on a total of 44 000, against a one-σ
  change of about 1.4. Near a flat minimum the refinement chases that noise.
  Quote the range the coarse grid supports (here 7–12 ns), not the refined
  decimals.
* Hold the competing local term away from the shared one (for example bound a
  local rotation to ≤ 3 ns), or the two swap roles between datasets.

### Pooled replicates are not a global fit

Summing replicate decays before fitting mixes their small IRF and time
shifts, and the pooled fit is worse than any single file (measured: χ²r 2–3
pooled against 1.1–1.5 single). Fit each file and link what is shared.

Always state which parameters were linked when reporting a global result.
