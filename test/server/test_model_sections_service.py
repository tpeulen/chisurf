"""Curve pickers and custom sections of a model's editor over RPC: resolved data and declared writes.

``model.editor`` resolves ``curve_input`` and ``custom`` sections into plain data
(:mod:`chisurf.server.services.model_sections`); ``model.curve.set`` /
``model.curve.unload`` and ``model.section.call`` write back, and refuse what the
model's ``view.json`` does not declare. Real fits on a fresh :class:`SessionState`,
no server process.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from chisurf.server.session import SessionState

REPO = Path(__file__).resolve().parents[2]
TCSPC = REPO / "test" / "data" / "tcspc" / "decay_fit"
KRISTINE = REPO / "test" / "data" / "fcs" / "kristine" / "Kristine_with_error.cor"


def _reader(experiment: str, name: str):
    import chisurf
    from chisurf.core.experiments.bootstrap import ensure_experiments_registered

    ensure_experiments_registered()
    return next(r for r in chisurf.experiment[experiment].readers if str(r.name) == name)


@pytest.fixture
def session():
    from chisurf.core.api import ChiSurfAPI

    state = SessionState()
    reader = _reader("TCSPC", "TXT/CSV")
    state.add_dataset(reader.get_data(filename=str(TCSPC / "Prompt.txt")))
    state.add_dataset(reader.get_data(filename=str(TCSPC / "Decay_577D.txt")))
    return ChiSurfAPI(mode="local", state=state), state


def _fit(state, model: str, dataset: int = 1) -> str:
    from chisurf.server.services.fits import fit_create

    created = fit_create(state, dataset_index=dataset, model_name=model)
    assert created["ok"], created
    return created["uid"]


def _sections(editor: dict) -> dict:
    found = {}

    def walk(sections):
        for section in sections:
            if section.get("type") in ("curve_input", "custom"):
                found[section.get("id") or section["key"]] = section
            for header in section.get("header") or []:
                found[header["id"]] = header
            walk(section.get("sections") or [])

    walk(editor["sections"])
    return found


def test_a_curve_picker_takes_a_session_dataset_and_unloads_it(session):
    api, state = session
    uid = _fit(state, "FRET: Gaussian distances")
    sections = _sections(api.model_editor(fit_uid=uid))
    assert {"convolve.irf", "generic.background_curve", "corrections.lintable"} <= set(sections)
    assert not sections["convolve.irf"]["loaded"] and sections["convolve.irf"]["shows_fwhm"]
    prompt = str(state.datasets[0].unique_identifier)
    result = api.model_curve_set("convolve.irf", prompt, fit_uid=uid)
    assert result["ok"] and result["curve"]["fwhm"] == pytest.approx(18.0)
    model = state.fits[0].model
    assert "Prompt" in model.convolve.irf.name
    assert model.convolve.irf is not state.datasets[0], "a copy is stored"
    assert api.model_curve_set("generic.background_curve", prompt, fit_uid=uid)["ok"]
    assert api.model_curve_unload("generic.background_curve", fit_uid=uid)["ok"]
    assert model.generic.background_curve is None
    assert not api.model_curve_set("convolve.nothing", prompt, fit_uid=uid)["ok"]
    assert not api.model_curve_set("convolve.irf", "no-such-dataset", fit_uid=uid)["ok"]


def test_only_declared_sections_and_operations_are_written(session):
    api, state = session
    uid = _fit(state, "FRET: Gaussian distances")
    refused = api.model_section_call("scalar_table:", "set", {"attr": "x", "value": 1}, fit_uid=uid)
    assert not refused["ok"] and "declares no section" in refused["error"]
    unknown = api.model_section_call("kappa2_controls:", "explode", {}, fit_uid=uid)
    assert not unknown["ok"] and "no operation" in unknown["error"]
    bad = api.model_section_call("kappa2_controls:", "set_mode", {"mode": "sideways"}, fit_uid=uid)
    assert not bad["ok"]


def test_kappa2_controls_regime_distribution_and_forster_radius(session):
    api, state = session
    uid = _fit(state, "FRET: Gaussian distances")
    model = state.fits[0].model
    assert api.model_section_call("kappa2_controls:", "set_mode", {"mode": "slow"}, fit_uid=uid)[
        "ok"
    ]
    assert model.orientation_parameter.mode == "slow"
    shown = api.model_section_call(
        "kappa2_controls:", "distribution", {"use_fast": True}, fit_uid=uid
    )
    assert shown["ok"] and shown["result"]["k2"] and shown["result"]["ratio"]
    applied = api.model_section_call(
        "kappa2_controls:",
        "apply_distribution",
        {"k2": [0.0, 0.5, 1.0, 1.5], "p_k2": [1.0, 2.0, 1.0]},
        fit_uid=uid,
    )
    # One edge too many is dropped, as the calculator returns bin edges.
    assert applied["ok"] and applied["result"]["kappa2"] == pytest.approx(1.0)
    assert model.fret_parameters.kappa2 == pytest.approx(1.0)
    assert api.model_section_call(
        "kappa2_controls:", "set_forster_radius", {"r0": 57.5}, fit_uid=uid
    )["ok"]
    assert model.fret_parameters.forster_radius == pytest.approx(57.5)
    assert not api.model_section_call(
        "kappa2_controls:", "set_forster_radius", {"r0": -1}, fit_uid=uid
    )["ok"]


def test_lifetime_options_read_and_link_another_group(session):
    api, state = session
    first = _fit(state, "Lifetime")
    second = _fit(state, "Lifetime")
    ident = "lifetime_amplitude_options:lifetimes"
    data = _sections(api.model_editor(fit_uid=second))[ident]["data"]
    target = next(t for t in data["targets"] if t["fit_uid"] == first)
    source, mine = state.fits[0].model, state.fits[1].model
    source.lifetimes.parameters_all[1].value = 3.25
    args = {k: target[k] for k in ("fit_uid", "member", "group")}
    assert api.model_section_call(ident, "read", args, fit_uid=second)["ok"]
    assert mine.lifetimes.parameters_all[1].value == pytest.approx(3.25)
    assert api.model_section_call(ident, "link", args, fit_uid=second)["ok"]
    assert mine.lifetimes.parameters_all[1].link is source.lifetimes.parameters_all[1]
    assert api.model_section_call(ident, "set", {"normalize": False}, fit_uid=second)["ok"]
    assert not mine.lifetimes.normalize_amplitudes


def test_a_mixture_lists_the_fits_of_its_own_session(session, monkeypatch):
    import chisurf

    api, state = session
    lifetime = _fit(state, "Lifetime")
    mixture = _fit(state, "Lifetime mixture")
    # Fits of another session (the Qt one's chisurf.fits) are not candidates.
    monkeypatch.setattr(chisurf, "fits", [], raising=False)
    data = _sections(api.model_editor(fit_uid=mixture))["fit_mixer:"]["data"]
    assert [c["uid"] for c in data["candidates"]] == [lifetime]
    refused = api.model_section_call("fit_mixer:", "add", {"fit_uids": ["nope"]}, fit_uid=mixture)
    assert not refused["ok"]


def test_rate_matrix_scalar_table_and_global_table():
    from chisurf.core.api import ChiSurfAPI

    sys.path.insert(0, str(REPO / "test" / "native_emtk"))
    from pda_fixture import make_pda_curve, pda_reader

    state = SessionState()
    api = ChiSurfAPI(mode="local", state=state)
    state.add_dataset(_reader("FCS", "Seidel Kristine").get_data(filename=str(KRISTINE)))
    reader = pda_reader()
    curve = make_pda_curve()
    curve.experiment = reader.experiment
    curve.setup = reader
    state.add_dataset(curve)
    kinetics = _fit(state, "FCS (kinetics)", dataset=0)
    ident = "rate_matrix:saturation.dark.rate_values"
    data = _sections(api.model_editor(fit_uid=kinetics))[ident]["data"]
    n = data["n"]
    assert len(data["labels"]) == n and len(data["values"]) == n * n
    assert api.model_section_call(
        ident, "set_cell", {"source": 0, "target": 1, "value": 4.5}, fit_uid=kinetics
    )["ok"]
    assert list(state.fits[0].model.saturation.dark.rate_values)[1] == pytest.approx(4.5)
    diagonal = api.model_section_call(
        ident, "set_cell", {"source": 1, "target": 1, "value": 1.0}, fit_uid=kinetics
    )
    assert not diagonal["ok"]

    pda = _fit(state, "PDA2c-discrete", dataset=1)
    table = next(
        s for s in _sections(api.model_editor(fit_uid=pda)).values() if s["key"] == "scalar_table"
    )
    row = next(r for r in table["data"]["rows"] if r["kind"] == "float")
    assert api.model_section_call(
        table["id"], "set", {"attr": row["attr"], "value": 0.125}, fit_uid=pda
    )["ok"]
    assert not api.model_section_call(
        table["id"], "set", {"attr": "__class__", "value": 1}, fit_uid=pda
    )["ok"]

    from chisurf.server.services.fits import fit_create

    glob = fit_create(state, dataset_index=0, model_name="Global fit")
    if glob.get("ok"):
        rows = _sections(api.model_editor(fit_uid=glob["uid"]))["global_parameter_table:"]["data"][
            "rows"
        ]
        assert rows and rows[0]["row"] == 1 and "owner" in rows[0]


def test_the_described_mixture_state_is_the_same_before_and_after_binding(session):
    """``capture_session`` with a mixture fit (the Qt shell's history recorded every action so)."""
    from chisurf.core.project.session import capture_session

    api, state = session
    _fit(state, "Lifetime")
    _fit(state, "Lifetime mixture")
    assert capture_session(state.datasets, state.fits) is not None


def test_a_mixture_mixes_a_lifetime_fit_made_in_the_app(session):
    """The app's *Lifetime* fit (``tcspc_polarized``) publishes its lifetimes to a mixture.

    Its published ``lifetime_spectrum`` named a port the polarised decay does not write, so
    the mixture read ``[0.]`` and refused it as "not (amplitude, lifetime) pairs".
    """
    import numpy as np

    api, state = session
    _fit(state, "Lifetime")
    _fit(state, "Lifetime mixture")
    lifetime, mixture = state.fits[0].model, state.fits[1].model
    prompt = str(state.datasets[0].unique_identifier)
    for fit in state.fits:
        assert api.model_curve_set("convolve.irf", prompt, fit_uid=str(fit.unique_identifier))["ok"]
    mixture.append_model(lifetime)
    spectrum = np.asarray(lifetime.problem.get_output("lifetime_spectrum"))
    assert spectrum.size >= 2 and spectrum.size % 2 == 0 and np.all(spectrum[1::2] > 0)
    assert mixture.problem is not None
    mixture.update()
    assert np.all(np.isfinite(np.asarray(mixture.y)))


def _bff_has_time_resolved_kappa2() -> bool:
    try:
        import IMP.bff as bff
    except ImportError:
        return False
    return hasattr(bff, "wobbling_from_anisotropy_decay") and hasattr(bff, "Kappa2Motion")


@pytest.mark.skipif(
    not _bff_has_time_resolved_kappa2(), reason="IMP.bff without time-resolved kappa2 (PRD-161)"
)
def test_kappa2_controls_time_resolved_regime_and_dye_motion(session):
    api, state = session
    uid = _fit(state, "FRET: Gaussian distances")
    model = state.fits[0].model
    shown = api.model_section_call("kappa2_controls:", "set_mode", {"mode": "fast"}, fit_uid=uid)
    assert shown["ok"]
    fast = list(model.lifetime_spectrum)
    assert api.model_section_call(
        "kappa2_controls:", "set_mode", {"mode": "time_resolved"}, fit_uid=uid
    )["ok"]
    assert model.orientation_parameter.mode == "time_resolved"
    # Route 3: a fitted r(t) -- local 0.6 ns, global 20 ns with S^2 = 0.25 of r0 = 0.38.
    routes = api.model_section_call(
        "kappa2_controls:",
        "motion_from_anisotropy",
        {
            "route": "anisotropy_decay",
            "donor": {"amplitudes": [0.285, 0.095], "correlation_times": [0.6, 20.0]},
        },
        fit_uid=uid,
    )
    assert routes["ok"], routes
    donor = routes["result"]["donor"]
    assert donor["s"] == pytest.approx(0.5, abs=1e-6) and donor["rho_g"] == pytest.approx(20.0)
    assert donor["d"] > 0
    # Route 2 takes the residual and steady-state anisotropies and the lifetime.
    r2 = api.model_section_call(
        "kappa2_controls:",
        "motion_from_anisotropy",
        {"route": "residual_anisotropy", "acceptor": {"r_inf": 0.0, "r_ss": 0.05, "tau": 4.0}},
        fit_uid=uid,
    )
    assert r2["ok"] and r2["result"]["acceptor"]["phi"] > 0
    set_ = api.model_section_call(
        "kappa2_controls:",
        "set_motion",
        {"s_donor": 0.0, "s_acceptor": 0.0, "d_donor": 1 / 24.0, "d_acceptor": 1 / 24.0},
        fit_uid=uid,
    )
    assert set_["ok"] and set_["result"]["motion"]["d_donor"] == pytest.approx(1 / 24.0)
    # D and S are fit parameters, shown with the FRET parameters.
    ids = {getattr(p, "canonical_id", None) for p in model.fret_parameters.parameters_all}
    assert {"fret.d_donor", "fret.d_acceptor", "fret.s_donor", "fret.s_acceptor"} <= ids
    # Slow dyes on the lifetime scale: not the dynamic-average decay.
    assert list(model.lifetime_spectrum) != fast
    editor = api.model_section_call("kappa2_controls:", "distribution", {}, fit_uid=uid)
    assert editor["ok"] and editor["result"]["mode"] == "time_resolved"
    assert not api.model_section_call(
        "kappa2_controls:", "set_motion", {"s_donor": 1.5}, fit_uid=uid
    )["ok"]
    assert api.model_section_call("kappa2_controls:", "set_mode", {"mode": "slow"}, fit_uid=uid)[
        "ok"
    ]
    assert model.orientation_parameter.mode == "slow"


def test_a_plain_fit_takes_and_drops_a_curve_and_gets_a_range(session):
    """Projects of the MFD preparation hold fits that are no group, on data without a file type."""
    from chisurf.core.data import DataCurve
    from chisurf.core.fitting.fit import Fit

    api, state = session
    group = state.fits[_index(state, _fit(state, "FRET: Gaussian distances"))]
    curve = group.data
    plain = Fit(
        data=DataCurve(x=curve.x, y=curve.y, ey=curve.ey), model_class=type(group.model), xmax=10
    )
    state.fits.append(plain)
    uid = str(plain.unique_identifier)
    prompt = str(state.datasets[0].unique_identifier)
    assert api.model_curve_set("convolve.irf", prompt, fit_uid=uid)["ok"]
    assert api.model_curve_unload("convolve.irf", fit_uid=uid)["ok"]
    result = api.auto_fit_range(fit_uid=uid)
    assert (result["xmin"], result["xmax"]) == (0, len(curve.x) - 1)


def _index(state, uid: str) -> int:
    return next(i for i, fit in enumerate(state.fits) if str(fit.unique_identifier) == uid)


def test_removing_a_fit_ends_the_links_into_it(session):
    """The project could not be recorded, saved or autosaved any more: "dangling parameter link"."""
    from chisurf.server.services import fits

    _api, state = session
    source, middle, follower = (
        state.fits[_index(state, _fit(state, "Lifetime"))] for _number in range(3)
    )
    first, second, third = (
        list(fit.model.lifetimes.parameters_all[:2]) for fit in (source, middle, follower)
    )
    first[1].value, second[0].value = 3.5, 0.25
    second[1].link = first[1]
    third[0].link, third[1].link = second
    result = fits.remove_fits(state, fit_uids=[str(middle.unique_identifier)])
    assert result["ok"] and middle not in state.fits
    assert third[1].link is first[1]  # it followed the source through the removed fit
    assert third[0].link is None and third[0].value == pytest.approx(0.25)  # this keeps its value
    first[1].value = 4.5
    assert third[1].value == pytest.approx(4.5)


def test_a_fit_another_model_computes_from_is_not_removed_alone(session, monkeypatch):
    from chisurf.server.services import fits

    _api, state = session
    used = state.fits[_index(state, _fit(state, "FRET: Gaussian distances"))]
    user = state.fits[_index(state, _fit(state, "FRET: Gaussian distances"))]
    models = [getattr(m, "model", None) for m in getattr(used, "grouped_fits", None) or [used]]
    target = (getattr(user, "grouped_fits", None) or [user])[0].model
    monkeypatch.setattr(
        type(target),
        "get_model_references",
        lambda self: {"sources": models} if self is target else {},
        raising=False,
    )
    refused = fits.remove_fits(state, fit_uids=[str(used.unique_identifier)])
    assert not refused["ok"] and "computes from the fit to remove" in refused["error"]
    assert used in state.fits
    both = [str(used.unique_identifier), str(user.unique_identifier)]
    assert fits.remove_fits(state, fit_uids=both)["removed_count"] == 2


def test_the_corner_of_an_l_curve_is_picked():
    """It failed: "The truth value of an array with more than one element is ambiguous"."""
    from chisurf.core.api import ChiSurfAPI

    state = SessionState()
    api = ChiSurfAPI(mode="local", state=state)
    state.add_dataset(_reader("FCS", "Seidel Kristine").get_data(filename=str(KRISTINE)))
    fit = _fit(state, "FCS MaxEnt", dataset=0)
    ident = next(key for key in _sections(api.model_editor(fit_uid=fit)) if "lcurve" in key)
    scan = {"n_points": 5, "log10_min": -4.0, "log10_max": 0.0}
    assert api.model_section_call(ident, "compute", scan, fit_uid=fit)["ok"]
    picked = api.model_section_call(ident, "select", {"index": 3}, fit_uid=fit)
    assert picked["ok"], picked
    refused = api.model_section_call(ident, "select", {"index": 5}, fit_uid=fit)
    assert not refused["ok"] and "no point 5" in refused["error"]


def test_a_component_beyond_the_models_limit_is_refused_in_words(session):
    """Pressing "add" for a third rotation did nothing; only the log said why."""
    from chisurf.core.models.description import for_family
    from chisurf.server.services import model_svc

    api, state = session
    uid = _fit(state, for_family("tcspc_polarized").name)

    def rotations() -> dict:
        def walk(sections):
            for section in sections:
                if section.get("type") == "components" and "nisotropy" in section["key"]:
                    yield section
                yield from walk(section.get("sections") or [])

        return next(walk(api.model_editor(fit_uid=uid)["sections"]))

    section = rotations()  # magic angle: no rotations at all
    assert not section["can_add"] and "Choose the polarization" in section["add_refused"]
    next(f for f in state.fits if str(f.unique_identifier) == uid).model.set_scalar(
        "polarization", 1.0
    )
    section = rotations()
    assert section["can_add"] and section["add_refused"] == ""
    assert model_svc.model_component_add(state, fit_uid=uid, target=section["key"])["ok"]
    section = rotations()
    assert not section["can_add"]
    assert section["add_refused"] == "This model has at most 2 rotations."
    refused = model_svc.model_component_add(state, fit_uid=uid, target=section["key"])
    assert not refused["ok"] and refused["error"] == "This model has at most 2 rotations."
