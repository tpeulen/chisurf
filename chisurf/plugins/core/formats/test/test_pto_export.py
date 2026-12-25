"""Exporting analysis tables (and their measurement) into a .pto container."""

from __future__ import annotations

import json

import numpy as np
import pytest

from chisurf.plugins.core.formats import api
from chisurf.plugins.core.formats.pto import Measurement


def _csv(path, rows):
    cols = list(rows[0])
    path.write_text(
        ",".join(cols) + "\n" + "".join(",".join(str(r[c]) for c in cols) + "\n" for r in rows)
    )
    return path


def test_read_csv_columns_types(tmp_path):
    f = _csv(
        tmp_path / "t.csv",
        [
            {"file": "a-0000.ht3", "n_photons": 60, "tau_green": 2.5},
            {"file": "a-0001.ht3", "n_photons": 75, "tau_green": 3.25},
        ],
    )
    cols = api.read_csv_columns(f)
    assert cols["file"].dtype.kind == "U"
    assert cols["n_photons"].dtype == np.int64 and cols["tau_green"].dtype == np.float64
    assert cols["tau_green"].tolist() == [2.5, 3.25]


def test_tables_to_pto_round_trip(tmp_path):
    f = _csv(
        tmp_path / "bursts.csv",
        [
            {"first_photon": 10, "last_photon": 80, "tau_green": 2.5},
            {"first_photon": 200, "last_photon": 290, "tau_green": 3.1},
        ],
    )
    out = api.tables_to_pto(
        tmp_path / "m.mmfdb.pto",
        [
            {
                "name": "bursts",
                "path": str(f),
                "artifact_kind": "burst_table",
                "operation_type": "burst_lifetime_fitting",
                "row_grain": "burst",
                "algorithm": "mle",
                "parameters": {"model": "fit23", "r0": 0.38},
                "units": {"tau_green": "nanoseconds"},
                "items": {"tau_green": "_mmfdb_burst_column.tau_green"},
            }
        ],
        metadata={"flr_sample": {"sample_description": "test sample"}},
    )
    assert out.is_file()
    m = Measurement.open(out)
    try:
        store = m.get_store("bursts")
        rows = __import__("chisurf.core.datastore", fromlist=["rows_from_table"]).rows_from_table(
            store
        )
        assert [r["first_photon"] for r in rows] == [10, 200]
        assert np.allclose([r["tau_green"] for r in rows], [2.5, 3.1])
        assert not m.verify()
    finally:
        m.close()


def test_spec_validation(tmp_path):
    with pytest.raises(ValueError, match="required"):
        api.tables_to_pto(tmp_path / "x.pto", [{"name": "t", "table": {"a": [1]}}])
    with pytest.raises(ValueError, match="exactly one"):
        api.tables_to_pto(
            tmp_path / "x.pto",
            [
                {
                    "name": "t",
                    "artifact_kind": "burst_table",
                    "operation_type": "analysis",
                    "row_grain": "burst",
                }
            ],
        )


def test_readme_sidecar_says_raw_is_external():
    from chisurf.plugins.core.formats.pto import readme_text

    embedded, sidecar = readme_text(False), readme_text(True)
    assert "No external references" in embedded
    assert "No external references" not in sidecar
    assert "NOT embedded" in sidecar and "Full specification:" in sidecar
    assert sidecar.isascii()


def test_the_export_leaves_the_measurements_own_container_alone(tmp_path):
    """It began a container with the measurement's name in the folder of the export and renamed it:
    the container of the measurement itself, analyses included, was gone."""
    raw = tmp_path / "m000.ptu"
    raw.write_bytes(b"photons")
    own = tmp_path / "m000.pto"
    own.write_bytes(b"the user's analyses")
    table = {
        "name": "bursts",
        "table": {"n": [1, 2]},
        "artifact_kind": "burst_table",
        "operation_type": "burst_selection",
        "row_grain": "burst",
    }

    out = api.tables_to_pto(tmp_path / "paper.mmfdb.pto", [table], raw=[raw])

    assert own.read_bytes() == b"the user's analyses"
    assert out.is_file() and sorted(f.name for f in tmp_path.glob("*.pto")) == [
        "m000.pto",
        "paper.mmfdb.pto",
    ]
