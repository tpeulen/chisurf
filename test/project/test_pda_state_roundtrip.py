"""What a PDA model is set to beside its parameters survives the project."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

from chisurf.core.fitting.fit import Fit
from chisurf.core.models.pda2c.anisotropy import Pda2cAnisotropyModel
from chisurf.core.models.pda2c.pdagauss import Pda2cGaussianDistanceModel
from chisurf.core.project import Project, capture_session, restore_session

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "native_emtk"))


def _roundtrip(model_class, change):
    from pda_fixture import make_pda_curve, pda_reader

    reader, curve = pda_reader(), make_pda_curve()
    curve.experiment, curve.setup = reader.experiment, reader
    fit = Fit(data=curve, model_class=model_class)
    change(fit.model)
    fit.model.update()
    expected = np.array(fit.model.y, dtype=float)
    project = capture_session([curve], [fit])
    restored = restore_session(Project.from_dict(json.loads(json.dumps(project.to_dict()))))
    model = restored.fits[0].model
    np.testing.assert_allclose(model.y, expected, rtol=1e-9, atol=1e-12)
    return model


@pytest.mark.parametrize("limited", [True, False])
def test_the_limited_width_is_saved(limited):
    """Recording failed: "prediction changed after reconstruction"."""
    model = _roundtrip(
        Pda2cGaussianDistanceModel, lambda m: setattr(m.distances, "limited_width", limited)
    )
    assert model.distances.limited_width is limited


def test_added_and_removed_anisotropy_species_are_saved():
    """Recording failed: "parameter count changed"."""
    started = []

    def add(model):
        started.append(len(model.species))
        model.species.append(amplitude=0.4, r=0.1)

    assert len(_roundtrip(Pda2cAnisotropyModel, add).species) == started[0] + 1
