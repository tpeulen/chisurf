"""An IRF whose file ends at another channel than the decay's is used, channel by channel."""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("IMP.bff")

from chisurf.core.data import DataCurve, DataCurveGroup
from chisurf.core.fitting.fit import Fit
from chisurf.core.models.description import tcspc_lifetime

DT, N = 0.05, 512
T = DT * np.arange(N)
IRF = np.round(1e5 * np.exp(-0.5 * ((T - 3.0) / 0.1) ** 2))


def _decay(tau=2.5):
    e = np.exp(-T / tau)
    periodic = e / (1.0 - np.exp(-N * DT / tau))
    y = np.real(np.fft.ifft(np.fft.fft(IRF) * np.fft.fft(periodic)))
    return np.round(y * 1e4 / y.max())


def _curve(y, n=N, start=0.0, dt=DT):
    y = np.pad(np.asarray(y, float)[:n], (0, max(0, n - len(y))))
    return DataCurve(x=start + dt * np.arange(n), y=y, ey=np.sqrt(np.maximum(y, 1.0)))


def _fit(response, decay=None):
    data = decay if decay is not None else _curve(_decay())
    data.meta_data["excitation_period_ns"] = N * DT
    fit = Fit(data=data, model_class=tcspc_lifetime)
    fit.fit_range = (0, len(data.y))
    fit.model.set_dataset("response", response)
    fit.model.update()
    return fit


@pytest.mark.parametrize("n", [90, N, N + 40])
def test_the_length_of_the_response_does_not_change_the_model(n):
    """The photon readers end at the last channel with counts, an IRF long before the decay."""
    fit, whole = _fit(_curve(IRF, n)), _fit(_curve(IRF))
    np.testing.assert_allclose(fit.model.y, whole.model.y, rtol=1e-12)
    assert len(fit.model.y) == N
    assert fit.model.notes == []
    fit.run()
    assert fit.model.parameters_all_dict["t0"].value == pytest.approx(2.5, rel=0.02)
    assert len(fit.model.datasets.response.y) == n, "the curve the user chose is kept as it is"


def test_a_response_follows_data_of_another_length():
    fit = _fit(_curve(IRF, 90))
    short = _curve(_decay(), 400)
    short.meta_data["excitation_period_ns"] = N * DT
    fit.data = short
    fit.fit_range = (0, 400)
    fit.model.update()
    whole = _fit(_curve(IRF), short)
    fit.model.parameters_all_dict["n0"].value = whole.model.parameters_all_dict["n0"].value
    fit.model.update()
    np.testing.assert_allclose(fit.model.y, whole.model.y, rtol=1e-12)


def test_other_channels_are_named_beside_the_result():
    assert "channel width" in " ".join(_fit(_curve(IRF, dt=2 * DT)).notes)
    assert "time shift" in " ".join(_fit(_curve(IRF, start=7 * DT)).notes)


def test_a_photon_file_read_to_one_decay_can_be_the_response():
    """Scripts and agents take the IRF by the dataset's identifier; a plain group has no curve."""
    from chisurf.core.data import DataGroup
    from chisurf.server.services.model_sections import _session_curve
    from chisurf.server.session import SessionState

    state, curve = SessionState(), _curve(IRF)
    for group in (DataGroup([curve]), DataCurveGroup([curve])):
        state.add_dataset(group)
        assert np.sum(_session_curve(state, str(group.unique_identifier), None).y) == IRF.sum()
