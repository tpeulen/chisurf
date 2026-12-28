"""The native FCS entry points host the real workflow and navigation."""

import pytest

from chisurf.plugins.emtk_layout import action_caption, help_close_caption


def test_fcs_workflow_is_one_native_surface_and_closes_once(monkeypatch):
    """The FCS entry keeps the actual app and its scientific context, and closes its children once."""
    from chisurf.plugins.fcs.fcs_correlator.gui.app import FcsHubApp
    from chisurf.plugins.fcs.fcs_correlator.gui.app import make_app as correlator

    app = correlator()
    assert isinstance(app, FcsHubApp)
    assert app.workflow.context is not None
    roles = [panel["role"] for panel in app.tools]
    assert roles == ["channel_def", "files", "filter", "correlator", "merger"]
    try:
        app.select("unknown")
    except ValueError:
        pass
    else:
        raise AssertionError("an unknown role must be refused")
    calls = []
    close = app.close
    monkeypatch.setattr(app, "close", lambda: (calls.append("close"), close()))
    app.close()
    assert calls == ["close"]
    assert app.children == {}


def test_burst_app_closure_cancels_real_queued_work_once(monkeypatch):
    """The native burst-FCS app closes its owned executor once, even on repeated close."""
    from concurrent.futures import CancelledError
    from threading import Event

    from chisurf.plugins.burst.burst_fcs_correlator.gui.app import create_app

    app = create_app()
    started, release = Event(), Event()
    ctrl = app.controller

    def in_flight():
        started.set()
        release.wait(timeout=5)
        ctrl.check_cancel()

    running = ctrl._executor.submit(in_flight)
    assert started.wait(timeout=2)
    queued = ctrl._executor.submit(lambda: "must never run")
    ctrl._future, ctrl.running = queued, True
    try:
        app.close()
        app.close()
        assert queued.cancelled() and ctrl._cancel.is_set()
    finally:
        release.set()
    with pytest.raises(CancelledError):
        running.result(timeout=5)


def test_native_correlator_host_correlates_a_real_measurement(tmp_path):
    """The hub's correlator splits the photons in two and correlates each half as tttrlib does.

    The oracle is the input file: each chunk's photon counts per channel group are counted here,
    and each chunk is correlated here through ``tttrlib.Correlator`` selecting the channels itself.
    """
    import shutil
    from pathlib import Path

    import numpy as np
    from emtk.testing import RecordingPainter

    from chisurf.plugins.fcs.fcs_correlator.gui.app import make_app

    root = Path(__file__).resolve().parents[2]
    source = tmp_path / "BH_SPC132.spc"
    shutil.copy2(root / "test/data/tttr/BH/132/BH_SPC132.spc", source)
    app = make_app()
    try:
        app.files_step.add_paths([str(source)])
        app.select("correlator")
        app.draw(RecordingPainter(), 0, 0, 1200, 800)
        assert app.selected == "correlator"
        model = app.correlator_model
        model.channel_a, model.channel_b, model.n_splits = "0,1", "8,9", 2
        assert len(model._tttr) == 183657
        model.correlate_data()
        import tttrlib

        assert len(model._correlations) == 2
        tttr = tttrlib.TTTR(str(source))
        size = len(tttr)  # odd: the last photon belongs to the second half
        settings = {"n_bins": 9, "n_casc": 20, "make_fine": False, "method": "laurence"}
        for index, measured in enumerate(model._correlations):
            chunk = tttr[index * size // 2 : (index + 1) * size // 2]
            routing = np.asarray(chunk.routing_channels)
            for side, channels in (("channel_a", [0, 1]), ("channel_b", [8, 9])):
                assert measured[side]["channels"] == channels
                assert measured[side]["counts"] == np.isin(routing, channels).sum()
            assert measured["correlation_settings"] == settings
            dt = chunk.header.macro_time_resolution * 1000.0  # ms
            t = np.asarray(chunk.macro_times, dtype=float)
            duration = (np.percentile(t, 99.9) - np.percentile(t, 0.1)) * dt
            assert measured["duration"] == pytest.approx(duration / 1000.0)
            reference = tttrlib.Correlator(
                channels=([0, 1], [8, 9]), tttr=chunk, n_bins=9, n_casc=20, method="laurence"
            )
            # given the TTTR, tttrlib's lags are in s. laurence counts the photon pairs between two
            # lags, so a value belongs to the middle of its bin and the last lag opens none
            edges = np.asarray(reference.x_axis) * 1000.0
            x = 0.5 * (edges[:-1] + edges[1:] - dt)
            y = np.asarray(reference.correlation, dtype=float)[:-1]
            y[x > duration] = 1.0  # lags past the chunk's span are flattened to G = 1
            np.testing.assert_allclose(measured["x"], x)
            # Weights on the whole stream vs. the channels selected by tttrlib: the two paths
            # normalise by marginally different spans (1e-4 relative at short lags, a few 1e-3 at
            # lags near the chunk's span, where few photon pairs remain).
            np.testing.assert_allclose(measured["y"], y, rtol=5e-3)
    finally:
        app.close()


@pytest.mark.parametrize("width", [800, 1200])
def test_burst_resize_keeps_actual_radio_and_distribution_inside_canvas(width):
    """Live resizing retires clipped radios and plot axes without painting hidden controls."""
    from emtk import implot
    from emtk.testing import Driver

    from chisurf.plugins.burst.burst_fcs_correlator.gui.app import create_app

    app = create_app()
    try:
        driver = Driver(app, size=(1200, 800))
        app.select_tab("Settings")
        driver.draw(2)
        driver.draw(2, size=(width, 600))
        x, y, w, h = driver.rect("fit_mode.2")
        assert x >= 0 and x + w <= width and 0 <= y < y + h <= 600
        plot = implot.gp.last_plot
        assert plot.title is None
        assert 0 <= plot.frame_rect[0] < plot.frame_rect[2] <= width
        assert 0 <= plot.frame_rect[1] < plot.frame_rect[3] <= 600
        driver.click("fit_mode.2")
        assert app.controller._model.fit_mode == "maxent"
    finally:
        app.close()


def test_actual_native_fcs_factory_help_and_guide_buttons_are_bound(tmp_path, monkeypatch):
    """Visible native hub actions open real help and advance a tour through its real Example target."""
    from emtk.testing import Driver

    from chisurf.plugins.fcs.fcs_correlator.gui.app import make_app as correlator

    monkeypatch.setenv("CHISURF_SETTINGS_DIR", str(tmp_path / "settings"))
    monkeypatch.setenv("MMFDB_SETTINGS_DIR", str(tmp_path / "mmfdb"))
    monkeypatch.setenv("MMFDB_DATABASE_PATH", str(tmp_path / "mmfdb.sqlite"))
    monkeypatch.setenv("MMFDB_OBJECT_STORE_ROOT", str(tmp_path / "objects"))
    app = correlator()
    driver = Driver(app, size=(1200, 800))
    try:
        driver.draw(3)
        assert {"help", "guide"} <= set(driver.ids())
        driver.click("help")
        painter = driver.draw(3)
        visible = {call[6] for call in painter.calls if call[0] == "text"}
        # emtk 9753aeb: the help window closes via its DialogWindow header glyph,
        # the "✕  Close" content button is gone (help_close_caption documents this).
        assert app.help.open and help_close_caption() in visible
        assert any("correl" in text.casefold() for text in visible)
        driver.click(help_close_caption())
        assert not app.help.open
        driver.click("guide")
        painter = driver.draw(3)
        visible = {call[6] for call in painter.calls if call[0] == "text"}
        assert app.tour.active
        assert any(app.tour.steps[0]["title"] in text for text in visible)
        driver.click("Next ►")
        assert app.tour.step_idx == 1 and app.tour.awaiting
        driver.draw(3)
        target = app._target_rect("load_example")
        assert target is not None
        driver.click(target)
        assert app.files_step.checked_files
        assert not app.tour.awaiting
    finally:
        app.close()
