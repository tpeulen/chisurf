"""PRD-158 step 1: a decay set states the setup, detector, channel and polarisation of every decay,
in MMFDB / flrCIF names, and refuses a mapping that is incomplete or contradicts its setup."""
from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("tttrlib")
pytest.importorskip("mmfdb")

from chisurf.core.fio.fluorescence.decay_set import (  # noqa: E402
    Decay, DecaySet, DecaySetError, PROFILE, read_decay_set, write_decay_set,
)
from chisurf.core.fio.pto import Measurement  # noqa: E402

SETUP = {
    "detectors": {
        "G|G": {"chs": [0, 8], "micro_time_ranges": [[0, 255]], "g_factor": 0.98, "l1": 0.0175, "l2": 0.0526},
        "R|G": {"chs": [1, 9], "micro_time_ranges": [[0, 255]], "g_factor": 1.0, "l1": 0.0, "l2": 0.0},
        "B|B": {"chs": [4], "micro_time_ranges": [], "g_factor": 1.0, "l1": 0.0, "l2": 0.0},
    },
    "windows": {"prompt": [0.0, 255.0], "delayed": [256.0, 511.0]},
    "tttr_reading": {"micro_time_resolution": 0.064},
}


def _decays(rng):
    out = [Decay(rng.poisson(40, 300).astype(float), 0.064, "da", "sample", det, ch, window="prompt",
                 source={"file": "da.dat", "slice": i})
           for i, (det, ch) in enumerate((("G|G", 0), ("G|G", 8), ("R|G", 1), ("R|G", 9)))]
    out.append(Decay(rng.poisson(3, 300).astype(float), 0.064, "water", "irf", "G|G", 0))
    out.append(Decay(rng.poisson(3, 300).astype(float), 0.064, "da", "sample", "B|B", 4))
    return out


def test_round_trip_keeps_every_number_and_every_mapping_field(tmp_path):
    ds = DecaySet("lab MFD", SETUP, {"da": "DNA, donor + acceptor", "water": "water"}, _decays(np.random.default_rng(0)))
    path = write_decay_set(tmp_path / "set.pto", ds)
    back = read_decay_set(path)
    assert back.setup_name == "lab MFD" and back.setup == SETUP and back.samples == ds.samples
    assert len(back.decays) == len(ds.decays)
    for a, b in zip(ds.decays, back.decays):
        assert np.array_equal(a.counts, b.counts)
        assert (a.sample, a.role, a.detector, a.routing_channel, a.window, a.source, a.dt_ns) == \
               (b.sample, b.role, b.detector, b.routing_channel, b.window, b.source, b.dt_ns)
    assert [d.polarization for d in back.decays] == ["VV", "VH", "VV", "VH", "VV", "VM"]
    with Measurement.open(path) as m:
        meta = m.metadata_categories()
        kinds = [o.kind for o in m.artifacts() if o.kind in ("tcspc_decay", "irf_curve")]
    assert kinds == ["tcspc_decay"] * 4 + ["irf_curve", "tcspc_decay"]
    assert [r["name"] for r in meta["mmfdb_setup_detector_channel"]] == list(SETUP["detectors"])
    from chisurf.core.registry.data_types import pto_profile
    assert pto_profile(path) == PROFILE


def test_item_names_are_the_mmfdb_dictionary_s():
    import re
    from importlib.resources import files
    text = (files("mmfdb") / "data" / "mmfdb_flr_ext.dic").read_text()
    from chisurf.core.fio.fluorescence.decay_set import _setup_metadata
    for cat, rows in _setup_metadata("x", SETUP).items():
        for row in rows if isinstance(rows, list) else [rows]:
            for item in row:
                assert re.search(rf"save__{cat}\.{item}\b", text), f"_{cat}.{item}"


@pytest.mark.parametrize("change,reason", [
    (dict(detector="Y|Y"), "not in the setup"),
    (dict(routing_channel=3), "not a channel of detector"),
    (dict(polarization="VH"), "makes it VV"),
    (dict(sample="nobody"), "not one of the set's samples"),
    (dict(role="donor"), "is not one of sample"),
    (dict(window="red"), "not a window"),
    (dict(dt_ns=0.0), "bin width"),
])
def test_a_mapping_that_contradicts_the_setup_is_refused(tmp_path, change, reason):
    decays = _decays(np.random.default_rng(1))
    for k, v in change.items():
        setattr(decays[0], k, v)
    with pytest.raises(DecaySetError, match=reason):
        write_decay_set(tmp_path / "bad.pto", DecaySet("s", SETUP, {"da": "", "water": ""}, decays))
    assert not (tmp_path / "bad.pto").exists()


def test_the_same_channel_twice_is_refused(tmp_path):
    decays = _decays(np.random.default_rng(2))
    decays[1].routing_channel = 0
    with pytest.raises(DecaySetError, match="same sample, role, detector and channel"):
        write_decay_set(tmp_path / "dup.pto", DecaySet("s", SETUP, {"da": "", "water": ""}, decays))


def test_metadata_loops_round_trip(tmp_path):
    m = Measurement.create_empty(tmp_path / "m.pto")
    rows = [{"id": "a b", "sample_description": "it's \"quoted\""}, {"id": "c", "sample_description": None}]
    m.put_metadata({"flr_sample": rows, "mmfdb_setup": {"setup_id": "s", "name": "[x]"}})
    m.commit(); m.close()
    with Measurement.open(tmp_path / "m.pto") as m:
        meta = m.metadata_categories()
    assert meta["flr_sample"] == [{"id": "a b", "sample_description": "it's \"quoted\""}, {"id": "c", "sample_description": ""}]
    assert meta["mmfdb_setup"] == [{"setup_id": "s", "name": "[x]"}]
