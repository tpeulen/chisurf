import sys
import time

import pytest

import chisurf as cs
import chisurf.core.actions
from chisurf.core.fitting.fit import Fit
from chisurf.core.fitting.parameter import FittingParameter, FittingParameterGroup
from chisurf.core.models.model import Model


def test_parameter_sync_via_dispatch(monkeypatch):
    """A value set through the dispatcher arrives in the parameter of the fit."""

    # 1. Setup a Model and Fit
    class SimpleModel(Model):
        def _update_model(self):
            pass

    p = FittingParameter(name="p1", value=1.0)
    # Important: p MUST be an attribute of pg for find_parameters to find it
    pg = FittingParameterGroup(name="group1")
    pg.p1 = p

    fit = Fit(name="fit1")
    model = SimpleModel(fit=fit)
    model.pg = pg
    fit.model = model

    # Discovery
    model.find_parameters()
    print(f"DEBUG: parameters_all: {model.parameters_all}")

    # Register the fit in cs.fits so the action can find it
    # monkeypatch: a leaked cs.fits made every later test in the process see this fit
    monkeypatch.setattr(cs, "fits", [fit], raising=False)

    # 2. Dispatch the action (this is what the GUI does)
    # The action handler calls fit.set_parameter_value(p.name, value)
    cs.core.actions.dispatch(
        name="parameter.value", payload={"parameter_name": "p1", "value": 5.0, "fit_index": 0}
    )

    assert p.value == 5.0


def test_rapid_parameter_updates(monkeypatch):
    """
    Test that rapid parameter updates (simulating a slider drag)
    eventually synchronize to the final value.
    """

    class SimpleModel(Model):
        def _update_model(self):
            pass

    p = FittingParameter(name="tau", value=1.0)
    pg = FittingParameterGroup(name="group1", parameters=[p])
    fit = Fit(name="fit2")
    model = SimpleModel(fit=fit)
    model.parameter_groups = [pg]
    fit.model = model
    model.find_parameters()
    # monkeypatch: a leaked cs.fits made every later test in the process see this fit
    monkeypatch.setattr(cs, "fits", [fit], raising=False)

    # Fire multiple updates rapidly
    values = [1.1, 1.2, 1.3, 1.4, 1.5]
    for v in values:
        cs.core.actions.dispatch(
            name="parameter.value", payload={"parameter_name": "tau", "value": v, "fit_index": 0}
        )

    # Wait for debounce (200ms) plus a buffer
    time.sleep(0.4)

    # The final value should be 1.5
    print(f"DEBUG: Final p.value after rapid updates: {p.value}")
    assert p.value == 1.5


if __name__ == "__main__":
    print("DEBUG: STARTING TEST")
    try:
        test_parameter_sync_via_dispatch(pytest.MonkeyPatch())
        print("test_parameter_sync_via_dispatch PASSED")
        test_rapid_parameter_updates(pytest.MonkeyPatch())
        print("test_rapid_parameter_updates PASSED")
        print("All tests passed!")
    except AssertionError as e:
        print(f"Test FAILED: {e}")
        import traceback

        traceback.print_exc()
        sys.exit(1)
    except Exception as e:
        print(f"An error occurred: {e}")
        import traceback

        traceback.print_exc()
        sys.exit(1)
