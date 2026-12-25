from types import SimpleNamespace

import numpy as np

from chisurf.plugins.core.table_viewer.gui.app import (
    TableViewerApp,
    columns_for_dataset,
    receive_data,
)


def test_curve_workspace_dataset_columns(monkeypatch):
    from chisurf.core.plugin import workspace_input

    curve = SimpleNamespace(x=np.array([1.0, 2.0]), y=np.array([3.0, 4.0]), ey=np.array([0.2, 0.3]))
    monkeypatch.setattr(workspace_input, "resolve_dataset", lambda address: curve)
    columns = columns_for_dataset("@curve", "curve")
    assert set(columns) == {"x", "y", "ey"}
    assert columns["y"].tolist() == [3.0, 4.0]


def test_individual_curve_in_a_group_resolves_by_its_uid(monkeypatch):
    import chisurf.core.api
    from chisurf.core.data import DataCurve, DataCurveGroup
    from chisurf.core.plugin.workspace_input import resolve_dataset

    first = DataCurve(x=np.array([1.0, 2.0]), y=np.array([3.0, 4.0]))
    second = DataCurve(x=np.array([1.0, 2.0]), y=np.array([5.0, 6.0]))
    group = DataCurveGroup([first, second])
    monkeypatch.setattr(chisurf.core.api, "dataset_objects", lambda: [group])
    assert resolve_dataset(f"@{second.unique_identifier}") is second
    assert columns_for_dataset(f"@{second.unique_identifier}", str(second.unique_identifier))[
        "y"
    ].tolist() == [5.0, 6.0]


def test_csv_table_and_viewer(tmp_path):
    from emtk.testing import RecordingPainter

    path = tmp_path / "data.csv"
    path.write_text("time,counts\n1,2\n3,4\n")
    app = TableViewerApp()
    try:
        app.open_data(str(path))
        assert set(app.payload) == {"time", "counts"}
        assert app.payload["counts"].tolist() == [2, 4]
        assert "2 rows" in app.status
        painter = RecordingPainter()
        app.draw(painter, 0, 0, 1000, 650)
        assert len(app.table.control.arrays["counts"]) == 2
        app.table.control.begin_edit(0, "counts")
        app.table.control.editor.set_text("7")
        app.table.control.commit_edit()
        assert app.payload["counts"].tolist() == [7, 4]
        assert "not saved" in app.status
        assert path.read_text() == "time,counts\n1,2\n3,4\n"
        saved = app.active_tab.save_copy(tmp_path / "edited.csv")
        assert saved.read_text().splitlines() == ["time,counts", "1,7", "3,4"]
        import json

        history = json.loads((tmp_path / "edited.csv.provenance.json").read_text())
        assert history["source_address"] == str(path)
        assert history["changes"] == [{"row": 0, "column": "counts", "previous": 2, "value": 7}]
        assert "not saved" not in app.status
        import pytest

        with pytest.raises(FileExistsError):
            app.active_tab.save_copy(saved)
        assert saved.read_text().splitlines() == ["time,counts", "1,7", "3,4"]
    finally:
        app.close()


def test_multiple_tables_keep_independent_tabs_and_focus(monkeypatch):
    from emtk.testing import Driver, RecordingPainter

    from chisurf.core.plugin import workspace_input
    from chisurf.plugins.core.table_viewer.gui import app as viewer

    datasets = {
        "@cal": SimpleNamespace(name="Calibration"),
        "@bg": SimpleNamespace(name="Background"),
    }
    monkeypatch.setattr(workspace_input, "resolve_dataset", lambda address: datasets.get(address))
    monkeypatch.setattr(
        viewer,
        "columns_for_dataset",
        lambda address, uid="": {"value": np.array([1 if uid == "cal" else 2])},
    )
    app = TableViewerApp()
    try:
        cal = "/data/BmrA.pto/run/burst_calibration"
        bg = "/data/BmrA.pto/run/background"
        app.open_data(cal, "cal")
        app.draw(RecordingPainter(), 0, 0, 1000, 650)
        app.open_data(bg, "bg")
        app.draw(RecordingPainter(), 0, 0, 1000, 650)
        assert [tab.title for tab in app.tabs] == ["BmrA: Calibration", "BmrA: Background"]
        assert app.active_tab is app.tabs[1] and app.payload["value"].tolist() == [2]
        app.open_data(cal, "cal")
        app.draw(RecordingPainter(), 0, 0, 1000, 650)
        assert len(app.tabs) == 2 and app.payload["value"].tolist() == [1]
        driver = Driver(app, (1000, 650))
        driver.frame()
        driver.click("BmrA: Background")
        assert app.payload["value"].tolist() == [2]
        driver.click("BmrA: Calibration")
        assert app.payload["value"].tolist() == [1]
        app.close_tab(app.active_tab)
        app.draw(RecordingPainter(), 0, 0, 1000, 650)
        assert len(app.tabs) == 1 and app.payload["value"].tolist() == [2]
    finally:
        app.close()


def test_close_tabs_on_either_side(monkeypatch):
    from chisurf.plugins.core.table_viewer.gui import app as viewer

    monkeypatch.setattr(viewer, "columns_for_dataset", lambda *_args: {"x": np.array([1])})
    app = TableViewerApp()
    try:
        for name in ("a.csv", "b.csv", "c.csv", "d.csv"):
            app.open_data(name)
        middle = app.tabs[1]
        app.close_tabs_side(middle, "right")
        assert [tab.address for tab in app.tabs] == ["a.csv", "b.csv"]
        app.close_tabs_side(middle, "left")
        assert [tab.address for tab in app.tabs] == ["b.csv"]
        assert app.active_tab is middle
    finally:
        app.close()


def test_cif_artifact_preserves_canonical_items_and_loop_rows(tmp_path):
    import shutil

    import pytest

    from chisurf.plugins.core.formats.pto import Measurement
    from chisurf.plugins.core.pto_inspector.test.test_core import PTU

    if not PTU.exists():
        pytest.skip("instrument sample unavailable")
    raw = tmp_path / "m.ptu"
    shutil.copy(PTU, raw)
    payload = b"data_calibration\nloop_\n_mmfdb_setup.setup_id\n_mmfdb_setup.name\none First\ntwo Second\n"
    with Measurement.create(raw) as measurement:
        measurement.put_blob(
            "run/calibration.cif",
            payload,
            artifact_kind="calibration_data",
            data_format="cif",
            operation_type="calibration",
            derived_from=measurement.instrument_uid,
            mime_type="chemical/x-cif",
        )
    columns = columns_for_dataset(str(tmp_path / "m.pto" / "run" / "calibration.cif"))
    assert columns["Field"].tolist() == ["_mmfdb_setup.setup_id", "_mmfdb_setup.name"] * 2
    assert columns["Row"].tolist() == [1, 1, 2, 2]
    assert columns["Value"].tolist() == ["one", "First", "two", "Second"]


def test_double_click_routes_to_generic_viewer():
    from chisurf.emtk.fit_docks import DatasetsModel

    calls = []
    shell = SimpleNamespace(feed_from_workspace=lambda *args: calls.append(args))
    model = DatasetsModel(SimpleNamespace(shell=shell))
    row = {"uid": "a", "kind": "table", "address": "sample.csv"}
    model.inspect_dataset(row)
    assert calls == [("table_viewer", [row])]


def test_double_click_group_opens_every_member_in_viewer():
    from chisurf.emtk.fit_docks import DatasetsModel

    calls = []
    model = DatasetsModel(
        SimpleNamespace(shell=SimpleNamespace(feed_from_workspace=lambda *args: calls.append(args)))
    )
    group = {"uid": "group", "kind": "decay", "group": True}
    first = {"uid": "a", "parent": "group", "kind": "decay"}
    second = {"uid": "b", "parent": "group", "kind": "decay"}
    model.datasets = [group, first, second]
    model.inspect_dataset(group)
    assert calls == [("table_viewer", [first]), ("table_viewer", [second])]


def test_correlation_preview_uses_logarithmic_time(monkeypatch):
    from chisurf.core.plugin import workspace_input
    from chisurf.emtk.fit_docks import DatasetsModel

    curve = SimpleNamespace(x=np.array([0.001, 0.01, 0.1]), y=np.array([3.0, 2.0, 1.0]))
    monkeypatch.setattr(workspace_input, "resolve_dataset", lambda _address: curve)
    model = DatasetsModel(SimpleNamespace())
    assert model.curve_preview({"uid": "c", "kind": "correlation"})[2] == "log"
    assert len(model.curve_preview({"uid": "c", "kind": "decay"})) == 2


def test_double_click_on_photon_dataset_opens_photon_table():
    from chisurf.emtk.fit_docks import DatasetsModel

    calls = []
    model = DatasetsModel(
        SimpleNamespace(shell=SimpleNamespace(feed_from_workspace=lambda *args: calls.append(args)))
    )
    row = {"uid": "photon-id", "kind": "photons", "address": "sample.ptu"}
    model.inspect_dataset(row)
    assert calls == [("photon_table", [row])]


def test_stored_analysis_table_is_read_by_its_exact_name(tmp_path):
    import shutil

    import pytest

    from chisurf.plugins.core.formats.pto import Measurement
    from chisurf.plugins.core.pto_inspector.test.test_core import PTU

    if not PTU.exists():
        pytest.skip("instrument sample unavailable")
    raw = tmp_path / "m.ptu"
    shutil.copy(PTU, raw)
    with Measurement.create(raw) as measurement:
        measurement.put_table(
            "run/background",
            {"rate": np.array([1.2, 0.7])},
            artifact_kind="background_data",
            operation_type="background_correction",
            row_grain="channel",
            derived_from=measurement.instrument_uid,
        )
    columns = columns_for_dataset(str(tmp_path / "m.pto" / "run" / "background"))
    np.testing.assert_allclose(columns["rate"], [1.2, 0.7])


def test_save_edits_as_separate_project_artifact_with_lineage(tmp_path):
    import shutil

    import pytest

    from chisurf.plugins.core.formats.pto import Measurement
    from chisurf.plugins.core.pto_inspector.test.test_core import PTU

    if not PTU.exists():
        pytest.skip("instrument sample unavailable")
    raw = tmp_path / "m.ptu"
    shutil.copy(PTU, raw)
    with Measurement.create(raw) as measurement:
        source_uid = measurement.put_table(
            "run/background",
            {"rate": np.array([1.2, 0.7])},
            artifact_kind="background_data",
            operation_type="background_correction",
            row_grain="channel",
            units={"rate": "kilohertz"},
            derived_from=measurement.instrument_uid,
        )
    container = tmp_path / "m.pto"
    app = TableViewerApp()
    try:
        app.open_data(str(container / "run/background"))
        app.active_tab.edit_cell(0, "rate", 2.5)
        result = app.active_tab.save_in_project()
        assert columns_for_dataset(result)["rate"].tolist() == [2.5, 0.7]
        assert columns_for_dataset(str(container / "run/background"))["rate"].tolist() == [1.2, 0.7]
        with Measurement.open(container) as measurement:
            edited_uid = measurement._f.find(result.split(".pto/", 1)[1])
            assert source_uid in measurement.parents(edited_uid)
            assert measurement.tag(edited_uid, "_mmfdb_artifact.row_grain") == "channel"
            assert (
                Measurement.column_units(measurement.get_store(edited_uid), "rate") == "kilohertz"
            )
    finally:
        app.close()


def test_project_save_refuses_changed_source(tmp_path):
    import shutil

    import pytest

    from chisurf.plugins.core.formats.pto import Measurement
    from chisurf.plugins.core.pto_inspector.test.test_core import PTU

    if not PTU.exists():
        pytest.skip("instrument sample unavailable")
    raw = tmp_path / "m.ptu"
    shutil.copy(PTU, raw)
    with Measurement.create(raw) as measurement:
        measurement.put_table(
            "run/data",
            {"x": np.array([1.0])},
            artifact_kind="background_data",
            operation_type="analysis",
            row_grain="channel",
            derived_from=measurement.instrument_uid,
        )
    app = TableViewerApp()
    try:
        container = tmp_path / "m.pto"
        app.open_data(str(container / "run/data"))
        app.active_tab.edit_cell(0, "x", 2.0)
        with Measurement.open(container, writable=True) as measurement:
            measurement.put_table(
                "run/another",
                {"x": np.array([3.0])},
                artifact_kind="background_data",
                operation_type="analysis",
                row_grain="channel",
                derived_from=measurement.instrument_uid,
            )
        with pytest.raises(ValueError, match="source container changed"):
            app.active_tab.save_in_project()
        assert app.active_tab.edited
    finally:
        app.close()


def test_existing_burst_dataset_can_gain_its_photon_parent(monkeypatch):
    from chisurf.core import api
    from chisurf.core.plugin.workspace_input import register_result

    existing = SimpleNamespace(address="measurement.pto/run", result_of="")
    monkeypatch.setattr(api, "dataset_objects", lambda: [existing])
    assert register_result(existing.address, kind="bursts", result_of="photon-id") is existing
    assert existing.result_of == "photon-id"


def test_calibration_json_artifact_opens_in_viewer(tmp_path):
    import json
    import shutil

    import pytest

    from chisurf.plugins.core.formats.pto import Measurement
    from chisurf.plugins.core.pto_inspector.test.test_core import PTU

    if not PTU.exists():
        pytest.skip("instrument sample unavailable")
    raw = tmp_path / "m.ptu"
    shutil.copy(PTU, raw)
    report = {
        "schema": "chisurf.burst_calibration/1",
        "colours": {"G": {"g_factor": {"G|G": {"g": 1.436}}}},
    }
    with Measurement.create(raw) as measurement:
        measurement.put_blob(
            "run/burst_calibration",
            json.dumps(report).encode(),
            artifact_kind="calibration_data",
            data_format="json",
            operation_type="calibration",
            mime_type="application/json",
            derived_from=measurement.instrument_uid,
        )
    app = TableViewerApp()
    try:
        receive_data(
            app,
            {
                "address": str(tmp_path / "m.pto" / "run" / "burst_calibration"),
                "datasets": ["workspace-artifact-id"],
            },
        )
        rows = dict(zip(app.payload["Field"], app.payload["Value"]))
        assert rows["colours.G.g_factor.G|G.g"] == "1.436"
        assert rows["schema"] == "chisurf.burst_calibration/1"
    finally:
        app.close()
