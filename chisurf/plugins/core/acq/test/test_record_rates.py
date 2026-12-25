"""The count rates' settings (Settings: Count rates): a preset or a pick from every rate the
setup allows, the span they average over, the unit and what the top bar shows."""

import time

from chisurf.plugins.core.acq.gui.record_app import RecordApp, RecordModel
from chisurf.plugins.microscopy.imaging_emtk.testing import Driver, hermetic_env

SETUP = {
    "detectors": {"G|G": {"chs": [3, 0]}, "R|G": {"chs": [2, 1]}},
    "windows": {"prompt": [0, 200], "delay": [200, 400]},
    "polarization_resolved": True,
}


def _model(tmp_path, monkeypatch):
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    model.setup_editor_setup = lambda: SETUP
    return model


def test_the_presets_and_a_pick(tmp_path, monkeypatch):
    m = _model(tmp_path, monkeypatch)
    every = m.available_rates()
    assert every[0] == "Sync" and every[-1] == "Mean recorded"
    assert {"G", "R", "GG", "GR", "RR"} <= set(every)  # detectors, PIE channels
    assert m.chosen_rates() == set(every)  # "all": as before
    m.rates_preset = "detectors"
    assert not ({"GG", "GR", "RR", "GG VV"} & m.chosen_rates()) and "G" in m.chosen_rates()
    # a click picks; a preset starts again from its set
    m.toggle_rate_choice({"id": "G"})
    assert m.rates_selected is not None and "G" not in m.chosen_rates()
    rows = {r["id"]: r for r in m.rate_choice_rows()}
    assert rows["G"]["table"] is False and rows["Sync"]["table"] is True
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


def test_the_top_bar_keeps_its_channels_whatever_the_counts(tmp_path, monkeypatch):
    """The strip's cells are the setup's inputs: a low rate (a short number) or a high one
    never makes a channel come or go, and the strip's width does not change with them."""
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    app = RecordApp(model)
    names = ["Sync", "GVH (1)", "RVH (2)", "RVV (3)", "GVV (4)"]
    try:
        for size in ((1500, 950), (1150, 950)):
            ui = Driver(app, size)
            seen = []
            for values in ((25e6, 3, 0, 1, 2), (25e6, 980e3, 1.2e3, 640, 99.9e3)):
                model.strip_rates = lambda v=values: list(zip(names, v))
                ui.draw(3)
                shown = [n.split(" (")[0] for n in names if n.split(" (")[0] in ui.strings()]
                seen.append((tuple(shown), app.form.rects["count_strip"]))
            assert seen[0][0] == seen[1][0] and len(seen[0][0]) == len(names), (size, seen)
            # each value starts right after its name in a fixed-width cell: the strip stays put
            assert abs(seen[0][1][0] - seen[1][1][0]) < 1.0
        # a long status text gives way: every channel stays, at the bar's own font size
        model.status_text = "References overridden -- a long status line " * 3
        ui = Driver(app, (1280, 950))
        model.strip_rates = lambda: list(zip(names, (25e6, 460, 120, 140, 980e3)))
        ui.draw(4)
        assert all(n.split(" (")[0] in ui.strings() for n in names)
        assert any(t.endswith("…") for t in ui.strings())
    finally:
        app.close()


def test_table_plot_and_colour_are_separate_controls(tmp_path, monkeypatch):
    """A rate can be listed and not plotted and the other way round; its colour applies
    wherever its name is drawn (the trace, the decays, the top bar)."""
    m = _model(tmp_path, monkeypatch)
    m.preset = "pie"
    rows = {r["id"]: r for r in m.rate_choice_rows()}
    # untouched: the trace is PIE's own -- DD, DA, AA are the rates GG, GR, RR
    assert {k for k, r in rows.items() if r["plot"] is True} == {"GG", "GR", "RR"}
    assert rows["Sync"]["plot"] == "" and not m.rate_cell_editable(rows["Sync"], "plot")
    assert m.run_trace_streams() is None
    # plot GVV without listing it; list GG without plotting it
    m.edit_rate_cell(rows["GVV"], "plot", True)
    m.edit_rate_cell(rows["GG"], "plot", False)
    m.edit_rate_cell(rows["GVV"], "table", False)
    rows = {r["id"]: r for r in m.rate_choice_rows()}
    assert rows["GVV"]["plot"] is True and rows["GVV"]["table"] is False
    assert rows["GG"]["plot"] is False and rows["GG"]["table"] is True
    streams = {s.name: s for s in m.run_trace_streams()}
    assert set(streams) == {"GVV", "GR", "RR"}
    assert streams["GVV"].channels == (3,) and streams["GVV"].sign == 1 and streams["GR"].sign == -1
    assert streams["GR"].window == (0, 200) and streams["RR"].window == (200, 400)
    # a colour set for a name: the trace stream (by its photons: DD is GG), decays and the bar
    m.edit_rate_cell(rows["GG"], "colour", "blue")
    blue = m.curve_colour("GG", (0, 0, 0, 1))
    assert blue != (0, 0, 0, 1)
    trace = {
        "streams": [
            {
                "name": "DD (donor, donor exc.)",
                "channels": (3, 0),
                "window": (0, 200),
                "phase": None,
                "colour": (0, 1, 0, 1),
                "sign": 1,
                "counts": [],
            }
        ]
    }
    assert m.recoloured_trace(trace)["streams"][0]["colour"] == blue
    m.edit_rate_cell(rows["GG"], "colour", "")
    assert m.colour_name("GG") == "light green"  # back to its default
    # every row shows the colour it is drawn in -- never an empty cell
    rows = {r["id"]: r for r in m.rate_choice_rows()}
    assert all(r["colour"] for r in rows.values())
    assert (
        rows["GVV"]["colour"],
        rows["GVH"]["colour"],
        rows["GR"]["colour"],
        rows["RR"]["colour"],
        rows["Sync"]["colour"],
    ) == ("light green", "dark green", "light red", "magenta", "white")
    # the trace's own streams are drawn in those defaults (DA = GR: light red)
    trace = {
        "streams": [
            {
                "name": "DA (FRET, donor exc.)",
                "channels": (2, 1),
                "window": (0, 200),
                "phase": None,
                "colour": (1, 0, 0, 1),
                "sign": -1,
                "counts": [],
            }
        ]
    }
    assert m.recoloured_trace(trace)["streams"][0]["colour"] == m.curve_colour("GR", None)


def test_the_fcs_curves_take_a_colour_too(tmp_path, monkeypatch):
    m = _model(tmp_path, monkeypatch)
    monkeypatch.setattr(type(m), "_setup_for_correlations", lambda self: SETUP)
    rows = {r["id"]: r for r in m.corr_choice_rows()}
    key = next(k for k in rows if "×" in k)
    default = m.correlation_colour(key, 0)
    assert all(r["colour"] for r in rows.values())  # every curve shows its colour
    m.edit_corr_cell(rows[key], "colour", "magenta")
    assert m.correlation_colour(key, 0) != default
    assert m.correlation_swatch(key, 0) != m.correlation_swatch("other", 0)
    # Compute is a tick of its own
    was = rows[key]["computed"]
    m.edit_corr_cell(rows[key], "computed", not was)
    assert {r["id"]: r for r in m.corr_choice_rows()}[key]["computed"] is (not was)


def test_a_run_draws_the_picked_rates(tmp_path, monkeypatch):
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    app = RecordApp(model)
    try:
        ui = Driver(app, (1500, 950))
        model.load_example()
        model.rates_plot = ["G", "R"]
        model.stop_after, model.duration_s = True, 1.0
        assert model.start()
        names = [s.name for s in model.session.trace.streams]
        assert names == ["G", "R"]
        end = time.monotonic() + 120
        while model.running:
            ui.draw(1)
            assert time.monotonic() < end
    finally:
        app.close()


def test_the_bar_shows_a_rate_in_four_characters_at_most():
    from chisurf.plugins.core.acq.gui.record_app import _compact_rate

    for hz, text in (
        (3, "3"),
        (460, "460"),
        (999.4, "999"),
        (1234, "1.2k"),
        (98e3, "98k"),
        (980e3, "980k"),
        (2.5e6, "2.5M"),
        (25e6, "25M"),
        (8.33e6, "8.3M"),
    ):
        assert _compact_rate(hz) == text and len(text) <= 4, (hz, _compact_rate(hz))
