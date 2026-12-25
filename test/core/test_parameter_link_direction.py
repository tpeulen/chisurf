"""``parameter.link`` has one direction: the source follows the target.

The action, the RPC method and Global View name the same two parameters; the
action linked them the other way round.
"""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("IMP.bff")

import chisurf
import chisurf.core.actions as actions
from chisurf.core.data import DataCurve
from chisurf.core.fitting.fit import Fit
from chisurf.core.models.description import for_family


def _fit():
    x = np.arange(256) * 0.1
    y = np.exp(-x / 4.0) * 1e4 + 1.0
    return Fit(model_class=for_family("tcspc_lifetime"), data=DataCurve(x=x, y=y, ey=np.sqrt(y)))


@pytest.fixture()
def fits(monkeypatch):
    pair = [_fit(), _fit()]
    monkeypatch.setattr(chisurf, "fits", pair)
    return pair


def _by_action():
    actions.dispatch(
        name="parameter.link",
        payload={
            "source_fit_index": 0,
            "source_parameter": "t1",
            "target_fit_index": 1,
            "target_parameter": "t1",
        },
    )


def _by_rpc():
    from chisurf.server.services.parameters import parameter_link
    from chisurf.server.session import SessionState

    result = parameter_link(
        SessionState(fits=chisurf.fits),
        parameter_name="t1",
        target_parameter_name="t1",
        fit_index=0,
        target_fit_index=1,
    )
    assert result["ok"], result


@pytest.mark.parametrize("link", [_by_action, _by_rpc])
def test_the_source_follows_the_target(fits, link):
    follower, master = (f.model.parameters_all_dict["t1"] for f in fits)
    link()
    assert follower.link is master
    assert master.link is None
    master.value = 2.5
    assert follower.value == pytest.approx(2.5)


def test_unlink_releases_what_link_bound(fits):
    _by_action()
    actions.dispatch(name="parameter.unlink", payload={"source_parameter": "t1", "fit_index": 0})
    assert all(f.model.parameters_all_dict["t1"].link is None for f in fits)
