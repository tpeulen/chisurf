"""The native Burst Selection app (cards BS1 to BS6): real input on copies of the in-repository BH SPC-132 files.

Files arrive by a host drop, the search runs by a click on Run, numbers on screen are the model's (which
``test_emtk_native_model.py`` checks against the photons). Nothing is plotted without photons.
"""

from __future__ import annotations

import json
import shutil
import time
from pathlib import Path

import numpy as np
import pytest
from emtk import implot

from chisurf.plugins.emtk_test_input import SMALL, Driver

DATA = Path(__file__).parent / "data" / "bh_spc132_sm_dna"
GUI = Path(__file__).parents[1] / "gui"
SETUP = {
    "detectors": {
        "G|G": {"chs": [0, 1], "micro_time_ranges": []},
        "R|G": {"chs": [8, 9], "micro_time_ranges": []},
    },
    "windows": {},
    "tttr_reading": {"file_type": "SPC-130"},
}
WINDOWS = (
    "Inter-photon time",
    "Micro-time decay",
    "Bursts",
    "Summary",
)


class PlotSpy:
    """Records every ``implot.plot_*`` call that was given data."""

    def __init__(self, monkeypatch) -> None:
        self.calls: list[tuple[str, str]] = []
        for name in [n for n in dir(implot) if n.startswith("plot_") and "pixels" not in n]:
            monkeypatch.setattr(implot, name, self._wrap(name, getattr(implot, name)))

    def _wrap(self, name, original):
        def spy(*args, **kwargs):
            self.calls.append((name, args[0] if args and isinstance(args[0], str) else ""))
            return original(*args, **kwargs)

        return spy


def feed(window, *paths) -> bool:
    """Hand photon files over as the workspace does (Input section / Open in… / a drag)."""
    from chisurf.plugins.burst.burst_selection.gui.native import receive_photons

    try:
        receive_photons(window, {"files": [str(p) for p in paths], "datasets": []})
    except ValueError:
        return False
    return True


@pytest.fixture
def files(tmp_path, monkeypatch):
    monkeypatch.setenv("CHISURF_SETTINGS_DIR", str(tmp_path / "settings"))
    monkeypatch.setenv("MMFDB_SETTINGS_DIR", str(tmp_path / "mmfdb"))
    monkeypatch.setenv("MMFDB_DATABASE_PATH", str(tmp_path / "mmfdb.sqlite"))
    (tmp_path / "settings").mkdir()
    (tmp_path / "mmfdb").mkdir()
    data = tmp_path / "data"
    data.mkdir()
    for name in ("m000.spc", "m001.spc"):
        shutil.copy(DATA / name, data / name)
    from chisurf.plugins.burst.burst_selection.gui.model import save_setup

    save_setup("probe", SETUP)
    return [data / "m000.spc", data / "m001.spc"]


@pytest.fixture
def app(files):
    from chisurf.plugins.burst.burst_selection.gui.native import create_app

    window = create_app(restore=False)
    window.apply_setup(SETUP, "probe")
    yield window
    window.close()


def wait(drv, timeout=300.0):
    end = time.monotonic() + timeout
    drv.draw(1)
    while drv.app.job.busy and time.monotonic() < end:
        time.sleep(0.05)
        drv.draw(1)
    assert not drv.app.job.busy, "the run did not finish"
    drv.draw(2)


def texts(painter) -> str:
    return " ".join(t[5] for t in painter.texts)


def test_empty_app_draws_no_data_and_says_so(monkeypatch, files):
    from chisurf.plugins.burst.burst_selection.gui.native import create_app

    window = create_app(restore=False)
    try:
        spy = PlotSpy(monkeypatch)
        shown = ""
        for size in ((1200, 800), SMALL):
            drv = Driver(window, size)
            shown += texts(drv.draw())
            for title in WINDOWS:
                drv.click_text(title)
                shown += texts(drv.draw())
        assert spy.calls == []
        assert "No count-rate trace" in shown
        assert "No bursts in the visible window" in shown
        assert "No search yet" in shown
    finally:
        window.close()


def test_drop_run_and_draw_the_models_numbers(monkeypatch, app, files):
    drv = Driver(app, (1200, 800))
    assert feed(drv.app, *files)
    assert [p.name for p in app.model.files] == ["m000.spc", "m001.spc"]
    drv.draw(2)
    drv.click_name("toolAction_run")
    wait(drv)
    assert app.model.n_bursts == 198, app.model.status_text
    assert "198 bursts" in texts(drv.draw())
    assert [r["bursts"] for r in app.model.file_rows()] == ["71", "127"]
    # the diagnostics are recomputed after the run, and the trace drawn is the model's
    app._diag_due = 0.0
    drv.draw(2)
    assert app.model.diagnostic is not None
    spy = PlotSpy(monkeypatch)
    drv.draw(1)
    assert ("plot_stairs", "Selected photons") in spy.calls  # the count-rate trace, as stairs
    # unchanged request: kept; Restart searches again
    drv.click_name("toolAction_run")
    drv.draw(1)
    assert "Unchanged" in app.model.status_text
    drv.click_name("toolAction_restart")
    wait(drv)
    assert app.model.n_bursts == 198


def test_dragging_window_updates_the_actual_photon_plots(monkeypatch, app, files):
    """A real slider gesture must redraw data from the new part of the photon stream."""
    drv = Driver(app, (1200, 800))
    assert feed(app, *files)
    drv.draw(2)
    drv.click_name("toolAction_run")
    wait(drv)
    app._diag_due = 0.0
    drv.draw(2)
    span = app.model.timeline_span()
    assert span > 0
    app.model.window_length_s = span / 4
    app.model.window_start_s = 0
    drv.draw(2)
    before = app.model.decay_curves()["all"][1].copy()
    rect = drv.rect("window_start_s.slider")
    x, y, w, h = rect
    drv.drag((x + w * 0.1, y + h * 0.5), (x + w * 0.75, y + h * 0.5))
    assert app.model.window_start_s > 0
    after = app.model.decay_curves()["all"][1]
    assert not np.array_equal(before, after)
    spy = PlotSpy(monkeypatch)
    drv.click_text("Micro-time decay")
    drv.draw(2)
    assert any(label == "Selected photons" for _, label in spy.calls)
    spy.calls.clear()
    drv.click_text("Inter-photon time")
    drv.draw(2)
    assert any(label == "Selected photons" for _, label in spy.calls)
    spy.calls.clear()
    drv.click_text("Count rate")
    drv.draw(2)
    assert ("plot_stairs", "Selected photons") in spy.calls


def test_simple_pipeline_exposes_detector_and_sixty_photon_default(app):
    app.pipeline = True
    app.model.advanced = False
    drv = Driver(app, (1200, 800))
    drv.draw(3)
    drv.click_text("Filter settings")
    drv.draw(2)
    assert {"detector.All", "detector.G|G", "detector.R|G"} <= set(app.item_rects)
    assert app.model.min_photons == 60
    assert app.model.detector_options() == ["All", "G|G", "R|G"]
    drv.click_name("detector.G|G")
    drv.click_name("detector.R|G")
    assert app.model.selected_detectors == ["G|G", "R|G"]
    assert app.model.channels == [0, 1, 8, 9]
    drv.click_name("detector.All")
    assert app.model.selected_detectors is None


def test_typed_settings_reach_the_model(app):
    drv = Driver(app, (1200, 800))
    drv.click_text("Filter settings")
    drv.draw(2)
    drv.type_into_name("min_photons", "61")
    drv.draw(1)
    assert app.model.min_photons == 61
    drv.type_into_name("search.m", "12")  # the search's own parameters are their own form
    drv.draw(1)
    assert app.model.parameters["m"] == 12
    assert app.model.analysis_settings().photon_filter.tttrlib_search.parameters["m"] == 12


def test_algorithm_switch_regenerates_the_parameter_form(app):
    drv = Driver(app, (1200, 800))
    drv.click_text("Filter settings")
    drv.draw(2)
    assert "T" in app.search_form.rects
    app.model.algorithm_choice = "maxtree"
    drv.draw(2)
    # the essential parameters show; the rest are folded under "More search parameters"
    assert "min_significance" in app.search_form.rects and "delta" not in app.search_form.rects
    drv.click(app.search_form.rects["More search parameters.fold"])
    drv.draw(2)
    assert "delta" in app.search_form.rects and "max_variation" in app.search_form.rects


def test_simple_mode_shows_the_essential_inputs_only(app):
    """Simple: the search's key parameters and the burst size; the photon pre-filter, the channel
    selection (step 0's), the other search parameters and Save as setup default are Advanced."""
    drv = Driver(app, (1200, 800))
    app.set_advanced(False)
    app.model.algorithm_choice = "cusum_sprt"
    drv.draw(2)
    drv.click_text("Filter settings")
    drv.draw(3)
    shown = set(app.search_form.rects)
    assert {"min_photons", "signal_to_background_ratio"} <= shown
    # the background rate is prefilled from the Background tool's estimate: Advanced shows it
    assert "background_cps" not in shown
    assert "alpha" not in shown and "More search parameters.fold" not in shown
    assert "min_photons" in app.form.rects
    for hidden in ("dt_max", "detector", "photon_window", "filter_active", "save_defaults"):
        assert hidden not in app.form.rects and hidden not in app.item_rects, hidden
    app.set_advanced(True)
    drv.draw(2)
    drv.click_text("Filter settings")
    drv.draw(3)
    assert "dt_max" in app.form.rects and "More search parameters.fold" in app.search_form.rects


def test_a_search_parameter_named_like_a_filter_field_is_its_own_field(app):
    """CUSUM's min_photons beside the burst size cut: one keystroke typed into both ("00")."""
    drv = Driver(app, (1200, 800))
    drv.click_text("Filter settings")
    app.model.algorithm_choice = "cusum_sprt"
    drv.draw(3)
    cut = app.model.min_photons
    drv.type_into_name("search.min_photons", "7")
    assert app.model.parameters["min_photons"] == 7 and app.model.min_photons == cut
    drv.type_into_name("min_photons", "33")
    assert app.model.min_photons == 33 and app.model.parameters["min_photons"] == 7


def test_metadata_dialog_and_flrcif_export(app, files, tmp_path):
    """The shared metadata editor (core plugin) behind the Metadata button."""
    drv = Driver(app, (1200, 800))
    drv.click_name("metadata")
    drv.draw(2)
    assert app.panel_dialog == "metadata"
    # pH is a typed field of the flrCIF schema: type it and apply
    assert "pH" in app.metadata_editor.editor.values
    drv.type_into_name("pH", "7.4")
    drv.click_name("apply")
    drv.draw(1)
    assert app.model.metadata["pH"] == "7.4" and app.panel_dialog == ""
    # a free-form entry beyond the schema joins the same way
    drv.click_name("metadata")
    drv.draw(2)
    drv.type_into_name("extra_key", "note")
    drv.type_into_name("extra_value", "hello")
    drv.click_name("add_extra")
    drv.click_name("apply")
    drv.draw(1)
    assert app.model.metadata["note"] == "hello"
    # a dropped key is removed on apply
    drv.click_name("metadata")
    drv.draw(2)
    editor = app.metadata_editor.editor
    editor.values["pH"] = ""
    editor.extras = [r for r in editor.extras if r[0] != "note"]
    drv.click_name("apply")
    drv.draw(1)
    assert "pH" not in app.model.metadata and "note" not in app.model.metadata
    app.model.add_paths(files[:1])
    app.model.load_diagnostics()
    app.model.set_metadata("pH", "7.4")
    out = app.model.export_flr_cif(tmp_path / "x.cif")
    assert '"pH":"7.4"' in out.read_text()


def test_every_control_has_a_tooltip(app, files):
    import sys

    sys.modules.pop("test", None)
    from test.gui.emtk_port_parity import emtk_inventory

    app.model.add_paths(files)
    app.model.load_diagnostics()
    missing = set()
    for key in ("files", "settings", "detectors", "summary", "histogram", "table"):
        app.docks.focus(key)
        missing |= set(emtk_inventory(app)["controls_without_tooltip"])
    assert sorted(missing) == []


def test_guide_steps_point_at_real_controls(app, files):
    steps = json.loads((GUI / "guide.json").read_text())["steps"]
    app.model.add_paths(files)
    app.model.load_diagnostics()
    drv = Driver(app, (1200, 800))
    for step in steps:
        key = app.tour._target_key(step.get("target"))
        if not key:
            continue
        if step["target"].get("tab"):
            app.docks.focus(step["target"]["tab"])
        drv.draw(2)
        assert app.item_rects.get(key) or app.form.rects.get(key), key


def test_the_window_opens_in_a_fresh_process():
    import sys

    sys.modules.pop("test", None)
    from test.gui.emtk_port_parity import opens_in_fresh_process

    result = opens_in_fresh_process(
        "burst_selection", "chisurf.plugins.burst.burst_selection.gui.native:create_app"
    )
    assert result["ok"], result["output"]


def test_a_photon_stream_inside_a_container_is_searched_through_it(tmp_path):
    """A ``.pto`` dropped on ChiSurf is a row ``m.pto/m.spc``; the tool refused it ("nothing new
    to add (already listed, or not a photon file)")."""
    from chisurf.plugins.burst.burst_selection import demo
    from chisurf.plugins.burst.burst_selection.gui.native import create_app, receive_photons
    from chisurf.plugins.core.formats.pto import Measurement

    raw = demo.make_demo(tmp_path)
    with Measurement.create(raw, title="demo") as measurement:
        container = Path(measurement.path).resolve()
        (stream,) = measurement.photon_member_names()
    app = create_app(restore=False)
    receive_photons(app, {"files": [f"{container}/{stream}"], "datasets": ["photons-uid"]})
    assert app.model.files == [container]
    assert app.sources == {str(container): "photons-uid"}
    with pytest.raises(ValueError, match="not a photon file"):
        receive_photons(app, {"files": [f"{container}/nothing.spc"]})


def test_the_run_of_a_container_is_shown_in_the_workspace(tmp_path, monkeypatch):
    """A ``.pto`` keeps its runs in itself; the workspace looked for them in the project only, so a
    search of a container left no row there and no later tool could take the bursts."""
    from types import SimpleNamespace

    from chisurf.core.plugin import workspace_input
    from chisurf.plugins.burst.burst_selection import demo
    from chisurf.plugins.burst.burst_selection.gui.native import register_runs
    from chisurf.plugins.core.formats.pto import Measurement

    with Measurement.create(demo.make_demo(tmp_path), title="demo") as measurement:
        container = Path(measurement.path).resolve()
        measurement.put_table(
            "search/bursts",
            {"photons": [60.0, 70.0]},
            artifact_kind="burst_table",
            operation_type="burst_selection",
            row_grain="burst",
            derived_from=measurement.instrument_uid,
        )
    seen = []
    monkeypatch.setattr(
        workspace_input, "register_result", lambda address, **kw: seen.append((address, kw))
    )
    model = SimpleNamespace(
        files=[container], container_dirs=lambda: {str(container): str(tmp_path / "project")}
    )
    register_runs(model, {str(container): "photons-uid"})
    [(address, kw)] = seen
    assert address == f"{container}/search"
    assert kw == {"kind": "bursts", "result_of": "photons-uid"}


def test_settings_survive_a_restart(files):
    from chisurf.plugins.burst.burst_selection.gui.native import create_app

    window = create_app(restore=False)
    window.model.hist_bins = 23
    window.model.dt_max = 0.2
    window.close()  # remembers
    again = create_app()
    try:
        assert again.model.hist_bins == 23 and again.model.dt_max == 0.2
        assert np.isclose(
            again.model.analysis_settings().photon_filter.delta_macro_time_filter.dT_max, 0.2
        )
    finally:
        again.close()
