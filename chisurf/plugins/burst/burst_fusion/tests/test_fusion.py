"""End-to-end burst-fusion tests on a real burst-analysis folder.

The fixture is the ten-measurement ``bh_spc132_sm_dna`` burst analysis shipped
with the burst-selection plugin: real SPC photon streams with a real ``bi4_bur``
folder beside them.
"""

from __future__ import annotations

import pathlib
import shutil

import numpy as np
import pytest
from tttrlib import micro_time_windows, setup_gates

from chisurf.core.datastore import column_names, numeric_column, row_count
from chisurf.plugins.burst.burst_fusion.api.models import FusionSettings
from chisurf.plugins.burst.burst_fusion.core.fusion import (
    FusionError,
    analyze,
    bur_files,
    fuse_folder,
    read_measurements,
    write_fused_runs,
)
from chisurf.plugins.core.formats.analysis_path import list_runs, read_tables
from chisurf.plugins.core.formats.fluorescence.burst import read_bur_file
from chisurf.plugins.core.formats.fluorescence.burst_tree import read_burst_table

DATA = (
    pathlib.Path(__file__).resolve().parents[2]
    / "burst_selection"
    / "tests"
    / "data"
    / "bh_spc132_sm_dna"
)
ANALYSIS = "burstwise_All 0.1000#15"

#: The folder records no detector definition, so it is supplied — as the workflow's
#: channel page supplies it.
DETECTORS = {
    "G|G": {"chs": [0, 8], "micro_time_ranges": [[0, 2048]]},
    "R|G": {"chs": [1, 9], "micro_time_ranges": [[0, 2048]]},
}
#: The windows record (``tttrlib.micro_time_windows``): the PIE windows and the detectors'
#: gates, in raw channels of the data (the channel width is not given).
WINDOWS = micro_time_windows(
    {"prompt": [0, 2048], "delayed": [2048, 4095]}, setup_gates({"detectors": DETECTORS}), None
)


@pytest.fixture
def folder(tmp_path):
    """Return a private copy of the burst analysis, beside its raw measurements."""
    if not DATA.is_dir():
        pytest.skip("burst-selection test data not available")
    target = tmp_path / "data"
    shutil.copytree(DATA, target)
    return target / ANALYSIS


def test_reads_every_measurement_without_the_zero_rows(folder):
    frames = read_measurements(folder)
    assert len(frames) == 10
    for stem, frame in frames.items():
        raw = read_bur_file(folder / "bi4_bur" / f"{stem}.bur")
        # 2n + 1 interleaved on disk, n bursts in memory.
        assert row_count(frame) == (row_count(raw) - 1) // 2
        assert set(np.asarray(frame["First File"])) == {f"{stem}.spc"}


def test_analyze_reports_a_window_and_fewer_bursts(folder):
    result = analyze(folder, FusionSettings(threshold=0.5))
    stats = result.statistics

    assert stats["n_measurements"] == 10
    assert stats["n_bursts_before"] > stats["n_bursts_after"] > 0
    assert result.window.tau_max_s > 0
    # The gap ceiling binds on this dilute sample: P_same stays high far longer
    # than any single passage lasts.
    assert result.tau_used_s == pytest.approx(0.01)
    assert stats["gap_capped"] is True
    assert stats["photons"]["after"]["mean"] > stats["photons"]["before"]["mean"]


def test_a_threshold_of_one_fuses_nothing(folder):
    result = analyze(folder, FusionSettings(threshold=1.0))
    assert result.statistics["n_bursts_after"] == result.statistics["n_bursts_before"]
    assert result.statistics["n_fused_groups"] == 0


def test_a_lower_threshold_fuses_at_least_as_much(folder):
    strict = analyze(folder, FusionSettings(threshold=0.9)).statistics
    loose = analyze(folder, FusionSettings(threshold=0.2)).statistics
    assert loose["n_bursts_after"] <= strict["n_bursts_after"]


def test_the_gap_ceiling_bounds_the_fused_span(folder):
    tight = analyze(folder, FusionSettings(threshold=0.5, max_gap_ms=0.5))
    loose = analyze(folder, FusionSettings(threshold=0.5, max_gap_ms=50.0))
    assert tight.tau_used_s == pytest.approx(5e-4)
    assert tight.statistics["n_bursts_after"] > loose.statistics["n_bursts_after"]


def _fuse(folder, **settings):
    """The analysis of *folder* and its fused runs, by measurement."""
    result = analyze(folder, FusionSettings(**settings))
    out = write_fused_runs(result, detectors=DETECTORS, windows=WINDOWS)
    return result, out, {pathlib.Path(run).parent.stem: run for run in out["runs"]}


def test_a_folder_is_stored_and_fused_in_the_containers(folder):
    """The bursts of the folder become a run beside each photon file, the fused ones a second."""
    result, out, runs = _fuse(folder, threshold=0.5)
    assert sorted(runs) == sorted(p.stem for p in bur_files(folder)) and len(runs) == 10
    container = folder.parent / "m000.pto"
    assert list_runs(container) == [ANALYSIS, f"{ANALYSIS} fused p0.50"]
    assert runs["m000"] == f"{container}/{ANALYSIS} fused p0.50"
    np.testing.assert_array_equal(
        numeric_column(read_burst_table(container / ANALYSIS), "First Photon"),
        numeric_column(result.measurements[0].source, "First Photon"),
    )

    # The fused table has the columns of a burst search, regenerated from the photons.
    rows = read_burst_table(runs["m000"])
    assert row_count(rows) == out["per_measurement"]["m000"]["bursts_after"]
    for column in ("First Photon", "Number of Photons (G|G)", "Mean Microtime (R|G) (ns)"):
        assert column in column_names(rows)
    photons = numeric_column(rows, "Number of Photons")
    first = numeric_column(rows, "First Photon")
    last = numeric_column(rows, "Last Photon")
    np.testing.assert_array_equal(photons, last - first + 1)
    assert np.all(np.diff(first) >= 0)


def test_fused_bursts_span_their_fragments(folder):
    """A fused burst starts at its first fragment and ends at its last."""
    result, _out, runs = _fuse(folder, threshold=0.5)
    source = result.measurements[0].source
    labels = np.asarray(result.measurements[0].labels)
    emitted = read_burst_table(runs["m000"])

    source_first = numeric_column(source, "First Photon")
    source_last = numeric_column(source, "Last Photon")
    emitted_first = numeric_column(emitted, "First Photon")
    emitted_last = numeric_column(emitted, "Last Photon")
    for label in range(min(5, labels.max() + 1)):
        in_group = labels == label
        hit = np.nonzero(emitted_first == int(source_first[in_group].min()))[0]
        if hit.size == 0:  # a degenerate one-photon burst the writer skips
            continue
        assert int(emitted_last[hit[0]]) == int(source_last[in_group].max())


def test_the_grouping_and_the_assembly_are_stored(folder):
    result, out, runs = _fuse(folder, threshold=0.5)
    groups = read_tables(folder.parent / "m000.pto" / ANALYSIS)["fusion groups"]
    assert row_count(groups) == row_count(result.measurements[0].source)
    np.testing.assert_allclose(
        numeric_column(groups, "Fusion Group"),
        np.asarray(result.measurements[0].labels, dtype=float),
    )
    assembly = read_tables(runs["m000"])["assembly"]
    assert row_count(assembly) == out["per_measurement"]["m000"]["bursts_after"]
    assert numeric_column(assembly, "Fused Bursts").min() >= 1
    assert numeric_column(assembly, "Fused Bursts").max() > 1


def test_nothing_is_written_into_the_burst_folder(folder):
    def content():
        return {p.relative_to(folder): p.read_bytes() for p in folder.rglob("*") if p.is_file()}

    def folders():
        return sorted(p for p in folder.parent.iterdir() if p.is_dir())

    before, beside = content(), folders()
    fuse_folder(folder, FusionSettings(threshold=0.4), detectors=DETECTORS, windows=WINDOWS)
    assert content() == before
    assert folders() == beside


def test_the_settings_are_recorded_with_the_fused_run(folder):
    _result, out, runs = _fuse(folder, threshold=0.7, max_gap_ms=5.0)
    from chisurf.plugins.burst.workspace_io import run_setup
    from chisurf.plugins.core.formats.pto import Measurement

    assert out["tau_used_s"] == pytest.approx(0.005)
    container = folder.parent / "m000.pto"
    with Measurement.open(container, writable=False) as m:
        uid = next(o.uid for o in m.artifacts() if o.name.startswith(f"{ANALYSIS} fused p0.70/b"))
        settings = m.provenance(uid)["settings"]
    assert settings["burst_fusion"]["threshold"] == 0.7
    assert settings["burst_fusion"]["max_gap_ms"] == 5.0
    assert settings["fused_from"] == ANALYSIS
    # A later step reads the detectors with the run.
    assert run_setup(runs["m000"])["detectors"].keys() == DETECTORS.keys()


def test_another_threshold_is_another_run(folder):
    for threshold in (0.5, 0.5, 0.8):
        _fuse(folder, threshold=threshold)
    assert list_runs(folder.parent / "m000.pto") == [
        ANALYSIS,
        f"{ANALYSIS} fused p0.50",
        f"{ANALYSIS} fused p0.80",
    ]


def test_missing_detector_definition_is_an_error_not_a_broken_table(folder):
    """Better to refuse than to write a table missing its per-detector columns."""
    result = analyze(folder, FusionSettings(threshold=0.5))
    with pytest.raises(FusionError, match="detector definition"):
        write_fused_runs(result)
    assert not list(folder.parent.glob("*.pto"))


def test_folder_without_bursts_is_reported(tmp_path):
    (tmp_path / "empty").mkdir()
    with pytest.raises(FusionError, match="no .bur"):
        analyze(tmp_path / "empty")


def test_a_fused_run_can_itself_be_fused(folder):
    """The output is an ordinary burst run — including for this step."""
    _result, out, runs = _fuse(folder, threshold=0.5, max_gap_ms=1.0)
    again = analyze(runs["m000"], FusionSettings(threshold=0.5))
    assert again.statistics["n_bursts_before"] == out["per_measurement"]["m000"]["bursts_after"]
