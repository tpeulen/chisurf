"""The example record: reviewed and packed to the end without data or an account of one's own."""

from __future__ import annotations

import time

import pytest

pytest.importorskip("mmfdb.deposit")

from chisurf.plugins.core.zenodo_deposit.gui.model import ZenodoDepositModel  # noqa: E402


@pytest.fixture()
def model(tmp_path, monkeypatch):
    from chisurf.plugins.core.zenodo_deposit import demo

    write = demo.example_records
    monkeypatch.setattr(demo, "example_records", lambda: write(tmp_path / "example"))
    monkeypatch.setenv("MMFDB_DEPOSIT_ROOT", str(tmp_path / "mine"))
    return ZenodoDepositModel()


def test_the_upload_page_offers_the_first_package(model):
    """A record without a package shows the page to its last row: that is where one is built."""
    from emtk.testing import Driver

    from chisurf.plugins.core.zenodo_deposit.gui.app import ZenodoDepositApp

    model.load_example()
    model.select_record(model.records[0])
    assert model.gate_text.startswith("Package: not built")
    ui = Driver(ZenodoDepositApp(model), (1400, 1000))
    ui.click("3 · Upload")
    ui.frame(2)
    drawn = ui.app.form.rects
    assert "build_package" in drawn and "DOI & publish.fold" in drawn


def test_the_example_can_be_reviewed_and_packed(model):
    model.load_example()
    model.select_record(model.records[0])
    assert model.metadata_status.startswith("**Complete.**")
    model.approve_all()
    model.build_package()
    end = time.monotonic() + 30
    while model.job.running and time.monotonic() < end:
        model.poll()
        time.sleep(0.01)
    model.poll()
    assert "**Cleared for upload.**" in model.gate_text


def test_the_example_does_not_replace_the_users_folder(model, tmp_path):
    """What is saved with the window is the user's own records folder, not the example's."""
    mine = str(tmp_path / "mine")
    model.load_example()
    model.load_example()
    assert model.records_folder != mine
    assert model.export_settings()["data_root"] == mine
    assert model.enabled("leave_example")
    model.leave_example()
    assert model.records_folder == mine and not model.enabled("leave_example")


def test_no_folder_of_another_computer_is_the_default(tmp_path, monkeypatch):
    """Records and configs start in the settings folder, and no script is run by default."""
    from chisurf.core.settings import get_path

    monkeypatch.delenv("MMFDB_DEPOSIT_ROOT", raising=False)
    monkeypatch.delenv("MMFDB_DEPOSIT_CONFIGS", raising=False)
    model = ZenodoDepositModel()
    settings = str(get_path("settings"))
    assert model.data_root.startswith(settings) and model.configs_dir.startswith(settings)
    model.config_name = "x"
    assert not model.enabled("build_record")
