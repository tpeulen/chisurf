"""The project transition guard: what a user is asked before a project is left."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from chisurf.core.project.lifecycle import SaveDecision, confirm_transition


def test_save_decision_is_explicit_and_save_must_succeed():
    """The GUI delegates the three-way policy to the GUI-independent guard."""
    calls = []

    assert not confirm_transition(
        has_content=True,
        prompt=lambda: SaveDecision.SAVE,
        save=lambda: calls.append("save") or False,
    )
    assert calls == ["save"]
    assert confirm_transition(
        has_content=True,
        prompt=lambda: SaveDecision.DISCARD,
        save=lambda: pytest.fail("discard must not save"),
    )
    assert not confirm_transition(
        has_content=True,
        prompt=lambda: SaveDecision.CANCEL,
        save=lambda: pytest.fail("cancel must not save"),
    )


def test_project_browser_uses_configured_transport(monkeypatch):
    """Lazy browser clients must not force the embedded MMFDB service."""
    from chisurf.core.project import storage as storage_module

    calls = []
    client = object()
    monkeypatch.setattr(storage_module, "_settings", lambda value: {"client": {"mode": "remote"}})
    monkeypatch.setattr(
        storage_module, "_real_client", lambda settings: calls.append(settings) or client
    )
    monkeypatch.setattr(storage_module, "select_backend", lambda: "mmfdb")
    from chisurf.plugins.core.project_browser.gui.model import OpenProject, ProjectBrowserModel

    model = ProjectBrowserModel(session=OpenProject())
    assert model.client is model.client
    assert model.client is client
    assert calls == [{"client": {"mode": "remote"}}]


def test_project_browser_never_bootstraps_database_in_file_mode(monkeypatch):
    from chisurf.core.project import storage as storage_module
    from chisurf.plugins.core.project_browser.gui import client as client_module
    from chisurf.plugins.core.project_browser.gui.model import OpenProject, ProjectBrowserModel

    monkeypatch.setattr(storage_module, "select_backend", lambda: "file")
    monkeypatch.setattr(
        client_module,
        "ProjectBrowserClient",
        lambda **kwargs: pytest.fail("file policy must not construct an embedded database"),
    )

    with pytest.raises(storage_module.ProjectStorageError, match="No project database"):
        ProjectBrowserModel(session=OpenProject()).client


def test_browser_asks_before_it_fetches_a_version():
    """A cancelled replacement starts nothing and leaves the open project alone."""
    from chisurf.plugins.core.project_browser.gui.app import ProjectBrowserApp
    from chisurf.plugins.core.project_browser.gui.model import OpenProject, ProjectBrowserModel

    class Cancelled(OpenProject):
        def guard(self, then):
            return False

    model = ProjectBrowserModel(client=object(), session=Cancelled())
    model.projects = [
        {
            "project_id": "p1",
            "latest_version_id": "v1",
            "versions": [{"project_id": "p1", "version_id": "v1"}],
        }
    ]
    model.selected_id = "p1"
    app = ProjectBrowserApp(model, autoload=False)
    try:
        assert app.open_selected() is False
        assert app.jobs.future is None
        assert model.session.document.version_id is None
    finally:
        app.close()


def test_project_browser_requires_explicit_success():
    from chisurf.plugins.core.project_browser.gui.model import ProjectBrowserModel

    with pytest.raises(RuntimeError, match="failed"):
        ProjectBrowserModel.checked({"project_id": "p1", "version_id": "v1"})


def test_project_browser_stages_identity_before_payload_restore():
    from chisurf.core.project import Project
    from chisurf.core.project.lifecycle import ProjectDocument
    from chisurf.plugins.core.project_browser.gui.model import OpenProject, ProjectBrowserModel

    document = ProjectDocument(project_id="old", version_id="old-v", backend="mmfdb")
    document.stage_database_save = lambda *args: (_ for _ in ()).throw(
        ValueError("identity rejected")
    )
    session = OpenProject(document)
    session.replace = lambda *args: pytest.fail("replaced without an identity")
    model = ProjectBrowserModel(client=object(), session=session)
    result = {
        "ok": True,
        "project_id": "p1",
        "version_id": "v1",
        "project_payload": Project(name="remote").to_dict(),
    }

    with pytest.raises(ValueError, match="identity rejected"):
        model.apply_restore(result, "v1")

    assert document.project_id == "old"


def test_project_browser_real_save_uses_verified_storage(monkeypatch):
    from chisurf.core.project import Project
    from chisurf.core.project.lifecycle import ProjectDocument
    from chisurf.plugins.core.project_browser.gui.model import OpenProject, ProjectBrowserModel

    calls = []
    monkeypatch.setattr("chisurf.core.project.storage.select_backend", lambda: "mmfdb")
    monkeypatch.setattr(
        "chisurf.core.project.storage.save_database",
        lambda project, **kwargs: (
            calls.append((project, kwargs)) or {"ok": True, "project_id": "p1", "version_id": "v2"}
        ),
    )
    session = OpenProject(ProjectDocument(project_id="p1", version_id="v1", backend="mmfdb"))
    model = ProjectBrowserModel(client=object(), session=session)

    result = model.save_remote(Project(name="remote"), "private", "note")

    assert result["ok"] is True
    assert (calls[0][1]["project_id"], calls[0][1]["parent_version_id"]) == ("p1", "v1")
