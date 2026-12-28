# MaxEnt TCSPC lifetime / FRET plugin

This development plugin implements maximum-entropy (MaxEnt) analysis for
TCSPC decays in two modes:

- **Lifetime mode**: distribution of lifetimes `p(τ)`.
- **FRET distance mode**: distribution of donor–acceptor distances `p(R)`
  with an explicit donor lifetime spectrum (me\_vin4\_E and
  me\_vin4\_E\_do analogues).

The implementation is self-contained in this folder and does **not** modify
core `chisurf` models.

## Modules

- `__init__.py`
  - Plugin metadata and `load()` function returning the emtk app.
- `fmem/`
  - `core.py`: numerical MaxEnt solvers (`solve_lifetime_mem`, `solve_fret_mem`).
  - `api.py`: convenience helpers for scripts/notebooks (grid builders and `run_*` helpers).
  - `gui/app.py`: native emtk front-end (`make_app`).
  - `settings.py`: JSON-based user defaults.
  - `sampling.py`: Q-MCMC sampling utilities built on the ensemble sampler in
    `chisurf.core.fitting.ensemble`.

## In the program

**Spectroscopy → Decay → MaxEnt MEM**. The help page of the tool, `gui/help.md`, describes the
steps, the settings and how to judge the result; it is the page that **Help** opens and that the
documentation shows.

## Parameter conventions

- **`dt`**
  Time per detector channel (typically in ns).
- **`timeshift`**
  IRF shift in **detector channels (samples)** (fractional values allowed).
- **`fitrange`**
  `(start, stop)` indices in detector channels.
- **FRET distance grid**
  The solver uses `R` in Å, but the GUI defines the grid via **fractions of `R0`**:
  `R = linspace(r_min_frac * R0, r_max_frac * R0, r_bins)`.

## Reference

The underlying maximum-entropy algorithm is based on:

- {cite}`vinogradov2000` — the recursive maximum-entropy algorithm.
