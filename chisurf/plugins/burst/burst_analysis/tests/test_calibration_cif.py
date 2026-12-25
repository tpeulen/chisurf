import shutil

import pytest

from chisurf.plugins.burst.burst_analysis.calibration_cif import (
    calibration_cif,
    detector_calibration_categories,
)


def _categories():
    return detector_calibration_categories(
        {
            "calibrated_at": "2026-11-16T12:00:00+00:00",
            "colours": {"G": {"g_factor": {"G|G": {"g": 1.436}}}},
        },
        {"setup_name": "Detector setup", "detectors": {"G|G": {"l1": 0.03, "l2": 0.04}}},
    )


def test_detector_calibration_uses_dictionary_names_and_validates():
    from mmfdb.schema.cif_validate import read_cif, validate_cif

    text = calibration_cif(_categories())
    assert validate_cif(text) == []
    _, categories = read_cif(text)
    row = categories["mmfdb_setup_calibration"]
    assert "g_factor" in row["items"]
    assert "1.436" in row["rows"][0]
    assert set(categories) == {"mmfdb_setup", "mmfdb_setup_calibration"}


def test_legacy_timestamp_and_setup_identity_are_not_invented():
    assert detector_calibration_categories({"colours": {}}, {"setup_name": "Setup"}) == {}
    assert detector_calibration_categories({"calibrated_at": "2026-11-16T12:00:00Z"}, {}) == {}


def test_invalid_dictionary_content_is_rejected_before_writing():
    categories = _categories()
    categories["mmfdb_setup_calibration"][0]["g_factor"] = "not a number"
    with pytest.raises(ValueError, match="Invalid detector calibration CIF"):
        calibration_cif(categories)


def test_report_rebuild_preserves_original_calibration_snapshot():
    from chisurf.plugins.burst.burst_analysis.calibration_report import build_report

    original = _categories()
    report = build_report(
        original, {}, {"setup_name": "Edited later", "detectors": {"G|G": {"l1": 0.8}}}
    )
    assert report["mmfdb_setup_calibration"] == original["mmfdb_setup_calibration"]
    assert report["mmfdb_setup"] == original["mmfdb_setup"]


def test_validated_companion_roundtrips_with_json_report(tmp_path):
    from mmfdb.schema.cif_validate import validate_cif

    from chisurf.plugins.burst.burst_analysis.calibration_report import read_report, write_report
    from chisurf.plugins.core.formats.pto import Measurement
    from chisurf.plugins.core.pto_inspector.test.test_core import PTU

    if not PTU.exists():
        pytest.skip("instrument sample unavailable")
    raw = tmp_path / "measurement.ptu"
    shutil.copy(PTU, raw)
    report = {"schema": "chisurf.burst_calibration/1", **_categories()}
    path = write_report(raw, report, tmp_path / "analyses")
    assert read_report(path) == report
    with Measurement.open(path, writable=False) as measurement:
        text = measurement.get_blob("burst_calibration.cif").decode()
        assert validate_cif(text) == []
        uid = measurement._f.find("burst_calibration.cif")
        assert measurement.parents(uid)
