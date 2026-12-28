"""What a project keeps of a catalogue equation, and fits saved when some equations read seconds."""

from __future__ import annotations

import copy

import numpy as np
import pytest

pytest.importorskip("IMP.bff")

from chisurf.core.experiments.core.experiment import Experiment
from chisurf.core.experiments.fcs.reader import FCS
from chisurf.core.fitting.fit import Fit
from chisurf.core.models.fcs.parse import ParseFCSModel
from chisurf.core.project.saved_units import _ENTRIES, _FACTORS
from chisurf.core.project.session import capture_session, restore_session


def _fit(entry):
    experiment = Experiment(name="fcs")
    experiment.add_model_class(ParseFCSModel)
    reader = FCS(experiment=experiment, experiment_reader="kristine", record_provenance=False)
    data = reader.get_data(filename="test/data/fcs/kristine/Kristine_with_error.cor")[0]
    fit = Fit(model_class=ParseFCSModel, data=data)
    fit.model.model_name = entry
    return data, fit


def _values(model):
    active = set(model.structure_parameter_ids())
    return {p.canonical_id: p.value for p in model.parameters_all if p.canonical_id in active}


def _as_saved_in_seconds(project):
    """The project as the version before wrote it: no equation, numbers of an equation in seconds."""
    project = copy.deepcopy(project)
    state = project.fits[0]["members"][0]["model"]
    del state["adapter_state"]["equation"]
    values = state["adapter_state"]["values"]
    for name in set(values) & set(_FACTORS):
        values[name] /= _FACTORS[name]
    for parameter in state["parameters"]:
        factor = _FACTORS.get(parameter["canonical_id"])
        if factor:
            for field in ("value", "error_estimate", "stored_error_estimate"):
                if parameter.get(field) is not None:
                    parameter[field] /= factor
            parameter["bounds"] = [b if b is None else b / factor for b in parameter["bounds"]]
    return project


@pytest.mark.parametrize("entry", sorted(_ENTRIES))
def test_a_fit_saved_in_seconds_keeps_its_curve_and_states_its_units(entry):
    data, fit = _fit(entry)
    fit.model.update()
    curve, values = np.array(fit.model.y), _values(fit.model)
    old = _as_saved_in_seconds(capture_session([data], [fit]))
    model = restore_session(old).fits[0].model
    assert model.model_name == entry
    assert _values(model) == pytest.approx(values)
    np.testing.assert_allclose(model.y, curve, rtol=1e-12)


def test_a_fit_saved_now_is_not_converted():
    data, fit = _fit("3D diffusion (tauD, triplet)")
    fit.model.parameters_all_dict["tau_D"].value = 321.0
    model = restore_session(capture_session([data], [fit])).fits[0].model
    assert _values(model)["tau_D"] == 321.0


def test_a_typed_equation_is_in_the_project():
    data, fit = _fit("3D Gauss")
    typed = "b+1/N/(1+x/td)+c*exp(-x/tc)"
    fit.model.func = typed
    parameters = {p.canonical_id: p for p in fit.model.parameters_all}
    parameters["c"].value, parameters["tc"].value = 0.25, 0.01
    fit.model.update()
    curve = np.array(fit.model.y)
    model = restore_session(capture_session([data], [fit])).fits[0].model
    assert model.func == typed
    np.testing.assert_allclose(model.y, curve, rtol=1e-12)
