"""The exported images hold the photons of the file: each once, with or without gates and windows."""

from __future__ import annotations

import pathlib
import shutil

import numpy as np
import pytest
import tttrlib

from chisurf.plugins.tttr.tttr_image_browser.core import image

SCAN = pathlib.Path(__file__).resolve().parents[5] / "test/data/clsm/Leica_SP8.ptu"

SETUP = {
    # Two windows: a detector was once added up once per window.
    "windows": {"prompt": [0, 1000], "delayed": [1000, 4096]},
    "detectors": {
        "early": {"chs": [1], "micro_time_ranges": [[0, 1000]]},
        "late": {"chs": [1], "micro_time_ranges": [[1000, 4096]]},
        "both": {"chs": [1], "micro_time_ranges": [[0, 1000], [1000, 4096]]},
        "all_times": {"chs": [1], "micro_time_ranges": []},
    },
}


@pytest.fixture(scope="module")
def scan(tmp_path_factory):
    path = tmp_path_factory.mktemp("scan") / SCAN.name
    shutil.copy2(SCAN, path)
    return path


def test_the_exported_counts_are_the_photons_of_the_file(scan, tmp_path):
    from chisurf.plugins.core.formats.image import imread

    result = image.save_tiff_stacks([str(scan)], str(tmp_path), SETUP)
    counts = {
        name: int(np.sum(imread(str(tmp_path / f"{scan.stem}_{name}.tiff"))))
        for name in SETUP["detectors"]
    }
    assert len(result["paths"]) == 4
    photons = tttrlib.CLSMImage(tttr_data=tttrlib.TTTR(str(scan)), channels=[1], fill=True)
    total = int(np.sum(photons.intensity))
    assert counts["all_times"] == counts["both"] == total
    # Micro time 1000 belongs to the second gate only.
    assert counts["early"] + counts["late"] == total and counts["early"] > 0


def test_every_detector_has_a_tile(scan):
    shown = image.load_image(str(scan), SETUP, max_side=256)
    assert [label.split("  |  ")[0] for label in shown["labels"]] == list(SETUP["detectors"])
    mosaic = np.asarray(shown["mosaic"])
    height, width = mosaic.shape[0] // shown["rows"], mosaic.shape[1] // shown["cols"]
    for k in range(4):
        row, column = divmod(k, shown["cols"])
        assert mosaic[
            row * height : (row + 1) * height, column * width : (column + 1) * width
        ].any()


def test_the_cached_mosaic_has_the_size_asked_for(scan):
    small, large = (
        max(np.shape(image.load_image(str(scan), SETUP, n)["mosaic"])) for n in (64, 256)
    )
    assert small <= 66 and 250 <= large <= 258
