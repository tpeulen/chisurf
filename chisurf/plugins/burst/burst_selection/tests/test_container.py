"""Burst selection writes one container per measurement.

The table keeps the columns and the zero rows of a `.bur` file, so the burst folder export
writes it as it is; a reader of the container sees neither the zero rows nor the blank column.
The column list is compared with `test/data/baselines/burst_columns.json`.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from chisurf.core.datastore import column_names, numeric_column, row_count
from chisurf.plugins.burst.burst_selection.api.models import (
    AnalysisRequest,
    AnalysisSettings,
    BurstDetectionSettings,
    DeltaMacroTimeFilterSettings,
    GMMSettings,
    PhotonFilterSettings,
)
from chisurf.plugins.burst.burst_selection.api.selection import analyze_request
from chisurf.plugins.core.formats.fluorescence.burst_container import deinterleave_bursts
from chisurf.plugins.core.formats.pto import Measurement

DATA = Path(__file__).resolve().parent / "data" / "bh_spc132_sm_dna"
SPC = DATA / "m000.spc"
BASELINE = (
    Path(__file__).resolve().parents[5] / "test" / "data" / "baselines" / "burst_columns.json"
)

pytestmark = pytest.mark.skipif(not SPC.exists(), reason="no BH SPC test data")


def _settings() -> AnalysisSettings:
    s = AnalysisSettings()
    s.photon_filter = PhotonFilterSettings(
        channels=[],
        filter_active=False,
        delta_macro_time_filter=DeltaMacroTimeFilterSettings(dT_min=0.0, dT_max=0.2),
    )
    s.burst_detection = BurstDetectionSettings(min_photons=60, photon_window=10, time_window=1e-3)
    s.gmm = GMMSettings(covariance_type="spherical", random_state=42, max_iter=50)
    return s


@pytest.fixture
def analysed(tmp_path: Path) -> Path:
    source = tmp_path / SPC.name
    source.write_bytes(SPC.read_bytes())
    companion = SPC.with_suffix(".set")
    if companion.exists():
        (tmp_path / companion.name).write_bytes(companion.read_bytes())

    result = analyze_request(
        AnalysisRequest(
            files=[str(source)],
            settings=_settings(),
            selected_setup="Test",
        )
    )
    return Path(result.output_paths["pto"])


# -- nothing is lost -----------------------------------------------------------


def test_every_column_of_a_bur_file_is_stored(analysed: Path):
    want = json.loads(BASELINE.read_text())
    with Measurement.open(analysed) as m:
        got = column_names(m.get_store("bursts"))
    missing = [c for c in want if c not in got]
    assert not missing, f"columns not stored: {missing}"


# -- and the bookkeeping does not come with it ---------------------------------


def test_the_interleave_is_not_carried_out_of_the_container(analysed: Path):
    """The zero rows are file-format padding, and a *reader* never sees them.

    They are stored — the container holds the `.bur` 1:1 so that unpacking
    reproduces it — and they come off on the way out, which is the same stride
    the folder reader applies to the same rows. What must never happen is a
    caller receiving them as bursts.
    """
    from chisurf.plugins.core.formats.fluorescence.burst_tree import read_burst_table

    store = read_burst_table(analysed)
    numeric_names = [n for n in column_names(store) if store[n].dtype not in ("str", "bool")]
    numeric = np.column_stack([numeric_column(store, n) for n in numeric_names])
    all_zero = np.all(numeric == 0, axis=1)
    assert not all_zero.any(), f"{int(all_zero.sum())} sentinel rows came through"


def test_the_trailing_tab_column_is_not_handed_to_a_reader(analysed: Path):
    """The blank column exists only to produce the trailing tab the `.bur`
    header needs. It is not data, and a reader is not given it.
    """
    from chisurf.plugins.core.formats.fluorescence.burst_tree import read_burst_table

    store = read_burst_table(analysed)
    assert [c for c in column_names(store) if not str(c).strip()] == []


def test_one_measurement_leaves_one_container_and_no_folder(analysed: Path):
    beside = sorted(p.name for p in analysed.parent.iterdir())
    assert analysed.name in beside
    assert not [p for p in analysed.parent.iterdir() if p.is_dir()]


# -- provenance ----------------------------------------------------------------


def test_the_bursts_record_where_they_came_from(analysed: Path):
    with Measurement.open(analysed) as m:
        uid = m._resolve("bursts")
        assert m.tag(uid, "_mmfdb_operation.operation_type") == "burst_selection"
        assert m.tag(uid, "_mmfdb_artifact.row_grain") == "burst"
        assert m.parents(uid) == [m.instrument_uid]
        assert m.tag(uid, "_mmfdb_operation.settings_hash")
        assert m.verify() == []


def test_the_instrument_file_is_still_recoverable(tmp_path: Path, analysed: Path):
    import hashlib

    with Measurement.open(analysed) as m:
        out = m.extract(m.instrument_uid, tmp_path / "back.spc")
    assert hashlib.sha256(out.read_bytes()).hexdigest() == (
        hashlib.sha256(SPC.read_bytes()).hexdigest()
    )


def test_rerunning_does_not_accumulate(tmp_path: Path):
    source = tmp_path / SPC.name
    source.write_bytes(SPC.read_bytes())
    request = AnalysisRequest(files=[str(source)], settings=_settings())
    first = Path(analyze_request(request).output_paths["pto"])
    with Measurement.open(first) as m:
        before = m._f.n_objects()
    analyze_request(request)
    with Measurement.open(first) as m:
        assert m._f.n_objects() == before


# -- the de-interleaver on its own ---------------------------------------------


def test_deinterleave_takes_the_odd_rows():
    frame = pd.DataFrame({"a": [0, 1, 0, 2, 0], "b": [0.0, 1.5, 0.0, 2.5, 0.0], "": [""] * 5})
    out = deinterleave_bursts(frame)
    assert list(np.asarray(out["a"])) == [1, 2]
    assert column_names(out) == ["a", "b"]


def test_deinterleave_leaves_a_plain_table_alone():
    frame = pd.DataFrame({"a": [1, 2, 3], "b": [1.0, 2.0, 3.0]})
    out = deinterleave_bursts(frame)
    assert row_count(out) == 3
    assert list(np.asarray(out["a"])) == [1, 2, 3]


def test_deinterleave_keeps_a_genuine_zero_burst():
    """An odd row that happens to be all zeros is data; only the *even* rows
    are the padding, and the check is on those.
    """
    frame = pd.DataFrame({"a": [0, 0, 0, 5, 0], "b": [0.0, 0.0, 0.0, 5.0, 0.0]})
    out = deinterleave_bursts(frame)
    assert row_count(out) == 2
    assert list(np.asarray(out["a"])) == [0, 5]


# -- the default ---------------------------------------------------------------


def test_the_container_is_what_an_analysis_writes_by_default(tmp_path: Path):
    """A measurement's results belong in the measurement's file."""
    source = tmp_path / SPC.name
    source.write_bytes(SPC.read_bytes())

    result = analyze_request(AnalysisRequest(files=[str(source)], settings=AnalysisSettings()))
    written = Path(result.output_paths["pto"])
    assert written == source.with_suffix(".pto")
    with Measurement.open(written) as m:
        assert row_count(m.get_store("bursts")) > 0


# -- a container is the output, not a thing to write beside ---------------------


def test_a_container_as_the_source_keeps_its_bursts(tmp_path: Path):
    """`.pto` in, `.pto` out: no second file and no folder beside it."""
    from chisurf.plugins.core.tttr_to_pto import api as pto_api

    source = tmp_path / SPC.name
    source.write_bytes(SPC.read_bytes())
    container = pto_api.convert(source)
    source.unlink()

    result = analyze_request(
        AnalysisRequest(
            files=[str(container)],
            settings=_settings(),
        )
    )

    assert result.output_paths.get("pto") == str(container)
    assert not [p for p in container.parent.iterdir() if p.is_dir()]

    # The analysis path points inside the container: `m000.pto/<run>`.
    from chisurf.plugins.core.formats.analysis_path import is_container_path, split_container_path

    analysis = result.output_paths["output_folder"]
    assert is_container_path(analysis)
    assert split_container_path(analysis) == (container, "sliding_window_All 0.2000#60")
    assert not Path(analysis).exists()
