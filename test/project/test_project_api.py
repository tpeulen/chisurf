"""Local/hybrid API persistence uses the same scientific session as the server."""

from __future__ import annotations

import numpy as np
import pytest

import chisurf as cs
from chisurf.core.api import ChiSurfAPI
from chisurf.core.data import DataCurve


@pytest.mark.parametrize("mode", ["local", "hybrid"])
def test_api_can_save_and_restore_its_local_session(mode, monkeypatch, tmp_path):
    curve = DataCurve(x=np.arange(5.0), y=np.arange(5.0) + 10.0, unique_identifier="api-data")
    monkeypatch.setattr(cs, "imported_datasets", [curve])
    monkeypatch.setattr(cs, "fits", [])
    api = ChiSurfAPI(mode=mode)
    target = tmp_path / "api.cs.pto"

    saved = api.save_project(str(target), "API project")
    assert saved["ok"] is True, saved
    assert target.is_file()
    cs.imported_datasets[:] = []
    loaded = api.load_project(str(target))
    assert loaded["ok"] is True, loaded
    assert loaded["dataset_count"] == 1
    assert cs.imported_datasets[0].unique_identifier == "api-data"
    np.testing.assert_array_equal(cs.imported_datasets[0].y, curve.y)


@pytest.mark.parametrize("mode", ["local", "hybrid"])
def test_session_restore_accepts_portable_project_in_local_modes(mode, monkeypatch, tmp_path):
    curve = DataCurve(x=np.arange(4.0), y=np.arange(4.0) + 2.0, unique_identifier="session-data")
    monkeypatch.setattr(cs, "imported_datasets", [curve])
    monkeypatch.setattr(cs, "fits", [])
    api = ChiSurfAPI(mode=mode)
    target = tmp_path / "session.cs.pto"
    assert api.save_project(str(target))["ok"] is True
    cs.imported_datasets.clear()

    restored = api.session_restore(str(target))
    assert restored["ok"] is True, restored
    assert cs.imported_datasets[0].unique_identifier == "session-data"


@pytest.mark.parametrize("mode", ["local", "hybrid"])
def test_api_failed_load_preserves_its_session(mode, monkeypatch, tmp_path):
    curve = DataCurve(x=np.arange(3.0), y=np.arange(3.0))
    monkeypatch.setattr(cs, "imported_datasets", [curve])
    monkeypatch.setattr(cs, "fits", [])
    api = ChiSurfAPI(mode=mode)
    bad = tmp_path / "bad.cs.pto"
    bad.write_bytes(b"broken PTO")
    assert api.load_project(str(bad))["ok"] is False
    assert cs.imported_datasets == [curve]


@pytest.mark.parametrize("name", ["plain", "sample_1.5uM_run", "2026.07.29", "named.cs.pto"])
def test_a_project_loads_from_the_path_it_was_saved_to(name, monkeypatch, tmp_path):
    """A name with a dot is kept, and a save into a folder is found there again."""
    monkeypatch.setattr(cs, "imported_datasets", [DataCurve(x=np.arange(3.0), y=np.arange(3.0))])
    monkeypatch.setattr(cs, "fits", [])
    api = ChiSurfAPI(mode="local")
    saved = api.save_project(str(tmp_path / name))
    assert saved["ok"], saved
    loaded = api.load_project(str(tmp_path / name))
    assert loaded["ok"], loaded
    assert loaded["project_name"] == name.removesuffix(".cs.pto")


def test_a_folder_of_several_projects_asks_for_one(monkeypatch, tmp_path):
    monkeypatch.setattr(cs, "imported_datasets", [DataCurve(x=np.arange(3.0), y=np.arange(3.0))])
    monkeypatch.setattr(cs, "fits", [])
    api = ChiSurfAPI(mode="local")
    for name in ("one", "two"):
        assert api.save_project(str(tmp_path), name)["ok"]
    refused = api.load_project(str(tmp_path))
    assert not refused["ok"] and "one.cs.pto, two.cs.pto" in refused["error"]
    assert api.save_project(str(tmp_path), "project")["ok"]
    assert api.load_project(str(tmp_path))["project_name"] == "project"
