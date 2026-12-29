# FRET docking and screening

Rigid-body docking under FRET restraints, screening of structure libraries, evaluation of trajectories and the choice of
informative label pairs. The accessible volumes and the docking engine are those of IMP.bff; the files are those of FPS
and Olga (`fps.json`).

- **Window** (`gui/app.py`): **Structure → FRET → Docking & Screening**, with the pages Docking and Pair Selection.
- **Command line** (`cli/main.py`): `csc fret --help`, see [docs/cli.md](./docs/cli.md).
- **RPC** (`backend/services.py`): the methods `fret.*`.
- **HTTP** (`api/router.py`, needs `fastapi`): see [docs/api.md](./docs/api.md).

`api/operations.py` is what all of them call. How the pairs are chosen: [docs/pair_selection.md](./docs/pair_selection.md).
