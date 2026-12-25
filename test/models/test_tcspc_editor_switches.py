"""Every switch and choice a TCSPC editor shows keeps what the user sets.

A control whose model lacks the scalar behind it silently showed its default
again: *Type* and *Convolve* of the parsed equation, *Convolve* of the MaxEnt
models.
"""

from __future__ import annotations

import pathlib

import numpy as np
import pytest

pytest.importorskip("IMP.bff")

from chisurf.core.data import DataCurve
from chisurf.core.fitting.fit import Fit
from chisurf.core.models import description
from chisurf.core.models import view_spec as vs
from chisurf.core.models.tcspc.parse.tcspc_parse import ParseDecayModel

_VIEWS = pathlib.Path(description.__file__).parent / "views"
_FAMILIES = sorted(p.name.removesuffix(".view.json") for p in _VIEWS.glob("*.view.json"))


def _model(name):
    x = np.arange(512) * 0.05
    y = np.exp(-x / 4.0) * 1e4 + 1.0
    cls = ParseDecayModel if name == "parse" else description.for_family(name)
    return Fit(data=DataCurve(x=x, y=y, ey=np.sqrt(y)), model_class=cls).model


def _controls(model):
    """``(owner, attribute, values to set)`` of the editor's toggles and choices."""
    for s in model.view_spec().flat_sections():
        owner = getattr(model, s.target) if getattr(s, "target", None) else model
        if isinstance(s, vs.ToggleSection):
            yield owner, s.attr, [not getattr(owner, s.attr)]
        elif isinstance(s, vs.ToggleRowSection):
            for item in s.items:
                owner = getattr(model, item["target"]) if item.get("target") else model
                yield owner, item["attr"], [not getattr(owner, item["attr"])]
        elif isinstance(s, vs.ChoiceSection) and s.options:
            yield owner, s.attr, list(s.options)


@pytest.mark.parametrize("name", [*_FAMILIES, "parse"])
def test_every_switch_keeps_its_value(name):
    model = _model(name)
    lost = []
    for owner, attr, values in _controls(model):
        if attr == "correct_dnl":  # needs a loaded linearization table
            continue
        before = getattr(owner, attr)
        for value in values:
            setattr(owner, attr, value)
            if getattr(owner, attr) != value:
                lost.append((attr, value))
        setattr(owner, attr, before)
    assert not lost


def test_type_of_a_parsed_equation_selects_the_laser_pulses():
    model = _model("parse")
    x = np.arange(512) * 0.05
    model.set_dataset("response", DataCurve(x=x, y=np.exp(-0.5 * ((x - 3.0) / 0.1) ** 2)))
    assert model.convolve.mode == "exp", "one laser pulse, as it has always been calculated"

    next(p for p in model.parameters_all if p.name == "background").value = 0.0

    def curve(mode):
        model.convolve.mode = mode
        model.update()
        return np.array(model.y)

    single, train = curve("exp"), curve("per")
    np.testing.assert_allclose(curve("full"), single)
    # Before the pulse at 3 ns only a pulse train has light: the tail of the earlier pulses.
    assert train[20] > 5.0 * single[20]


def test_a_model_that_always_convolves_says_so():
    model = _model("parse")
    model.convolve.do_convolution = True
    with pytest.raises(ValueError, match="cannot be switched off"):
        model.convolve.do_convolution = False
