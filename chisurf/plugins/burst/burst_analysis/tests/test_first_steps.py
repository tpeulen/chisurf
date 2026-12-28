"""Burst Analysis for a person who opens it for the first time: no setup saved, no data.

The hub used to open on an empty setup table ("Setup: Unsaved"), offered no example, and
*Run remaining* answered "Fast-forward finished." after running nothing.
"""

from __future__ import annotations

import statistics
import time

import pytest

from chisurf.plugins.emtk_test_input import Driver


@pytest.fixture
def hub(tmp_path, monkeypatch):
    monkeypatch.setenv("CHISURF_SETTINGS_DIR", str(tmp_path / "settings"))
    monkeypatch.setenv("MMFDB_SETTINGS_DIR", str(tmp_path / "mmfdb"))
    monkeypatch.setenv("MMFDB_DATABASE_PATH", str(tmp_path / "mmfdb.sqlite"))
    (tmp_path / "settings").mkdir()
    (tmp_path / "mmfdb").mkdir()
    from chisurf.plugins.burst.burst_analysis.gui.native import create_app

    app = create_app()
    yield app
    app.close()


def _wait(drv, done, seconds=240.0) -> None:
    end = time.monotonic() + seconds
    while not done():
        assert time.monotonic() < end, drv.app.status
        drv.draw(1)
        time.sleep(0.02)
    drv.draw(2)


def _opened(hub):
    drv = Driver(hub, (1200, 800))
    _wait(drv, lambda: "setup" in hub.children and not hub.children["setup"].page.toolbar.loading)
    return drv


def _child_rect(hub, name):
    x, y, w, h = hub.child.item_rects[name]
    return x + hub.child_box[0], y + hub.child_box[1], w, h


def test_without_a_setup_the_first_step_says_what_to_do_next(hub):
    drv = _opened(hub)
    text = " ".join(drv.draw(2).strings)
    assert hub.selected == "setup" and "No detector setup yet." in text
    assert "Setup: Unsaved" not in text  # not an empty table in place of the first step
    drv.click(_child_rect(hub, "start.choose_files"))
    drv.draw(2)
    assert hub.selected == "data"


def test_run_remaining_without_data_names_the_missing_input(hub):
    drv = _opened(hub)
    drv.click(hub.item_rects["fast_forward"])
    _wait(drv, lambda: not hub.fast_forwarding)
    assert hub.status == (
        "Not run: 2. Burst Selection. Add the measurements in 1. Data Selection first."
    )


def test_the_example_goes_from_one_press_to_fitted_lifetimes(hub):
    """Load example, Run remaining: the simulated 3 ns sample is found, calibrated and fitted."""
    drv = _opened(hub)
    drv.click(hub.item_rects["example"])
    _wait(drv, lambda: not hub.example_busy and len(hub.context.samples) == 4)
    assert hub.selected == "data" and [p.name for p in hub.context.raw_files] == [
        "sample_dsDNA.ptu"
    ]
    assert set(hub.context.samples.values()) == {"measurement", "buffer", "irf", "reference"}
    assert list(hub.setup_model.data["detectors"]) == ["G|G"]
    drv.click(hub.item_rects["fast_forward"])
    _wait(drv, lambda: hub.step_done("mle") and not hub.fast_forwarding)
    model = hub.children["mle"].model
    assert model.n_bursts > 100
    tau = next(r for r in model.parameter_records() if r["name"] == "tau")
    # Six seeds give 2.94 to 2.99 ns: the free scatter fraction, which cannot be negative, takes 1 %.
    assert tau["unit"] == "ns" and float(tau["result"]) == pytest.approx(3.0, abs=0.075)
    # and the lifetimes of the single bursts scatter about the same value
    hub.children["mle"].fit_bursts(force=True)
    _wait(drv, lambda: not hub.children["mle"].job.busy and model.burst_results)
    single = [float(r["Tau (G|G)"]) for r in model.burst_results if r["Detector"] == "G|G"]
    error = statistics.stdev(single) / len(single) ** 0.5
    assert statistics.mean(single) == pytest.approx(3.0, abs=3 * error)


def test_the_example_asks_before_it_replaces_the_users_files(hub, tmp_path):
    drv = _opened(hub)
    own = tmp_path / "own.ptu"
    own.write_bytes(b"x")
    hub.context.raw_files = [own]
    drv.click(hub.item_rects["example"])
    drv.draw(2)
    assert hub.dialogs.modal and not hub.example_busy
    assert hub.context.raw_files == [own]
