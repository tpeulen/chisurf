"""Real TTTR conversion, provenance, native actions and lifecycle."""

import numpy as np
import pytest
from emtk.testing import RecordingPainter

from ..gui.app import create_app
from .test_container import INTERVALS, SPC


def selection(tmp_path):
    (tmp_path / "m000.spc").write_bytes(SPC.read_bytes())
    path = tmp_path / "m000.bid"
    np.savetxt(path, INTERVALS, fmt="%d")
    return path


def test_native_conversion_outputs_and_original_provenance(tmp_path, caplog):
    """The container is the one output: original BID in, burst table out -- written into the
    photon stream's analysis container in the project, never beside the measurement."""
    from chisurf.core.datastore import row_count
    from chisurf.core.plugin.workspace_input import register_result
    from chisurf.core.project.analysis import container_dir
    from chisurf.plugins.burst.bid_to_analysis.gui.app import receive_photons
    from chisurf.plugins.core.formats.pto import Measurement
    from test.gui.burst_workspace import restore_workspace

    path = selection(tmp_path)
    photons = path.with_suffix(".spc")
    raw = photons.read_bytes()
    app = create_app()
    try:
        with restore_workspace() as held:
            stream = register_result(str(photons), kind="photons", name=photons.name)
            payload = {"files": [str(photons)], "datasets": [stream.unique_identifier]}
            receive_photons(app, payload)
            receive_photons(app, payload)  # the same stream twice is queued once
            assert len(app.rows) == 1 and app.rows[0]["bid"] == str(path)
            app.process()
            app.future.result(timeout=30)
            app.poll()
            assert app.rows[0]["status"] == "Done"
            container = container_dir(stream.unique_identifier) / "m000.pto"
            with Measurement.open(container) as measurement:
                assert row_count(measurement.get_store("bursts")) == len(INTERVALS)
                assert measurement.get_blob("m000.bid") == path.read_bytes()
                assert measurement.parents(measurement._resolve("bursts")) == [
                    measurement._resolve("m000.bid")
                ]
            runs = [d for d in held if getattr(d, "data_kind", "") == "bursts"]
            assert [r.result_of for r in runs] == [stream.unique_identifier]  # its child row
            assert not path.with_suffix(".pto").exists()  # nothing beside the measurement
            assert not (tmp_path / "m000").exists()
            del held
        assert photons.read_bytes() == raw
        for width, height in ((1200, 800), (800, 600)):
            app.draw(RecordingPainter(), 0, 0, width, height)
        assert not [record for record in caplog.records if record.levelno >= 40]
    finally:
        app.close()


def test_native_errors_dialogs_preferences_and_help(tmp_path):
    path = tmp_path / "missing.bid"
    np.savetxt(path, INTERVALS, fmt="%d")
    app = create_app()
    try:
        app.add_files([tmp_path])
        assert app.rows[0]["status"] == "Missing TTTR"
        app.process()
        app.future.result(timeout=10)
        app.poll()
        assert app.rows[0]["status"].startswith("Error:")
        # The input comes from the workspace: no file, folder or output dialog, no drop hook.
        assert not any(hasattr(app, n) for n in ("browse", "on_paths_dropped", "dialog"))
        app.setup.model.data["windows"] = {"prompt": [50, 500]}
        preferences = app.export_settings()
        assert preferences["channel_definition"]["windows"] == {"prompt": [50, 500]}
        restored = create_app()
        try:
            restored.restore_settings(preferences)
            assert restored.export_settings() == preferences
        finally:
            restored.close()
        app.io.wall_clock = False
        app.io.delta_time = 0.01
        for _ in range(2):  # a message that wraps moves what is below it one frame later
            painter = RecordingPainter()
            app.draw(painter, 0, 0, 800, 600)
        button = next(text for text in painter.texts if text[5] == "Process")
        app.hover(button[0] + button[2] / 2, button[1] + button[3] / 2)
        hovered = RecordingPainter()
        app.draw(hovered, 0, 0, 800, 600)
        app.io.delta_time = 0.6
        app.draw(hovered, 0, 0, 800, 600)
        assert "Convert each selection" in " ".join(hovered.strings)
        app.clear()
        assert not app.rows and not app.messages
    finally:
        app.close()


def test_one_list_and_a_batch_from_a_script(tmp_path):
    """The container is all that is written, beside the measurement or in the given folder."""
    from chisurf.core.datastore import row_count
    from chisurf.plugins.core.formats.pto import Measurement

    from .. import convert_bid_file, convert_many

    path = selection(tmp_path)
    into = tmp_path / "project"
    into.mkdir()
    assert convert_many([tmp_path / "none.bid", path], container_dir=into) == [into / "m000.pto"]
    before = {p.name for p in tmp_path.iterdir()}
    container = convert_bid_file(path)
    assert container == path.with_suffix(".pto")
    assert {p.name for p in tmp_path.iterdir()} - before == {"m000.pto"}
    with Measurement.open(container) as measurement:
        assert row_count(measurement.get_store("bursts")) == len(INTERVALS)
    # The photon file named wins over the container that is beside the list by then.
    second = convert_bid_file(path, tttr_path=path.with_suffix(".spc"), container_dir=into)
    assert second == into / "m000.pto"


def test_a_list_without_a_burst_of_the_measurement_is_refused(tmp_path):
    from .. import convert_bid_file

    path = selection(tmp_path)
    np.savetxt(path, np.array([[500, 400]]), fmt="%d")
    with pytest.raises(ValueError, match="m000.bid holds no burst of m000.spc"):
        convert_bid_file(path)
    assert not path.with_suffix(".pto").exists()


def test_cancel_finishes_current_conversion_and_skips_remaining(tmp_path, monkeypatch):
    import threading

    from ..gui import app as module

    path = selection(tmp_path)
    second = tmp_path / "m000_second.bid"
    second.write_bytes(path.read_bytes())
    ready, release = threading.Event(), threading.Event()
    original = module.convert_bid_file

    def convert(*args, **kwargs):
        ready.set()
        assert release.wait(5)
        return original(*args, **kwargs)

    monkeypatch.setattr(module, "convert_bid_file", convert)
    app = create_app()
    try:
        app.add_files([path, second])
        app.process()
        assert ready.wait(5)
        app.cancel.set()
        release.set()
        app.future.result(timeout=20)
        app.poll()
        assert [row["status"] for row in app.rows] == ["Done", "Cancelled"]
    finally:
        release.set()
        app.close()


def test_real_populated_native_conversion_without_qt(tmp_path):
    import os
    import subprocess
    import sys
    import textwrap

    path = selection(tmp_path)
    script = textwrap.dedent("""
        import importlib.abc,sys
        class Block(importlib.abc.MetaPathFinder):
            def find_spec(self,fullname,path=None,target=None):
                if fullname.split('.')[0] in {'qtpy','PyQt5','PyQt6','PySide2','PySide6','pyqtgraph'}:raise ImportError(fullname)
        sys.meta_path.insert(0,Block())
        from chisurf.plugins.burst.bid_to_analysis.gui.app import create_app
        from emtk.testing import RecordingPainter
        app=create_app()
        try:
            app.add_files([sys.argv[1]]);app.process();app.future.result(timeout=20);app.poll()
            assert app.rows[0]['status']=='Done'
            for width,height in ((1200,800),(800,600)):
                painter=RecordingPainter();app.draw(painter,0,0,width,height)
                assert 'Done' in painter.strings
        finally:app.close()
    """)
    result = subprocess.run(
        [sys.executable, "-c", script, str(path)],
        capture_output=True,
        text=True,
        timeout=35,
        env=dict(
            os.environ,
            MPLCONFIGDIR="/private/tmp/chisurf-mpl",
            CHISURF_SETTINGS_DIR=str(tmp_path / "settings"),
        ),
    )
    assert result.returncode == 0, result.stdout + result.stderr


def _click(app, key, width=1200, height=800):
    """Show a frame, then press and release the real control registered under ``key``."""
    app.draw(RecordingPainter(), 0, 0, width, height)
    x, y, w, h = app.item_rects[key]
    app.press(x + w / 2, y + h / 2)
    app.draw(RecordingPainter(), 0, 0, width, height)
    app.release()
    app.draw(RecordingPainter(), 0, 0, width, height)


def test_tour_waits_for_real_example_and_process(tmp_path, monkeypatch):
    """The guide advances only when the user presses Load example, then Process."""
    from .. import demo

    monkeypatch.setattr(demo, "demo_folder", lambda: tmp_path / "demo")
    app = create_app()
    try:
        app.io.wall_clock = False
        app.io.delta_time = 0.01
        app.draw(RecordingPainter(), 0, 0, 1200, 800)
        app.start_guide()
        app.tour.next()
        app.draw(RecordingPainter(), 0, 0, 1200, 800)
        assert app.tour.awaiting and app.tour.step_idx == 1
        app.tour.next()
        assert app.tour.step_idx == 1, "Next must not skip an awaited step"
        _click(app, "process")  # greyed: nothing is queued
        assert app.future is None and app.status != "Done"
        _click(app, "load_example")
        assert [row["status"] for row in app.rows] == ["Ready"]
        painter = RecordingPainter()
        app.draw(painter, 0, 0, 1200, 800)
        shown = [str(entry[5]) for entry in painter.texts]
        assert not any(str(tmp_path) in text for text in shown), "names, not whole paths"
        assert not app.tour.awaiting
        app.tour.next()
        app.tour.next()
        assert app.tour.awaiting and app.tour.step_idx == 3
        _click(app, "process")
        if app.future is not None:
            app.future.result(timeout=60)
        app.draw(RecordingPainter(), 0, 0, 1200, 800)
        assert app.rows[0]["status"] == "Done" and not app.tour.awaiting
        assert "1/1" in app.status
    finally:
        app.close()


def test_import_records_original_window_width_and_gates(tmp_path):
    from chisurf.plugins.burst.bid_to_analysis import convert_bid_file
    from chisurf.plugins.core.formats.pto import Measurement

    path = selection(tmp_path)
    detectors = {"green": {"chs": [0, 8], "micro_time_ranges": [[100, 400]]}}
    windows = {"prompt": [50, 500]}
    convert_bid_file(path, detectors=detectors, windows=windows, micro_time_resolution_ps=8)
    with Measurement.open(path.with_suffix(".pto"), writable=False) as measurement:
        settings = measurement.provenance(measurement._resolve("bursts"))["settings"]
    assert settings["micro_time_windows"] == {
        "windows": {"prompt": [50, 500]},
        "gates": {"green": [[100, 400]]},
        "micro_time_resolution_ps": 8,
    }
    assert settings["detectors"] == detectors
