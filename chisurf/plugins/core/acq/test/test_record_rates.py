"""The count rates' settings (Settings: Count rates): a preset or a pick from every rate the
setup allows, the span they average over, the unit and what the top bar shows."""

import time

from chisurf.plugins.core.acq.gui.record_app import RecordApp, RecordModel
from chisurf.plugins.microscopy.imaging_emtk.testing import Driver, hermetic_env

SETUP = {"detectors": {"G|G": {"chs": [3, 0]}, "R|G": {"chs": [2, 1]}},
         "windows": {"prompt": [0, 200], "delay": [200, 400]}, "polarization_resolved": True}


def _model(tmp_path, monkeypatch):
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    model.setup_editor_setup = lambda: SETUP
    return model


def test_the_presets_and_a_pick(tmp_path, monkeypatch):
    m = _model(tmp_path, monkeypatch)
    every = m.available_rates()
    assert every[0] == "Sync" and every[-1] == "Mean recorded"
    assert {"G", "R", "GG", "GR", "RR"} <= set(every)                  # detectors, PIE channels
    assert m.chosen_rates() == set(every)                              # "all": as before
    m.rates_preset = "detectors"
    assert not ({"GG", "GR", "RR", "GG VV"} & m.chosen_rates()) and "G" in m.chosen_rates()
    # a click picks; a preset starts again from its set
    m.toggle_rate_choice({"id": "G"})
    assert m.rates_selected is not None and "G" not in m.chosen_rates()
    rows = {r["id"]: r for r in m.rate_choice_rows()}
    assert rows["G"]["shown"] == "—" and rows["Sync"]["shown"] == "✓"
    m.rates_preset_changed()
    assert m.rates_selected is None and "G" in m.chosen_rates()
    # the pick filters what is listed; a name outside the table stays without a pick
    m.rates_selected = ["Sync", "GG"]
    assert m.filter_rates([("Sync", 1.0), ("G", 2.0), ("GG", 3.0)]) == [("Sync", 1.0), ("GG", 3.0)]
    m.rates_selected = None
    assert ("odd", 1.0) in m.filter_rates([("odd", 1.0)])


def test_the_unit_and_the_top_bar(tmp_path, monkeypatch):
    m = _model(tmp_path, monkeypatch)
    assert m.rate_unit(2.5e6) == (1e6, "MHz") and m.rate_unit(500.0) == (1.0, "Hz")
    m.rates_unit = "kHz"
    assert m.rate_unit(2.5e6) == (1e3, "kHz")
    inputs = [("Sync", 25e6), ("GVV (4)", 1e3)]
    assert m.bar_rates(inputs) == inputs
    m.rates_in_bar = "off"
    assert m.bar_rates(inputs) == []


def test_a_run_averages_over_the_chosen_span_and_the_page_shows(tmp_path, monkeypatch):
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    app = RecordApp(model)
    try:
        ui = Driver(app, (1500, 950))
        model.load_example()
        model.rate_window_s = 0.25
        model.rates_preset = "detectors"
        model.stop_after, model.duration_s = True, 2.0
        assert model.start()
        assert model.session.rate_window_s == 0.25
        end = time.monotonic() + 120
        listed = []
        while model.running:
            ui.draw(1)
            listed = [r["channel"] for r in model.count_rate_rows()] or listed
            assert time.monotonic() < end
        assert listed and not any(n in ("GG", "GR", "RR") for n in listed)
        app.open_settings()
        app.settings_panel.category = "rates"
        ui.draw(3)
        assert any("Averaged over" in t for t in ui.strings())
        assert any("Count rate" in t for t in ui.strings())
    finally:
        app.close()
