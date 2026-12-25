"""Burst MLE ahead of Next: the bursts a search found in memory are prepared and fitted before
they are written; once Next wrote them as a run the state becomes the run's, and what it gives
is what reading that run gives -- the same rows, written into the same container."""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from chisurf.plugins.burst.burst_mle_analysis import engine

from .test_mle_restored_inputs import fresh_session, inputs, set_window  # noqa: F401 - fixture


def _photons_and_table(container_run: Path):
    """The demo's photon file and the bursts of its run, as the search ahead hands them over."""
    from chisurf.core.datastore import column_names, concat_stores
    from chisurf.plugins.core.formats.analysis_path import split_container_path

    table, container = engine.read_burst_container(container_run)
    keep = [c for c in column_names(table) if not c.startswith("_") and c != "burst_file"]
    ahead = concat_stores([{c: table[c] for c in keep}])
    box, run = split_container_path(container_run)
    assert box is not None
    photons = Path(box).parent / f"{Path(box).stem}.ptu"
    assert photons.is_file(), photons
    return photons, ahead, Path(box) / (run or "demo")


def _prepare(session, inputs):  # noqa: F811 - the fixture
    session.set_binning(1)
    session.set_pattern_files("irf", "synthetic", [inputs["irf"]])
    session.set_pattern_files("bg", "synthetic", [inputs["bg"]])
    set_window(session)


def _same(a, b):
    if isinstance(a, float) and isinstance(b, float) and math.isnan(a) and math.isnan(b):
        return True
    return a == b


def test_fitted_ahead_then_attached_is_the_run_read_and_fitted(inputs, tmp_path):  # noqa: F811
    photons, table, run = _photons_and_table(Path(inputs["bur"]))

    from_run = fresh_session(run)
    _prepare(from_run, inputs)
    want = from_run.run_batch(max_workers=2)

    ahead = engine.MleSession(template=engine.MleSettings(gamma=0.0, r0=0.0))
    from chisurf.plugins.burst.burst_mle_analysis import demo

    ahead.set_definition(demo.SETUP)
    ahead.take_ahead({str(photons): table}, key="search-1")
    assert ahead.ahead_key == "search-1" and ahead.bur_files == [photons.resolve()]
    _prepare(ahead, inputs)
    got = ahead.run_batch(max_workers=2)
    with pytest.raises(ValueError, match="searched ahead"):
        ahead.export_results()  # no run to write into yet
    strict = ahead._memo_key()
    assert ahead.attach_run([run])
    assert ahead.burst_results is not got, "the rows fitted ahead are renamed as new rows"
    got = ahead.burst_results
    assert not ahead.ahead_key and ahead.bur_files == [run]
    assert ahead._memo_key() != strict and ahead.__dict__["_memo_cache"]["key"] == ahead._memo_key()
    assert len(got) == len(want) > 0
    for a, b in zip(want, got):
        assert list(a) == list(b)
        assert all(_same(a[k], b[k]) for k in a), {
            k: (a[k], b[k]) for k in a if not _same(a[k], b[k])
        }
    assert ahead.measurement_files() == from_run.measurement_files()
    assert ahead.export_results()


def test_runs_of_other_bursts_are_not_attached(inputs):  # noqa: F811
    photons, table, run = _photons_and_table(Path(inputs["bur"]))
    ahead = engine.MleSession()
    ahead.take_ahead({str(photons): table}, key="k")
    assert not ahead.attach_run([Path(str(run).replace("synthetic_mle", "another"))])
    assert ahead.ahead_key == "k"
    session = fresh_session(run)
    assert not session.attach_run([run]), "bursts read from a run are not ahead"


def test_ahead_does_not_attach_duplicate_measurement_names(inputs, tmp_path):  # noqa: F811
    _, table, _ = _photons_and_table(Path(inputs["bur"]))
    first = tmp_path / "one" / "sample.ptu"
    second = tmp_path / "two" / "sample.ptu"
    session = engine.MleSession()
    session.take_ahead({str(first): table, str(second): table}, key="search")
    assert not session.attach_run(
        [tmp_path / "one" / "sample.pto" / "run", tmp_path / "two" / "sample.pto" / "run"]
    )
    assert session.ahead_key == "search"


def test_ahead_does_not_attach_a_different_burst_table(inputs):  # noqa: F811
    from chisurf.core.datastore import concat_stores, numeric_column, set_cell

    photons, table, run = _photons_and_table(Path(inputs["bur"]))
    changed = concat_stores([table])
    first = numeric_column(changed, "First Photon")
    assert set_cell(changed, 0, changed.find("First Photon"), int(first[0]) + 1)
    session = engine.MleSession()
    session.take_ahead({str(photons): changed}, key="search")
    assert not session.attach_run([run])
    assert session.ahead_key == "search"


def test_export_refuses_partial_file_or_detector_results_before_writing(monkeypatch):
    import dataclasses

    import numpy as np

    session = engine.MleSession()
    session.df_bursts = {"_measurement_path": np.array(["first", "first", "second"])}
    session.batch_files_snapshot = {
        "first": Path("/tmp/first.pto/run"),
        "second": Path("/tmp/second.pto/run"),
    }
    session.batch_settings_snapshot = {
        "G|G": dataclasses.asdict(engine.MleSettings()),
        "R|G": dataclasses.asdict(engine.MleSettings()),
    }
    session.burst_results = [
        {"First File": "first", "Detector": detector}
        for detector in ("G|G", "R|G")
        for _ in range(2)
    ] + [{"First File": "second", "Detector": "G|G"}]
    monkeypatch.setattr(
        engine,
        "write_container_tables",
        lambda *_args, **_kwargs: pytest.fail("an incomplete batch must not write any tables"),
    )
    with pytest.raises(ValueError, match="Incomplete burst lifetime results"):
        session.export_results()


def test_replacing_ahead_raw_photons_with_stored_run_does_not_read_a_legacy_folder(inputs):  # noqa: F811 - the fixture
    """A changed handoff must replace the speculative PTU, not reload it as a .bur."""
    from chisurf.plugins.burst.burst_mle_analysis import demo
    from chisurf.plugins.burst.burst_mle_analysis.gui.model import MleViewModel

    photons, table, run = _photons_and_table(Path(inputs["bur"]))
    model = MleViewModel()
    model.session.set_definition(demo.SETUP)
    model.session.take_ahead({str(photons): table}, "old-search")
    old_tttr = model.session.current_tttr()
    old_cache = model.session.tttrs
    old_outcome = object()
    model.session.outcome = old_outcome
    assert old_tttr is not None and model.session.ahead_key == "old-search"
    model.take_bursts([run], demo.SETUP, [photons], references={})
    assert model.session.bur_files == [run]
    assert not model.session.ahead_key
    assert model.session.tttrs is not old_cache
    assert model.session.outcome is not old_outcome
    assert model.session.current_tttr() is not None
    rows = model.session.run_batch(max_workers=1)
    assert rows and model.session.export_results()


def test_clear_files_cannot_interrupt_running_snapshot():
    from chisurf.plugins.burst.burst_mle_analysis.gui.model import MleViewModel

    model = MleViewModel()
    model._snapshot_running.set()
    with pytest.raises(RuntimeError, match="running Burst MLE job"):
        model.clear_files()


def _run_jobs(app, timeout=120.0):
    import time

    end = time.monotonic() + timeout
    while (app.pending or app.job.busy) and time.monotonic() < end:
        app.job.poll()
        app._fit_if_waiting()
        time.sleep(0.02)
    app.job.poll()
    assert not app.pending, "the jobs did not finish"


def test_the_app_fits_ahead_and_writes_after_next(inputs):  # noqa: F811
    """Through the app's real background jobs: fitted ahead (nothing written), then attached to
    the run Next wrote -- the step is fitted and the lifetimes are in the container."""
    from chisurf.plugins.burst.burst_mle_analysis import demo
    from chisurf.plugins.burst.burst_mle_analysis.gui.native import create_app

    photons, table, run = _photons_and_table(Path(inputs["bur"]))
    app = create_app()
    session = app.model.session
    session.set_definition(demo.SETUP)
    # what the preparation would find (no references in this test), set before the bursts come
    reference = fresh_session(run)
    _prepare(reference, inputs)
    session.set_binning(1)
    session.set_pattern_files("irf", "synthetic", [inputs["irf"]])
    session.set_pattern_files("bg", "synthetic", [inputs["bg"]])
    session.settings.micro_time_start = reference.settings.micro_time_start
    session.settings.micro_time_stop = reference.settings.micro_time_stop
    written = []
    real = engine.MleSession.export_results

    def export(self, tick=None):
        paths = real(self, tick)  # raises when no row names a loaded run
        written.append(len(paths))
        return paths

    engine.MleSession.export_results = export
    try:
        app.take_ahead({str(photons): table}, "search-1")
        assert app.ahead_key == "search-1"
        _run_jobs(app)
        assert app.model.burst_results, (app.job.error, app.model.status_text)
        assert not written, "nothing is written before the run exists"
        held = app.model.burst_results
        named = [row.get("First File") for row in held]
        # a job's copy shares the fitted rows (no copy of 65 k rows on the UI thread) ...
        import copy as _copy

        snapshot = _copy.copy(app.model)
        assert (
            snapshot.burst_results is held
            and snapshot.session.burst_results is app.model.session.burst_results
        )
        app.model.release_snapshot()
        assert app.attach_ahead([run])
        _run_jobs(app)
        # ... so attaching builds new rows and never renames the held ones
        assert [row.get("First File") for row in held] == named
        assert app.model.burst_results is not held
        assert app.model.burst_results is app.model.session.burst_results
        assert len(app.model.burst_results) == len(held)
        assert [row.get("First File") for row in app.model.burst_results] != named
    finally:
        engine.MleSession.export_results = real
    assert written and written[0] > 0, app.model.status_text
    assert app.model.session.bur_files == [run]
    assert app.model.held_fingerprint == app.model.session.batch_fingerprint()


def test_prepared_decay_is_visible_while_ahead_fitting_runs(inputs, monkeypatch):  # noqa: F811 - the fixture
    import threading
    import time

    from chisurf.plugins.burst.burst_mle_analysis import demo
    from chisurf.plugins.burst.burst_mle_analysis.gui.native import create_app

    photons, table, run = _photons_and_table(Path(inputs["bur"]))
    app = create_app()
    app.model.session.set_definition(demo.SETUP)
    reference = fresh_session(run)
    _prepare(reference, inputs)
    app.model.session.set_binning(1)
    app.model.session.set_pattern_files("irf", "synthetic", [inputs["irf"]])
    app.model.session.set_pattern_files("bg", "synthetic", [inputs["bg"]])
    app.model.session.settings.micro_time_start = reference.settings.micro_time_start
    app.model.session.settings.micro_time_stop = reference.settings.micro_time_stop
    entered, release = threading.Event(), threading.Event()

    def slow_fit(_session, **_kwargs):
        entered.set()
        assert release.wait(20)
        return []

    monkeypatch.setattr(engine.MleSession, "run_batch", slow_fit)
    try:
        app.take_ahead({str(photons): table}, "search")
        deadline = time.monotonic() + 20
        while not entered.is_set() and time.monotonic() < deadline:
            app.job.poll()
            app._fit_if_waiting()
            time.sleep(0.01)
        assert entered.is_set()
        assert app.job.busy and app.model.session.decay is not None
        assert not app.busy_overlay
    finally:
        release.set()
        _run_jobs(app)
        app.close()


def test_a_dropped_preparation_merges_nothing(inputs):  # noqa: F811
    from chisurf.plugins.burst.burst_mle_analysis.gui.native import create_app

    photons, table, _run = _photons_and_table(Path(inputs["bur"]))
    app = create_app()
    app._queue_job("load_example")  # a job ahead of it: the preparation is queued
    app.take_ahead({str(photons): table}, "old")
    app.drop_ahead()
    assert app.ahead_key is None
    assert all(job[0] != "take_ahead" for job in app.__dict__.get("_queued_jobs", []))
    _run_jobs(app)
    assert app.model.session.ahead_key == ""


def test_ahead_fit_is_discarded_if_reference_g_changes_before_attach(monkeypatch):
    from chisurf.plugins.burst.burst_mle_analysis.gui.native import create_app

    app = create_app()
    queued = []
    monkeypatch.setattr(app, "_queue_job", lambda method, *args: queued.append((method, args)))
    old = {"detectors": {"G|G": {"g_factor": 1.0}}}
    current = {"detectors": {"G|G": {"g_factor": 1.436}}}
    references = {"reference": {"G|G": ["rh110.ptu"]}}
    try:
        app.take_ahead(
            {"measurement.ptu": object()}, "search", old, ["measurement.ptu"], references
        )
        app.attach_ahead(["measurement.pto/run"], current, ["measurement.ptu"], references)
        assert [method for method, _ in queued] == ["take_ahead", "fit_ahead", "take_bursts"]
        assert app._ahead_dropped.is_set()
        assert queued[-1][1][1] == current
        assert app._fit_when_ready
    finally:
        app.close()


def test_changed_g_refits_stored_bursts_instead_of_writing_ahead_results(inputs):  # noqa: F811 - the fixture
    import copy

    from chisurf.plugins.burst.burst_mle_analysis import demo
    from chisurf.plugins.burst.burst_mle_analysis.gui.native import create_app

    photons, table, run = _photons_and_table(Path(inputs["bur"]))
    app = create_app()
    old = copy.deepcopy(demo.SETUP)
    current = copy.deepcopy(old)
    det = next(iter(current["detectors"]))
    current["detectors"][det]["g_factor"] = 1.436
    try:
        app.model.session.set_definition(old)
        reference = fresh_session(run)
        _prepare(reference, inputs)
        app.model.session.set_pattern_files("irf", det, [inputs["irf"]])
        app.model.session.set_pattern_files("bg", det, [inputs["bg"]])
        app.model.session.settings.micro_time_start = reference.settings.micro_time_start
        app.model.session.settings.micro_time_stop = reference.settings.micro_time_stop
        app.take_ahead({str(photons): table}, "search", old)
        _run_jobs(app)
        stale = app.model.burst_results
        assert stale
        assert app.attach_ahead([run], current)
        _run_jobs(app)
        assert not app.job.error, app.job.error
        assert app.model.session.detectors[det]["g_factor"] == pytest.approx(1.436)
        assert app.model.burst_results and app.model.burst_results is not stale
        assert app.model.held_fingerprint == app.model.session.batch_fingerprint()
    finally:
        app.close()


def test_handoff_prepares_once_with_the_new_setup(inputs, monkeypatch):  # noqa: F811 - the fixture
    import copy

    from chisurf.plugins.burst.burst_mle_analysis import demo
    from chisurf.plugins.burst.burst_mle_analysis.gui.model import MleViewModel

    _, _, run = _photons_and_table(Path(inputs["bur"]))
    model = MleViewModel()
    settings = copy.deepcopy(demo.SETUP)
    det = next(iter(settings["detectors"]))
    settings["detectors"][det]["g_factor"] = 1.436
    events = []
    model._observers.append(lambda event: events.append((event, model.status_text)))
    # The old set_setup path reads patterns and refits before prepare_patterns, which
    # immediately discards that work. The new handoff must not call it.
    monkeypatch.setattr(model, "set_setup", lambda *_: pytest.fail("redundant setup refit"))
    model.take_bursts([run], settings, [run], references={})
    assert model.session.detectors[det]["g_factor"] == pytest.approx(1.436)
    assert model.session.outcome is not None
    assert any("Reading burst" in text for _, text in events)
    assert any("Extracting background" in text for _, text in events)


def test_ahead_without_references_prepares_once_and_fits(inputs, monkeypatch):  # noqa: F811 - the fixture
    import copy

    from chisurf.plugins.burst.burst_mle_analysis import demo
    from chisurf.plugins.burst.burst_mle_analysis.gui.model import MleViewModel

    photons, table, _run = _photons_and_table(Path(inputs["bur"]))
    model = MleViewModel()
    settings = copy.deepcopy(demo.SETUP)
    detector = next(iter(settings["detectors"]))
    settings["detectors"][detector]["g_factor"] = 1.436
    events = []
    model._observers.append(lambda event: events.append((event, model.status_text)))
    monkeypatch.setattr(model, "set_setup", lambda *_: pytest.fail("redundant setup refit"))
    model.take_ahead({str(photons): table}, "search", settings, [photons], references={})
    assert model.session.detectors[detector]["g_factor"] == pytest.approx(1.436)
    assert model.session.outcome is not None and model.burst_results
    assert any("Reading burst" in text for _, text in events)
    assert any("Extracting background" in text for _, text in events)
