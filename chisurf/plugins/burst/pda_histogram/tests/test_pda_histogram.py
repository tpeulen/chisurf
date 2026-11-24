"""The PDA histogram tool: Burst IDs and photons in, S1S2 histograms of the PDA experiment out."""
from __future__ import annotations

import time

import numpy as np

from chisurf.plugins.burst.pda_histogram.gui import app as pda_app


def _wait(app, seconds=60):
    deadline = time.time() + seconds
    while time.time() < deadline and app._busy:
        app._deliver()
        time.sleep(0.02)


def test_manifest_declares_burst_ids_and_photons():
    import json
    from pathlib import Path

    manifest = json.loads((Path(pda_app.__file__).parents[1] / "manifest.json").read_text())
    assert {a["name"] for a in manifest["accepts"]} == {"photons", "burst_ids"}
    assert "emtk" in manifest["entrypoints"]


def test_burst_ids_wait_for_the_user_then_become_pda_datasets(monkeypatch):
    app = pda_app.create_app()
    registered, reads = [], []

    class Curve:
        name = "run"
        data_kind = ""

    class Reader:
        files = []

    def get_data(filename, **kwargs):
        reads.append((filename, kwargs))
        return [Curve()]

    app.model.get_data = get_data
    monkeypatch.setattr("chisurf.core.plugin.workspace_input.register_result",
                        lambda ds, **kw: registered.append((ds, kw)))
    app.take_files(["m.pto/stream"], {"m.pto/stream": [(0, 10), (20, 30)]}, "Burst IDs ab")
    assert reads == [] and registered == []          # nothing runs before the user's Load
    assert app.model.filename == "m.pto/stream"
    app.compute(app.model.filename)
    _wait(app)
    assert reads == [("m.pto/stream", {"burst_slices": {"m.pto/stream": [(0, 10), (20, 30)]}})]
    assert registered[0][1]["kind"] == "histogram"
    assert registered[0][0].name == "run (Burst IDs ab)"


def test_the_form_draws_with_the_pda_reader_sections():
    app = pda_app.create_app()
    from chisurf.emtk.pda_sections import PdaSectionsModel

    assert isinstance(app._sections_model(), PdaSectionsModel) or app._sections_model() is None
    assert app.model.auto_load is False


def test_burst_ids_of_a_real_container_give_s1s2_histograms(tmp_path, monkeypatch):
    """Exported intervals of a burst run -> one PDA dataset per time window, only those bursts' photons."""
    from chisurf.core.experiments.pda2c import burstwise as bw
    from chisurf.plugins.burst.burst_variance.tests.demo_run import demo_run
    from chisurf.plugins.core.formats.address import split_address

    address, _setup = demo_run(tmp_path)
    table = bw._run_columns(address)
    pairs = [(int(a), int(b)) for a, b in zip(table["First Photon"][:200], table["Last Photon"][:200])]
    container, _ = split_address(address)
    registered = []
    monkeypatch.setattr("chisurf.core.plugin.workspace_input.register_result",
                        lambda ds, **kw: registered.append(ds))
    app = pda_app.create_app()
    app.take_files([str(container)], {str(container): pairs}, "demo")
    app.compute(app.model.filename)
    _wait(app)
    assert len(registered) == 3                      # the reader's three default time windows
    for curve in registered:
        s1s2 = np.asarray(curve.pda["s1s2"])
        assert s1s2.ndim == 2 and s1s2.sum() > 0
        assert curve.data_kind == "histogram"


def test_the_tour_points_at_real_controls_and_every_control_has_a_tooltip():
    import json
    import sys
    from pathlib import Path

    from chisurf.plugins.emtk_test_input import Driver

    sys.modules.pop("test", None)
    from test.gui.emtk_port_parity import emtk_inventory

    app = pda_app.create_app()
    Driver(app, (480, 1000)).draw(3)
    steps = json.loads((Path(pda_app.__file__).parent / "guide.json").read_text())["steps"]
    for step in steps:
        name = (step.get("target") or {}).get("name")
        if name:
            assert name in app.item_rects, name
    assert emtk_inventory(app, (480, 1000))["controls_without_tooltip"] == []


def test_a_pressed_button_moves_an_awaiting_tour_on():
    from chisurf.plugins.emtk_test_input import Driver

    app = pda_app.create_app()
    drv = Driver(app, (480, 1000))
    drv.draw(3)
    app.tour.start(7)                      # "Time windows": waits for +
    drv.draw(2)
    assert app.tour.awaiting
    drv.click(app.item_rects["add_tw"])
    drv.draw(2)
    assert not app.tour.awaiting
