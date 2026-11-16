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
    gate = SimpleNamespace(name="S", lower=0.3, upper=0.75, invert=False, enabled=True,
                           parameter_idx=3)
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
    monkeypatch.setattr(handoff, "hand_off",
                        lambda plugin, kind, payload, **kw: calls.append((plugin, kind, payload)))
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
