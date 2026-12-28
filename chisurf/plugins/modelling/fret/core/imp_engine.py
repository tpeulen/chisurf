"""FRET-restrained rigid-body docking: the plugin's face on ``IMP.bff``.

The engine is ``IMP.bff``'s and it is C++ -- the assembly, the restraints, the
samplers, the minimiser, the screening, the error estimate. This module is
what the plugin calls it through: it names the operations, turns a Python
``stop_check`` callback into the object the C++ expects, and hands results
back as plain dictionaries.

It used to be 1391 lines that built the model, the restraints and the walk in
Python. None of that is here, and none of it should come back: a docking run
that crosses the SWIG boundary once per proposal per body is paying for the
boundary, not for the science.

Sampler backends
----------------
``DockingParameters.sampler`` names one of ``IMP.bff.MCMCSampler``'s backends and
nothing else changes: ``"metropolis"`` (plain Monte Carlo, the default),
``"stretch"`` (emcee-like, affine invariant), ``"slice"`` (zeus-like ensemble
slice) and ``"de"`` (differential evolution).
"""

from __future__ import annotations

import json
import os
from collections.abc import Callable, Sequence
from typing import Any


def _bff():
    """Return ``IMP.bff``, imported on first use.

    Returns
    -------
    module
        The ``IMP.bff`` module.

    Raises
    ------
    RuntimeError
        When the installed build has no docking, naming the build. The
        IMP-free wheel is such a build: docking is the connection layer's.
    """
    import IMP.bff as bff

    if not hasattr(bff, "dock"):
        raise RuntimeError(
            "this IMP.bff has no docking engine (build "
            f"{getattr(bff, 'get_build', lambda: '?')()}); it needs a build "
            "that links IMP"
        )
    return bff


def DockingParameters(**kwargs):  # noqa: N802 - it is a type name upstream
    """Create ``IMP.bff.DockingParameters``, optionally setting fields.

    Parameters
    ----------
    **kwargs
        Any field of the upstream struct: ``sampler``, ``n_frames``,
        ``mc_steps``, ``mc_temperature``, ``max_translation``,
        ``max_rotation``, ``shuffle_max_translation``, ``n_best``,
        ``fixed_body``, ``score_set``, ``sigma_da``, ``ev_weight`` and the
        rest.

    Returns
    -------
    IMP.bff.DockingParameters
        The parameters, with the upstream defaults for anything not given.

    Raises
    ------
    AttributeError
        For a name the struct does not have -- rather than accepting it
        silently and running with the default, which is how a run comes back
        looking fine and answering a different question.
    """
    params = _bff().DockingParameters()
    for key, value in kwargs.items():
        if key in _PLUGIN_ONLY:
            continue
        if not hasattr(params, key):
            raise AttributeError(f"DockingParameters has no field {key!r}")
        setattr(params, key, value)
    return params


#: Request knobs that are the plugin's and have no upstream field. They are
#: accepted and dropped rather than rejected: `av_backend` chose between
#: LabelLib and IMP.bff, and there is one backend now because
#: `IMP.bff.labellib` *is* LabelLib's interface. A request that still carries
#: it is not wrong, it is just describing a choice that no longer exists.
_PLUGIN_ONLY = frozenset({"av_backend"})


def DockingResult(**kwargs):  # noqa: N802 - it is a type name upstream
    """Create an ``IMP.bff.DockingResult``, optionally setting fields.

    Parameters
    ----------
    **kwargs
        Any field of the upstream struct.

    Returns
    -------
    IMP.bff.DockingResult
        The result record. Every operation here returns a **dict** rather
        than one of these; this exists because callers construct empty ones
        to describe a run that did not happen.

    Raises
    ------
    AttributeError
        For a name the struct does not have.
    """
    result = _bff().DockingResult()
    for key, value in kwargs.items():
        if not hasattr(result, key):
            raise AttributeError(f"DockingResult has no field {key!r}")
        setattr(result, key, value)
    return result


def _stop(stop_check: Callable[[], bool] | None):
    """Wrap a Python predicate as the ``DockingStop`` the engine asks.

    Parameters
    ----------
    stop_check : callable or None
        Called with no arguments between chunks; a true answer stops the run.
        ``None`` never stops.

    Returns
    -------
    IMP.bff.DockingStop or None
        The object to hand to the engine.
    """
    if stop_check is None:
        return None
    bff = _bff()
    check = stop_check  # bound non-None for the director below
    # A SWIG director class from a module without stubs: its type is only known at runtime.
    stop_base: Any = bff.DockingStop

    class _Stop(stop_base):
        def should_stop(self) -> bool:
            try:
                return bool(check())
            except Exception:
                # A predicate that raises must not take the run down with it;
                # a docking job that dies at 90% because a progress dialog was
                # closed is worse than one that finishes.
                return False

    return _Stop()


class Result(dict):
    """A docking result: a mapping, and an object with attributes.

    Both, because both are wanted and neither alone is. The GUI and the RPC
    layer serialise it (``to_dict``, ``json.dumps``), and the tests and the
    scripts read ``res.score`` and ``res.extra["method"]``. A dict subclass
    whose attributes are its keys is the smallest thing that is honestly
    both.
    """

    def __getattr__(self, name: str) -> Any:
        """Read a field as an attribute.

        Parameters
        ----------
        name : str
            The field.

        Returns
        -------
        object
            The value.

        Raises
        ------
        AttributeError
            When the result has no such field.
        """
        try:
            return self[name]
        except KeyError:
            raise AttributeError(f"docking result has no field {name!r}") from None

    def to_dict(self) -> dict[str, Any]:
        """Return this result as a plain dict."""
        return dict(self)


def _as_dict(result) -> Result:
    """Render a ``DockingResult`` as plain data.

    Parameters
    ----------
    result : IMP.bff.DockingResult
        What the engine returned.

    Returns
    -------
    Result
        The scalar fields, the written paths, the per-pair table and the
        run's ``extra`` parsed from JSON.
    """
    out = Result(
        score=float(result.score),
        e_clash=float(result.e_clash),
        e_bond=float(result.e_bond),
        n_avs=int(result.n_avs),
        n_bonds=int(result.n_bonds),
        n_distances=int(result.n_distances),
        converged=bool(result.converged),
        output_dir=str(result.output_dir),
        score_csv=str(result.score_csv),
        rmf_file=str(result.rmf_file),
        best_pdbs=[str(p) for p in result.best_pdbs],
    )
    # Parsed, not the raw text, and for the same reason capture_poses is: a
    # caller reads one body's transform out of it, and the project file
    # stores it as a list. Text that failed to parse is kept as text rather
    # than dropped -- the run happened either way.
    try:
        out["poses"] = json.loads(result.poses) if result.poses else []
    except ValueError:
        out["poses"] = str(result.poses)
    out["pairs"] = [
        {
            "name": str(p.name),
            "distance_type": str(p.distance_type),
            "model": float(p.distance_model),
            "experiment": float(p.distance_exp),
            "efficiency_model": float(p.efficiency_model),
            "efficiency_exp": float(p.efficiency_exp),
            "error_neg": float(p.error_neg),
            "error_pos": float(p.error_pos),
            "forster_radius": float(p.forster_radius),
            "chi2": float(p.chi2),
            "residual": float(p.residual),
            "is_bond": bool(p.is_bond),
            "position1": str(p.position1),
            "position2": str(p.position2),
        }
        for p in result.pairs
    ]
    try:
        out["extra"] = json.loads(result.extra) if result.extra else {}
    except ValueError:
        # The engine writes this; if it is ever unparseable the run still
        # happened, and the text says more than a dropped field.
        out["extra"] = {"raw": str(result.extra)}
    return out


def _write_distributions(result, fps_json_path: str, output_dir: str) -> None:
    """Write P(R_DA) per distance for a finished run, and record the path.

    Parameters
    ----------
    result : Result
        A finished run; its ``best_pdbs`` name the pose to measure.
    fps_json_path : str
        The labelling and distance file.
    output_dir : str
        Where ``distributions.csv`` goes.

    Notes
    -----
    A distribution is read off the *docked* pose, so it is something to do
    after a run rather than during one, and it walks an fps.json -- which is
    why it is a workflow here rather than an output of the C++ engine.
    Failure is recorded and not raised: a run that produced a pose has
    succeeded, whatever happens to a diagnostic written from it.
    """
    from . import distributions as _distr
    from . import io as _io

    docked = result.get("best_pdbs") or []
    if not docked:
        return
    out_csv = os.path.join(str(output_dir), "distributions.csv")
    try:
        positions, distances, _score_sets, _extra = _io.read_fps_json(str(fps_json_path))
        _distr.compute_distance_distributions(docked[0], positions, distances, out_csv=out_csv)
    except Exception as exc:  # noqa: BLE001 - a diagnostic, not the run
        result["extra"]["distributions_error"] = str(exc)
        return
    result["extra"]["distributions_csv"] = out_csv


def dock(
    pdb_paths: Sequence[str],
    fps_json_path: str,
    output_dir: str,
    params=None,
    stop_check: Callable[[], bool] | None = None,
    initial_poses=None,
) -> Result:
    """Dock by sampling, with the backend ``params.sampler`` names.

    Parameters
    ----------
    pdb_paths : sequence of str
        One structure per rigid body.
    fps_json_path : str
        The labelling and distance file.
    output_dir : str
        Where the models, the table and the trace go.
    params : IMP.bff.DockingParameters, optional
    stop_check : callable, optional
        Asked between frames; a true answer stops the run.
    initial_poses : str
        A docked state to resume from, as JSON.

    Returns
    -------
    dict
        The best score, its table, its pose and what was written.
    """
    bff = _bff()
    params = params if params is not None else bff.DockingParameters()
    result = _as_dict(
        bff.dock(
            [str(p) for p in pdb_paths],
            str(fps_json_path),
            str(output_dir),
            params,
            _stop(stop_check),
            _poses_json(initial_poses),
        )
    )
    if getattr(params, "save_distributions", False):
        _write_distributions(result, fps_json_path, output_dir)
    return result


def dock_minimize(
    pdb_paths: Sequence[str],
    fps_json_path: str,
    output_dir: str,
    params=None,
    stop_check: Callable[[], bool] | None = None,
    initial_poses=None,
) -> Result:
    """Dock by FRET-restrained energy minimisation.

    The deterministic road, and FPS's: a local descent from where the input
    pose is, rather than a walk. See :func:`dock` for the parameters.

    Returns
    -------
    dict
        As :func:`dock`.
    """
    bff = _bff()
    params = params if params is not None else bff.DockingParameters()
    result = _as_dict(
        bff.dock_minimize(
            [str(p) for p in pdb_paths],
            str(fps_json_path),
            str(output_dir),
            params,
            _stop(stop_check),
            _poses_json(initial_poses),
        )
    )
    if getattr(params, "save_distributions", False):
        _write_distributions(result, fps_json_path, output_dir)
    return result


def refine(
    pdb_paths: Sequence[str],
    fps_json_path: str,
    output_dir: str,
    score_set: str = "",
    steps: int = 500,
    ev_weight: float = 1.0,
) -> Result:
    """Polish a pose in place: minimise, write the structure and the table.

    Parameters
    ----------
    pdb_paths, fps_json_path, output_dir : as for :func:`dock`
    score_set : str
        A named score set; empty uses every distance.
    steps : int
        The iteration budget.
    ev_weight : float
        Weight of the excluded-volume term.

    Returns
    -------
    dict
        As :func:`dock`.
    """
    return _as_dict(
        _bff().refine_docking(
            [str(p) for p in pdb_paths],
            str(fps_json_path),
            str(output_dir),
            str(score_set),
            int(steps),
            float(ev_weight),
        )
    )


def score(
    pdb_paths: Sequence[str],
    fps_json_path: str,
    score_set: str = "",
    output_csv: str = "",
    mean_position_restraint: bool = False,
    ev_weight: float = 1.0,
    sigma_da: float = 6.0,
) -> Result:
    """Score the structures as they stand, without moving them.

    The assembly is built, the volumes computed and the network evaluated
    once. Use :func:`screen` to rank a *library*; this answers about one pose.

    Parameters
    ----------
    pdb_paths : sequence of str
        One structure per rigid body.
    fps_json_path : str
        The labelling and distance file.
    score_set : str
        A named score set; empty uses every distance.
    output_csv : str
        Where to write the per-pair table; empty writes none.
    mean_position_restraint : bool
        Score the separation of the volumes' mean positions rather than
        rebuilding both volumes on every evaluation.
    ev_weight : float
        Weight of the excluded-volume term.
    sigma_da : float
        The mean-position transfer width, Angstrom.

    Returns
    -------
    Result
        The score, the per-pair table and the counts.
    """
    bff = _bff()
    assembly = bff.create_docking_assembly(
        [str(p) for p in pdb_paths],
        str(fps_json_path),
        str(score_set),
        bool(mean_position_restraint),
        float(ev_weight),
        float(sigma_da),
    )
    return _as_dict(bff.score_assembly(assembly, str(output_csv or "")))


def screen(
    pdb_paths: Sequence[str],
    fps_json_path: str,
    score_set: str = "",
    output_csv: str = "",
    mean_position_restraint: bool = False,
) -> list[dict[str, Any]]:
    """Score a library of structures and rank them.

    Parameters
    ----------
    pdb_paths : sequence of str
        The structures; a directory is expanded to the ``*.pdb`` in it.
    fps_json_path : str
        The labelling and distance file.
    score_set : str
        A named score set; empty uses every distance.
    output_csv : str
        Where to write the ranked table; empty writes none.
    mean_position_restraint : bool
        Score mean positions rather than rebuilding both volumes for every
        structure.

    Returns
    -------
    list of dict
        Per structure: its path, its score, the reduced chi-squared and the
        violation counts FPS reports.
    """
    out = []
    for s in _bff().screen_structures(
        [str(p) for p in pdb_paths],
        str(fps_json_path),
        str(score_set or ""),
        str(output_csv or ""),
        bool(mean_position_restraint),
    ):
        out.append(
            {
                "path": str(s.path),
                "score": float(s.score),
                # FPS's screening diagnostics, under its own names: the
                # reduced chi-squared, the 1/2/3-sigma violation counts, how
                # many distances had no model value, and the reference fit.
                "chi2_r": float(s.chi2_r),
                "sigma1": int(s.sigma1),
                "sigma2": int(s.sigma2),
                "sigma3": int(s.sigma3),
                "invalid_r": int(s.invalid_r),
                "ref_rmsd": float(s.ref_rmsd),
            }
        )
    return out


def _fixed_body_chains(pdb_paths: Sequence[str], params) -> list[str]:
    """The chain ids of the body held fixed during docking.

    Parameters
    ----------
    pdb_paths : sequence of str
        One structure per rigid body, in body order.
    params : IMP.bff.DockingParameters or None
        Its ``fixed_body`` names which one.

    Returns
    -------
    list of str
        The chains of that structure, or an empty list when it cannot be
        read -- which makes the caller align on everything rather than guess.
    """
    fixed = 0 if params is None else int(getattr(params, "fixed_body", 0))
    if not (0 <= fixed < len(pdb_paths)):
        return []
    try:
        import IMP.bff as bff

        seen = []
        for record in bff.read_pdb_records(str(pdb_paths[fixed])):
            chain = str(record.chain).strip() or "A"
            if chain not in seen:
                seen.append(chain)
        return seen
    except Exception:
        return []


def estimate_errors(
    pdb_paths: Sequence[str],
    fps_json_path: str,
    output_dir: str,
    n_trials: int = 10,
    params=None,
    minimize: bool = True,
    stop_check: Callable[[], bool] | None = None,
    n_workers: int | None = None,
) -> dict[str, Any]:
    """Repeat docking from independent random starts and report the spread.

    The precision the distances actually pin down, as opposed to the score one
    run happened to reach. What the trials disagree about is what the data
    does not determine.

    Returns
    -------
    dict
        The best trial's result, with ``n_trials``, ``score_mean``,
        ``score_std``, ``best_trial`` and ``trial_scores`` in its ``extra``.
    """
    # n_workers is accepted and ignored: the trials run in sequence in C++,
    # where each one already uses whatever threading the solver has. A
    # process pool around them was how the Python engine got parallelism, and
    # taking the argument rather than raising keeps every caller working.
    bff = _bff()
    result = _as_dict(
        bff.estimate_docking_errors(
            [str(p) for p in pdb_paths],
            str(fps_json_path),
            str(output_dir),
            params if params is not None else bff.DockingParameters(),
            int(n_trials),
            bool(minimize),
            _stop(stop_check),
        )
    )
    # Echoed, not honoured: the trials run in sequence in C++, where the
    # solver already threads. A process pool around them was how the Python
    # engine got parallelism, and a caller that asked for workers should see
    # what it actually got rather than nothing.
    result["n_workers"] = 1
    result["n_workers_requested"] = 1 if n_workers is None else int(n_workers)

    # The spread of the *score* is what the trials disagree about; the spread
    # of the *structure* is what an experimenter is asking for. It is a
    # workflow over the trials' outputs, so it is computed here rather than
    # in the engine.
    from . import uncertainty as _unc

    docked = []
    for trial_dir in result.get("extra", {}).get("trial_dirs", []):
        candidate = os.path.join(str(trial_dir), "docked.pdb")
        if os.path.exists(candidate):
            docked.append(candidate)
    if len(docked) >= 2:
        # The chains of the fixed body: the models are superposed on it, so
        # what is left is how much the *mobile* bodies moved. Empty lets the
        # routine align on everything, which measures the spread of the whole
        # assembly rather than of the docking.
        fixed_chains = _fixed_body_chains(pdb_paths, params)
        result["uncertainty"] = _unc.estimate_position_uncertainty(
            docked,
            fixed_chains,
            out_pdb=os.path.join(str(output_dir), "uncertainty.pdb"),
            out_csv=os.path.join(str(output_dir), "uncertainty.csv"),
        )
    else:
        result["uncertainty"] = None
    return result


def build_assembly(
    pdb_paths: Sequence[str],
    fps_json_path: str,
    score_set: str = "",
    mean_position_restraint: bool = True,
    ev_weight: float = 1.0,
    sigma_da: float = 6.0,
):
    """Assemble a model from PDBs and an fps.json.

    Returns
    -------
    IMP.bff.DockingAssembly
        The bodies, the FRET network and the excluded volume. Handed back as
        the upstream object: it holds an ``IMP::Model``, so there is nothing
        useful to flatten it into.
    """
    return _bff().create_docking_assembly(
        [str(p) for p in pdb_paths],
        str(fps_json_path),
        str(score_set),
        bool(mean_position_restraint),
        float(ev_weight),
        float(sigma_da),
    )


def capture_poses(assembly) -> list[dict[str, Any]]:
    """The assembly's current pose, one entry per rigid body.

    Parameters
    ----------
    assembly : IMP.bff.DockingAssembly
        The assembly to read.

    Returns
    -------
    list of dict
        ``{"body_id", "t", "q"}`` per body -- a translation and a rotation
        quaternion. Upstream hands this back as JSON *text*, which is the
        right thing to store in a result and the wrong thing for a caller
        that wants to look at one body's transform. Parsed here, once.
    """
    return json.loads(_bff().capture_poses(assembly))


def _poses_json(poses) -> str:
    """Render a pose as the JSON text the engine takes.

    Parameters
    ----------
    poses : str or sequence of dict or None
        Text is passed through, a list is dumped, and ``None`` or empty
        becomes ``""`` -- which the engine reads as "start from the input
        pose" rather than as a malformed one.

    Returns
    -------
    str
        The JSON text.
    """
    if poses is None:
        return ""
    if isinstance(poses, str):
        return poses
    if not poses:
        return ""
    return json.dumps(list(poses))


def apply_poses(assembly, poses) -> None:
    """Put a captured pose back onto an assembly.

    Parameters
    ----------
    assembly : IMP.bff.DockingAssembly
        The assembly to move.
    poses : str or sequence of dict
        What :func:`capture_poses` returned, or its JSON text.
    """
    _bff().apply_poses(assembly, _poses_json(poses))


def ensure_fps_json(fps_path: str, pdb_paths: Sequence[str] = ()) -> str:
    """Return an fps.json path the engine can read.

    A legacy C# labelling file (``.txt``) is converted beside itself; a file
    that is already JSON is returned unchanged.

    Parameters
    ----------
    fps_path : str
        The labelling file as the caller named it.
    pdb_paths : sequence of str
        The structures it describes. The converter needs them to resolve
        which molecule a position belongs to.

    Returns
    -------
    str
        The path the engine will actually read.

    Raises
    ------
    RuntimeError
        When the file cannot be read or converted, naming it. A conversion
        that quietly returned the input would send an unreadable file into
        the engine and fail there instead, with a worse message.
    """
    bff = _bff()
    path = str(fps_path)
    if path.lower().endswith(".json"):
        return path
    # read_fps_json reads a legacy file into a document and writes nothing; it
    # once converted beside itself as a side effect, and this waited for that
    # file. The document is written here, beside the legacy file.
    converted = os.path.splitext(path)[0] + ".fps.json"
    try:
        document = bff.read_fps_json(path, [str(p) for p in pdb_paths], False)
        bff.write_fps_json(
            converted,
            document.positions,
            document.distances,
            document.score_sets or "{}",
            document.extra or "{}",
            False,
        )
    except Exception as exc:
        raise RuntimeError(f"could not convert the labelling file {path}: {exc}") from exc
    return converted


__all__ = [
    "DockingParameters",
    "Result",
    "DockingResult",
    "apply_poses",
    "build_assembly",
    "capture_poses",
    "dock",
    "dock_minimize",
    "ensure_fps_json",
    "estimate_errors",
    "refine",
    "score",
    "screen",
]
