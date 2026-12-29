# QuEst — Quenching Estimator

Structure-based simulation of dynamic PET quenching and FRET for dyes tethered
to proteins by flexible linkers. Peulen, Opanasyuk & Seidel, *J. Phys. Chem. B*
**2017**, 121, 8211 — https://doi.org/10.1021/acs.jpcb.7b03441

`import quest` is not allowed: a guard test (`test/test_no_retired_dependency_imports.py`) fails on it.

| path | what it is |
|---|---|
| `core/` | The engine: `av.py` (accessible volume via `IMP.bff.get_av`, grid stamps, Brownian walk, FRET rate traces), `dye_diffusion.py` (PET chemistry from IMP.bff, the donor model), `photon.py`, `simulation.py`, `project.py`, `scan.py`, `runs.py`, `tasks.py`, `i18n.py`, `structure/` |
| `settings/` | Parameter catalogue, dye presets, locale files (en/de/fr) |
| `api/local.py` | The facade (`template`, `validate`, `simulate`, `scan`, ...) every surface goes through |
| `rpc/` | Method table (`services.py`), contract, in-process dispatcher |
| `cli/cli.py` | `csc quest` |
| `gui/` | Form model, generated view spec (`generate_view_spec.py` → `quest.view[.de|.fr].json`), the window (`app.py`), `help.md`, `guide.json` |
| `demo.py`, `examples/148l.pdb` | The demo the guided tour starts from |
| `examples/0[1-5]_*.py` | Linear tutorials (donor quenching, FRET pair, site scan, E(t) → p(R), Haas–Steinberg); run by `test/test_examples.py` |
| `test/` | The tests of engine and window; `test/baselines/` pins geometry and decay numbers |

## Tests

    python -m pytest chisurf/plugins/quenching_estimator/test -q

Regenerate the baselines only in a change whose log accounts for every moved
number: `python chisurf/plugins/quenching_estimator/test/baselines/generate.py`.
