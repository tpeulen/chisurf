"""A ChiSurf without a measurement database (the browser version): greyed with the reason."""

from __future__ import annotations

import pytest

from chisurf.core import mmfdb_services


@pytest.fixture
def without_database(monkeypatch):
    monkeypatch.setattr(mmfdb_services, "database_ships", lambda: False)


def test_the_installed_program_has_one():
    from chisurf.emtk.dataset_picker import no_database

    assert mmfdb_services.database_ships()
    assert no_database() == ""


def test_the_datasets_panel_greys_add_from_mmfdb(without_database):
    from chisurf.emtk.fit_docks import DatasetsModel, load_view

    panel = DatasetsModel.__new__(DatasetsModel)
    assert not panel.enabled("add_from_mmfdb")
    assert "browser version" in panel.mmfdb_tooltip()
    buttons = [
        b
        for s in load_view("datasets")["sections"]
        if s["type"] == "button_row"
        for b in s["buttons"]
    ]
    (button,) = [b for b in buttons if b["action"] == "add_from_mmfdb"]
    assert button["tooltip_source"] == "mmfdb_tooltip"


def test_the_burst_workflow_takes_files_without_a_word_about_the_database(
    without_database, tmp_path
):
    """It said "not signed in to MMFDB", where nobody can sign in."""
    from chisurf.plugins.burst.burst_analysis.gui.data_selection_app import BurstDataSelectionModel

    path = tmp_path / "m000.spc"
    path.write_bytes(b"\0" * 16)
    model = BurstDataSelectionModel()
    model.propose = False
    assert model.add_paths([path]) == 1
    assert model.status_text == "1 TTTR file(s) selected."
    assert not model.imports.get(str(path))


def test_the_settings_leave_out_panels_of_tools_that_are_not_offered(monkeypatch, tmp_path):
    """The browser version packs no manifest of the updater, the accounts and the acquisition."""
    from chisurf.plugins.core.setup.gui import model

    offered = {panel.key for panel in model.built_in_panels()}
    assert offered == {panel.key for panel in model.PANELS}
    for name in ("core/boarding", "core/style_manager"):
        (tmp_path / name).mkdir(parents=True)
        (tmp_path / name / "manifest.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(model, "PLUGIN_ROOT", tmp_path)
    left = {panel.key for panel in model.built_in_panels()}
    assert {"boarding", "chisurf", "fonts"} <= left
    assert not {"acq", "users", "updates", "packages"} & left
