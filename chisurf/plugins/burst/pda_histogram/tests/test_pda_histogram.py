"""The PDA histogram tool: Burst IDs and photons in, S1S2 histograms of the PDA experiment out."""

from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import pytest

from chisurf.plugins.burst.pda_histogram.gui import app as pda_app


@pytest.fixture(autouse=True)
def _no_saved_setup(monkeypatch):
    """Start without saved detector setups: the reader takes the last one used, and the channels of
    a setup that another test file saved hold no photons of the measurements made here."""
    monkeypatch.setattr("chisurf.emtk.detector_cascade.detector_setups", dict)


def _wait(app, seconds=60):
    deadline = time.time() + seconds
    while time.time() < deadline and app._busy:
        app._deliver()
        time.sleep(0.02)


def test_manifest_declares_burst_ids_and_photons():
    import json
    from pathlib import Path

    manifest = json.loads((Path(pda_app.__file__).parents[1] / "manifest.json").read_text())
    assert {a["name"] for a in manifest["accepts"]} == {"photons", "burst_ids", "bursts"}
    assert "emtk" in manifest["entrypoints"]


def test_burst_ids_wait_for_the_user_then_become_pda_datasets(monkeypatch):
    app = pda_app.create_app()
    registered, reads = [], []

    class Curve:
        name = "run"
        data_kind = ""

    class Reader:
        files = []

    def get_data(filename, **kwargs):
        reads.append((filename, kwargs))
        return [Curve()]

    app.model.get_data = get_data
    monkeypatch.setattr(
        "chisurf.core.plugin.workspace_input.register_result",
        lambda ds, **kw: registered.append((ds, kw)),
    )
    app.take_files(["m.pto/stream"], {"m.pto/stream": [(0, 10), (20, 30)]}, "Burst IDs ab")
    assert reads == [] and registered == []  # nothing runs before the user's Load
    assert app.model.filename == "m.pto/stream"
    app.compute(app.model.filename)
    _wait(app)
    assert reads == [("m.pto/stream", {"burst_slices": {"m.pto/stream": [(0, 10), (20, 30)]}})]
    assert registered[0][1]["kind"] == "histogram"
    assert registered[0][0].name == "run (Burst IDs ab)"


def test_the_form_draws_with_the_pda_reader_sections():
    app = pda_app.create_app()
    from chisurf.emtk.pda_sections import PdaSectionsModel

    assert isinstance(app._sections_model(), PdaSectionsModel) or app._sections_model() is None
    assert app.model.auto_load is False


def test_burst_ids_of_a_real_container_give_s1s2_histograms(tmp_path, monkeypatch):
    """Exported intervals of a burst run -> one PDA dataset per time window, only those bursts' photons."""
    from chisurf.core.experiments.pda2c import burstwise as bw
    from chisurf.plugins.burst.burst_variance.tests.demo_run import demo_run
    from chisurf.plugins.core.formats.address import split_address

    address, _setup = demo_run(tmp_path)
    table = bw._run_columns(address)
    pairs = [
        (int(a), int(b)) for a, b in zip(table["First Photon"][:200], table["Last Photon"][:200])
    ]
    container, _ = split_address(address)
    registered = []
    monkeypatch.setattr(
        "chisurf.core.plugin.workspace_input.register_result",
        lambda ds, **kw: registered.append(ds),
    )
    app = pda_app.create_app()
    app.take_files([str(container)], {str(container): pairs}, "demo")
    app.compute(app.model.filename)
    _wait(app)
    assert len(registered) == 3  # the reader's three default time windows
    for curve in registered:
        s1s2 = np.asarray(curve.pda["s1s2"])
        assert s1s2.ndim == 2 and s1s2.sum() > 0
        assert curve.data_kind == "histogram"


def _handed_burst_ids(tmp_path):
    """A tool opened on Burst IDs of the demo run, as ndX's Send selection to -> PDA opens it."""
    from chisurf.plugins.burst.burst_variance.tests.demo_run import demo_run
    from chisurf.plugins.core.formats.address import split_address

    address, _ = demo_run(tmp_path)
    container, run = split_address(address)
    app = pda_app.create_app()
    pda_app.receive_burst_ids(app, {"ids": [_export_burst_ids(str(container), run, 50)]})
    return app


def test_the_tool_has_no_input_list_and_compute_is_the_first_action(tmp_path):
    """Opened empty it says where data comes from and Compute is off; the file list is advanced."""
    from chisurf.emtk.advanced import set_advanced_mode
    from chisurf.plugins.emtk_test_input import Driver

    app = pda_app.create_app()
    Driver(app, (480, 1000)).draw(3)
    assert "Open in" in app.data_hint and not app.has_data
    assert not app.enabled("compute_histograms")
    assert "file_rows" not in app.item_rects and "bursts" not in app.item_rects
    app = _handed_burst_ids(tmp_path)
    Driver(app, (480, 1000)).draw(3)
    assert app.enabled("compute_histograms")
    assert (
        app.item_rects["bursts"][1]
        < app.item_rects["compute_histograms"][1]
        < app.item_rects["n_colors"][1]
    )
    try:
        set_advanced_mode(True)
        Driver(app, (480, 1400)).draw(3)
        assert "file_rows" in app.item_rects
    finally:
        set_advanced_mode(False)


def test_pressing_compute_adds_the_histograms(tmp_path, monkeypatch):
    from chisurf.plugins.emtk_test_input import Driver

    registered = []
    monkeypatch.setattr(
        "chisurf.core.plugin.workspace_input.register_result",
        lambda ds, **kw: registered.append(ds),
    )
    app = _handed_burst_ids(tmp_path)
    drv = Driver(app, (480, 1000))
    drv.draw(3)
    drv.click(app.item_rects["compute_histograms"])
    _wait(app)
    drv.draw(2)
    assert len(registered) == 3
    assert "added to the Datasets" in app.status_text


def test_the_tour_points_at_real_controls_and_every_control_has_a_tooltip(tmp_path):
    import json
    import sys
    from pathlib import Path

    from chisurf.plugins.emtk_test_input import Driver

    sys.modules.pop("test", None)
    from test.gui.emtk_port_parity import emtk_inventory

    app = _handed_burst_ids(tmp_path)
    Driver(app, (480, 1000)).draw(3)
    steps = json.loads((Path(pda_app.__file__).parent / "guide.json").read_text())["steps"]
    for step in steps:
        name = (step.get("target") or {}).get("name")
        if name:
            assert name in app.item_rects, name
    assert emtk_inventory(app, (480, 1000))["controls_without_tooltip"] == []


def test_a_pressed_button_moves_an_awaiting_tour_on():
    from chisurf.plugins.emtk_test_input import Driver

    app = pda_app.create_app()
    drv = Driver(app, (480, 1000))
    drv.draw(3)
    app.tour.start(6)  # "Time windows": waits for +
    drv.draw(2)
    assert app.tour.awaiting
    drv.click(app.item_rects["add_tw"])
    drv.draw(2)
    assert not app.tour.awaiting


def _counts(app, monkeypatch):
    """Compute with the queued input; the total S1S2 counts per time window."""
    registered = []
    monkeypatch.setattr(
        "chisurf.core.plugin.workspace_input.register_result",
        lambda ds, **kw: registered.append(ds),
    )
    app.compute(app.model.filename)
    _wait(app)
    assert not app._busy
    return [int(np.asarray(c.pda["s1s2"]).sum()) for c in registered]


def _export_burst_ids(container, run, n):
    """Store the first *n* bursts of *run* as Burst IDs, as ndX's export writes them."""
    import hashlib
    import json

    from chisurf.core.experiments.pda2c.inputs import burst_run_slices
    from chisurf.plugins.core.formats.pto import Measurement

    slices = burst_run_slices(container, run)
    stream, pairs = next(iter(slices.items()))
    doc = {
        "format": "ndx.burst_selection",
        "schema_version": 1,
        "source": f"{container}/{run}",
        "gates": [{"kind": "Interval", "column": "S", "lower": 0.3, "upper": 0.75}],
        "mask": [True] * n,
        "burst_slices": {stream: [list(p) for p in pairs[:n]]},
    }
    data = json.dumps(doc, sort_keys=True).encode()
    name = f"ndx_selection/{hashlib.sha256(data).hexdigest()}"
    with Measurement.open(container, writable=True) as m:
        m.put_blob(
            name,
            data,
            artifact_kind="selection_mask",
            data_format="json",
            operation_type="analysis",
            mime_type="application/json",
        )
    return f"{container}/{name}"


def test_photons_of_the_workspace_come_with_their_burst_processing(tmp_path, monkeypatch):
    """A photon stream handed over offers the burst runs and Burst IDs its container records and
    takes the newest: the bursts the user already chose, not the whole stream."""
    from chisurf.plugins.burst.burst_variance.tests.demo_run import demo_run
    from chisurf.plugins.core.formats.address import split_address
    from chisurf.plugins.core.formats.pto import Measurement

    run_address, _setup = demo_run(tmp_path)
    container, run = split_address(run_address)
    container = Path(str(container))
    with Measurement.open(container) as m:
        stream = f"{container}/{m.photon_member_names()[0]}"

    # A burst run only: it is chosen, and reads exactly that run's bursts.
    app = pda_app.create_app()
    pda_app.receive_photons(app, {"files": [stream]})
    assert [c["kind"] for c in app.choices] == ["run"]
    assert app.choice == 1 and app.model.filename == run_address
    run_counts = _counts(app, monkeypatch)

    # The whole stream is still one pick away, and holds more photons than the bursts.
    app.choice = 0
    app.apply_choice()
    assert app.model.filename == stream and app.burst_slices is None
    whole_counts = _counts(app, monkeypatch)
    assert sum(whole_counts) > sum(run_counts) > 0

    # Burst IDs exported from that run: the newest processing, chosen first, fewer bursts.
    ids = _export_burst_ids(container, str(run), 40)
    app = pda_app.create_app()
    pda_app.receive_photons(app, {"files": [stream]})
    assert [c["kind"] for c in app.choices] == ["burst_ids", "run"]
    assert app.choice == 1 and app.burst_slices and app.choices[0]["address"] == ids
    assert "40 bursts" in app.bursts_options[1]
    id_counts = _counts(app, monkeypatch)
    assert 0 < sum(id_counts) < sum(run_counts)

    # A burst run handed over directly is chosen as given, with the Burst IDs still listed.
    app = pda_app.create_app()
    pda_app.receive_bursts(app, {"runs": [run_address]})
    assert app.choices[app.choice - 1]["address"] == run_address


def test_a_stream_without_burst_processing_is_read_whole(tmp_path):
    app = pda_app.create_app()
    plain = tmp_path / "m.ptu"
    plain.write_bytes(b"")
    pda_app.receive_photons(app, {"files": [str(plain)]})
    assert app.choices == [] and app.choice == 0
    assert app.model.filename == str(plain)


def _measurement(folder):
    """A demo measurement with a burst run: ``(container, run, stream address)``."""
    from chisurf.plugins.burst.burst_variance.tests.demo_run import demo_run
    from chisurf.plugins.core.formats.address import split_address
    from chisurf.plugins.core.formats.pto import Measurement

    folder.mkdir(parents=True, exist_ok=True)
    run_address, _setup = demo_run(folder)
    container, run = split_address(run_address)
    container = Path(str(container))
    with Measurement.open(container) as m:
        stream = f"{container}/{m.photon_member_names()[0]}"
    return container, str(run), stream


def test_empty_histograms_are_said_to_be_empty(tmp_path, monkeypatch):
    """With a setup whose channels hold no photons the tool says so, not only "added"."""
    from chisurf.plugins.burst.burst_variance.tests.demo_run import demo_run

    other = {
        "G|G": {"chs": [2, 3], "micro_time_ranges": [[0, 2048]]},
        "R|G": {"chs": [4, 5], "micro_time_ranges": [[0, 2048]]},
    }
    monkeypatch.setattr(
        "chisurf.emtk.detector_cascade.detector_setups", lambda: {"Other": {"detectors": other}}
    )
    run_address, _setup = demo_run(tmp_path)
    app = pda_app.create_app()
    pda_app.receive_bursts(app, {"runs": [run_address]})
    app._sections_model().setup = "Other"  # chosen by hand: the run brings its own detectors
    said = []
    monkeypatch.setattr(app, "say", said.append)
    assert sum(_counts(app, monkeypatch)) == 0
    assert "empty" in said[-1]


def test_a_burst_run_brings_its_own_detectors(tmp_path, monkeypatch):
    """The rows take the channels and gates the search recorded, not the setup used last; a saved
    setup of the same name that was changed since stays beside it."""
    from tttrlib import ranges_to_inclusive

    from chisurf.plugins.burst.burst_variance.tests.demo_run import demo_run

    other = {"G|G": {"chs": [7]}, "R|G": {"chs": [8]}}
    monkeypatch.setattr(
        "chisurf.emtk.detector_cascade.detector_setups",
        lambda: {"Other": {"detectors": other}, "burst run": {"detectors": other}},
    )
    run_address, setup = demo_run(tmp_path)
    app = pda_app.create_app()
    pda_app.receive_bursts(app, {"runs": [run_address]})
    detectors = setup["detectors"]
    assert app.model.channels == [detectors[n]["chs"] for n in ("G|G", "R|G")]
    gates = [ranges_to_inclusive(detectors[n]["micro_time_ranges"]) for n in ("G|G", "R|G")]
    assert [[tuple(r) for r in w] for w in app.model.micro_time_ranges] == [
        [tuple(r) for r in w] for w in gates
    ]
    assert app._sections_model().setups["Other"]["detectors"] == other
    assert app._sections_model().setups["burst run"]["detectors"] == other


def test_photons_of_several_measurements_read_each_ones_newest_bursts(tmp_path, monkeypatch):
    """Streams of two measurements: one chooser entry reads the newest bursts of both together, and
    Burst IDs ndX sends from both are read together too (never 'Whole photon streams')."""
    a, run_a, stream_a = _measurement(tmp_path / "a")
    b, run_b, stream_b = _measurement(tmp_path / "b")
    ids_a = _export_burst_ids(a, run_a, 40)

    app = pda_app.create_app()
    pda_app.receive_photons(app, {"files": [stream_a, stream_b]})
    first = app.choices[0]
    assert first["kind"] == "together" and app.choice == 1
    assert first["addresses"] == [ids_a, f"{b}/{run_b}"]  # newest of each: IDs of a, run of b
    assert set(app.burst_slices) == {stream_a, stream_b}
    both = sum(_counts(app, monkeypatch))
    app.choice = app.choices.index(next(c for c in app.choices if c.get("address") == ids_a)) + 1
    app.apply_choice()
    only_a = sum(_counts(app, monkeypatch))
    assert both > only_a > 0

    ids_b = _export_burst_ids(b, run_b, 30)
    app = pda_app.create_app()
    pda_app.receive_burst_ids(app, {"ids": [ids_a, ids_b]})
    assert app.choice == 1 and app.choices[0]["kind"] == "together"
    assert "2 selections of 2 measurement" in app.bursts_options[1]
    assert set(app.burst_slices) == {stream_a, stream_b}
    assert sum(len(v) for v in app.burst_slices.values()) <= 70


def test_bursts_that_cannot_be_read_are_named_in_the_window(tmp_path, monkeypatch):
    """A histogram without one of the measurements must not look like the whole data set."""
    from chisurf.plugins.burst import burst_ids_input

    a, run_a, stream_a = _measurement(tmp_path / "a")
    b, run_b, stream_b = _measurement(tmp_path / "b")
    read = burst_ids_input.entry_slices

    def entry_slices(entry):
        if str(b) in str(entry["address"]):
            raise ValueError("the burst table is damaged")
        return read(entry)

    monkeypatch.setattr(burst_ids_input, "entry_slices", entry_slices)
    app = pda_app.create_app()
    pda_app.receive_photons(app, {"files": [stream_a, stream_b]})
    assert set(app.burst_slices) == {stream_a}
    status = app._sections_model().status
    assert f"{b.name}/{run_b} (the burst table is damaged)" in status and "Left out" in status


def test_burst_ids_naming_the_raw_file_are_matched_to_the_stream_by_file_name(tmp_path):
    """A burst table names the raw file its bursts were searched in, wherever it was; the Burst IDs
    cut from it reach the measurement's photon stream by file name."""
    import hashlib
    import json

    from chisurf.plugins.burst.burst_ids_input import selection_payload
    from chisurf.plugins.core.formats.pto import Measurement

    container, run, stream = _measurement(tmp_path)
    member = stream.rsplit("/", 1)[-1]
    doc = {
        "format": "ndx.burst_selection",
        "schema_version": 1,
        "source": f"{container}/{run}",
        "gates": [],
        "mask": [True, True],
        "burst_slices": {f"/elsewhere/raw/{member}": [[10, 50], [90, 140]]},
    }
    data = json.dumps(doc, sort_keys=True).encode()
    name = f"ndx_selection/{hashlib.sha256(data).hexdigest()}"
    with Measurement.open(container, writable=True) as m:
        m.put_blob(
            name,
            data,
            artifact_kind="selection_mask",
            data_format="json",
            operation_type="analysis",
            mime_type="application/json",
        )
    given = selection_payload([f"{container}/{name}"])
    assert given["burst_slices"] == {stream: [(10, 50), (90, 140)]}

    app = pda_app.create_app()
    pda_app.receive_photons(app, {"files": [stream]})
    assert app.choice == 1 and app.burst_slices == {stream: [(10, 50), (90, 140)]}


def test_a_file_the_form_does_not_take_is_declined_after_data_was_handed_over():
    """The addresses handed over are not the reader form's declared file inputs."""
    app = pda_app.create_app()
    app.drop_handlers.clear()  # nothing takes the drop before the declared inputs
    app.handed_over = ["m.pto/stream"]
    assert app.on_files_dropped(["notes.txt"]) is False
