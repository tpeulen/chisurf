"""The entropy weight of a DEER inversion belongs to the fitted background, not to the start values."""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("IMP.bff")

from chisurf.core.data import DataCurve
from chisurf.core.fitting.fit import Fit
from chisurf.core.models.deer.deer import DeerMaxEntModel
from chisurf.core.models.deer.models import gaussian_signal


def _fit():
    t = np.arange(120) * 0.025  # µs
    r = np.linspace(15.0, 80.0, 200)  # Å
    v, _ = gaussian_signal(t, r, [40.0], [3.0], [1.0], 0.3, "exp", 0.1, 3.0, 1.0)
    y = v + np.random.default_rng(0).normal(0.0, 0.005, v.size)
    data = DataCurve(x=t, y=y, ey=np.full(t.size, 0.005), name="deer")
    fit = Fit(data=data, model_class=DeerMaxEntModel)
    fit.fit_range = (0, t.size)
    fit.model.maxent_alpha_samples = 12
    fit.model.update()
    return fit


def _moments(model):
    r, p = np.asarray(model._r), np.asarray(model._p_r)
    mean = np.sum(r * p) / p.sum()
    return mean, np.sqrt(np.sum((r - mean) ** 2 * p) / p.sum())


def test_the_weight_is_chosen_again_at_the_solution():
    fit = _fit()
    first = fit.model._alpha_cached
    fit.run()
    assert fit.model._alpha_cached < first
    assert not fit.model.choose_again(), "the finished fit has the weight its parameters call for"
    mean, width = _moments(fit.model)
    assert mean == pytest.approx(40.0, abs=1.0)
    assert 3.0 <= width < 4.6, "3 Å and what the regularisation adds; 6 Å with the first weight"
    assert fit.chi2r < 1.3


def test_a_weight_typed_in_stays():
    fit = _fit()
    fit.model.regularization._alpha.value = 0.05
    assert not fit.model.choose_again()
    fit.run()
    assert fit.model._alpha_used == pytest.approx(0.05)
