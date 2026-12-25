"""*Send selection to > TCSPC decay* in ChiSurf's ndX opens the decay, not a text box.

Before, ChiSurf set no ``send_result_opener``: the decays came back over the RPC and ndX could
only list their photon counts in a message box, so "compute a micro-time histogram from ndX"
produced no histogram anywhere.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest


class _Gates:
    def __init__(self, selections):
        self._selections = selections

    def selections(self):
        return list(self._selections)


def _app(path):
    gate = SimpleNamespace(
        name="S", lower=0.3, upper=0.75, invert=False, enabled=True, parameter_idx=3
    )
    return SimpleNamespace(model=SimpleNamespace(path=path, gates=_Gates([gate])))


def _reply(container):
    return {
        "target": "tcspc",
        "n_bursts": 2,
        "n_files": 1,
        "burst_slices": {container: [[10, 19], [390, 409]]},
        "result": {"decays": [{"name": "green", "counts": [1, 2], "n_photons": 3}]},
    }


@pytest.fixture
def handed(monkeypatch):
    from chisurf.core.plugin import handoff

    calls = []
    monkeypatch.setattr(handoff, "available", lambda plugin, kind: True)
    monkeypatch.setattr(
        handoff,
        "hand_off",
        lambda plugin, kind, payload, **kw: calls.append((plugin, kind, payload)),
    )
    return calls


def test_a_decay_opens_the_microtime_histogram_on_the_sent_photons(handed, tmp_path):
    from chisurf.plugins.ndxplorer.gui.app import open_send_result

    container = tmp_path / "m000_alex.pto"
    container.write_bytes(b"x")
    run = f"{container}/cusum_All 0.1500#60"
    line = open_send_result(_app(run), "tcspc", _reply(str(container)))
    assert line and "2 selected bursts" in line
    [(plugin, kind, payload)] = handed
    assert (plugin, kind) == ("microtime_histogram", "bursts")
    assert payload["bursts"] == [run]  # the run ndX shows
    assert payload["ranges"] == {str(container): [[10, 19], [390, 409]]}
    assert payload["selection"] == "S 0.3..0.75"


def test_what_it_cannot_open_is_left_to_the_message_box(handed, tmp_path):
    from chisurf.plugins.ndxplorer.gui.app import open_send_result

    container = str(tmp_path / "m000_alex.pto")
    no_decay = dict(_reply(container), result={"curves": []})
    assert open_send_result(_app(container), "fcs", no_decay) is None
    legacy = _reply(str(tmp_path / "m000.spc"))  # a burst folder's loose file: no burst run
    assert open_send_result(_app(container), "tcspc", legacy) is None
    assert handed == []


def test_chisurf_ndx_installs_the_opener():
    from chisurf.plugins.ndxplorer.gui.app import make_app

    app = make_app(session_autosave=False, chisurf_rpc=SimpleNamespace(call=lambda *a: {}))
    try:
        assert callable(app.send_result_opener)
    finally:
        app.close()


@pytest.mark.parametrize(
    "target,plugin,key",
    [
        ("tcspc", "microtime_histogram", "bursts"),
        ("fcs", "burst_fcs_correlator", "files"),
        ("pch", "pch", "files"),
    ],
)
def test_selected_bursts_open_downstream_with_exact_ranges_and_artifact(
    handed, tmp_path, target, plugin, key
):
    from chisurf.plugins.ndxplorer.gui.app import open_burst_selection

    container = tmp_path / "m.pto"
    container.write_bytes(b"x")
    run = f"{container}/run"
    app = _app(run)
    ranges = {str(container): [(10, 19), (390, 409)]}
    artifact = {"container": str(container), "uid": "selection1"}
    assert open_burst_selection(app, target, app.model.gates.selections(), ranges, artifact)
    [(given_plugin, kind, payload)] = handed
    assert (given_plugin, kind) == (plugin, "bursts")
    assert payload[key] == [run]
    assert payload["ranges"] == {str(container): [[10, 19], [390, 409]]}
    assert payload["selection_artifact"] == artifact
    assert payload["selection"] == "S 0.3..0.75"


def test_sequential_selected_populations_open_independent_tools(monkeypatch, tmp_path):
    from chisurf.core.plugin import handoff
    from chisurf.plugins.ndxplorer.gui.app import open_burst_selection

    container = tmp_path / "m.pto"
    container.write_bytes(b"x")
    app = _app(f"{container}/run")
    calls = []
    monkeypatch.setattr(handoff, "available", lambda *_: True)
    monkeypatch.setattr(handoff, "hand_off", lambda *args, **kw: calls.append((args, kw)))
    open_burst_selection(app, "tcspc", [], {str(container): [(1, 5)]})
    open_burst_selection(app, "tcspc", [], {str(container): [(8, 12)]})
    assert all(kwargs["new"] for _, kwargs in calls)
    assert [args[2]["ranges"][str(container)] for args, _ in calls] == [[[1, 5]], [[8, 12]]]


def test_saved_pto_population_is_delivered_to_real_pda_receiver(monkeypatch, tmp_path):
    import numpy as np
    import tttrlib
    from ndxplorer.core.data_source import DataSource
    from ndxplorer.core.gates import GateList

    from chisurf.core.plugin import handoff
    from chisurf.plugins.burst.pda_histogram.gui.app import create_app, receive_burst_ids
    from chisurf.plugins.ndxplorer.gui.app import open_burst_selection
    from chisurf.plugins.ndxplorer.selection_provenance import (
        persist_burst_selection,
        read_burst_selection,
    )

    container = tmp_path / "measurement.pto"
    handle = tttrlib.PtoFile()
    assert handle.create(str(container), "test")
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
    source.source_paths = [str(container)]
    gates = GateList()
    gates.add_interval(4, "value", 0.3, 0.7)
    model = SimpleNamespace(
        path=f"{container}/run", source=source, gates=gates, parameter_names=source.parameter_names
    )
    app = SimpleNamespace(model=model)
    artifact = persist_burst_selection(app)
    document = read_burst_selection(container, artifact["name"])
    selected = document["burst_slices"]

    taken = []
    target = create_app()
    monkeypatch.setattr(
        target, "take_files", lambda files, slices, label: taken.append((files, slices))
    )
    monkeypatch.setattr(handoff, "available", lambda *_: True)
    monkeypatch.setattr(
        handoff,
        "hand_off",
        lambda _plugin, _kind, payload, **_kw: receive_burst_ids(target, payload),
    )
    open_burst_selection(app, "pda", gates.selections(), selected, artifact)
    target.close()
    [(files, slices)] = taken
    assert list(slices.values()) == [[(20, 29)]] and files == list(slices)
    assert document["mask"] == [False, True, False]


def test_open_burst_selection_hands_the_ids_to_the_pda_histogram_tool(monkeypatch, tmp_path):
    """Nothing is computed with default settings: the processor opens on the burst IDs."""
    from types import SimpleNamespace

    from chisurf.core.plugin import handoff
    from chisurf.plugins.ndxplorer.gui.app import open_burst_selection

    container = tmp_path / "sample.pto"
    container.write_bytes(b"placeholder")
    handed = []
    monkeypatch.setattr(handoff, "available", lambda *_: True)
    monkeypatch.setattr(
        handoff,
        "hand_off",
        lambda plugin, kind, payload, **kw: handed.append((plugin, kind, payload)),
    )
    app = SimpleNamespace(
        model=SimpleNamespace(
            path=str(container),
            source=SimpleNamespace(provenance={"container_path": str(container), "run": "run_1"}),
        ),
        request_frame=lambda: None,
    )
    artifact = {"container": str(container), "name": "ndx_selection/abc"}
    status = open_burst_selection(app, "pda", [], {str(container): [(0, 10)]}, artifact)
    assert "burst IDs" in status
    assert [(p, k) for p, k, _ in handed] == [("pda_histogram", "burst_ids")]
    assert handed[0][2]["ids"] == [str(container / "ndx_selection/abc")]
