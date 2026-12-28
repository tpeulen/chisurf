"""A group of described polarised fits takes VV, VH from position, as the classic ones did.

The rule is data: a description's ``presentation.group_position`` names the
scalar (``polarization``) and its values, so the view knows no family.
"""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("IMP.bff")

from chisurf.core.data import DataCurve, ExperimentDataCurveGroup
from chisurf.core.fitting.fit import FitGroup
from chisurf.core.models.description import for_family

VM, VV, VH = 0.0, 1.0, 2.0


def _group(family, n, recorded=()):
    x = np.arange(128) * 0.05
    curves = [DataCurve(x=x, y=np.exp(-x / 3.0) * 1000.0 + 1.0, name=f"d{i}") for i in range(n)]
    for curve, polarization in zip(curves, recorded):
        curve.meta_data["polarization"] = polarization
    return FitGroup(data=ExperimentDataCurveGroup(curves), model_class=for_family(family))


@pytest.mark.parametrize("family", ["tcspc_polarized", "tcspc_fret_gaussian", "tcspc_pddem"])
@pytest.mark.parametrize("n", [1, 2, 3, 4])
def test_polarization_follows_the_position_in_the_group(family, n):
    group = _group(family, n)
    got = [f.model.get_scalar("polarization") for f in group.grouped_fits]
    assert got == ([VM] if n == 1 else [VV if i % 2 == 0 else VH for i in range(n)])


def test_a_family_without_the_rule_is_left_alone():
    """tcspc_lifetime has no polarization scalar and no rule: grouping sets nothing."""
    group = _group("tcspc_lifetime", 2)
    for fit in group.grouped_fits:
        assert "polarization" not in fit.model.scalar_names()
        assert fit.model._scalars == {}


@pytest.mark.parametrize(
    "recorded, expected",
    [
        (["vv"], [VV]),
        (["vh"], [VH]),
        (["vm"], [VM]),
        (["vm", "vm", "vm"], [VM, VM, VM]),
        (["vh", "vv"], [VH, VV]),
    ],
)
def test_what_the_reader_recorded_goes_before_the_position(recorded, expected):
    """A parallel decay read alone was fitted as a magic-angle one, its rotation as a lifetime."""
    group = _group("tcspc_polarized", len(recorded), recorded)
    assert [f.model.get_scalar("polarization") for f in group.grouped_fits] == expected


def test_the_readers_record_the_polarization(tmp_path):
    from chisurf.core.experiments.tcspc.simulator import TCSPCSimulatorSetup
    from chisurf.plugins.core.formats.fluorescence.tcspc import read_tcspc_csv
    from chisurf.plugins.core.formats.vv_vh import write_vv_vh

    simulated = TCSPCSimulatorSetup(polarization="vv/vh").read()
    assert [c.meta_data["polarization"] for c in simulated] == ["vv", "vh"]
    counts = np.round(1000.0 * np.exp(-np.arange(64) / 20.0)) + 1.0
    path = str(tmp_path / "pair.txt")
    write_vv_vh(path, vv=counts, vh=counts / 2)
    for mode, labels in {"vv/vh": ["vv", "vh"], "vv": ["vv"], "vh": ["vh"], "vm": ["vm"]}.items():
        curves = read_tcspc_csv(path, is_vv_vh=True, polarization=mode)
        assert [c.meta_data["polarization"] for c in curves] == labels, mode
