# IRF Estimation

The one place ChiSurf takes an instrument response function (IRF) from: a fluorescence decay
(blind), a reference dye of known lifetime, a scatter, or the photons outside the bursts. Burst MLE
and Burst IRF & Background call the same code (`core/extraction.py`).

Menu: **Spectroscopy → Decay → IRF Estimation**.

- What the window's controls do and how far to trust a blind estimate: [`gui/help.md`](gui/help.md)
  (the **?** button).
- Sources, method, accuracy on decays of known answer, use in scripts:
  [`docs/guides/irf_estimation.md`](../../../../docs/guides/irf_estimation.md).
- Theory: [`docs/concepts/irf_extraction.md`](../../../../docs/concepts/irf_extraction.md).

## Blind estimate in one paragraph

One to three lifetimes on a constant background are fitted to the decay's tail, Poisson weighted, as
many as the counts support. The prompt is then deconvolved with them (Richardson–Lucy) until it is
described at its counting noise. The code is `chisurf/core/fluorescence/tcspc/blind_irf.py`. The idea
that the tail fixes the exponential and the rest of the decay then gives the IRF is that of
Gómez-Sánchez et al., *Biophysical Reports* 4, 100155 (2024),
[doi:10.1016/j.bpr.2024.100155](https://doi.org/10.1016/j.bpr.2024.100155), who show it for one
lifetime.

## Command line

```bash
csc irf-estimator --file decay_vvvh.dat --dt 0.0141 --output irf_vvvh.dat
```

`--max-lifetimes` (1 to 3), `--rl-iterations` (a limit) and `--regularization` (channels of a running
median over the IRF, 1: none) are the settings of the window.

## Files

VV/VH text files: the first half is the parallel, the second half the perpendicular channel. A saved
IRF holds the same curve in both.

## Layout

| Path | What it holds |
|---|---|
| `core/estimation.py` | `estimate_irf`: the blind estimate with the window's settings |
| `core/extraction.py` | every source, `best_irf`, the fit of the reference dye |
| `api/`, `backend/`, `cli/` | settings and result, JSON-RPC services, `csc irf-estimator` |
| `gui/app.py`, `gui/view_model.py`, `gui/irf_estimator_emtk.view.json` | the window |
| `demo.py` | the decay of known answer behind **Load example** |
