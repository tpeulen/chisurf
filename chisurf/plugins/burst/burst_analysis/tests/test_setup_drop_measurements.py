"""Measurement drops on setup feed the next workflow step."""

from types import SimpleNamespace

from chisurf.plugins.burst.burst_analysis.gui.setup_selection_app import BurstSetupSelectionApp


def test_setup_drop_queues_all_measurements_and_previews_first(tmp_path):
    paths = [tmp_path / "a.ptu", tmp_path / "b.ptu"]
    for path in paths:
        path.touch()
    received, previews = [], []
    app = BurstSetupSelectionApp.__new__(BurstSetupSelectionApp)
    app.on_photons_dropped = lambda values: received.extend(values)
    app.page = SimpleNamespace(files_dropped=lambda values: previews.extend(values) or True)
    assert app.files_dropped(paths)
    assert received == paths
    assert previews == [str(paths[0])]


def test_setup_drop_retains_setup_loading(tmp_path):
    path = tmp_path / "setup.json"
    path.touch()
    previews = []
    app = BurstSetupSelectionApp.__new__(BurstSetupSelectionApp)
    app.on_photons_dropped = lambda values: None
    app.page = SimpleNamespace(files_dropped=lambda values: previews.extend(values) or True)
    assert app.files_dropped([path])
    assert previews == [path]
