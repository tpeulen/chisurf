"""Headless test of the FRET docking model: the form fields map to the right api.operations request."""

from __future__ import annotations

import pytest


def test_build_params_dock():
    from chisurf.plugins.modelling.fret.gui.docking_model import DockingModel as _DockingModel

    m = _DockingModel()
    m.pdb_paths = "a.pdb, b.pdb"
    m.fps_json = "x.fps.json"
    m.output_dir = "out"
    m.operation = "dock"
    m.sigma_da = 8.0
    op, params = m.build_params()
    assert op == "dock"
    assert params["pdb_paths"] == ["a.pdb", "b.pdb"]
    assert params["fps_json"] == "x.fps.json"
    assert params["sigma_da"] == 8.0


def test_build_params_screen():
    from chisurf.plugins.modelling.fret.gui.docking_model import DockingModel as _DockingModel

    m = _DockingModel()
    m.pdb_paths = "lib/"
    m.fps_json = "x.fps.json"
    m.operation = "screen"
    op, params = m.build_params()
    assert op == "screen"
    assert params["pdb_inputs"] == ["lib/"]


def test_repeats_route_to_errors():
    """Dock + n_repeats>1 becomes an 'errors' (repeated-docking) request."""
    from chisurf.plugins.modelling.fret.gui.docking_model import DockingModel as _DockingModel

    m = _DockingModel()
    m.pdb_paths = "a.pdb"
    m.fps_json = "x.fps.json"
    m.output_dir = "out"
    m.operation = "dock"
    m.n_repeats = 5
    op, params = m.build_params()
    assert op == "errors"
    assert params["n_trials"] == 5


class _Screened:
    """A row of IMP.bff's screen_structures."""

    chi2_r, sigma1, sigma2, sigma3, invalid_r, ref_rmsd = 1.0, 0, 0, 0, 0, 0.0

    def __init__(self, path, score):
        self.path, self.score = path, score


@pytest.mark.parametrize(
    "scores, status, message",
    [
        ((3.0, 7.5), "ok", "ranked 2 structures"),
        ((3.0, float("nan")), "ok", "ranked 1 structures, 1 could not be scored (first: b.pdb)"),
        ((float("nan"),) * 2, "error", "ranked 0 structures, 2 could not be scored (first: a.pdb)"),
    ],
)
def test_a_library_is_ranked_and_failures_are_named(monkeypatch, scores, status, message):
    """Every screening ended in "too many values to unpack"; before, failures were ranked as nan."""
    from types import SimpleNamespace

    from chisurf.plugins.modelling.fret.api import operations
    from chisurf.plugins.modelling.fret.core import imp_engine

    written = []

    def screen_structures(paths, fps, score_set, csv, mean):
        written.append(csv)
        return [_Screened(p, s) for p, s in zip(paths, scores)]

    monkeypatch.setattr(
        imp_engine, "_bff", lambda: SimpleNamespace(screen_structures=screen_structures)
    )
    out = operations.screen({"pdb_inputs": ["a.pdb", "b.pdb"], "fps_json": "x.fps.json"})
    assert out["status"] == status and out["message"] == message
    assert [r["score"] for r in out["data"]["ranked"]] == [s for s in scores if s == s]
    assert written == [""]  # no file asked for: a file named "None" was written
