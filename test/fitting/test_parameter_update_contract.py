"""A parameter is evaluated when it is read: links and callables follow at once."""

from __future__ import annotations

import pytest

from chisurf.core.fitting.parameter import FittingParameter
from chisurf.core.parameter import Parameter


@pytest.mark.parametrize("parameter_type", [Parameter, FittingParameter])
def test_linked_and_callable_parameters_follow_when_read(parameter_type):
    """Nothing is calculated ahead; a new value of the master shows in both at the next reading."""
    master = parameter_type(name="master", value=2.0)
    follower = parameter_type(name="follower", link=master)
    calls = []
    computed = parameter_type(value=lambda: calls.append(master.value) or master.value * 3.0)
    before = len(calls)
    master.value = 3.0
    assert len(calls) == before
    master.value = 4.0
    assert follower.value == 4.0 and computed.value == 12.0
    master.set_state({"value": 5.0})
    assert follower.value == 5.0 and computed.value == 15.0
