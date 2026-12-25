"""Setup-reference QC must not be confused with burst/acquisition QC."""

import pytest


def test_missing_reference_measurements_are_visible_not_green(tmp_path):
    from chisurf.plugins.core.acq.gui.record_app import RecordModel
    from chisurf.plugins.core.acq.gui.setup_quality import SetupQualityModel

    m = RecordModel(output_dir=tmp_path)
    qc = SetupQualityModel(m)
    rows = qc.quality_rows()
    assert {r["dye"] for r in rows} >= {"Rh110", "Alexa647"}
    assert all(r["status"] == "missing" for r in rows)
    assert all(r["value"] == "—" for r in rows)
    m.close()


def test_reference_fits_are_stored_and_compared_only_at_matching_conditions(tmp_path):
    from chisurf.plugins.core.acq.gui.record_app import RecordModel
    from chisurf.plugins.core.acq.gui.setup_quality import SetupQualityModel

    m = RecordModel(output_dir=tmp_path)
    qc = SetupQualityModel(m)
    qc.dye = "Rh110"
    qc.lifetime_ns = "4.1"
    qc.diffusion_ms = ".4"
    qc.brightness_khz = "20"
    qc.laser_nm = "488"
    qc.power_uw = "5"
    qc.optics = "test optics"
    qc.detector = "green0"
    qc.excitation = "cw"
    qc.file = "fitted_reference.ptu"
    qc.fit_notes = "External fit; background corrected."
    assert qc.save_reference(), qc.message
    records = qc.history.records()
    assert len(records) == 1
    assert records[0]["provenance"]["lifetime_ns"] == pytest.approx(4.1)
    assert records[0]["provenance"]["timestamp_kind"] == "entry_time"
    assert records[0]["provenance"]["measurement_time"] is None
    assert records[0]["power_verified"] is False
    rows = [r for r in qc.quality_rows() if r["dye"] == "Rh110"]
    assert len(rows) == 3
    assert all(r["status"] not in ("pass", "within reference") for r in rows)
    assert any(r["metric"] == "Diffusion time" and r["value"] == pytest.approx(0.4) for r in rows)
    # the stamp is UTC: compare with the UTC date (the local one differs around midnight)
    from datetime import datetime, timezone  # noqa: PLC0415

    assert datetime.now(timezone.utc).date().isoformat() in records[0]["timestamp_utc"]
    m.close()


def test_setup_quality_is_reachable_in_record_app(tmp_path):
    from chisurf.plugins.core.acq.gui.record_app import RecordApp, RecordModel
    from chisurf.plugins.microscopy.imaging_emtk.testing import Driver

    model = RecordModel(output_dir=tmp_path)
    model.ui_mode = "advanced"
    model.ui_mode_changed()
    app = RecordApp(model)
    try:
        ui = Driver(app, (1500, 950))
        app.focus_dock("setup_quality")
        ui.draw(3)
        assert "process_control" in app.item_rects
        # no reference yet: the process control says so (one table, filled as references come)
        assert any("No references yet" in text for text in ui.strings())
        assert any("(simulation)" in text for text in ui.strings())
        # the entry-time note is the Save reference button's tooltip, under New reference
        assert any("New reference" in text for text in ui.strings())
    finally:
        app.close()


def test_quality_rows_cache_and_external_change_invalidation(tmp_path, monkeypatch):
    from chisurf.plugins.core.acq.gui.record_app import RecordModel
    from chisurf.plugins.core.acq.gui.setup_quality import SetupQualityModel
    from chisurf.plugins.core.acq.live.reference_history import ReferenceHistory

    m = RecordModel(output_dir=tmp_path)
    qc = SetupQualityModel(m)
    calls = []
    original = ReferenceHistory.records

    def counted(history):
        calls.append(1)
        return original(history)

    monkeypatch.setattr(ReferenceHistory, "records", counted)
    assert qc.quality_rows()[0]["status"] == "missing"
    qc.quality_rows()
    assert len(calls) == 1
    qc.lifetime_ns, qc.diffusion_ms, qc.brightness_khz = "4.1", ".4", "20"
    qc.laser_nm, qc.power_uw, qc.optics, qc.detector = "488", "5", "optics", "green0"
    assert qc.save_reference(), qc.message
    assert qc.quality_rows()[0]["status"] != "missing"
    assert len(calls) == 2
    # Atomic replacement by an independent writer must invalidate the cached rows.
    external = qc.history
    record = original(external)[0]
    fields = {
        key: value for key, value in record.items() if key not in ("uid", "stored_at_utc", "key")
    }
    fields["dye"] = "Alexa647"
    external.add(**fields)
    assert qc.quality_rows()[3]["status"] != "missing"
    assert len(calls) == 3
    m.close()


def test_verified_bounds_produce_per_metric_verdicts_only(tmp_path):
    from datetime import datetime, timezone  # noqa: PLC0415

    from chisurf.plugins.core.acq.gui.record_app import RecordModel
    from chisurf.plugins.core.acq.gui.setup_quality import SetupQualityModel

    m = RecordModel(output_dir=tmp_path)
    qc = SetupQualityModel(m)
    history = qc.history
    record = history.add(
        timestamp_utc=datetime.now(timezone.utc),
        dye="Rh110",
        laser_nm=488.0,
        power_uw=5.0,
        power_verified=True,
        excitation_mode="cw",
        optical_configuration="optics",
        detector="green0",
        tau_diff_s=0.0004,
        brightness_cps=20000.0,
        provenance={"lifetime_ns": 4.1},
    )
    history.set_bounds(record, {"tau_diff_s": {"max": 0.0003}})
    rows = {row["metric"]: row["status"] for row in qc.quality_rows() if row["dye"] == "Rh110"}
    assert rows == {
        "Lifetime": "no_verdict",
        "Diffusion time": "recommend_inspection",
        "Brightness": "no_bounds",
    }
    history.set_bounds(
        record, {"tau_diff_s": {"max": 0.0003}, "brightness_cps": {"min": 10000.0, "max": 30000.0}}
    )
    rows = {row["metric"]: row["status"] for row in qc.quality_rows() if row["dye"] == "Rh110"}
    assert rows == {
        "Lifetime": "no_verdict",
        "Diffusion time": "recommend_inspection",
        "Brightness": "within_reference",
    }
    m.close()


def test_history_follows_output_directory_and_separates_simulation(tmp_path):
    from chisurf.plugins.core.acq.gui.record_app import RecordModel
    from chisurf.plugins.core.acq.gui.setup_quality import SetupQualityModel

    m = RecordModel(output_dir=tmp_path)
    qc = SetupQualityModel(m)
    qc.lifetime_ns, qc.diffusion_ms, qc.brightness_khz = "4.1", ".4", "20"
    qc.laser_nm, qc.power_uw, qc.optics, qc.detector = "488", "5", "optics", "green0"
    m.output_dir = tmp_path / "simulator"
    assert qc.save_reference(), qc.message
    assert len(qc.history.records()) == 1
    m.output_dir = tmp_path
    assert qc.history.records() == []
    assert not (tmp_path / "setup-reference-history.json").exists()
    m.close()


def test_settings_storage_cannot_mix_simulated_and_real_references(tmp_path, monkeypatch):
    from chisurf.plugins.core.acq.gui.record_app import RecordModel
    from chisurf.plugins.core.acq.gui.setup_quality import SetupQualityModel
    from chisurf.plugins.core.acq.live import settings_file

    real_dir = tmp_path / "real"
    real_dir.mkdir()
    path = tmp_path / "settings.json"
    settings_file.save(
        settings_file.new_settings(
            storage={
                "local_directory": str(real_dir),
                "archive_directory": str(tmp_path / "archive"),
            }
        ),
        path,
    )
    m = RecordModel(output_dir=tmp_path / "initial")
    qc = SetupQualityModel(m)
    qc.lifetime_ns, qc.diffusion_ms, qc.brightness_khz = "4.1", ".4", "20"
    qc.laser_nm, qc.power_uw, qc.optics, qc.detector = "488", "5", "optics", "green0"
    assert m.load_settings_path(path)
    assert m.output_dir == real_dir
    # The default photon simulator has no connected simulated rig.
    assert m.source_kind == "simulator" and not m.simulation_connected
    assert qc.save_reference(), qc.message
    assert (real_dir / "setup-reference-history-simulation.json").exists()
    m.source_kind = "device"
    assert qc.history.records() == []
    assert not (real_dir / "setup-reference-history.json").exists()
    # A still-attached simulated rig remains simulated even if source selection changes.
    monkeypatch.setattr(RecordModel, "simulation_connected", property(lambda self: True))
    assert len(qc.history.records()) == 1
    monkeypatch.undo()
    m.close()


def test_setup_quality_is_hidden_outside_advanced_mode(tmp_path):
    from chisurf.plugins.core.acq.gui.record_app import RecordApp, RecordModel
    from chisurf.plugins.microscopy.imaging_emtk.testing import Driver

    model = RecordModel(output_dir=tmp_path)
    app = RecordApp(model)
    try:
        ui = Driver(app, (1500, 950))
        app.focus_dock("setup_quality")
        ui.draw(3)
        assert "process_control" not in app.item_rects
        model.ui_mode = "advanced"
        model.ui_mode_changed()
        app.focus_dock("setup_quality")
        ui.draw(3)
        assert "process_control" in app.item_rects
        model.ui_mode = "simple"
        model.ui_mode_changed()
        ui.draw(3)
        assert "process_control" not in app.item_rects
    finally:
        app.close()


def test_process_control_tracks_every_item_of_a_run(tmp_path):
    """A run's numbers by wildcard: every IRF (detector x PIE window) and every detector's dark
    rate is its own control chart; the hovered row's series is the tooltip plot."""
    import json
    from types import SimpleNamespace

    from chisurf.plugins.core.acq.gui.setup_quality import SetupQualityModel

    cal = tmp_path / "calibration"
    cal.mkdir()
    lines = []
    for k in range(8):
        values = {
            f"irf/{lab}.fwhm_ns": 0.30
            + 0.004 * ((-1) ** k)
            + (0.2 if (lab == "R (2) delayed" and k == 7) else 0)
            for lab in ("G (1) prompt", "G (1) delayed", "R (2) prompt", "R (2) delayed")
        }
        lines.append(
            json.dumps({"step": "irf", "time": f"2026-11-{10 + k}T09:00:00", "values": values})
        )
        lines.append(
            json.dumps(
                {
                    "step": "dark",
                    "time": f"2026-11-{10 + k}T09:05:00",
                    "values": {
                        "background/GVV (4).rate_hz": 300.0 + k,
                        "background/RVV (3).rate_hz": 150.0 - k,
                    },
                }
            )
        )
    lines.append(
        json.dumps({"step": "irf", "stopped": "abort", "values": {"irf/G (1) prompt.fwhm_ns": 9.0}})
    )
    (cal / "reference_history.jsonl").write_text("\n".join(lines))
    model = SimpleNamespace(output_dir=tmp_path, source_kind="device", simulation_connected=False)
    qc = SetupQualityModel(model)
    series = {s["id"]: s for s in qc.spc_series()}
    assert {
        f"irf_fwhm:{lab}"
        for lab in ("G (1) prompt", "G (1) delayed", "R (2) prompt", "R (2) delayed")
    } <= set(series)
    assert {"dark:GVV (4)", "dark:RVV (3)"} <= set(series)
    assert series["irf_fwhm:G (1) prompt"]["n"] == 8  # the stopped run is not a reference
    assert series["irf_fwhm:R (2) delayed"]["level"] == "red"  # its jump
    rows = qc.spc_rows()
    assert qc.spc_selected == "irf_fwhm:R (2) delayed"  # the worst one is shown first
    x, y = qc.spc_preview(next(r for r in rows if r["id"] == "dark:GVV (4)"))
    assert list(x) == [float(k) for k in range(8)] and y[0] == 300.0  # days since the first run


def test_runs_carry_their_date_and_room_temperature(tmp_path):
    """Every run's time is the chart's date axis; the room temperature recorded with each run
    (a CMC probe, when there is one) is its own control chart over all runs."""
    import json
    from types import SimpleNamespace

    from chisurf.plugins.core.acq.gui.record_calibration import _mean_temp
    from chisurf.plugins.core.acq.gui.setup_quality import SetupQualityModel, spc_days

    cal = tmp_path / "calibration"
    cal.mkdir()
    lines = [
        json.dumps(
            {
                "step": "irf" if k % 2 else "dark",
                "time": f"2026-11-{10 + k:02d}T09:00:00",
                "room_temp_c": 21.0 + 0.1 * k,
                "values": {},
            }
        )
        for k in range(7)
    ]
    (cal / "reference_history.jsonl").write_text("\n".join(lines))
    qc = SetupQualityModel(
        SimpleNamespace(output_dir=tmp_path, source_kind="device", simulation_connected=False)
    )
    room = next(s for s in qc.spc_series() if s["id"] == "room_temp:all runs")
    assert room["n"] == 7 and list(spc_days(room)) == [float(k) for k in range(7)]
    row = next(r for r in qc.spc_rows() if r["id"] == "room_temp:all runs")
    assert row["when"] == "16 Nov" and "2026-11-16 09:00" in row["why"]
    assert (
        _mean_temp(21.0, 22.0) == 21.5
        and _mean_temp(None, 22.0) == 22.0
        and _mean_temp(None, None) is None
    )
