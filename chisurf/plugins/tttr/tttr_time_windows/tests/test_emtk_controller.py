"""Standalone EMTK controller behavior, with Qt imports forbidden."""

import subprocess
import sys
from types import SimpleNamespace


def test_factories_do_not_import_qt():
    script = """
import sys
class BlockQt:
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'qtpy','PyQt5','PyQt6','PySide2','PySide6'}:
            raise AssertionError('Qt imported: ' + fullname)
sys.meta_path.insert(0, BlockQt())
from chisurf.plugins.tttr.tttr_time_windows.gui.controller import create_app
from chisurf.plugins.tttr.tttr_splitter.gui.controller import create_app as splitter
from types import SimpleNamespace
for app in (create_app(), splitter()):  # the input is the workspace: no picker, no file dialog
    assert not hasattr(app.tool, 'dataset_picker')
    assert not hasattr(app, 'files_dropped')
"""
    result = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_time_window_processing_preserves_backend_inputs(tmp_path):
    from chisurf.plugins.tttr.tttr_time_windows.gui.controller import TimeWindowController

    captured = {}

    def analyze(files, **kwargs):
        captured.update(files=files, **kwargs)
        return dict(
            files=[str(f) for f in files],
            output_paths={},
            n_windows={str(files[0]): 2},
            metadata={"total_windows": 2, "output_dir": str(tmp_path)},
        )

    client = SimpleNamespace(load_preview=lambda *a: {}, analyze_files=analyze)
    tool = TimeWindowController(client=client)
    tool.add_paths(["/data/a.ptu", "/data/no.txt", "/data/a.ptu"])
    tool.job.future.result(timeout=5)
    tool.job.poll()
    tool.time_window_ms = 12.5
    tool._process_all()
    tool.job.future.result(timeout=5)
    tool.job.poll()
    assert len(captured["files"]) == 1
    assert captured["time_window_ms"] == 12.5
    assert captured["output_dir"] is None
    assert tool.output_dir_text == str(tmp_path)
    assert tool._last_result.metadata["total_windows"] == 2


def test_a_file_chosen_while_a_preview_loads_is_previewed_next(tmp_path):
    """Handing over a second file at once showed the first one: the choice was dropped."""
    from threading import Event

    from emtk.testing import RecordingPainter

    from chisurf.plugins.tttr.tttr_time_windows.gui.controller import (
        TimeWindowController,
        receive_files,
    )

    files = [tmp_path / "a.ptu", tmp_path / "b.ptu"]
    for path in files:
        path.write_bytes(b"")
    release, loaded = Event(), []

    def load(path, duration):
        assert release.wait(20)
        loaded.append((path.name, duration))
        return {"counts": [1, 2], "time_axis": [0.0, 1.0]}

    tool = TimeWindowController(client=SimpleNamespace(load_preview=load))
    try:
        receive_files(tool.app, {"files": [str(files[0])]})
        receive_files(tool.app, {"files": [str(files[1])], "window_ms": 20.0})
        assert tool.app.time_window_gui.preview_index == 1
        release.set()
        for _ in range(4):
            if tool.job.running:
                tool.job.future.result(timeout=20)
            tool.app.draw(RecordingPainter(), 0, 0, 900, 700)
        assert loaded == [("a.ptu", 10.0), ("b.ptu", 20.0)]  # and nothing is loaded again
        assert tool.message == "Preview: b.ptu" and tool.preview_data["time_window_ms"] == 20.0
    finally:
        release.set()
        tool.job.close()


def test_splitter_error_does_not_claim_complete(monkeypatch):
    from chisurf.plugins.tttr.tttr_splitter.gui.controller import SplitterController

    tool = SplitterController()
    monkeypatch.setattr(tool._model, "can_split", lambda: None)

    def fail(**kwargs):
        kwargs["progress_cb"](25)
        raise RuntimeError("disk full")

    monkeypatch.setattr(tool._model, "do_split", fail)
    tool._run()
    try:
        tool.job.future.result(timeout=5)
    except RuntimeError:
        pass
    tool.job.poll()
    assert not tool.run_running
    assert tool.run_progress == 25
    assert "disk full" in tool.message


def test_pure_apps_render_with_file_choosers():
    # photon_table is covered by its own suite: its controller module was removed by its
    # emtk port (the app owns the model now).
    from emtk.testing import RecordingPainter

    from chisurf.plugins.tttr.tttr_splitter.gui.controller import create_app as splitter
    from chisurf.plugins.tttr.tttr_time_windows.gui.controller import create_app

    for factory, picker in (
        (create_app, "_choose_dir"),
        (splitter, "_browse_output"),
    ):
        app = factory()
        getattr(app.tool, picker)()
        painter = RecordingPainter()
        app.draw(painter, 0, 0, 1000, 700)
        assert len(painter.strings) > 5
        assert app.tool.dialog is not None


def test_jobs_guard_busy_snapshot_settings_and_stop():
    from pathlib import Path
    from threading import Event

    from chisurf.plugins.tttr.tttr_time_windows.gui.controller import TimeWindowController

    entered, release = Event(), Event()
    captured = {}

    def analyze(files, **kwargs):
        captured.update(files=files, **kwargs)
        entered.set()
        assert release.wait(5)
        return dict(files=[str(f) for f in files], output_paths={}, n_windows={}, metadata={})

    tool = TimeWindowController(client=SimpleNamespace(analyze_files=analyze))
    tool._file_paths = [Path("/data/a.ptu")]
    tool._process_all()
    assert entered.wait(5)
    future = tool.job.future
    tool._file_paths.append(Path("/data/b.ptu"))
    tool.time_window_ms = 100
    tool._process_all()
    assert tool.job.future is future
    assert len(captured["files"]) == 1
    assert captured["time_window_ms"] == 10
    tool.job.stop()
    release.set()
    future.result(timeout=5)
    tool.job.poll()
    assert tool._last_result is None
    assert not tool.job.running
    tool.job.close()


def test_splitter_snapshot_and_cooperative_stop(monkeypatch):
    from threading import Event

    from chisurf.plugins.tttr.tttr_splitter.gui.controller import SplitterController
    from chisurf.plugins.tttr.tttr_splitter.gui.view_model import SplitterViewModel

    entered, release = Event(), Event()
    captured = {}
    monkeypatch.setattr(SplitterViewModel, "can_split", lambda self: None)

    def split(self, progress_cb):
        captured["size"] = self.photons_per_file_k
        entered.set()
        assert release.wait(5)
        progress_cb(50)
        return "/output"

    monkeypatch.setattr(SplitterViewModel, "do_split", split)
    tool = SplitterController()
    tool._run()
    assert entered.wait(5)
    tool._model.photons_per_file_k = 900
    tool._run()
    assert captured["size"] == 300
    tool.job.stop()
    release.set()
    try:
        tool.job.future.result(timeout=5)
    except RuntimeError:
        pass
    tool.job.poll()
    assert "stopped between chunks" in tool.message
    assert tool.run_progress != 100
    tool.job.close()
