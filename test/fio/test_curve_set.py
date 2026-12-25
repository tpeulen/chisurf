"""A curve set says what every curve is (its MMFDB artifact kind and a description) and which
setup channels it was recorded from, in MMFDB / flrCIF names, and refuses a curve that is
incomplete or contradicts its setup."""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("tttrlib")
pytest.importorskip("mmfdb")

from chisurf.plugins.core.formats.curve_set import (  # noqa: E402
    PROFILE,
    Curve,
    CurveSet,
    CurveSetError,
    read_curves_container,
    write_curves_container,
)
from chisurf.plugins.core.formats.pto import Measurement  # noqa: E402

SETUP = {
    "detectors": {
        "G|G": {
            "chs": [0, 8],
            "micro_time_ranges": [[0, 255]],
            "g_factor": 0.98,
            "l1": 0.0175,
            "l2": 0.0526,
        },
        "R|G": {
            "chs": [1, 9],
            "micro_time_ranges": [[0, 255]],
            "g_factor": 1.0,
            "l1": 0.0,
            "l2": 0.0,
        },
        "B|B": {"chs": [4], "micro_time_ranges": [], "g_factor": 1.0, "l1": 0.0, "l2": 0.0},
    },
    "windows": {"prompt": [0.0, 255.0], "delayed": [256.0, 511.0]},
    "tttr_reading": {"micro_time_resolution": 0.064},
}
SAMPLES = {"da": "DNA, donor + acceptor", "water": "water"}


def ch(det, c):
    return {"detector": det, "routing_channel": c}


def _curves(rng):
    out = [
        Curve(
            rng.poisson(40, 300).astype(float),
            "tcspc_decay",
            "da",
            "sample",
            dx=0.064,
            channels=[ch(det, c)],
            window="prompt",
            source={"file": "da.dat", "slice": i},
            description={"excitation": "485 nm"},
        )
        for i, (det, c) in enumerate((("G|G", 0), ("G|G", 8), ("R|G", 1), ("R|G", 9)))
    ]
    out.append(
        Curve(
            rng.poisson(3, 300).astype(float),
            "irf_curve",
            "water",
            "irf",
            dx=0.064,
            channels=[ch("G|G", 0)],
        )
    )
    out.append(
        Curve(
            rng.poisson(3, 300).astype(float),
            "tcspc_decay",
            "da",
            "sample",
            dx=0.064,
            channels=[ch("B|B", 4)],
        )
    )
    lag = np.geomspace(1e-4, 1e3, 80)
    out.append(
        Curve(
            1 + 1 / (1 + lag / 0.1),
            "fcs_correlation",
            "da",
            "sample",
            x=lag,
            channels=[ch("G|G", 0), ch("G|G", 8)],
            description={"correlator": "multi-tau"},
        )
    )
    out.append(
        Curve(
            0.38 * np.exp(-np.arange(100) * 0.064 / 2.0),
            "anisotropy_curve",
            "da",
            "sample",
            dx=0.064,
            channels=[ch("G|G", 0), ch("G|G", 8)],
        )
    )
    return out


def test_round_trip_keeps_every_number_and_every_field(tmp_path):
    cs = CurveSet("lab MFD", SETUP, SAMPLES, _curves(np.random.default_rng(0)))
    back = read_curves_container(write_curves_container(tmp_path / "set.curves.pto", cs))
    assert back.setup_name == "lab MFD" and back.setup == SETUP and back.samples == SAMPLES
    assert len(back.curves) == len(cs.curves)
    for a, b in zip(cs.curves, back.curves):
        assert np.array_equal(a.y, b.y) and np.allclose(a.axis(), b.axis(), rtol=0, atol=1e-12)
        assert (
            a.kind,
            a.sample,
            a.role,
            a.channels,
            a.window,
            a.source,
            a.description,
            a.x_units,
            a.y_units,
        ) == (
            b.kind,
            b.sample,
            b.role,
            b.channels,
            b.window,
            b.source,
            b.description,
            b.x_units,
            b.y_units,
        )
    assert [c.polarization for c in back.curves[:6]] == ["VV", "VH", "VV", "VH", "VV", "VM"]
    assert [c["polarization"] for c in back.curves[6].channels] == ["VV", "VH"]
    assert (back.curves[6].x_units, back.curves[0].x_units) == ("milliseconds", "nanoseconds")
    with Measurement.open(tmp_path / "set.curves.pto") as m:
        kinds = [o.kind for o in m.artifacts(operation_type="tcspc_curve_load")]
        meta = m.metadata_categories()
    assert kinds == ["tcspc_decay"] * 4 + [
        "irf_curve",
        "tcspc_decay",
        "fcs_correlation",
        "anisotropy_curve",
    ]
    assert [r["name"] for r in meta["mmfdb_setup_detector_channel"]] == list(SETUP["detectors"])
    from chisurf.core.registry.data_types import data_type, pto_profile

    assert pto_profile(tmp_path / "set.curves.pto") == PROFILE
    assert data_type(tmp_path / "set.curves.pto").id == "chisurf.curve_set"


def test_item_names_are_the_mmfdb_dictionary_s():
    import re
    from importlib.resources import files

    text = (files("mmfdb") / "data" / "mmfdb_flr_ext.dic").read_text()
    from chisurf.plugins.core.formats.curve_set import KINDS, _setup_metadata

    for cat, rows in _setup_metadata("x", SETUP).items():
        for row in rows if isinstance(rows, list) else [rows]:
            for item in row:
                assert re.search(rf"save__{cat}\.{item}\b", text), f"_{cat}.{item}"
    enum = text[text.index("save__mmfdb_artifact.artifact_kind") :][:8000]
    assert all(re.search(rf"^\s+{k}$", enum, re.M) for k in KINDS)


@pytest.mark.parametrize(
    "index,change,reason",
    [
        (0, dict(channels=[ch("Y|Y", 0)]), "not in the setup"),
        (0, dict(channels=[ch("G|G", 3)]), "not a channel of detector"),
        (0, dict(channels=[{**ch("G|G", 0), "polarization": "VH"}]), "makes it VV"),
        (0, dict(channels=[]), "names 1 setup channel"),
        (0, dict(kind="decay_curve"), "is not one of tcspc_decay"),
        (0, dict(sample="nobody"), "not one of the set's samples"),
        (0, dict(role="donor"), "is not one of sample"),
        (0, dict(window="red"), "not a window"),
        (0, dict(dx=0.0), "positive bin width"),
        (7, dict(channels=[ch("G|G", 0), ch("R|G", 1)]), "a VV and a VH channel"),
        (6, dict(channels=[]), "names 1 to 2 setup channel"),
    ],
)
def test_a_curve_that_contradicts_the_setup_is_refused(tmp_path, index, change, reason):
    curves = _curves(np.random.default_rng(1))
    for k, v in change.items():
        setattr(curves[index], k, v)
    with pytest.raises(CurveSetError, match=reason):
        write_curves_container(tmp_path / "bad.pto", CurveSet("s", SETUP, SAMPLES, curves))
    assert not (tmp_path / "bad.pto").exists()


def test_the_same_curve_twice_is_refused(tmp_path):
    curves = _curves(np.random.default_rng(2))
    curves[1].channels = [ch("G|G", 0)]
    with pytest.raises(CurveSetError, match="same kind, sample, role and channels"):
        write_curves_container(tmp_path / "dup.pto", CurveSet("s", SETUP, SAMPLES, curves))


def test_metadata_loops_round_trip(tmp_path):
    m = Measurement.create_empty(tmp_path / "m.pto")
    rows = [
        {"id": "a b", "sample_description": 'it\'s "quoted"'},
        {"id": "c", "sample_description": None},
    ]
    m.put_metadata({"flr_sample": rows, "mmfdb_setup": {"setup_id": "s", "name": "[x]"}})
    m.commit()
    m.close()
    with Measurement.open(tmp_path / "m.pto") as m:
        meta = m.metadata_categories()
    assert meta["flr_sample"] == [
        {"id": "a b", "sample_description": 'it\'s "quoted"'},
        {"id": "c", "sample_description": ""},
    ]
    assert meta["mmfdb_setup"] == [{"setup_id": "s", "name": "[x]"}]
