"""Burst folder -> container import, against real data.

The fixture is a real 2014 T4L burstwise tree (87 measurement stems, pulled
from the deposition server): ``bi4_bur`` bursts, ``bg4``/``br4`` MLE
companions, ``BIDs`` photon indices, an ``Info`` folder, and an ``.mti``
mapping each stem to its original TTTR path and duration.
"""

from __future__ import annotations

import importlib.util
import pathlib

import numpy as np
import pytest

from chisurf.plugins.core.formats.fluorescence.burst_folder_import import (
    BurstFolderImportError,
    convert_folder,
    dictionary_columns,
    parse_info,
    parse_mti,
    read_burst_folder_table,
    rename_columns,
    scan_folder,
)

#: A folder of the Seidel-lab programs with 45 measurements, from ndXplorer's repository.
SAMPLE = (
    pathlib.Path(importlib.util.find_spec("ndxplorer").origin).parents[1]
    / "tests/mfd/burstwise_All 0.1500#30"
)
pytestmark = pytest.mark.skipif(not SAMPLE.is_dir(), reason="ndXplorer without its source tree")


# -- the folder is read correctly ----------------------------------------------


def test_scan_finds_tables_info_and_mti():
    inv = scan_folder(SAMPLE)
    assert len(inv["tables"]) == 45
    roles = inv["tables"]["m000"]
    assert "bursts" in roles and roles["bursts"].name.endswith(".bur")
    assert roles["mle G|G"].name.endswith(".bg4")
    assert roles["mle R|G"].name.endswith(".br4")
    assert inv["info"] is not None and inv["info"].name.endswith(".txt")
    assert inv["mti"] is not None


def test_folder_name_parameters_are_parsed():
    inv = scan_folder(SAMPLE)
    assert inv["parameters"]["min_photons"] == 30
    assert inv["parameters"]["threshold"] == pytest.approx(0.15)


def test_burst_table_deinterleaves_and_keeps_columns():
    inv = scan_folder(SAMPLE)
    path = inv["tables"]["m000"]["bursts"]
    lines = path.read_text().splitlines()[1:]  # a row of zeros, a burst, a row of zeros, ...
    table = read_burst_folder_table(path)
    first = [float(line.split("\t")[0]) for line in lines[1::2]]
    assert table["First Photon"].tolist() == first and len(first) == 77
    assert (table["Number of Photons"] >= 30).all()


def test_info_file_parses_analysis_parameters():
    inv = scan_folder(SAMPLE)
    params = parse_info(inv["info"])
    assert params["reading routine"] == "SPC 830"
    assert float(params["Laser repetition time"]) == pytest.approx(13.596)
    assert params["G-factor channels.[0]"] == "130"


def test_mti_maps_stems_to_original_paths():
    inv = scan_folder(SAMPLE)
    mti = parse_mti(inv["mti"])
    assert len(mti) == 45
    (length_ms,) = [value for path, value in mti.items() if path.endswith("\\m000.spc")]
    assert length_ms == pytest.approx(104220.241751)


# -- renaming to dictionary terms -----------------------------------------------


def test_dictionary_loads_the_45_terms():
    d = dictionary_columns()
    assert len(d) >= 40
    assert "First Photon" in d
    assert d["Tau (G|G)"]["term"] == "_mmfdb_burst_column.tau_green"


def test_a_name_spelled_differently_gets_the_dictionary_spelling():
    cols = [
        "Mean Macrotime (ms)",  # old spelling
        "Tau  (R|G)",  # double space -> the dictionary spelling
        "First Photon",  # already conformant
        "Something New",  # unknown -> flagged, not coined
    ]
    renames, unmapped = rename_columns(cols)
    assert renames == {
        "Mean Macrotime (ms)": "Mean Macro Time (ms)",
        "Tau  (R|G)": "Tau (R|G)",
    }
    assert unmapped == ["Something New"]


def test_the_detector_names_of_an_old_folder_are_kept_and_reported():
    """Old burst files are not translated (chisurf.core.fluorescence.detector_names)."""
    table = read_burst_folder_table(scan_folder(SAMPLE)["tables"]["m000"]["bursts"])
    renames, unmapped = rename_columns(list(table))
    assert renames == {}
    assert "Mean Macrotime (green) (ms)" in unmapped and "Number of Photons (red)" in unmapped
    assert "Number of Photons" in table and "Number of Photons" not in unmapped


# -- conversion -----------------------------------------------------------------


def test_convert_folder_reports_without_source(tmp_path):
    """No resolver: stems are reported, nothing is written, no guessing."""
    report = convert_folder(SAMPLE, out_dir=tmp_path, dry_run=False)
    assert report.stems and not report.containers
    assert all("<no source TTTR>" in v for v in report.unmapped_columns.values())


def test_convert_one_measurement_writes_container(tmp_path):
    """With a resolver returning a real TTTR, one container is written.

    The container is created beside the instrument file (the
    ``write_burst_artifact`` convention), so the fixture TTTR is copied into
    tmp_path first.
    """
    pytest.importorskip("tttrlib")
    raw_src = pathlib.Path(__file__).resolve().parents[1] / "data" / "clsm" / "Leica_SP5.ptu"
    raw = tmp_path / "m000.ptu"
    raw.write_bytes(raw_src.read_bytes())

    own = raw.with_suffix(".pto")  # the measurement has a container of its own already
    own.write_bytes(b"the user's analyses")

    def resolver(stem, mti):
        # only the first stem, to keep the test fast
        return raw if stem == "m000" else None

    report = convert_folder(SAMPLE, source_resolver=resolver, out_dir=tmp_path)
    assert len(report.containers) == 1
    assert own.read_bytes() == b"the user's analyses", "the import took its name for a while"
    from chisurf.plugins.core.formats.pto import Measurement

    with Measurement.open(report.containers[0]) as m:
        run = f"{SAMPLE.name}/bursts"  # the tree is the run
        uid = m._resolve(run)
        assert m.tag(uid, "_mmfdb_artifact.row_grain") == "burst"
        store = m.get_store(run)
        names = [str(n) for n in store.column_names()]
        assert "Mean Macro Time (ms)" in names
        assert "Mean Macrotime (green) (ms)" in names  # an old detector name is kept
        # provenance settings carried
        prov = m.provenance(uid)
        assert prov["operation"] == "burst_selection"
        settings = prov["settings"]
        assert settings["folder_parameters"]["min_photons"] == 30
        assert settings["info"]["reading routine"] == "SPC 830"
        assert settings["column_renames"] == {}
    (unmapped,) = (v for k, v in report.unmapped_columns.items() if k.endswith("/bursts"))
    assert "Mean Macrotime (green) (ms)" in unmapped  # and reported
