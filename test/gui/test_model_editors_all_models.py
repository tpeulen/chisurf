"""The editor of every catalogued model, in the main window: unfolded, pressed, and fitted.

``test_fit_window_pages_all_models.py`` draws the plots of each model; the *Analysis* dock beside
them, where a user adds a lifetime, picks an IRF or links a distance, was opened for a few models
only. Slow: a producer and a window per model.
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


def _run(module: str, arguments: list, environment: dict, timeout: float):
    return subprocess.run(
        [sys.executable, "-m", module, *map(str, arguments)],
        cwd=ROOT,
        env=environment,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


@pytest.mark.slow
@pytest.mark.parametrize(
    "case", range(len(CATALOGUE)), ids=[e["configured_path"].split(".")[-1] for e in CATALOGUE]
)
def test_every_control_of_the_editor_works(case, tmp_path):
    environment = dict(
        os.environ,
        MPLBACKEND="Agg",
        IMP_BFF_GPU="off",
        HOME=str(tmp_path / "home"),
        CHISURF_SETTINGS_DIR=str(tmp_path / "settings"),
        CHISURF_PROJECT_TEMP_DIR=str(tmp_path / "projects"),
        MMFDB_SETTINGS_DIR=str(tmp_path / "mmfdb"),
    )
    (tmp_path / "home").mkdir()
    produced = _run(
        "test.project.scientific_catalogue_probe",
        ["--case", case, tmp_path],
        environment,
        240,
    )
    # The producer also reopens the project in a fresh process, within a minute: that is
    # test_all_model_catalogue_roundtrip's subject, here only the project is needed.
    project = tmp_path / "science-0.cs.pto"
    assert project.exists(), produced.stdout + produced.stderr
    out = Path(os.environ.get("CHISURF_MODEL_EDITORS_DIR") or tmp_path)
    out.mkdir(parents=True, exist_ok=True)
    probed = _run("test.gui.model_editor_probe", [tmp_path, out, case], environment, 900)
    report_path = out / f"{case}.json"
    assert report_path.exists(), probed.stdout[-2000:] + probed.stderr[-4000:]
    report = json.loads(report_path.read_text())
    assert not report["errors"], report["errors"][0]
    assert report["fits"], "no fit was opened"
    for fit in report["fits"]:
        assert fit["removed"] or report["refused"], f"{fit['label']}: Remove fit did nothing"
        assert not fit["errors"], f"{fit['label']}: " + "\n".join(fit["errors"])
