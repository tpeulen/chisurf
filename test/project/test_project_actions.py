"""Action and scripting entrypoints must not silently use the bootstrap DB."""

import numpy as np
import pytest

import chisurf as cs
from chisurf.core.actions import project_actions
from chisurf.core.data import DataCurve
from chisurf.core.project import capture_session, storage


@pytest.fixture
def isolated_session(monkeypatch):
    curve = DataCurve(x=np.arange(4.0), y=np.arange(4.0) + 1, name="action-data")
    curve.ex = np.ones(4)
    curve.ey = np.ones(4)
    monkeypatch.setattr(cs, "imported_datasets", [curve])
    monkeypatch.setattr(cs, "fits", [])
    monkeypatch.setattr(cs, "api", None, raising=False)
    monkeypatch.setattr(cs, "__client__", None, raising=False)
    monkeypatch.setattr(cs, "_project_authorizations", {}, raising=False)
    monkeypatch.setattr(cs, "_project_transition", None, raising=False)
    return curve


def test_archive_action_uses_file_without_real_database(isolated_session, monkeypatch, tmp_path):
    monkeypatch.setattr(
        cs.core.settings, "cs_settings", {**cs.core.settings.cs_settings, "mmfdb": {}}
    )
    monkeypatch.setattr(cs, "working_path", tmp_path)
    monkeypatch.setattr(storage, "_real_client", lambda: pytest.fail("file save imported MMFDB"))
    result = project_actions.archive_project._action_spec.handler("p1", "portable")
    assert result["ok"] is True
    assert result["backend"] == "file"
    project = storage.load_file(result["file_path"])
    assert project.datasets[isolated_session.unique_identifier]["name"] == "action-data"


def test_archive_action_uses_configured_store(isolated_session, monkeypatch):
    expected = {"ok": True, "project_id": "p1", "version_id": "v2"}
    calls = []
    monkeypatch.setattr(storage, "select_backend", lambda: "mmfdb")
    monkeypatch.setattr(
        storage,
        "save_database",
        lambda project, **kwargs: calls.append((project, kwargs)) or expected,
    )
    result = project_actions.archive_project._action_spec.handler("p1", "remote")
    assert result == expected
    assert calls[0][1]["project_id"] == "p1"
    assert calls[0][0].datasets[isolated_session.unique_identifier]["name"] == "action-data"


def test_close_action_respects_a_declining_owner(monkeypatch, isolated_session):
    monkeypatch.setattr(cs, "_project_transition_policy", lambda *_: False, raising=False)
    result = project_actions.close_project._action_spec.handler()
    assert result == {"ok": False, "cancelled": True}
    assert cs.imported_datasets == [isolated_session]


def test_close_action_empties_the_session(isolated_session):
    result = project_actions.close_project._action_spec.handler()
    assert result["ok"] is True
    assert cs.imported_datasets == []
    assert cs.fits == []


def test_restore_action_requires_real_database_before_constructing_client(monkeypatch):
    monkeypatch.setattr(storage, "select_backend", lambda: "file")
    with pytest.raises(storage.ProjectStorageError, match="configured"):
        project_actions.restore_project._action_spec.handler("ver_missing")


def test_restore_action_stages_exact_version_before_commit(monkeypatch, isolated_session):
    saved = capture_session([isolated_session], [], name="remote")
    received = []
    monkeypatch.setattr(storage, "_real_client", lambda *args: object())
    monkeypatch.setattr(storage, "select_backend", lambda: "mmfdb")
    result = {
        "ok": True,
        "project_id": "p1",
        "version_id": "ver_good",
        "project_payload": saved.to_dict(),
    }
    monkeypatch.setattr(
        storage,
        "load_database",
        lambda version_id, **kwargs: received.append(version_id) or (saved, result),
    )
    restored = project_actions.restore_project._action_spec.handler("ver_good")
    assert restored["ok"] is True
    assert received == ["ver_good"]
    assert cs.imported_datasets[0] is not isolated_session
    np.testing.assert_array_equal(cs.imported_datasets[0].y, isolated_session.y)


def test_load_action_replaces_the_session_and_names_its_file(
    monkeypatch, isolated_session, tmp_path
):
    loaded_curve = DataCurve(x=np.arange(3.0), y=np.arange(3.0) + 9, name="loaded")
    loaded_curve.ex = np.ones(3)
    loaded_curve.ey = np.ones(3)
    project = capture_session([loaded_curve], [], name="file-b")
    target = tmp_path / "b.cs.pto"
    monkeypatch.setattr("chisurf.macros.core_fit.load_file", lambda path: project)

    result = project_actions.load_project._action_spec.handler(str(target))

    assert result["ok"] is True
    assert result["file_path"] == str(target)
    assert cs.project_path == str(target)
    assert cs.imported_datasets[0].name == "loaded"


def test_save_action_writes_the_session(isolated_session, tmp_path):
    target = tmp_path / "saved.cs.pto"
    result = project_actions.save_project._action_spec.handler(str(target), "saved")
    assert result["ok"] is True
    saved = storage.load_file(result["file_path"])
    assert saved.datasets[isolated_session.unique_identifier]["name"] == "action-data"
