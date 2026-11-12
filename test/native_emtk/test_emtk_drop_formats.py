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


def _settle(shell, driver):
    for _ in range(300):
        if all(h.build is None for h in shell.hosted.values()):
            break
        driver.frame(1)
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
    _settle(shell, driver)
    m = _formats(shell).curves
    assert m.setup["detectors"]["G|G"]["chs"] == [1, 0] and len(m.rows) == 1
    m.layout, m.dx = "halves", 0.064
    m.recut()
    m.edited(m.rows[0], "channel", "G|G/1")
    m.edited(m.rows[1], "channel", "G|G/0")
    m.output_path = str(tmp_path / "d0.curves.pto")
    assert m.write() is not None
    assert shell.dropped == [[str(tmp_path / "d0.curves.pto")]]
