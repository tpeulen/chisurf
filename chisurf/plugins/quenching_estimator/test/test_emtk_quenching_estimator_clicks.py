"""Click coverage of the native QuEst window: Cancel, Load/Save project, Reset Defaults, attachment-site picking.

Everything is pressed at the rectangle the control was drawn in (``Ui``), on T4 lysozyme (PDB 148L) shipped beside these
tests. The simulated result is compared with the engine's ``simulate_project`` for the same project.
"""

from __future__ import annotations

import json
import shutil
import time
from pathlib import Path

import pytest

from chisurf.plugins.traj.traj_save_topology.test.real_input import Ui

SIZE = (1400, 900)


@pytest.fixture(autouse=True)
def hermetic(tmp_path, monkeypatch):
    from chisurf.plugins.microscopy.imaging_emtk.testing import hermetic_env

    hermetic_env(tmp_path, monkeypatch)
    monkeypatch.chdir(tmp_path)  # the file dialogs open in the working directory


@pytest.fixture
def pdb(tmp_path):
    src = Path(__file__).resolve().parent / "148l.pdb"
    return Path(shutil.copy(src, tmp_path / "148l.pdb"))


@pytest.fixture
def app(pdb):
    from chisurf.plugins.quenching_estimator.gui.app import make_app

    application = make_app()
    assert application.session.ready, application.session.error
    yield application
    application.close()


def test_the_manifest_declares_the_native_entrypoint():
    manifest = json.loads((Path(__file__).parents[1] / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["entrypoints"]["emtk"] == "chisurf.plugins.quenching_estimator.gui.app:make_app"


def _open_structure_tab(ui):
    ui.draw(3)
    ui.press_text("3D Structure")
    ui.draw(3)


def test_structure_from_the_workspace_project_save_and_reload_by_clicks(app, pdb, tmp_path):
    from chisurf.plugins.quenching_estimator.gui.app import receive_structure

    ui = Ui(app, SIZE)
    ui.draw(3)
    assert not ui.shown("Load PDB...")  # the structure is a workspace row (structure kind)
    receive_structure(app, {"structure": str(pdb)})
    ui.draw(2)
    assert app.session.model.project["pdb"] == str(pdb)

    saved = tmp_path / "quest_project.json"
    ui.click("save_project")
    assert ui.dialog_open and ui.shown("Save project")
    ui.save_dialog_type_name(str(saved))
    ui.press_text("Save")
    assert saved.exists()
    on_disk = json.loads(saved.read_text())
    assert on_disk["pdb"] == str(pdb)

    app.session.model.n_photons = 4321
    ui.draw(2)
    # The saved project comes back from the workspace (the Project input), not an open dialog.
    from chisurf.plugins.quenching_estimator.gui.app import receive_project

    assert "load_project" not in app.item_rects
    receive_project(app, {"project": str(saved)})
    ui.draw(2)
    assert app.session.model.project["n_photons"] == on_disk["n_photons"]
    assert "Loaded quest_project.json" in app.session.message


def test_reset_defaults_restores_the_reference_chemistry(app):
    from chisurf.plugins.quenching_estimator.core.project import template_project

    ui = Ui(app, SIZE)
    ui.draw(3)
    ui.press_text("Quenching Chemistry")
    ui.draw(3)
    app.session.model.project["amino_acid_interactions"] = {}
    ui.draw(2)
    ui.click("reset_defaults")
    ui.draw(2)
    assert (
        app.session.model.project["amino_acid_interactions"]
        == template_project()["amino_acid_interactions"]
    )
    assert "reset to the defaults" in app.session.message


def test_pick_donor_and_acceptor_residues_by_clicking_the_list(app, pdb):
    ui = Ui(app, SIZE)
    ui.draw(3)
    app.session.load_structure(str(pdb))
    _open_structure_tab(ui)
    assert {"pick_donor", "pick_acceptor"} <= set(app.item_rects)

    ui.click("pick_donor")
    ui.click("res.E.3")
    att = app.session.model.project["attachment"]
    assert (att["chain"], att["residue"]) == ("E", 3) and att["atom"] in ("CB", "CA")

    ui.click("pick_acceptor")
    ui.click("res.E.5")
    fret = app.session.model.project["fret"]
    assert fret["enabled"]
    acc = fret["dyes"][1]["attachment"]
    assert (acc["chain"], acc["residue"]) == ("E", 5)
    assert app.session.message == "Selected acceptor: E:5"


def test_a_placeholder_acceptor_takes_imp_bffs_av_defaults():
    """Owner, 2026-10-11: "all use same defaults". The acceptor ``pick_site``
    invents when the project has none is a placeholder, not a dye, so its AV is
    IMP.bff's declared AV1 default (it was QuEst's old 21.5/0.5/3.5)."""
    import types

    bff = pytest.importorskip("IMP.bff")
    from chisurf.plugins.quenching_estimator.gui.app import pick_site

    said = []
    session = types.SimpleNamespace(
        model=types.SimpleNamespace(project={}), structure=None, say=said.append
    )
    pick_site(session, "acceptor", "A", 7)
    dyes = session.model.project["fret"]["dyes"]
    assert len(dyes) == 2
    for dye in dyes:
        assert dye["av_parameter"] == {
            "linker_length": bff.AV_DEFAULT_LINKER_LENGTH,
            "linker_width": bff.AV_DEFAULT_LINKER_WIDTH,
            "radius1": bff.AV_DEFAULT_RADIUS1,
        }
    assert dyes[1]["attachment"]["residue"] == 7


def test_cancel_stops_a_running_simulation_by_click(app, pdb):
    s = app.session
    s.load_structure(str(pdb))
    m = s.model
    m.n_photons, m.t_max, m.parallel_trajectories = 2_000_000, 500.0, 1
    ui = Ui(app, SIZE)
    ui.draw(3)
    ui.click("simulate")
    if not s.running:
        pytest.skip(f"simulation did not start: {s.message}")
    ui.draw(3)
    ui.click("cancel")
    end = time.monotonic() + 120
    while s.running and time.monotonic() < end:
        time.sleep(0.05)
        ui.draw(1)
    assert not s.running


def test_a_cancelled_simulation_ends_before_its_next_stage(app, pdb):
    from chisurf.plugins.quenching_estimator.core.simulation import simulate_project
    from chisurf.plugins.quenching_estimator.core.tasks import CancelledError

    app.session.load_structure(str(pdb))
    m = app.session.model
    m.n_photons, m.t_max, m.parallel_trajectories = 2000, 30.0, 1
    asked = []

    def cancel():
        asked.append(True)
        return len(asked) == 4  # the walk is the next stage

    with pytest.raises(CancelledError):
        simulate_project(m.to_project_dict(), cancel=cancel)
    assert len(asked) == 4


def test_photons_without_a_seed_differ_and_take_one_seed_per_call(monkeypatch):
    import numpy as np

    from chisurf.plugins.quenching_estimator.core import photon

    bff = pytest.importorskip("IMP.bff")
    seeds, kernel = [], bff.simulate_photon_trace

    def recorded(n, rates, step, tau, seed):
        seeds.append(seed)
        return kernel(n, rates, step, tau, seed)

    monkeypatch.setattr(bff, "simulate_photon_trace", recorded)
    rates = np.full(1000, 0.1)
    first, second = (photon.simulate_photon_trace_rate(500, rates, 0.05, 4.0)[0] for _ in "ab")
    assert min(seeds) >= 0 and not np.array_equal(first, second)


def test_a_simulated_result_equals_the_engine_for_the_same_project(app, pdb):
    import numpy as np

    from chisurf.plugins.quenching_estimator.api.local import simulate_project

    s = app.session
    s.load_structure(str(pdb))
    m = s.model
    m.attachment_chain, m.attachment_residue, m.attachment_atom = "E", 36, "CB"
    m.n_photons, m.t_max, m.parallel_trajectories = 2000, 30.0, 1
    # Seeded, or the window and the engine draw different photons and the curves cannot agree.
    m.project["random_seed"] = 11
    project = json.loads(json.dumps(m.to_project_dict()))
    ui = Ui(app, SIZE)
    ui.draw(3)
    ui.click("simulate")
    assert s.running, s.message
    assert s.wait(300)
    ui.draw(3)
    assert not s.status_error, s.message
    shown = m.decay_series()
    assert shown and len(shown[0]["y"]) > 10
    engine = simulate_project(project, save_outputs=False)
    assert np.allclose(np.asarray(shown[0]["y"], float), np.asarray(engine.donor_counts, float))
    assert m.status.startswith("QY")
