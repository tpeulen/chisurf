# MaxEnt TCSPC lifetime / FRET plugin

Maximum-entropy (MaxEnt) analysis of TCSPC decays in two modes:

- **Lifetime mode**: distribution of lifetimes `p(τ)`.
- **FRET distance mode**: distribution of donor–acceptor distances `p(R)`
  with an explicit donor lifetime spectrum (me\_vin4\_E and
  me\_vin4\_E\_do analogues).

## Modules

- `core/solver.py`: the MaxEnt solvers (`solve_lifetime_mem`, `solve_fret_mem`).
- `core/uncertainty.py`: errors of the distribution and of its mean, width and peaks.
- `api/helpers.py`: functions for scripts and notebooks (grids and `run_*`).
- `gui/app.py`: the window (`make_app`).
- `cli/`: `csc maxent-decay`; `backend/`: the RPC methods.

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
