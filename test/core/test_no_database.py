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


@pytest.fixture
def no_database(monkeypatch, tmp_path):
    """The store of the setups as in the browser version: no database, the files in *tmp_path*."""
    from chisurf.core import mmfdb_services, setup_channel_definition
    from chisurf.core.fluorescence.fcs import channel_setups
    from chisurf.plugins.core.formats import setup_store

    monkeypatch.setattr(mmfdb_services, "database_ships", lambda: False)
    monkeypatch.setattr(setup_store, "get_db", lambda db_path=None: None)
    detectors, pairs = tmp_path / "detector_setups.json", tmp_path / "fcs_channel_setups.json"
    monkeypatch.setattr(setup_channel_definition.CONFIG, "canonical_file", detectors)
    monkeypatch.setattr(channel_setups._fcs_config(), "canonical_file", pairs)
    monkeypatch.setattr(channel_setups, "FCS_CHANNEL_SETUPS_FILE", pairs)
    return tmp_path


def test_a_detector_setup_is_kept_in_its_file_without_a_database(no_database):
    """In the browser version "Save" said that the setup could not be saved."""
    from chisurf.plugins.burst.burst_selection.gui.model import save_setup
    from chisurf.plugins.core.formats import setup_store

    channels = {"detectors": {"G|G": {"chs": [0, 8], "micro_time_ranges": [[0, 4095]]}}}
    save_setup("first", channels)
    save_setup("second", channels)
    from chisurf.core.setup_channel_definition import CONFIG

    stored = setup_store.load_setups(None, CONFIG)["setups"]
    assert list(stored) == ["first", "second"] and stored["first"] == channels
    assert setup_store.save_setups({"setups": {"first": channels}}, CONFIG, replace=True)
    assert list(setup_store.load_setups(None, CONFIG)["setups"]) == ["first"]


def test_a_database_that_does_not_open_still_refuses_the_setup(no_database, monkeypatch):
    """A setup in a file beside it would be missing once the database opens again."""
    from chisurf.core import mmfdb_services
    from chisurf.plugins.burst.burst_selection.gui.model import save_setup

    monkeypatch.setattr(mmfdb_services, "database_ships", lambda: True)
    with pytest.raises(OSError, match="could not be saved"):
        save_setup("first", {"detectors": {}})
    assert not list(no_database.iterdir())


def test_correlation_pairs_are_kept_in_their_file_without_a_database(no_database):
    from chisurf.core.fluorescence.fcs import channel_setups

    pairs = {"pairs": [{"name": "GG", "channel_a": "G", "channel_b": "G"}]}
    assert channel_setups.save_fcs_channel_setups(
        {"setups": {"first": pairs}, "last_used_setup": "first"}
    )
    loaded = channel_setups.load_fcs_channel_setups()
    assert loaded["setups"] == {"first": pairs} and loaded["last_used_setup"] == "first"
