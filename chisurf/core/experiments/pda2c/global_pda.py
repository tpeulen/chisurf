"""Global two-colour PDA: structural states over constructs and conditions.

One PDA dataset sees one donor-acceptor distance per conformational state,
weighted by the populations of that state in the condition it was measured in.
Many datasets of one protein -- labelling constructs ``c`` (single-cysteine
mutants, one inter-dye distance each) times conditions ``k`` (apo, ATP, ...)
-- share one representation:

* ``n`` structural states (the model-search axis);
* per construct and state a distance ``R.c.s``, per construct a width ``sigma.c``;
* per condition and state a population ``x.k.s``, shared by every construct
  measured in that condition;
* per dataset fixed backgrounds and accurate-FRET factors and a free
  donor-only fraction.

That model is IMP.bff's described family ``pda_global``
(``data/model_search/pda_global.json``): a ``GaussianDistances ->
PDAHistogram -> FitChiSquared`` chain per dataset under one
``FitJointChiSquared`` (the joint Poisson deviance of every fit histogram),
and the moves *add a state* / *remove a state*. Everything here is glue: it
turns burst-wise PDA data curves (:func:`~chisurf.core.experiments.pda2c.burstwise.pda_curve`)
into the family's measurements, sets the fixed nuisance values, and hands
fitting, searching and saving to ChiSurf's ordinary machinery. Nothing in this
module computes a PDA or a misfit.

Example
-------
>>> from chisurf.core.experiments.pda2c import burstwise, global_pda
>>> green = burstwise.Stream((0, 2), (0, 2047))
>>> red = burstwise.Stream((1, 3), (0, 2047))
>>> items = []
>>> for construct, condition, run, cal, bg in measured:   # doctest: +SKIP
...     curve = burstwise.pda_curve(run, green=green, red=red, window_length=1e-3,
...                                 min_photons=10, max_photons=120, s_range=(0.3, 0.75))
...     items.append(global_pda.PdaDataset(curve, construct, condition,
...                  alpha=cal["alpha"], beta=cal["beta"], gamma=cal["gamma"], delta=cal["delta"],
...                  background_green_khz=bg[0], background_red_khz=bg[1]))
>>> study = global_pda.build(items, forster_radius=51.0, max_states=4,  # doctest: +SKIP
...                          distance_starts={"S234C": [45, 60, 70, 80], "L62C": [60, 40, 50, 70]})
>>> study.fit.run()                                                       # doctest: +SKIP
>>> outcome = global_pda.search(study, simulations=60)                    # doctest: +SKIP
>>> study.summary()["states"]                                             # doctest: +SKIP
>>> global_pda.save(study, "bmra_global_pda.cs.pto")                      # doctest: +SKIP

The workflow is ``docs/guides/11_pda2c.md`` (*Global PDA with model search*).
"""

from __future__ import annotations

import dataclasses
import pathlib
from collections.abc import Sequence
from typing import Any

import numpy as np

__all__ = [
    "FAMILY",
    "GlobalPda",
    "PdaDataset",
    "accurate_detection",
    "build",
    "fit_histogram",
    "save",
    "search",
]

FAMILY = "pda_global"

#: The 1D projection the family fits, by its ``projection`` scalar, of the counts of
#: channel 1 (the row, green) and channel 2 (the column, red): the green fraction, the
#: red fraction (``S1/(S0+S1)`` of a single fit) and the red/green ratio, as in BFF's
#: ``PDAHistogram`` (``ch1_fraction``, ``ch2_fraction``, ``ch2_over_ch1``).
_PROJECTIONS = (
    lambda ch1, ch2: ch1 / max(1, ch1 + ch2),
    lambda ch1, ch2: ch2 / max(1, ch1 + ch2),
    lambda ch1, ch2: ch2 / max(1, ch1),
)


@dataclasses.dataclass
class PdaDataset:
    """One burst-wise PDA measurement and what is known about it.

    ``curve`` is a PDA :class:`~chisurf.core.data.DataCurve` (``data.pda`` with
    ``s1s2`` rows green / columns red, ``ps`` and ``observation_time``), as
    :func:`~chisurf.core.experiments.pda2c.burstwise.pda_curve` returns it.
    """

    curve: Any
    construct: str
    condition: str
    alpha: float = 0.0
    beta: float = 1.0
    gamma: float = 1.0
    delta: float = 0.0
    background_green_khz: float = 0.0
    background_red_khz: float = 0.0


def accurate_detection(alpha: float, beta: float, gamma: float, delta: float) -> dict:
    """The PDA detection terms of the accurate-FRET factors.

    ``gR = γ``, ``cRD = α/γ``, ``ExAG = δ·β`` with every other term 1 (``cGA``
    0) -- the convention :func:`~chisurf.core.experiments.pda2c.burstwise.apply_accurate_corrections`
    writes onto a single-dataset PDA model.
    """
    return {
        "gR": float(gamma),
        "cRD": float(alpha) / float(gamma),
        "ExAG": float(delta) * float(beta),
    }


def fit_histogram(
    curve,
    *,
    n_bins: int = 81,
    x_min: float = 0.0,
    x_max: float = 1.0,
    n_min: int | None = None,
    projection: int = 0,
    name: str | None = None,
):
    """The 1D fit histogram of a PDA curve, as the family compares it.

    The experimental S1S2 matrix is projected by ``tttrlib.Pda.get_1dhistogram``
    -- the projection the ``PDAHistogram`` node applies to the model -- with the
    burst-wise curve's own photon-number floor unless *n_min* is given.

    Returns
    -------
    chisurf.core.data.DataCurve
        ``x`` bin positions, ``y`` counts; the source PDA record is kept in
        ``meta_data["pda_source"]``.
    """
    import tttrlib

    import chisurf.core.data

    pda_meta = curve.pda
    s1s2 = np.asarray(pda_meta["s1s2"], dtype=float)
    n_max = int(pda_meta["maximum_number_of_photons"])
    if n_min is None:
        n_min = int(pda_meta.get("minimum_number_of_photons", 10) or 10)
    engine = tttrlib.Pda(hist2d_nmax=n_max, hist2d_nmin=int(n_min))
    engine.histogram_function = _PROJECTIONS[int(projection)]
    x, y = engine.get_1dhistogram(
        s1s2=s1s2.ravel(),
        x_min=float(x_min),
        x_max=float(x_max),
        n_bins=int(n_bins),
        log_x=False,
        n_min=int(n_min),
    )
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    meta = dict(getattr(curve, "meta_data", None) or {})
    meta["pda_source"] = {
        "maximum_number_of_photons": n_max,
        "minimum_number_of_photons": int(pda_meta.get("minimum_number_of_photons", 0) or 0),
        "observation_time": float(
            pda_meta.get("observation_time") or pda_meta.get("minimum_time_window_length") or 0.0
        ),
        "ps": np.asarray(pda_meta["ps"], dtype=float).tolist(),
        "s1s2": s1s2.tolist(),
        "fit_histogram": {
            "n_bins": int(n_bins),
            "x_min": float(x_min),
            "x_max": float(x_max),
            "n_min": int(n_min),
            "projection": int(projection),
        },
    }
    return chisurf.core.data.DataCurve(
        name=name or f"{getattr(curve, 'name', 'PDA')} (fit histogram)",
        x=x,
        y=y,
        ey=np.sqrt(np.maximum(y, 1.0)),
        meta_data=meta,
    )


@dataclasses.dataclass
class GlobalPda:
    """A global PDA fit: the ChiSurf fit, its described model, and the labels."""

    fit: object
    datasets: list
    constructs: list
    conditions: list
    histograms: list

    @property
    def model(self):
        return self.fit.model

    def value(self, canonical: str) -> float:
        return float(self.model.problem.get_parameter(canonical).value)

    def n_states(self) -> int:
        structure = str(self.model.problem.get_active_structure())
        return int(structure.rsplit(".", 1)[-1])

    def summary(self) -> dict:
        """States with their distances per construct and populations per condition.

        States are ordered by the distance of the first construct.
        """
        n = self.n_states()
        order = sorted(range(n), key=lambda s: self.value(f"R.0.{s}"))
        states = []
        populations = {}
        for k, condition in enumerate(self.conditions):
            x = np.abs([self.value(f"x.{k}.{s}") for s in range(n)])
            populations[condition] = (x / x.sum()) if x.sum() > 0 else x
        for rank, s in enumerate(order):
            states.append(
                {
                    "state": rank,
                    "R": {c: self.value(f"R.{i}.{s}") for i, c in enumerate(self.constructs)},
                    "x": {k: float(populations[k][s]) for k in self.conditions},
                }
            )
        return {
            "n_states": n,
            "structure": str(self.model.problem.get_active_structure()),
            "sigma": {c: self.value(f"sigma.{i}") for i, c in enumerate(self.constructs)},
            "states": states,
            "chi2": float(getattr(self.fit, "chi2", np.nan)),
        }


def _index(labels: Sequence[str]) -> list:
    seen: list = []
    for label in labels:
        if label not in seen:
            seen.append(label)
    return seen


def _hold(problem, canonical: str, value: float) -> None:
    port = problem.get_parameter(canonical)
    held = port.fixed
    port.fixed = False
    port.value = float(value)
    port.fixed = held
    problem.set_parameter_locked(canonical, True)


def build(
    datasets: Sequence[PdaDataset],
    *,
    forster_radius: float = 52.0,
    max_states: int = 4,
    n_bins: int = 81,
    x_min: float = 0.0,
    x_max: float = 1.0,
    n_min: int | None = None,
    donor_only: bool = True,
    distance_starts: dict | None = None,
) -> GlobalPda:
    """A ChiSurf fit of the ``pda_global`` family over *datasets*.

    Constructs and conditions are numbered in order of first appearance, so
    the first dataset is construct 0 in condition 0 (the fit's own curve).
    Combinations nobody measured stay unbound and drop out of the model.

    Parameters
    ----------
    datasets : sequence of PdaDataset
        The measurements, at most one per (construct, condition).
    forster_radius : float
        R0 in Å, held fixed.
    max_states : int
        The most structural states the search may use.
    n_bins, x_min, x_max, n_min
        The fit histogram (:func:`fit_histogram`); *n_min* defaults to the
        curves' own photon floor.
    donor_only : bool
        Fit a donor-only fraction per dataset; held at 0 otherwise.
    distance_starts : dict, optional
        ``{construct: [R_state0, R_state1, ...]}`` in Å, the starting distances
        every topology is fitted from. **States carry no label**: started from
        one guess shared by every construct, a local fit pairs the states of a
        construct whose distances change the other way round with the wrong
        partner, and no population then fits both (the search then over-counts
        states). A structure prediction (AV ``<R_DA>_E`` per construct of each
        reference structure) or single-dataset fits (``burstwise.fit_states``)
        are the starts to give.

    Returns
    -------
    GlobalPda
    """
    import chisurf.core.curve
    from chisurf.core.fitting.fit import Fit
    from chisurf.core.models.description import for_family

    datasets = list(datasets)
    if not datasets:
        raise ValueError("a global PDA needs at least one dataset")
    constructs = _index([d.construct for d in datasets])
    conditions = _index([d.condition for d in datasets])
    keys = [(constructs.index(d.construct), conditions.index(d.condition)) for d in datasets]
    if len(set(keys)) != len(keys):
        raise ValueError("two datasets share a (construct, condition)")
    if n_min is None:
        n_min = max(int(d.curve.pda.get("minimum_number_of_photons", 10) or 10) for d in datasets)
    histograms = [
        fit_histogram(
            d.curve,
            n_bins=n_bins,
            x_min=x_min,
            x_max=x_max,
            n_min=n_min,
            name=f"{d.construct} {d.condition} PDA",
        )
        for d in datasets
    ]
    fit = Fit(model_class=for_family(FAMILY), data=histograms[0])
    fit.name = "Global PDA"
    model = fit.model
    for name, value in (
        ("n_constructs", len(constructs)),
        ("n_conditions", len(conditions)),
        ("max_states", int(max_states)),
        ("x_min", x_min),
        ("x_max", x_max),
        ("n_min", int(n_min)),
        ("projection", 0),
    ):
        model.set_scalar(name, float(value))
    for (c, k), d, histogram in zip(keys, datasets, histograms):
        ps = np.asarray(d.curve.pda["ps"], dtype=float)
        model.set_dataset(
            f"pn_{c}_{k}", chisurf.core.curve.Curve(x=np.arange(ps.size, dtype=float), y=ps)
        )
        if (c, k) != (0, 0):
            model.set_dataset(
                f"pda_{c}_{k}", chisurf.core.curve.Curve(x=histogram.x, y=histogram.y)
            )
    for construct, starts in (distance_starts or {}).items():
        c = constructs.index(construct)
        for s, value in enumerate(starts):
            if s < int(max_states):
                model._spec.set_parameter_value(f"R.{c}.{s}", float(value), True)
    problem = model.problem
    if problem is None:
        raise RuntimeError("the global PDA model is incomplete: " + ", ".join(model.missing))
    _hold(problem, "forster_radius", forster_radius)
    for (c, k), d in zip(keys, datasets):
        window = float(
            d.curve.pda.get("observation_time")
            or d.curve.pda.get("minimum_time_window_length")
            or 0.0
        )
        values = accurate_detection(d.alpha, d.beta, d.gamma, d.delta)
        values["bg_ch1"] = float(d.background_green_khz) * 1e3 * window
        values["bg_ch2"] = float(d.background_red_khz) * 1e3 * window
        for name, value in values.items():
            _hold(problem, f"{name}.{c}.{k}", value)
        if not donor_only:
            _hold(problem, f"x_donly.{c}.{k}", 0.0)
    model.find_parameters()
    fit.update()
    return GlobalPda(fit, datasets, constructs, conditions, histograms)


def search(study: GlobalPda, *, simulations: int = 60, seed: int = 7, c_puct: float = 1.4) -> dict:
    """Search the number of states with BFF's model search and apply the winner.

    The same path as the fit dock's *Model search* (``fit.model_search``):
    :func:`~chisurf.core.fitting.mcts.dispatcher.prepare_model_search` on the
    fit's own live problem, then ``IMP.bff.ModelSearch``.

    Returns
    -------
    dict
        ``outcome``, and for a selected structure ``structure``, ``n_states``,
        ``reward``, ``acceptable``.
    """
    from chisurf.core.fitting.mcts.dispatcher import prepare_model_search
    from chisurf.core.fitting.mcts.execution import (
        NativeSearchSettings,
        run_native_search,
        search_outcome,
    )

    prepared = prepare_model_search(study.fit)
    if not prepared.supported:
        raise RuntimeError("; ".join(f"{r.code}: {r.message}" for r in prepared.reasons))
    settings = NativeSearchSettings(
        simulations=int(simulations),
        c_puct=float(c_puct),
        reward_scale=1.0,
        dirichlet_alpha=0.3,
        dirichlet_fraction=0.0,
        seed=int(seed),
    )
    result = run_native_search(prepared.problem, settings)
    outcome, missing = search_outcome(result)
    assert prepared.binding is not None  # supported
    if outcome != "selected":
        restore = getattr(prepared.binding, "restore", None)
        if callable(restore):
            restore(prepared.problem)
        return {"outcome": outcome, "missing": list(missing)}
    best = result.get_best_state()
    prepared.binding.apply_state(prepared.problem, best)
    return {
        "outcome": outcome,
        "structure": str(best.get_structure_key()),
        "n_states": study.n_states(),
        "reward": float(best.get_reward()),
        "acceptable": bool(result.get_acceptable()),
    }


def save(study: GlobalPda, path: str | pathlib.Path, *, name: str = "global PDA") -> pathlib.Path:
    """Save the fit, its curve and every bound measurement as a ChiSurf session (``*.cs.pto``).

    The other datasets' histograms and P(N) travel in the model's state; the fit
    histograms are also listed as datasets so they show in the dataset dock.
    """
    from chisurf.core.project.session import capture_session
    from chisurf.core.project.storage import save_file

    project = capture_session(study.histograms, [study.fit], name=name)
    return save_file(project, path)
