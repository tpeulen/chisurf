"""Every fit-window page of every catalogued model is emtk, and so are its settings.

A fit window is one emtk surface and its pages are not widgets; the *Plot settings*
dock shows the current page's settings. This sweep restores the real science of all
catalogued models, builds each fit's emtk fit window (no Qt), visits every page, and fails
on a page object that is a Qt widget, a page that declares nothing to draw, a page that
raises while reading the fit or drawing, settings that raise while drawn, a page whose
plots never reach the right-click menu, and Qt being imported at all.

Slow (a producer and a GUI child per model): runs with ``--run-slow``.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CATALOGUE = json.loads((ROOT / "test/project/fixtures/scientific_model_catalogue.json").read_text())


def _run(command, environment, timeout):
    return subprocess.run(
        command, cwd=ROOT, env=environment, capture_output=True, text=True, timeout=timeout
    )


@pytest.mark.slow
@pytest.mark.parametrize(
    "case", range(len(CATALOGUE)), ids=[e["configured_path"] for e in CATALOGUE]
)
def test_every_page_draws_in_emtk(case, tmp_path):
    environment = dict(
        os.environ,
        QT_QPA_PLATFORM="offscreen",
        MPLBACKEND="Agg",
        IMP_BFF_GPU="off",
        CHISURF_SETTINGS_DIR=str(tmp_path / "settings"),
        MMFDB_SETTINGS_DIR=str(tmp_path / "mmfdb"),
    )
    produced = _run(
        [
            sys.executable,
            "-m",
            "test.project.scientific_catalogue_probe",
            "--case",
            str(case),
            str(tmp_path),
        ],
        environment,
        120,
    )
    assert produced.returncode == 0, produced.stdout + produced.stderr
    environment.update(
        CHISURF_SETTINGS_DIR=str(tmp_path / "gui-settings"),
        MMFDB_SETTINGS_DIR=str(tmp_path / "gui-mmfdb"),
    )
    probed = _run(
        [
            sys.executable,
            "-m",
            "test.gui.fit_window_page_probe",
            str(tmp_path),
            str(tmp_path),
            str(case),
        ],
        environment,
        180,
    )
    report_path = tmp_path / f"{case}.json"
    assert report_path.exists(), probed.stdout[-2000:] + probed.stderr[-4000:]
    report = json.loads(report_path.read_text())
    assert not report["errors"], report["errors"][0] + probed.stderr[-2000:]
    assert report["pages"], "no fit-window pages were opened"
    assert report.get("qt_loaded") == [], f"Qt was imported: {report.get('qt_loaded')}"
    for page in report["pages"]:
        title = f"{page.get('title')} ({page.get('plot_class')})"
        assert "error" not in page, page["error"]
        assert not page["is_widget"], f"{title} is a Qt widget"
        assert page["missing"] == [], f"{title}: {page['missing']}"
        assert "update_error" not in page, f"{title}: {page['update_error']}"
        assert "draw_error" not in page, f"{title}: {page['draw_error']}"
        assert page["settings_error"] is None, f"{title}: {page['settings_error']}"
        if page["menu_plots"]:
            assert page["menu_plots_drawn"], f"{title}: no plot reached the right-click menu"
