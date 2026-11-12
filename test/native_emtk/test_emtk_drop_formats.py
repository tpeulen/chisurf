"""Drops go through the formats plugin (its ``drop`` entrypoint). A file whose format cannot be told
opens the curve dock (a setup file dropped with it is the setup); so does a curve without setup
channels dropped on a tool that takes only curve sets; the curve set written there is dropped in
turn. What ChiSurf reads goes on to the data list unchanged."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from emtk.app import ImApp
from emtk.testing_realistic import RealisticDriver

pytest.importorskip("mmfdb")

from chisurf.emtk.main_app import EmtkShellApp  # noqa: E402

FORMATS = Path(__file__).resolve().parents[2] / "chisurf" / "plugins" / "core" / "formats"
INFO = ("\toutput setup\tTAC cal.:\t64.00000000E-3\n\toutput setup\tgreen ch#.[0]:\t1\n"
        "\toutput setup\tgreen ch#.[1]:\t0\n")
CATALOG = {
    "formats": json.loads((FORMATS / "manifest.json").read_text(encoding="utf-8")),
    "sets_only": {"display_name": "Tools:Fit:Sets only", "entrypoints": {"emtk": "x:y"},
                  "accepts": [{"name": "sets", "required": ["sets"], "receive": "x:y",
                               "from_workspace": {"kinds": ["curve_set"], "key": "sets"}}]},
    "any_decay": {"display_name": "Tools:Fit:Any decay", "entrypoints": {"emtk": "x:y"},
                  "accepts": [{"name": "decays", "required": ["decays"], "receive": "x:y",
                               "from_workspace": {"kinds": ["decay"], "key": "decays"}}]},
}


@pytest.fixture
def shell(tmp_path, monkeypatch):
    monkeypatch.setenv("CHISURF_SETTINGS_DIR", str(tmp_path / "settings"))
    from chisurf.emtk import i18n
    from chisurf.plugins.core.formats.gui.app import create_app

    i18n.install("en")
    app = EmtkShellApp(CATALOG, loader=lambda pid: create_app() if pid == "formats" else ImApp(lambda: None))
    dropped: list = []
    monkeypatch.setattr(app.data, "drop", lambda paths: dropped.append(list(paths)) or True)
    app.dropped = dropped
    return app


def _settle(shell, driver, ready=lambda: True):
    import time

    end = time.monotonic() + 60
    while time.monotonic() < end:
        if all(h.build is None for h in shell.hosted.values()) and ready():
            break
        driver.frame(1)
        time.sleep(0.01)
    driver.frame(2)


def _formats(shell):
    for h in shell.hosted.values():
        if h.entry.plugin_id == "formats":
            return h.app
    return None


def test_the_drop_is_sorted_by_the_formats_plugin(shell, tmp_path):
    paired, odd, info = tmp_path / "D0_1-0.dat", tmp_path / "odd.txt", tmp_path / "info.txt"
    np.savetxt(paired, np.random.default_rng(0).poisson(30, 1024))
    odd.write_text("counts\n" + "\n".join(str(v) for v in (5, -1, 3, 2, 8, 1, 0, 4, 9, 2)))
    info.write_text(INFO, encoding="latin-1")
    ready, unmapped, setups, sorter = shell._sort_drop([str(paired), str(odd), str(info)], "any_decay")
    assert (ready, unmapped, setups, sorter) == ([str(paired)], [str(odd)], [str(info)], "formats")
    ready, unmapped, _s, _ = shell._sort_drop([str(paired)], "sets_only")
    assert ready == [] and unmapped == [str(paired)]


def test_an_unclear_file_opens_the_curve_dock_and_the_written_set_is_dropped_in(shell, tmp_path):
    driver = RealisticDriver(shell, (1300, 900), real_painter=False)
    driver.frame(3)
    paired, info = tmp_path / "D0_1-0.dat", tmp_path / "info.txt"
    np.savetxt(paired, np.random.default_rng(0).poisson(30, 1024))
    info.write_text(INFO, encoding="latin-1")
    assert shell._map_dropped("formats", [str(paired)], [str(info)], "any_decay")
    _settle(shell, driver, lambda: _formats(shell) is not None and bool(_formats(shell).curves.rows))
    m = _formats(shell).curves
    assert m.setup["detectors"]["G|G"]["chs"] == [1, 0] and len(m.rows) == 1
    m.layout, m.dx = "halves", 0.064
    m.recut()
    m.edited(m.rows[0], "channel", "G|G/1")
    m.edited(m.rows[1], "channel", "G|G/0")
    m.output_path = str(tmp_path / "d0.curves.pto")
    assert m.write() is not None
    assert shell.dropped == [[str(tmp_path / "d0.curves.pto")]]


def _real_experiments():
    import chisurf
    from chisurf.core.experiments.bootstrap import ensure_experiments_registered

    ensure_experiments_registered()
    return dict(chisurf.experiment)


def test_an_unclear_file_gets_a_modal_settings_window_that_remembers(shell, tmp_path, monkeypatch):
    experiments = _real_experiments()
    loads: list = []
    monkeypatch.setattr(shell.data, "experiments", lambda: experiments)
    monkeypatch.setattr(shell.data, "load", lambda reader, path: loads.append((reader.name, path, reader.dt, reader.is_vv_vh)) or True)
    driver = RealisticDriver(shell, (1300, 900), real_painter=False)
    driver.frame(3)
    first, second = tmp_path / "a.odd", tmp_path / "b.odd"
    for f in (first, second):
        f.write_text("counts\n" + "\n".join(str(v) for v in (5, -1, 3, 2, 8, 1, 0, 4, 9, 2)))
    assert shell.on_files_dropped([str(first), str(second)])
    window = shell._drop_settings
    assert window.modal and window.path == str(first) and window.queue == [str(second)]
    driver.frame(2)
    assert window.window.modal and window.window.open          # drawn as a modal (washed, blurred)
    assert shell._plugin_at(650, 450) is None                  # nothing behind it takes input
    window.experiment, window.reader_name = "TCSPC", "TXT/CSV"
    reader = window.reader()
    reader.dt, reader.is_vv_vh = 0.032, True                   # the user sets the form once
    assert window.load()
    assert loads == [("TXT/CSV", str(first), 0.032, True)]
    assert window.path == str(second)                          # the next file, filled in
    assert (window.experiment, window.reader_name) == ("TCSPC", "TXT/CSV")
    reader.dt, reader.is_vv_vh = 1.0, False                    # (a fresh session's reader)
    window._build(__import__("chisurf.plugins.core.formats.gui.drop_dialog", fromlist=["x"]).load_memory()[".odd"]["values"])
    driver.frame(2)
    assert window.load()                                       # one click
    assert loads[-1] == ("TXT/CSV", str(second), 0.032, True)
    assert not window.modal


def test_pda_from_a_photon_stream_in_the_list_is_read_as_and_remembered(shell, tmp_path, monkeypatch):
    experiments = _real_experiments()
    loads: list = []
    monkeypatch.setattr(shell.data, "experiments", lambda: experiments)
    monkeypatch.setattr(shell.data, "load", lambda reader, path: loads.append(
        (reader.name, path, reader.minimum_number_of_photons, reader.maximum_number_of_photons)) or True)
    driver = RealisticDriver(shell, (1300, 900), real_painter=False)
    driver.frame(3)
    streams = [tmp_path / "m000.ptu", tmp_path / "m001.ptu"]
    datasets = shell.data.datasets

    def read_as_pda(path):
        datasets.selection = [{"uid": path.stem, "kind": "photons", "address": str(path)}]
        items = datasets.read_as_items()
        labels = [i["label"] for i in items]
        assert "PDA · PTU/HT3/SPC" in labels and "TCSPC · TTTR-file" in labels
        next(i for i in items if i["label"] == "PDA · PTU/HT3/SPC")["call"](None)
        return shell._drop_settings

    window = read_as_pda(streams[0])
    assert window.modal and (window.experiment, window.reader_name) == ("PDA", "PTU/HT3/SPC")
    assert set(window.experiment_names()) == {"PDA", "TCSPC", "PCH", "Image correlation"}
    driver.frame(2)
    reader = window.reader()
    reader.minimum_number_of_photons, reader.maximum_number_of_photons = 20, 300
    assert window.load() and not window.modal
    reader.minimum_number_of_photons, reader.maximum_number_of_photons = 5, 500    # a fresh reader
    window = read_as_pda(streams[1])
    assert (window.reader().minimum_number_of_photons, window.reader().maximum_number_of_photons) == (20, 300)
    assert window.load()
    assert loads == [("PTU/HT3/SPC", str(streams[0]), 20, 300), ("PTU/HT3/SPC", str(streams[1]), 20, 300)]
    datasets.selection = [{"uid": "x", "kind": "decay", "address": "@x"}]
    assert datasets.read_as_items() == []                     # no reader takes a decay as input


def test_pda_reads_a_burst_run_selected_in_the_list(shell, tmp_path_factory, monkeypatch):
    """A burst run of a container (real BH data) offers PDA under Read as…, and the window reads it
    through the real PDA reader: the histogram holds the run's bursts."""
    from test.experiments.test_pda_containers import SPC, make_measurement

    if not SPC.is_file():
        pytest.skip("BH SPC-132 fixture absent")
    pto, run, _bur, _vendor = make_measurement(tmp_path_factory.mktemp("pda"))
    experiments = _real_experiments()
    histograms: list = []

    def load(reader, path):
        reader.channels, reader.micro_time_ranges, reader.reading_routine = ([0, 8], [1, 9]), [(0, 4095)], "SPC-130"
        histograms.append(np.asarray(reader.read(path)[0].pda["s1s2"]))
        return True

    monkeypatch.setattr(shell.data, "experiments", lambda: experiments)
    monkeypatch.setattr(shell.data, "load", load)
    datasets = shell.data.datasets
    datasets.selection = [{"uid": "run", "kind": "bursts", "address": f"{pto}/{run}"}]
    items = datasets.read_as_items()
    assert [i["label"] for i in items] == ["PDA · PTU/HT3/SPC"]
    items[0]["call"](None)
    assert shell._drop_settings.load()
    assert len(histograms) == 1 and histograms[0].sum() > 0

