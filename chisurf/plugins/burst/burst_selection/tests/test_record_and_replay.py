"""A recorded burst search, replayed from its record, finds the same bursts -- whichever search.

The database recorded the numbers of the count-rate search and not which search ran, and a replay
ran that one. With the sliding window as default a replayed run gave other bursts than the run it
claims to repeat.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("tttrlib")

from mmfdb.provenance.compute_spec import get_compute_spec, replay
from mmfdb.provenance.result_registry import (
    register_raw_measurement,
    register_result,
    set_global_db,
)
from mmfdb.repository import MFDatabase
from mmfdb.security.auth import create_session

from chisurf.core.datastore import column_names, read_csv_table
from chisurf.core.fluorescence.burst import tttrlib_search
from chisurf.core.transform.mmfdb import session_from_auth
from chisurf.plugins.burst.burst_selection.api import replay as _replay
from chisurf.plugins.burst.burst_selection.api.mmfdb import (
    BurstMMFDBPipeline,
    build_burst_metadata,
    extract_burst_parameters,
)
from chisurf.plugins.burst.burst_selection.api.models import (
    AnalysisRequest,
    AnalysisSettings,
    BocpdFilterSettings,
    BurstDetectionSettings,
    BurstFilterMode,
    CountRateFilterSettings,
    CusumFilterSettings,
    DeltaMacroTimeFilterSettings,
    KalmanFilterSettings,
    LeeFilterSettings,
    MMFDBContext,
    PhotonFilterSettings,
    TttrlibSearchSettings,
)
from chisurf.plugins.burst.burst_selection.api.record import recorded_settings, settings_from_record
from chisurf.plugins.burst.burst_selection.api.reproduce import (
    _intervals,
    reproduce_burst_search,
)
from chisurf.plugins.burst.burst_selection.api.selection import analyze_request
from chisurf.plugins.burst.burst_selection.api.transformer import (
    OPERATION_TYPE,
    settings_from_parameters,
)

SPC = Path(__file__).resolve().parent / "data" / "bh_spc132_sm_dna" / "m000.spc"
pytestmark = pytest.mark.skipif(not SPC.is_file(), reason="no BH SPC test data")

OWN = [mode for mode in BurstFilterMode if mode != BurstFilterMode.TTTRLIB]
SEARCHES = [*OWN, *sorted(tttrlib_search.algorithms())]


def _settings(search) -> AnalysisSettings:
    """Settings with no value at its default where the search allows it."""
    photon_filter = PhotonFilterSettings(
        channels=[0, 1, 8, 9],
        count_rate_filter=CountRateFilterSettings(n_ph_max=25, time_window=1.5e-3),
        bocpd_filter=BocpdFilterSettings(prior_count=2.0, changepoint_prob=1e-4),
        kalman_filter=KalmanFilterSettings(q=0.02, merge_gap=4),
        cusum_filter=CusumFilterSettings(min_photons=25, background_rate=1500, sb_ratio=20.0),
        lee_filter=LeeFilterSettings(m=20, threshold=0.12, plus_minus=5),
        delta_macro_time_filter=DeltaMacroTimeFilterSettings(dT_max=0.2),
        max_gap=2,
    )
    if isinstance(search, BurstFilterMode):
        photon_filter.used_filter = search
    else:
        photon_filter.used_filter = BurstFilterMode.TTTRLIB
        photon_filter.tttrlib_search = TttrlibSearchSettings(search, {})
        if "L" in tttrlib_search.defaults(search):
            photon_filter.tttrlib_search.parameters["L"] = 25
        if search == "coincident":  # the one search with a parameter that has no default
            photon_filter.tttrlib_search.parameters["channel_groups"] = [[0, 8], [1, 9]]
    return AnalysisSettings(
        photon_filter=photon_filter,
        burst_detection=BurstDetectionSettings(min_photons=25, photon_window=8, time_window=1e-3),
        output_formats=[],
    )


@pytest.fixture
def db(tmp_path):
    _replay.register_replay_executor(OPERATION_TYPE, _replay.burst_selection_replay_executor)
    database = MFDatabase(str(tmp_path / "replay.db"))
    database.ensure_user("replay-user")
    token = create_session(database.conn, "replay-user")["token"]
    database.conn.commit()
    database.session_context = session_from_auth(database, {"token": token})
    try:
        yield database
    finally:
        set_global_db(None)
        database.close()


def _bursts(db, artifact_id: str, tmp_path: Path):
    path = db.materialize_artifact_file(artifact_id, into=str(tmp_path))
    return np.array(_intervals(read_csv_table(path)))


def _record(db, settings: AnalysisSettings, **options) -> str:
    request = AnalysisRequest(
        files=[str(SPC)], settings=settings, mmfdb=MMFDBContext(enabled=True), **options
    )
    registered = BurstMMFDBPipeline(db=db, session=db.session_context).register_run(
        request, analyze_request(request)
    )
    assert not registered.warnings, registered.warnings
    return next(iter(registered.burst_table_artifacts.values()))


@pytest.mark.parametrize("search", SEARCHES, ids=lambda s: getattr(s, "name", s))
def test_a_replay_from_the_database_finds_the_same_bursts(db, tmp_path, search):
    original = _record(db, _settings(search))
    parameters = get_compute_spec(db, original).parameters
    assert parameters["search"] == getattr(search, "value", search)

    again = replay(db, original)
    want, got = _bursts(db, original, tmp_path), _bursts(db, again, tmp_path)
    assert want.shape[1] > 0, "nothing is compared"
    np.testing.assert_array_equal(got, want)
    # the replayed run records the same, so that it can be replayed in turn
    repeated = get_compute_spec(db, again).parameters
    assert json.loads(repeated["search_settings"]) == json.loads(parameters["search_settings"])


@pytest.mark.parametrize("search", SEARCHES, ids=lambda s: getattr(s, "name", s))
def test_a_container_reproduces_its_bursts(tmp_path, search):
    source = tmp_path / SPC.name
    source.write_bytes(SPC.read_bytes())
    settings = _settings(search)
    settings.output_formats = ["pto"]
    analyze_request(AnalysisRequest(files=[str(source)], settings=settings))
    report = reproduce_burst_search(source.with_suffix(".pto"))
    assert report.n_stored > 0
    assert report.is_exact, report


def test_the_record_does_not_depend_on_later_defaults(monkeypatch):
    """Settings left at a default are written out: a new default changes no recorded run."""
    record = recorded_settings(AnalysisSettings())
    search = record["photon_filter"]["tttrlib_search"]
    assert search["parameters"] == tttrlib_search.defaults("sliding_window")
    assert json.loads(json.dumps(record)) == record

    monkeypatch.setattr(tttrlib_search, "defaults", lambda algorithm: {"L": 999, "m": 999, "T": 9})
    monkeypatch.setattr(PhotonFilterSettings, "max_gap", 77)
    restored = settings_from_record(record)
    assert recorded_settings(restored) == record


def test_the_result_says_which_search_ran(tmp_path):
    result = analyze_request(AnalysisRequest(files=[str(SPC)], settings=_settings("maxtree")))
    search = result.metadata["settings"]["photon_filter"]["tttrlib_search"]
    assert search["algorithm"] == "maxtree"
    assert set(search["parameters"]) == set(tttrlib_search.defaults("maxtree"))


def test_the_container_names_the_algorithm(tmp_path):
    """The operation's ``algorithm`` was looked up in the wrong object and always empty."""
    from chisurf.plugins.core.formats.pto import Measurement

    source = tmp_path / SPC.name
    source.write_bytes(SPC.read_bytes())
    settings = _settings("maxtree")
    settings.output_formats = ["pto"]
    analyze_request(AnalysisRequest(files=[str(source)], settings=settings))
    with Measurement.open(source.with_suffix(".pto")) as m:
        assert "maxtree" in json.dumps(m.provenance(m._resolve("bursts")), default=str)


def test_windows_and_detectors_are_replayed(db, tmp_path):
    detectors = {"green": {"chs": [0, 8]}, "red": {"chs": [1, 9]}}
    original = _record(db, _settings("sliding_window"), detectors=detectors)
    path = db.materialize_artifact_file(replay(db, original), into=str(tmp_path))
    names = column_names(read_csv_table(path))
    assert "Number of Photons (green)" in names and "Number of Photons (red)" in names


def test_a_what_if_overrides_one_number(db, tmp_path):
    original = _record(db, _settings("sliding_window"))
    fewer = replay(db, original, {"min_photons": 100})
    more = replay(db, original, {"min_photons": 15})
    n = [_bursts(db, artifact, tmp_path).shape[1] for artifact in (fewer, original, more)]
    assert n[0] < n[1] < n[2], n
    assert get_compute_spec(db, more).parameters["search"] == "sliding_window"
    other = replay(db, original, {"search": "maxtree"})
    assert get_compute_spec(db, other).parameters["search"] == "maxtree"


# -- records from before the search was recorded ------------------------------------------------


def _legacy_parameters(settings: AnalysisSettings) -> dict:
    parameters = extract_burst_parameters(AnalysisRequest(files=[], settings=settings))
    return {k: v for k, v in parameters.items() if not k.startswith("search")}


def _legacy_settings(search) -> AnalysisSettings:
    """What the older program ran: gaps of 4 photons, the smallest photon distance applied."""
    settings = _settings(search)
    settings.photon_filter.max_gap = 4
    settings.photon_filter.delta_macro_time_filter.dT_min_active = True
    return settings


def test_an_old_record_is_the_count_rate_search_and_the_log_says_so(caplog):
    legacy = _legacy_settings(BurstFilterMode.COUNT_RATE)
    with caplog.at_level(logging.WARNING):
        restored = settings_from_parameters(_legacy_parameters(legacy), "the operation op-1")
    assert restored.photon_filter.used_filter == BurstFilterMode.COUNT_RATE
    assert restored.photon_filter.max_gap == 4
    assert restored.photon_filter.delta_macro_time_filter == (
        legacy.photon_filter.delta_macro_time_filter
    )
    assert restored.photon_filter.count_rate_filter == legacy.photon_filter.count_rate_filter
    assert "op-1" in caplog.text and "count-rate" in caplog.text


def test_an_old_record_in_the_database_is_replayed_as_it_ran(db, tmp_path):
    legacy = _legacy_settings(BurstFilterMode.COUNT_RATE)
    want = _bursts(db, _record(db, legacy), tmp_path)
    raw = register_raw_measurement(str(SPC), db=db, session=db.session_context)
    old = register_result(
        kind="burst_table",
        data=None,
        parent_artifact_id=raw,
        operation_type=OPERATION_TYPE,
        parameters=_legacy_parameters(legacy),
        db=db,
        session=db.session_context,
    )
    np.testing.assert_array_equal(_bursts(db, replay(db, old), tmp_path), want)


def test_an_old_record_whose_metadata_names_the_search_is_replayed_with_it(db, tmp_path):
    """The parameters lacked the search, the metadata of the same operation had it."""
    settings = _settings("maxtree")
    want = _bursts(db, _record(db, settings), tmp_path)
    request = AnalysisRequest(files=[str(SPC)], settings=settings)
    metadata = build_burst_metadata(request, analyze_request(request), str(SPC))
    raw = register_raw_measurement(str(SPC), db=db, session=db.session_context)
    old = register_result(
        kind="burst_table",
        data=None,
        parent_artifact_id=raw,
        operation_type=OPERATION_TYPE,
        parameters=_legacy_parameters(settings),
        metadata=metadata,
        db=db,
        session=db.session_context,
    )
    np.testing.assert_array_equal(_bursts(db, replay(db, old), tmp_path), want)
    # an override does not lose the search either
    more = get_compute_spec(db, replay(db, old, {"min_photons": 15})).parameters
    assert more["search"] == "maxtree" and more["min_photons"] == 15
