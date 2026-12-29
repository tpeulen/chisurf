"""The demo measurement: it must actually contain the problem it teaches.

A demo whose bursts are *not* split would walk a user through the tour and show
them nothing, quietly. These tests pin the three properties the guide depends
on: the search really does cut crossings up, fusing at the threshold the guide
quotes really does recover the declared molecule count, and the answer really is
declared rather than measured after the fact.
"""

from __future__ import annotations

import json
import pathlib

import numpy as np
import pytest

from chisurf.core.datastore import column_names, row_count
from chisurf.plugins.burst.burst_fusion.api.models import FusionSettings
from chisurf.plugins.burst.burst_fusion.core.fusion import analyze
from chisurf.plugins.burst.burst_fusion.demo import (
    DEMO,
    demo_detectors,
    demo_folder,
    describe,
    make_demo,
    read_demo,
)
from chisurf.plugins.core.formats.fluorescence.burst_tree import read_burst_table


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    """Build the demo once; it is deterministic, so the module can share it."""
    return read_demo(make_demo(tmp_path_factory.mktemp("burst_fusion_demo")))


def test_demo_writes_a_real_measurement_and_a_real_burst_run(demo):
    from chisurf.plugins.burst.workspace_io import run_setup
    from chisurf.plugins.core.formats.analysis_path import list_runs

    source = pathlib.Path(demo["source"])
    run = pathlib.Path(demo["folder"])

    assert source.is_file() and source.suffix == ".ht3"
    assert run.parent == source.with_suffix(".pto") and list_runs(run.parent) == [run.name]
    # The run records the detectors, so it is fused without anyone supplying them.
    assert run_setup(run)["detectors"].keys() == demo_detectors().keys()


def test_the_search_really_splits_the_crossings(demo):
    """Without this the demo teaches nothing: it must contain the defect."""
    truth = demo["truth"]
    assert truth["n_molecules"] == DEMO["n_molecules"]
    assert truth["n_crossings_split"] > 0.4 * truth["n_molecules"]
    # More bursts than molecules is the whole point.
    assert demo["bursts"] > 1.2 * truth["n_molecules"]


def test_fusing_recovers_the_declared_molecule_count(demo):
    """At the threshold the guide quotes, the burst count comes back to the truth."""
    truth = demo["truth"]
    result = analyze(demo["folder"], FusionSettings(threshold=0.7))
    recovered = result.statistics["n_bursts_after"]
    assert abs(recovered - truth["n_molecules"]) < 0.1 * truth["n_molecules"]
    # And it is a genuine repair, not just fewer rows: the width of the (single)
    # FRET population falls, because the fragments' shot noise is removed.
    ratio = result.statistics["proximity_ratio"]
    assert ratio["after"]["std"] < ratio["before"]["std"]
    assert abs(ratio["after"]["mean"] - ratio["before"]["mean"]) < 0.01


def test_a_higher_threshold_under_fuses_and_a_lower_one_overshoots(demo):
    """The three-point story the guide walks through has to hold."""
    truth = demo["truth"]["n_molecules"]
    conservative = analyze(demo["folder"], FusionSettings(threshold=0.9)).statistics
    balanced = analyze(demo["folder"], FusionSettings(threshold=0.7)).statistics
    permissive = analyze(demo["folder"], FusionSettings(threshold=0.5)).statistics

    assert conservative["n_bursts_after"] > truth
    assert permissive["n_bursts_after"] < truth < conservative["n_bursts_after"]
    assert (
        permissive["n_bursts_after"] <= balanced["n_bursts_after"] <= conservative["n_bursts_after"]
    )


def test_the_gaps_are_inside_the_default_ceiling(demo):
    """The demo must not need its ceiling raised to work."""
    gaps = np.asarray(demo["truth"]["gap_ms"], dtype=float)
    assert gaps.size
    assert float(np.median(gaps)) < 2.0
    # The shipped default is 10 ms; the demo must sit well inside it.
    assert float(np.percentile(gaps, 95)) < 10.0
    assert FusionSettings().max_gap_ms == 10.0


def test_the_demo_is_cached_not_rebuilt(demo, tmp_path):
    """The second press of the button must be instant, and the same run."""
    again = read_demo(make_demo(pathlib.Path(demo["source"]).parent))
    assert again["folder"] == demo["folder"]
    assert again["bursts"] == demo["bursts"]

    record = pathlib.Path(demo["source"]).parent / "burst_fusion_demo.json"
    assert record.is_file()
    assert json.loads(record.read_text())["truth"]["n_molecules"] == DEMO["n_molecules"]


def test_the_demo_bursts_are_readable_by_the_ordinary_reader(demo):
    frame = read_burst_table(demo["folder"])
    assert row_count(frame) == demo["bursts"]
    for detector in demo_detectors():
        assert f"Number of Photons ({detector})" in column_names(frame)


def test_describe_states_the_truth_next_to_the_result(demo):
    text = describe(demo)
    assert str(demo["truth"]["n_molecules"]) in text
    assert str(demo["bursts"]) in text


def test_demo_folder_is_absolute_even_without_settings(monkeypatch):
    """A relative default would write the demo into the working directory."""
    import chisurf.core.settings as settings_mod

    monkeypatch.setattr(settings_mod, "chisurf_settings_path", "", raising=False)
    assert demo_folder().is_absolute()
