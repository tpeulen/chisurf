import numpy as np
import pytest

from chisurf.plugins.spectra_downloader.mmfdb_adapter import FluorophoreDatabase


@pytest.fixture
def db():
    # Use an in-memory database for testing
    return FluorophoreDatabase(":memory:")


def name_of(db, probe_id):
    query = "SELECT chromophore_name FROM probes WHERE probe_id = ?"
    return db.conn.execute(query, (probe_id,)).fetchone()[0]


def test_connection_and_version(db):
    assert db.conn is not None
    assert db.get_schema_version() >= 4


def test_probe_types(db):
    tid = db.add_probe_type("organic", "Organic Dye")
    assert isinstance(tid, int)
    types = db.get_probe_types()
    assert any(t["type_name"] == "organic" for t in types)


def test_a_with_block_leaves_the_database_open(db):
    tid = db.add_probe_type("organic", "Organic Dye")
    pid = db.add_probe("Reusable Dye", tid)

    with db:
        assert name_of(db, pid) == "Reusable Dye"

    assert name_of(db, pid) == "Reusable Dye"


def test_probe_crud_and_validation(db):
    tid = db.add_probe_type("organic", "Organic Dye")

    # Valid probe
    pid = db.add_probe("Alexa 488", tid, category="organic_dye", probe_origin="extrinsic")
    assert pid > 0

    # Invalid category
    with pytest.raises(ValueError, match="Invalid category"):
        db.add_probe("Bad Dye", tid, category="unknown")

    # Invalid origin
    with pytest.raises(ValueError, match="Invalid probe_origin"):
        db.add_probe("Bad Dye", tid, probe_origin="alien")


def test_an_optical_property_is_stored_under_its_canonical_name(db):
    tid = db.add_probe_type("organic", "Organic Dye")
    pid = db.add_probe("Normal Dye", tid)
    db.add_optical_property(pid, "ηfl", "0.92")
    rows = db.conn.execute(
        "SELECT property_name, property_value FROM optical_properties WHERE probe_id = ?", (pid,)
    ).fetchall()
    assert [tuple(row) for row in rows] == [("qy", "0.92")]


def test_a_spectrum_needs_as_many_values_as_wavelengths(db):
    pid = db.add_probe("Dye", db.add_probe_type("organic", "Organic Dye"))
    with pytest.raises(ValueError, match="same shape"):
        db.add_spectrum(pid, "absorption", np.array([400, 500]), np.array([0]))
