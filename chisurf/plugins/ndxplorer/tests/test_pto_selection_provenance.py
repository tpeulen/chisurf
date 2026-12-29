"""An explicit ndX handoff archives the exact population in its measurement."""

from __future__ import annotations

import json
from types import SimpleNamespace

import numpy as np
import pytest
import tttrlib

from chisurf.plugins.core.formats.address import join_address
from chisurf.plugins.ndxplorer.selection_provenance import (
    persist_burst_selection,
    read_burst_selection,
)


def test_selection_is_saved_once_with_gate_intervals_and_parent(tmp_path):
    from ndxplorer.core.data_source import DataSource
    from ndxplorer.core.gates import GateList
    from ndxplorer.io.container import open_container

    path = tmp_path / "measurement.pto"
    handle = tttrlib.PtoFile()
    assert handle.create(str(path), "test")
    table = tttrlib.DataStore()
    table.add("value", np.array([0.1, 0.5, 0.9]))
    parent = tttrlib.pto_add_store(handle, "burst_table", "run/bi4_bur/m.bur", table)
    assert handle.commit()
    handle.close()
    source = DataSource.from_columns(
        {
            "First File": ["m.ptu"] * 3,
            "Last File": ["m.ptu"] * 3,
            "First Photon": np.array([0, 20, 40]),
            "Last Photon": np.array([9, 29, 49]),
            "value": np.array([0.1, 0.5, 0.9]),
        }
    )
    source.source_paths = [str(path)]
    gates = GateList()
    gates.add_interval(4, "value", 0.3, 0.7)
    model = SimpleNamespace(
        path=f"{path}/run", source=source, gates=gates, parameter_names=source.parameter_names
    )
    app = SimpleNamespace(model=model)
    result = persist_burst_selection(app)
    assert persist_burst_selection(app) == result
    with open_container(path) as handle:
        objects = [obj for obj in handle.objects() if obj.name == result["name"]]
        assert len(objects) == 1
        document = json.loads(tttrlib.pto_read_blob(handle, result["uid"]))
        assert document["mask"] == [False, True, False]
        assert document["source"] == f"{path}/run"
        assert document["gates"][0]["column"] == "value"
        assert list(document["burst_slices"].values()) == [[[20, 29]]]
        assert int(parent) in tttrlib.pto_parents(handle, result["uid"])
    assert read_burst_selection(path, result["name"]) == document
    visible = persist_burst_selection(app, keep_mask=np.array([True, False, False]))
    visible_doc = read_burst_selection(path, visible["name"])
    assert visible_doc["mask"] == [True, False, False]
    assert list(visible_doc["burst_slices"].values()) == [[[0, 9]]]
    model.path = str(path)
    source.provenance = {"container_path": str(path), "run": "run"}
    assert persist_burst_selection(app) == result
    with pytest.raises(KeyError):
        read_burst_selection(path, "missing")


def test_non_container_inputs_are_not_written(tmp_path):
    app = SimpleNamespace(model=SimpleNamespace(path=str(tmp_path / "data.ptu")))
    assert persist_burst_selection(app) is None


def test_merged_selection_rejects_missing_source_run(tmp_path):
    from ndxplorer.core.gates import GateList
    from ndxplorer.io.loading import read

    paths, sources = [], []
    for index in range(2):
        path = tmp_path / f"measurement{index}.pto"
        handle = tttrlib.PtoFile()
        assert handle.create(str(path), "test")
        photons = handle.add("tttr_photon_stream", "ptu", "same.ptu", b"raw")
        store = tttrlib.DataStore()
        store.add("First File", ["same.ptu", "same.ptu"])
        store.add("Last File", ["same.ptu", "same.ptu"])
        store.add("First Photon", np.array([0, 20], dtype=np.int64))
        store.add("Last Photon", np.array([9, 29], dtype=np.int64))
        parent = tttrlib.pto_add_store(handle, "burst_table", f"run{index}/bi4_bur/m.bur", store)
        tttrlib.pto_describe(
            handle,
            parent,
            data_format="dstore",
            row_grain="burst",
            operation_type="burst_selection",
            derived_from=[photons],
            parameters={"L": 60},
            software="test",
        )
        assert handle.commit()
        handle.close()
        paths.append(path)
        sources.append(read(str(path), kind="pto"))
    assert sources[0].merge(sources[1], mode="rows")
    # Deliberately incomplete: second container has no burst run mapping.
    sources[0].source_runs = {str(paths[0]): f"{paths[0]}/run0"}
    model = SimpleNamespace(
        path=f"{paths[0]}/run0",
        source=sources[0],
        gates=GateList(),
        parameter_names=sources[0].parameter_names,
    )
    with pytest.raises(ValueError, match="no uniquely identified source run"):
        persist_burst_selection(SimpleNamespace(model=model), keep_mask=[True, False, False, True])


def test_merged_measurements_save_each_selection_with_its_own_run(tmp_path):
    from ndxplorer.core.gates import GateList
    from ndxplorer.io.loading import read

    paths, parents, sources = [], [], []
    for index in range(2):
        path = tmp_path / f"measurement{index}.pto"
        handle = tttrlib.PtoFile()
        assert handle.create(str(path), "test")
        photons = handle.add("tttr_photon_stream", "ptu", "same.ptu", b"raw")
        store = tttrlib.DataStore()
        store.add("First File", ["same.ptu", "same.ptu"])
        store.add("Last File", ["same.ptu", "same.ptu"])
        store.add("First Photon", np.array([0, 20], dtype=np.int64))
        store.add("Last Photon", np.array([9, 29], dtype=np.int64))
        parent = tttrlib.pto_add_store(handle, "burst_table", f"run{index}/bi4_bur/m.bur", store)
        tttrlib.pto_describe(
            handle,
            parent,
            data_format="dstore",
            row_grain="burst",
            operation_type="burst_selection",
            derived_from=[photons],
            parameters={"L": 60},
            software="test",
        )
        assert handle.commit()
        handle.close()
        paths.append(path)
        parents.append(parent)
        sources.append(read(str(path), kind="pto"))
    assert sources[0].merge(sources[1], mode="rows")
    model = SimpleNamespace(
        path=f"{paths[0]}/run0",
        source=sources[0],
        gates=GateList(),
        parameter_names=sources[0].parameter_names,
    )
    result = persist_burst_selection(
        SimpleNamespace(model=model), keep_mask=[True, False, False, True]
    )
    assert len(result["artifacts"]) == 2
    for index, artifact in enumerate(result["artifacts"]):
        document = read_burst_selection(paths[index], artifact["name"])
        assert document["source"] == f"{paths[index]}/run{index}"
        assert document["mask"] == ([True, False] if index == 0 else [False, True])
        assert list(document["burst_slices"].values()) == (
            [[[0, 9]]] if index == 0 else [[[20, 29]]]
        )
        from ndxplorer.io.container import open_container

        with open_container(paths[index]) as handle:
            assert int(parents[index]) in tttrlib.pto_parents(handle, artifact["uid"])


def test_saved_selection_is_registered_under_the_source_burst(monkeypatch, tmp_path):
    from chisurf.core.plugin import workspace_input
    from chisurf.plugins.ndxplorer.selection_provenance import register_burst_selection

    calls = []
    monkeypatch.setattr(
        workspace_input,
        "resolve_dataset",
        lambda _address: SimpleNamespace(unique_identifier="burst-uid"),
    )
    monkeypatch.setattr(
        workspace_input,
        "register_result",
        lambda address, **kwargs: calls.append((address, kwargs)),
    )
    from chisurf.plugins.ndxplorer import selection_provenance

    monkeypatch.setattr(selection_provenance, "_file_in_burst_ids_folder", lambda *_a: None)
    artifact = {"container": str(tmp_path / "m.pto"), "name": "ndx_selection/hash"}
    register_burst_selection(artifact, str(tmp_path / "m.pto" / "run"))
    assert calls == [
        (
            join_address(tmp_path / "m.pto", "ndx_selection/hash"),
            {"kind": "burst_ids", "result_of": "burst-uid", "name": "Burst IDs"},
        )
    ]


def test_saved_selection_finds_parent_through_symlink(monkeypatch, tmp_path):
    import chisurf.core.api
    from chisurf.core.plugin import workspace_input
    from chisurf.plugins.ndxplorer.selection_provenance import register_burst_selection

    actual = tmp_path / "actual"
    actual.mkdir()
    alias = tmp_path / "alias"
    alias.symlink_to(actual, target_is_directory=True)
    source = SimpleNamespace(unique_identifier="burst-uid", address=str(actual / "m.pto" / "run"))
    monkeypatch.setattr(workspace_input, "resolve_dataset", lambda _address: None)
    monkeypatch.setattr(chisurf.core.api, "dataset_objects", lambda: [source])
    calls = []
    from chisurf.plugins.ndxplorer import selection_provenance

    monkeypatch.setattr(selection_provenance, "_file_in_burst_ids_folder", lambda *_a: None)
    monkeypatch.setattr(
        workspace_input, "register_result", lambda address, **kwargs: calls.append(kwargs)
    )
    register_burst_selection(
        {"container": str(actual / "m.pto"), "name": "ndx_selection/hash"},
        str(alias / "m.pto" / "run"),
    )
    assert calls[0]["result_of"] == "burst-uid"


def _touch(path):
    path.write_text("{}")
    return path


def test_burst_ids_are_filed_in_a_folder_of_their_burst_run(tmp_path):
    """The first export makes the ``Burst IDs`` group under the run; the next export joins it."""
    import chisurf as cs
    from chisurf.core.api import dataset_objects
    from chisurf.core.data import ExperimentDataGroup, LinkedDataset
    from chisurf.core.plugin.workspace_input import register_result
    from chisurf.plugins.ndxplorer.selection_provenance import (
        BURST_IDS_FOLDER,
        _file_in_burst_ids_folder,
    )

    before = len(dataset_objects())
    first = register_result(str(_touch(tmp_path / "a.json")), kind="burst_ids", name="Burst IDs: a")
    second = register_result(
        str(_touch(tmp_path / "b.json")), kind="burst_ids", name="Burst IDs: b"
    )
    _file_in_burst_ids_folder(first, "run-uid")
    _file_in_burst_ids_folder(second, "run-uid")
    folders = [
        d
        for d in dataset_objects()
        if isinstance(d, ExperimentDataGroup) and d.name == BURST_IDS_FOLDER
    ]
    assert len(folders) == 1 and folders[0].result_of == "run-uid"
    assert [m.name for m in folders[0]] == ["Burst IDs: a", "Burst IDs: b"]
    assert len(dataset_objects()) == before + 1
    assert all(isinstance(m, LinkedDataset) and m.data_kind == "burst_ids" for m in folders[0])


def test_a_processor_reads_the_exported_burst_ids(tmp_path):
    """A Burst IDs dataset's address gives a processor the run and the exact intervals."""
    from ndxplorer.core.data_source import DataSource
    from ndxplorer.core.gates import GateList

    from chisurf.plugins.burst.burst_ids_input import selection_payload

    path = tmp_path / "measurement.pto"
    handle = tttrlib.PtoFile()
    assert handle.create(str(path), "test")
    table = tttrlib.DataStore()
    table.add("value", np.array([0.1, 0.5, 0.9]))
    tttrlib.pto_add_store(handle, "burst_table", "run/bi4_bur/m.bur", table)
    assert handle.commit()
    handle.close()
    source = DataSource.from_columns(
        {
            "First File": ["m.ptu"] * 3,
            "Last File": ["m.ptu"] * 3,
            "First Photon": np.array([0, 20, 40]),
            "Last Photon": np.array([9, 29, 49]),
            "value": np.array([0.1, 0.5, 0.9]),
        }
    )
    source.source_paths = [str(path)]
    gates = GateList()
    gates.add_interval(4, "value", 0.3, 0.7)
    model = SimpleNamespace(
        path=f"{path}/run", source=source, gates=gates, parameter_names=source.parameter_names
    )
    saved = persist_burst_selection(SimpleNamespace(model=model))
    got = selection_payload(f"{path}/{saved['name']}")
    assert got["runs"] == [f"{path}/run"]
    assert list(got["ranges"].values()) == [[[20, 29]]]
    assert got["selection_artifact"] == {"container": str(path), "name": saved["name"]}


def _saved_selection(tmp_path):
    from ndxplorer.app.session_state import gate_state
    from ndxplorer.core.data_source import DataSource
    from ndxplorer.core.gates import GateList

    path = tmp_path / "measurement.pto"
    handle = tttrlib.PtoFile()
    assert handle.create(str(path), "test")
    table = tttrlib.DataStore()
    table.add("value", np.array([0.1, 0.5, 0.9]))
    tttrlib.pto_add_store(handle, "burst_table", "run/bi4_bur/m.bur", table)
    assert handle.commit()
    handle.close()
    source = DataSource.from_columns(
        {
            "First File": ["m.ptu"] * 3,
            "Last File": ["m.ptu"] * 3,
            "First Photon": np.array([0, 20, 40]),
            "Last Photon": np.array([9, 29, 49]),
            "value": np.array([0.1, 0.5, 0.9]),
        }
    )
    source.source_paths = [str(path)]
    gates = GateList()
    gates.add_interval(4, "value", 0.3, 0.7)
    names = source.parameter_names
    model = SimpleNamespace(path=f"{path}/run", source=source, gates=gates, parameter_names=names)
    saved = persist_burst_selection(
        SimpleNamespace(model=model), gates=[gate_state(row, names) for row in gates]
    )
    return f"{path}/{saved['name']}"


def test_the_tooltip_of_burst_ids_says_what_was_selected_and_how(tmp_path):
    from chisurf.plugins.ndxplorer.selection_provenance import burst_selection_tooltip

    text = burst_selection_tooltip(_saved_selection(tmp_path))
    assert text.splitlines()[0] == "1 of 3 bursts (33.3 %) · value 0.3 .. 0.7"
    assert "measurement.pto / run" in text, "the run, not its absolute path"
    assert "Source burst run:" in text and text.endswith("Double-click: details and provenance")


def test_the_display_filter_is_said_in_words_with_the_names_of_its_columns():
    from chisurf.plugins.ndxplorer.selection_provenance import _display_filter_lines

    doc = {
        "columns": ["Duration", "E", "S"],
        "display_filter": {
            "axis_indices": [1, 2, 0],
            "mask_inf": True,
            "mask_nan": True,
            "z_range": [0.5, 3.0],
            "cluster_label": 0,
            "slice_key": None,
        },
    }
    assert [text for _field, text in _display_filter_lines(doc)] == [
        "without bursts of infinite or missing values in E, S",
        "Duration 0.5 .. 3",
        "cluster 0",
    ]
    assert _display_filter_lines({"display_filter": {"axis_indices": [1, 2, 9]}}) == []
    assert _display_filter_lines({}) == []


def test_double_click_details_list_the_selection_provenance_and_every_burst(tmp_path):
    from chisurf.plugins.core.table_viewer.gui.app import columns_for_dataset

    model = columns_for_dataset(_saved_selection(tmp_path))
    rows = dict(model.rows())
    assert rows["Burst 1"] == "measurement.pto: photons 20 .. 29 (10)"
    assert "Derived from" in rows and rows["Derived from"].endswith("m.bur")
    assert "Operation" in rows and "SHA-256" in rows


def test_a_burst_ids_row_names_its_container_and_the_folder_row_is_not_a_selection(tmp_path):
    from chisurf.emtk.fit_docks import _kind_and_source

    address = _saved_selection(tmp_path)
    row = _kind_and_source({"kind": "burst_ids", "filename": address})
    assert row["source"] == "measurement.pto", "the container, not the selection's SHA-256"
    assert row["source_address"].startswith("1 of 3 bursts")
    folder = _kind_and_source(
        {
            "kind": "burst_ids",
            "filename": address,
            "type": "ExperimentDataGroup",
            "members": [{}, {}],
        }
    )
    assert folder["source"] == "" and folder["source_address"].startswith("2 Burst IDs selection")


def test_a_selection_is_read_once_and_a_receiver_cannot_change_the_cached_copy(
    tmp_path, monkeypatch
):
    import chisurf.plugins.ndxplorer.selection_provenance as provenance
    from chisurf.plugins.burst.burst_ids_input import selection_payload

    address = _saved_selection(tmp_path)
    provenance._READ.clear()
    reads = []
    original = provenance._read_burst_selection
    monkeypatch.setattr(
        provenance, "_read_burst_selection", lambda *a: reads.append(a) or original(*a)
    )
    first = selection_payload([address])
    provenance.burst_selection_tooltip(address)
    second = selection_payload([address])
    assert len(reads) == 1, "content-addressed: parsed once"
    first["burst_slices"][next(iter(first["burst_slices"]))].clear()
    next(iter(first["ranges"].values()))[0][0] = -1
    assert second["burst_slices"] == selection_payload([address])["burst_slices"]
    assert next(iter(selection_payload([address])["ranges"].values()))[0][0] != -1
