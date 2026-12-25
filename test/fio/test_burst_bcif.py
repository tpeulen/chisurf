"""BinaryCIF burst tables round-trip and remain readable by an independent reader."""

import numpy as np

from chisurf.core.datastore import column_names
from chisurf.plugins.core.formats.fluorescence.burst_bcif import (
    read_burst_bcif,
    write_burst_bcif,
    write_burst_cif,
)


def test_burst_bcif_round_trips_columns_and_provenance(tmp_path):
    table = {
        "First File": np.array(["m.ptu", "m.ptu"]),
        "Last File": np.array(["m.ptu", "m.ptu"]),
        "First Photon": np.array([1, 2**31 + 9], dtype=np.int64),
        "Last Photon": np.array([4, 2**31 + 15], dtype=np.int64),
        "Number of Photons": np.array([4, 7]),
        "tau_green": np.array([1.234567890123, 2.345678901234]),
        "Tau (G|G)": np.array([1.2, np.nan]),
        "Detector label": np.array(["green", "rot-grün"]),
    }
    provenance = {
        "operation_id": "search-1",
        "operation_type": "burst_selection",
        "settings": {"min_photons": 60},
        "source": "m.ptu",
    }
    path = tmp_path / "bursts.bcif"
    write_burst_bcif(path, table, provenance=provenance)
    result, metadata = read_burst_bcif(path)
    assert set(column_names(result)) == set(table)
    for name, expected in table.items():
        np.testing.assert_equal(np.asarray(result[name]), expected)
    assert metadata == provenance
    from chisurf.plugins.core.formats.classify import classify
    from chisurf.plugins.core.table_viewer.gui.app import columns_for_dataset

    assert classify(path) == "table"
    assert columns_for_dataset(path)["First Photon"].tolist() == [1, 2**31 + 9]

    import ihm.format_bcif

    from chisurf.plugins.core.formats.fluorescence.burst_bcif import _Rows

    rows = _Rows(["id", "file", "first_photon", "last_photon", "tau_green"], floats=["tau_green"])
    with path.open("rb") as stream:
        reader = ihm.format_bcif.BinaryCifReader(stream, {"_mmfdb_burst": rows})
        while reader.read_file():
            pass
    assert [
        (int(r["id"]), r["file"], int(r["first_photon"]), int(r["last_photon"])) for r in rows.rows
    ] == [(1, "m.ptu", 1, 4), (2, "m.ptu", 2**31 + 9, 2**31 + 15)]
    assert [r["tau_green"] for r in rows.rows] == table["tau_green"].tolist()


def test_written_categories_validate_against_mmfdb_and_flrcif_dictionaries(tmp_path):
    import io

    import ihm.format
    import ihm.format_bcif
    import msgpack
    from mmfdb.schema.cif_validate import validate_cif

    from chisurf.plugins.core.formats.fluorescence.burst_bcif import _Rows

    path = tmp_path / "bursts.bcif"
    write_burst_bcif(
        path,
        {
            "First File": ["sample.ptu"],
            "Last File": ["sample.ptu"],
            "First Photon": [1],
            "Last Photon": [3],
            "Number of Photons (G|G)": [3],
            "S prompt G|G (photons) | 10:250": [2],
            "S prompt G|G (photons) | 10:249": [2],
        },
        provenance={
            "operation_id": "search-1",
            "operation_type": "burst_selection",
            "settings": {
                "min_photons": 60,
                "selected_setup": "MT200",
                "detectors": {
                    "G|G": {
                        "chs": [0, 1],
                        "g_factor": 1.436123456789,
                        "l1": 0.03123456789,
                        "l2": 0.02,
                        "micro_time_ranges": [[10, 250]],
                    }
                },
                "windows": {"windows": {"prompt": [10, 250]}, "micro_time_resolution_ps": 16.0},
            },
        },
    )
    categories = msgpack.unpackb(path.read_bytes(), raw=False)["dataBlocks"][0]["categories"]
    handlers = {
        category["name"]: _Rows([column["name"] for column in category["columns"]])
        for category in categories
    }
    with path.open("rb") as stream:
        reader = ihm.format_bcif.BinaryCifReader(stream, handlers)
        while reader.read_file():
            pass
    output = io.StringIO()
    writer = ihm.format.CifWriter(output)
    writer.start_block("validation")
    for category in categories:
        with writer.loop(
            category["name"], [column["name"] for column in category["columns"]]
        ) as loop:
            for row in handlers[category["name"]].rows:
                loop.write(**row)
    writer.flush()
    assert validate_cif(output.getvalue()) == []
    window = handlers["_mmfdb_setup_pie_window"].rows[0]
    assert (int(window["start"]), int(window["end"])) == (10, 249)
    assert handlers["_mmfdb_setup_detector_channel"].rows[0]["name"] == "G|G"
    channel = handlers["_mmfdb_setup_detector_channel"].rows[0]
    assert float(channel["g_factor"]) == 1.436123456789
    assert float(channel["l1"]) == 0.03123456789
    cols = {row["name"]: row for row in handlers["_mmfdb_column"].rows}
    assert int(cols["Number of Photons (G|G)"]["detector_channel_id"]) == 1
    assert int(cols["S prompt G|G (photons) | 10:250"]["pie_window_id"]) == 1
    assert cols["S prompt G|G (photons) | 10:249"]["pie_window_id"] is None


def test_burst_bcif_keeps_both_files_for_a_cross_file_burst(tmp_path):
    table = {
        "First File": ["a.ptu"],
        "Last File": ["b.ptu"],
        "First Photon": [12],
        "Last Photon": [2],
    }
    path = write_burst_bcif(tmp_path / "cross-file.bcif", table, provenance={})
    result, _ = read_burst_bcif(path)
    assert np.asarray(result["First File"]).tolist() == ["a.ptu"]
    assert np.asarray(result["Last File"]).tolist() == ["b.ptu"]


def test_standard_reader_sees_complete_unicode_file_names(tmp_path):
    import ihm.format_bcif

    from chisurf.plugins.core.formats.fluorescence.burst_bcif import _Rows

    path = write_burst_bcif(
        tmp_path / "unicode.bcif",
        {
            "First File": ["grün.ptu", "z.ptu"],
            "Last File": ["grün.ptu", "z.ptu"],
            "First Photon": [1, 1],
            "Last Photon": [2, 2],
        },
        provenance={},
    )
    rows = _Rows(["file", "last_file"])
    with path.open("rb") as stream:
        reader = ihm.format_bcif.BinaryCifReader(stream, {"_mmfdb_burst": rows})
        reader.read_file()
    assert rows.rows == [
        {"file": "grün.ptu", "last_file": "grün.ptu"},
        {"file": "z.ptu", "last_file": "z.ptu"},
    ]


def test_reads_a_t4l_style_standard_category_without_embedded_payload(tmp_path):
    import msgpack

    path = tmp_path / "t4l.bcif"

    def numeric(name, value, dtype, code):
        return {
            "name": name,
            "data": {
                "data": np.array([value], dtype=dtype).tobytes(),
                "encoding": [{"kind": "ByteArray", "type": code}],
            },
        }

    doc = {
        "version": "0.3.0",
        "encoder": "T4L test",
        "dataBlocks": [
            {
                "header": "bursts",
                "categories": [
                    {
                        "name": "_mmfdb_burst",
                        "rowCount": 1,
                        "columns": [
                            numeric("id", 1, "<i4", 3),
                            numeric("first_photon", 2**31 + 9, "<f8", 33),
                            numeric("last_photon", 2**31 + 15, "<f8", 33),
                        ],
                    }
                ],
            }
        ],
    }
    path.write_bytes(msgpack.packb(doc, use_bin_type=True))
    result, metadata = read_burst_bcif(path)
    assert np.asarray(result["first_photon"]).tolist() == [2**31 + 9]
    assert np.asarray(result["last_photon"]).tolist() == [2**31 + 15]
    assert metadata == {}
    from ndxplorer.io.loading import load

    source = load(str(path))
    assert source.column_items(source.parameter_names.index("First Photon")).tolist() == [2**31 + 9]
    assert source.column_items(source.parameter_names.index("Last Photon")).tolist() == [2**31 + 15]


def test_ndx_reads_a_chisurf_binary_cif_with_its_provenance(tmp_path):
    from ndxplorer.io.loading import load

    path = tmp_path / "bursts.bcif"
    provenance = {
        "operation_type": "burst_selection",
        "settings": {"channel_settings": {"windows": {}, "detectors": {"G|G": {}, "R|G": {}}}},
    }
    write_burst_bcif(
        path,
        {
            "First File": ["sample.ptu"],
            "Last File": ["sample.ptu"],
            "First Photon": [1],
            "Last Photon": [3],
        },
        provenance=provenance,
    )
    source = load(str(path))
    assert source.size == 1
    assert source.provenance["record"] == provenance


def test_text_cif_preserves_small_floating_point_measurements(tmp_path):
    from mmfdb.schema.cif_validate import read_cif, validate_cif

    path = write_burst_cif(
        tmp_path / "bursts.cif",
        {
            "First Photon": [1],
            "Last Photon": [4],
            "duration_ms": [0.000123456789],
        },
        provenance={},
    )
    text = path.read_text()
    assert validate_cif(text) == []
    _block, categories = read_cif(text)
    burst = categories["mmfdb_burst"]
    value = burst["rows"][0][burst["items"].index("duration_ms")]
    assert float(value) == 0.000123456789


def test_standard_column_metadata_preserves_dictionary_units(tmp_path):
    from mmfdb.schema.cif_validate import read_cif, validate_cif

    path = write_burst_cif(
        tmp_path / "units.cif",
        {
            "First Photon": [1],
            "Last Photon": [4],
            "Duration (ms)": [0.25],
            "Tau (G|G)": [1.3],
        },
        provenance={},
    )
    text = path.read_text()
    assert validate_cif(text) == []
    _, categories = read_cif(text)
    category = categories["mmfdb_column"]
    rows = [dict(zip(category["items"], row)) for row in category["rows"]]
    units = {row["name"]: row["units"] for row in rows}
    assert units["Duration (ms)"] == "milliseconds"
    assert units["Tau (G|G)"] == "nanoseconds"


def test_structural_binary_cif_is_not_classified_as_a_burst_table(tmp_path):
    import msgpack

    from chisurf.plugins.core.formats.classify import classify

    path = tmp_path / "structure.bcif"
    path.write_bytes(
        msgpack.packb(
            {
                "dataBlocks": [
                    {
                        "header": "structure",
                        "categories": [{"name": "_atom_site", "rowCount": 0, "columns": []}],
                    }
                ]
            },
            use_bin_type=True,
        )
    )
    assert classify(path) == "structure"
