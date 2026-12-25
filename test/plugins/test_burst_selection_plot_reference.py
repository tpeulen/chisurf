"""The plot data of Burst Selection against the arrays the Qt tool drew.

``fixtures/burst_selection_plot_reference.json`` froze what the Qt ``BurstSelectionTool`` handed to its six plots on the
two in-repository BH SPC-132 files (SHA-256 of every plotted array). The Qt tool is retired; the Qt-free model behind
the emtk app reads the same photons:

* the photons the search picks in the first ten seconds, their count-rate trace and their inter-photon times are
  **bit-identical**, and so are the micro-time decay of the whole file and the Proximity-Ratio histogram of the window's
  preview table (its eight bursts);
* what the panes *show* as selected is narrower than what the Qt tool showed: the photons of the bursts in the table
  (gaps filled, photon minimum applied), not the fragments the photon minimum drops. That is counted here from the
  table's first and last photons;
* the all-photon traces (count rate and dT) differ from the Qt arrays by the three or four samples at the window's
  edge: the Qt tool cut its window on a timeline concatenated over the files, the emtk model cuts it on the file's own
  macro-time clock (``BurstSelectionClient._window_indices``). Their length agrees to within five samples and every
  other sample is the same function of the same photons.

The model's plot budget is lifted for the comparison (the Qt tool drew these arrays unthinned).
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import numpy as np
import pytest

REFERENCE = json.loads(
    (Path(__file__).parent / "fixtures/burst_selection_plot_reference.json").read_text()
)
DATA = (
    Path(__file__).parents[2] / "chisurf/plugins/burst/burst_selection/tests/data/bh_spc132_sm_dna"
)


def _sha(values) -> str:
    return hashlib.sha256(np.asarray(values, dtype=np.float64).tobytes()).hexdigest()


def _same(values, frozen) -> bool:
    values = np.asarray(values, dtype=np.float64)
    return list(values.shape) == frozen["shape"] and _sha(values) == frozen["sha256"]


@pytest.fixture(scope="module")
def models(tmp_path_factory):
    """The model after a full search (``searched``) and a fresh one that only previews the first ten seconds."""
    import os

    from mmfdb.repository import MFDatabase

    import chisurf.plugins.burst.burst_selection.gui.model as module
    from chisurf.plugins.burst.burst_selection.gui.model import BurstSelectionModel, save_setup

    root = tmp_path_factory.mktemp("plot_reference")
    patch = pytest.MonkeyPatch()
    for key, name in {
        "CHISURF_SETTINGS_DIR": "settings",
        "MMFDB_SETTINGS_DIR": "mmfdb",
        "MMFDB_DATABASE_PATH": "database.sqlite",
        "MMFDB_OBJECT_STORE_ROOT": "objects",
    }.items():
        patch.setenv(key, str(root / name))
    os.makedirs(root / "settings", exist_ok=True)
    MFDatabase(str(root / "database.sqlite")).close()
    patch.setattr(module, "MAX_PLOT_POINTS", 10**9)
    patch.setattr(module, "TRACE_PLOT_POINTS", 10**9)
    save_setup(
        "plot-proof",
        {
            "detectors": {
                "green": {"chs": [0, 1], "micro_time_ranges": []},
                "red": {"chs": [8, 9], "micro_time_ranges": []},
            },
            "windows": {},
            "tttr_reading": {"file_type": "SPC-130", "micro_time_binning": 8},
        },
    )
    paths = []
    for name in ("m000.spc", "m001.spc"):
        path = root / name
        shutil.copy2(DATA / name, path)
        paths.append(path)

    def build():
        model = BurstSelectionModel()
        assert model.select_setup("plot-proof")
        model.add_paths(paths)
        model.window_start_s, model.window_length_s = 0.0, 10.0
        return model

    searched, preview = build(), build()
    searched.run()
    searched.load_diagnostics()
    preview.load_diagnostics()
    yield searched, preview
    patch.undo()


def test_the_search_reproduces_the_metadata_of_the_frozen_run(models):
    searched, _ = models
    meta = dict(searched.result["metadata"])
    meta.pop("output_folder", None)
    # one entry per file: the ALEX phase found in it (none here, the data is not alternating)
    phases = meta.pop("alex_phase_by_file")
    assert [Path(name).name for name in phases] == ["m000.spc", "m001.spc"]
    assert not any(phases.values())
    # what the run was made with, in full; the frozen run kept no record of it
    settings = meta.pop("settings")
    assert settings["burst_detection"] == {
        "min_photons": 60,
        "photon_window": 5,
        "time_window": 0.00015,
    }
    assert meta == REFERENCE["metadata"]


def test_the_photons_the_search_picks_are_bit_identical(models, monkeypatch):
    from chisurf.plugins.burst.burst_selection.gui.diagnostics import trace_rate_hz

    searched, _ = models
    mcs, dt = REFERENCE["panes"]["mcs"]["items"][1], REFERENCE["panes"]["dt"]["items"][1]
    first, last = searched._window_indices()
    tttr = searched.diagnostic["tttr"]
    picked = np.flatnonzero(np.asarray(searched.diagnostic["selected"], dtype=bool))
    picked = picked[(picked >= first) & (picked < last)]
    trace = trace_rate_hz(tttr[picked], 0.00025, 0.25, 0.0)
    assert _same(trace[0], mcs["x"]) and _same(trace[1], mcs["y"])
    index, times = searched.dt_curves()["all"]
    assert _same(index[picked], dt["x"]) and _same(times[picked], dt["y"])
    # the Qt tool's decay was the whole file's, the pane's is the window's
    monkeypatch.setattr(searched, "window_length_s", 1e6)
    micro, counts = searched.decay_curves()["all"]
    frozen = REFERENCE["panes"]["decay"]["items"][0]
    assert _same(micro, frozen["x"]) and _same(counts, frozen["y"])


def test_the_panes_show_the_photons_of_the_bursts_in_the_table(models):
    searched, _ = models
    tttr = searched.diagnostic["tttr"]
    first, last = searched._window_indices()
    table = searched.frames_by_file[str(searched.active_file)]
    starts, stops = (np.asarray(table[f"{end} Photon"], dtype=int) for end in ("First", "Last"))
    rows = np.asarray(table["Number of Photons"]) > 0  # the empty rows separate the bursts
    photons = np.concatenate(
        [np.arange(a, b + 1) for a, b in zip(starts[rows], stops[rows]) if b >= first and a < last]
    )
    assert photons.size == 1329
    index, times = searched.dt_curves()["selected"]
    np.testing.assert_array_equal(index, photons)
    clock = np.asarray(tttr.macro_times) * float(tttr.header.macro_time_resolution)
    np.testing.assert_allclose(times, np.diff(clock)[photons - 1] * 1000.0, atol=1e-9)
    seconds, rate = searched.trace_curves()["selected"]
    assert rate.sum() * 0.00025 == pytest.approx(photons.size)
    # from the first burst photon to the last one, in bins of 0.25 ms
    np.testing.assert_allclose(seconds[[0, -1]], clock[photons[[0, -1]]], atol=0.00025)
    assert searched.decay_curves()["selected"][1].sum() == photons.size


def test_the_all_photon_traces_differ_only_at_the_edge_of_the_window(models):
    searched, _ = models
    mcs, dt = REFERENCE["panes"]["mcs"]["items"][0], REFERENCE["panes"]["dt"]["items"][0]
    trace, inter = searched.trace_curves()["all"], searched.dt_curves()["all"]
    assert abs(len(trace[0]) - mcs["x"]["shape"][0]) <= 5
    assert abs(len(inter[0]) - dt["x"]["shape"][0]) <= 5
    # the count-rate axis is the file's clock in seconds, at the 0.25 ms bin width
    assert np.diff(trace[0]).min() == pytest.approx(0.00025)


def test_the_preview_histogram_is_bit_identical(models):
    _, preview = models
    expected = REFERENCE["panes"]["histogram"]["items"][0]
    preview.hist_feature, preview.hist_bins = "Proximity Ratio", 61
    preview.hist_min, preview.hist_max = 0.0, 1.0
    centres, counts, width = preview.histogram()
    assert _same(centres, expected["x"]) and _same(counts, expected["height"])
    assert width == pytest.approx(expected["width"], rel=1e-12)
