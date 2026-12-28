"""Drops are sorted by the formats plugin: what ChiSurf reads passes on with what the file states;
a decay without setup channels needs mapping; a Paris info file is a setup."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("tttrlib")
pytest.importorskip("mmfdb")

from chisurf.plugins.core.formats.api import ingest  # noqa: E402
from chisurf.plugins.core.formats.curve_set import (  # noqa: E402
    Curve,
    CurveSet,
    write_curves_container,
)

INFO = "\toutput setup\tTAC cal.:\t64.00000000E-3\n\toutput setup\tgreen ch#.[0]:\t1\n\toutput setup\tgreen ch#.[1]:\t0\n"


def test_drops_are_sorted(tmp_path):
    info, paired, fcs, pdb = (
        tmp_path / "info.txt",
        tmp_path / "D0_1-0.dat",
        tmp_path / "g.cor",
        tmp_path / "m.pdb",
    )
    info.write_text(INFO, encoding="latin-1")
    np.savetxt(paired, np.random.default_rng(0).poisson(30, 1024))
    lag = np.geomspace(1e-4, 1e3, 60)
    np.savetxt(fcs, np.column_stack([lag, 1 + 1 / (1 + lag)]))
    pdb.write_text(
        "ATOM      1  CA  ALA A   1       0.000   0.000   0.000  1.00  0.00           C\nEND\n"
    )
    setup = {"detectors": {"G|G": {"chs": [1, 0]}}, "windows": {}}
    ds = write_curves_container(
        tmp_path / "s.curves.pto",
        CurveSet(
            "lab",
            setup,
            {"x": "x"},
            [
                Curve(
                    np.ones(16),
                    "tcspc_decay",
                    "x",
                    "sample",
                    dx=0.1,
                    channels=[{"detector": "G|G", "routing_channel": 1}],
                )
            ],
        ),
    )
    items = {Path(i.path).name: i for i in ingest([info, paired, fcs, pdb, ds])}
    assert items["info.txt"].kind == "setup_file" and items["info.txt"].metadata["setup"][
        "detectors"
    ]["G|G"]["chs"] == [1, 0]
    d = items["D0_1-0.dat"]
    assert d.ready and not d.channels_stated and d.reason == "a curve without setup channels"
    assert d.metadata["experiment"] == "TCSPC" and d.metadata["layout"] == "columns"
    assert items["g.cor"].ready and items["g.cor"].metadata["experiment"] == "FCS"
    assert items["m.pdb"].ready and items["m.pdb"].kind == "structure"
    s = items["s.curves.pto"]
    assert s.ready and s.kind == "curve_set" and s.data_type == "chisurf.curve_set"
    (c,) = s.metadata["curves"]
    assert (c["kind"], c["x_units"]) == ("tcspc_decay", "nanoseconds")
    assert c["channels"] == [{"detector": "G|G", "routing_channel": 1, "polarization": "VV"}]


def test_a_file_whose_format_cannot_be_told_needs_mapping(tmp_path):
    f = tmp_path / "odd.txt"
    f.write_text("counts\n" + "\n".join(str(v) for v in (5, -1, 3, 2, 8, 1, 0, 4, 9, 2)))
    (item,) = ingest([f])
    assert item.needs_mapping and item.reason == "format not recognised"
