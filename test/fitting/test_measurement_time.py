"""The measurement time and the laser period come from the file, and pile-up is corrected with them."""

from __future__ import annotations

import pathlib

import numpy as np
import pytest

pytest.importorskip("IMP.bff")

import chisurf
from chisurf.core.data import DataCurve
from chisurf.core.experiments.bootstrap import ensure_experiments_registered
from chisurf.core.fitting.fit import Fit
from chisurf.core.models.description import for_family
from chisurf.core.project.session import capture_session, restore_session
from chisurf.server.services.fits import fit_create, get_fit_info
from chisurf.server.session import SessionState

DATA = pathlib.Path("test/data")
DT, N, PERIOD = 0.05, 800, 50.0  # ns, channels, ns
T = np.arange(N) * DT


_FINE = 20  # points per channel of the simulation


def _shape():
    """Probability per channel of a photon of 0.4 x 1 ns + 0.6 x 4 ns, and that of the pulse.

    Convolved on a grid finer than the channels, then summed into them, as a card does.
    """
    t = (np.arange(N * _FINE) + 0.5) * DT / _FINE
    pulse = np.exp(-0.5 * ((t - 2.0) / 0.1) ** 2)
    decay = sum(
        a * np.exp(-t / tau) / (1.0 - np.exp(-PERIOD / tau)) for a, tau in ((0.4, 1.0), (0.6, 4.0))
    )
    size = 2 * t.size
    p = np.fft.irfft(np.fft.rfft(pulse, size) * np.fft.rfft(decay, size), size)[: t.size]
    p, pulse = (y.reshape(N, _FINE).sum(axis=1) for y in (p, pulse))
    return p / p.sum(), pulse / pulse.sum()


def _irf():
    return DataCurve(x=T, y=np.round(1.0e6 * _shape()[1]), name="irf")


def _lifetime_fit(y, **meta):
    data = DataCurve(x=T, y=y, ey=np.sqrt(np.maximum(y, 1.0)), name="decay")
    data.meta_data.update(excitation_period_ns=PERIOD, **meta)
    fit = Fit(data=data, model_class=for_family("tcspc_lifetime"))
    fit.fit_range = (0, N)
    model = fit.model
    model.set_dataset("response", _irf())
    if "measurement_time" in model.scalar_names():
        pytest.skip("this IMP.bff still has a second measurement time for pile-up")
    model.lifetimes.append()
    values = {p.name: p for p in model.parameters_all}
    for name, value in (("t0", 1.5), ("t1", 3.0), ("a0", 0.5), ("a1", 0.5)):
        values[name].value = value
    return fit


def _lifetimes(fit):
    values = {p.name: p.value for p in fit.model.parameters_all}
    return sorted((values["t0"], values["t1"]))


def _row(fit, name):
    rows = [*fit.model.generic.parameters_all, *fit.model.corrections.parameters_all]
    return next(row for row in rows if row.name == name)


def _piled_up(photons_per_pulse=0.8, live_pulses=1_500_000, dead_ns=100.0):
    """Counts of a card that times the first photon of a pulse and is then dead; measurement time in s."""
    expected = photons_per_pulse * _shape()[0]
    before = np.concatenate(([0.0], np.cumsum(expected)[:-1]))
    p = np.exp(-before) * (1.0 - np.exp(-expected))
    counts = np.random.default_rng(3).multinomial(live_pulses, np.append(p, 1.0 - p.sum()))[:N]
    seconds = (live_pulses * PERIOD + counts.sum() * dead_ns) * 1.0e-9
    return counts.astype(float), seconds, dead_ns


def test_pile_up_is_corrected_with_the_time_dead_time_and_rate_of_the_measurement():
    counts, seconds, dead_ns = _piled_up()
    fit = _lifetime_fit(counts, acquisition_time_s=seconds)
    fit.noise_model = "poisson"
    fit.run()
    _, long = _lifetimes(fit)
    assert long < 3.9, "pile-up shortens the decay"
    assert fit.chi2r < 1.5, "and chi2 does not show it: two exponentials absorb the distortion"

    fit.model.corrections.correct_pile_up = True
    _row(fit, "tDead").value = dead_ns
    assert fit.model.get_scalar("t_decay") == pytest.approx(seconds)
    fit.run()
    short, long = _lifetimes(fit)
    assert long == pytest.approx(4.0, rel=0.01)
    assert short == pytest.approx(1.0, abs=0.06), "three standard errors"
    assert fit.chi2r < 1.2
    assert not fit.notes


@pytest.mark.parametrize("noise", ["default", "poisson"])
def test_a_single_fit_minimises_with_its_own_noise_model(noise):
    """Few counts: least squares on the counted errors shortens the decay, the Poisson deviance not."""
    lifetimes = []
    for seed in range(12):
        counts = np.random.default_rng(seed).poisson(2.0e4 * _shape()[0] + 0.5).astype(float)
        fit = _lifetime_fit(counts)
        fit.noise_model = noise
        fit.run()
        lifetimes.append(_lifetimes(fit)[1])
    if noise == "poisson":
        assert np.mean(lifetimes) == pytest.approx(4.0, abs=0.1)
    else:
        assert np.mean(lifetimes) < 3.85


def test_the_time_typed_in_the_editor_reaches_the_pile_up_correction():
    counts, seconds, dead_ns = _piled_up()
    fit = _lifetime_fit(counts)
    model = fit.model
    model.update()
    without = np.array(model.y)
    model.corrections.correct_pile_up = True
    changes = []
    for time in (seconds, 10.0 * seconds):
        _row(fit, "tMeas").value = time
        model.update()
        changes.append(np.max(np.abs(np.asarray(model.y) / without - 1.0)))
    assert changes[0] > 0.1 > 0.03 > changes[1] > 0.0


def test_an_unknown_or_impossible_measurement_time_is_said():
    counts, seconds, _ = _piled_up()
    fit = _lifetime_fit(counts)
    assert fit.notes == []
    fit.model.corrections.correct_pile_up = True
    assert len(fit.notes) == 1 and "1 s" in fit.notes[0] and "tMeas" in fit.notes[0]
    assert fit.model.pile_up_note() == fit.notes[0]
    _row(fit, "tMeas").value = seconds
    assert fit.notes == []
    _row(fit, "tMeas").value = seconds / 100.0  # fewer pulses than photons
    assert "not corrected" in fit.notes[0]


def test_the_background_is_scaled_by_the_two_measurement_times():
    counts, _, _ = _piled_up()
    background = DataCurve(x=T, y=np.full(N, 10.0), name="background")
    fit = _lifetime_fit(counts, acquisition_time_s=100.0)
    model = fit.model
    model.set_dataset("background_pattern", background)
    assert (model.get_scalar("t_decay"), model.get_scalar("t_background")) == (100.0, 100.0)
    assert model.generic.n_ph_bg == pytest.approx(10.0 * N, rel=0.05), "an unknown time: as long"
    background.meta_data["acquisition_time_s"] = 50.0
    assert model.problem is not None
    assert model.get_scalar("t_background") == 50.0
    _row(fit, "tBg").value = 25.0
    assert model.get_scalar("t_background") == 25.0, "the user's value stays"


def test_the_times_follow_the_data():
    counts, _, _ = _piled_up()
    fit = _lifetime_fit(counts, acquisition_time_s=100.0)
    assert fit.model.problem is not None and fit.model.get_scalar("t_decay") == 100.0
    fit.data.meta_data["acquisition_time_s"] = 30.0
    assert fit.model.problem is not None and fit.model.get_scalar("t_decay") == 30.0
    del fit.data.meta_data["acquisition_time_s"]
    assert fit.model.problem is not None and fit.model.get_scalar("t_decay") == 1.0


def test_a_project_keeps_the_measured_time():
    counts, seconds, _ = _piled_up()
    fit = _lifetime_fit(counts, acquisition_time_s=seconds)
    fit.model.corrections.correct_pile_up = True
    fit.model.update()
    curve = np.array(fit.model.y)
    restored = restore_session(capture_session([fit.data], [fit])).fits[0]
    assert restored.model.get_scalar("t_decay") == pytest.approx(seconds)
    np.testing.assert_allclose(restored.model.y, curve, rtol=1e-9)
    assert restored.notes == []


def _reader(name):
    ensure_experiments_registered()
    return next(r for r in chisurf.experiment["TCSPC"].readers if r.name == name)


def test_a_photon_file_gives_its_period_and_duration():
    import tttrlib

    path = DATA / "tttr" / "BH" / "BH_SPC132.spc"
    if not path.exists():
        path = next(iter(sorted((DATA / "tttr").rglob("*.spc"))), None)
    if path is None:
        pytest.skip("no photon file in the test data")
    tttr = tttrlib.TTTR(str(path))
    reader = _reader("TTTR-file")
    reader.channel_numbers = [int(tttr.routing_channels[0])]
    curve = reader.read(filename=str(path))[0]
    tick = tttr.header.macro_time_resolution
    assert curve.meta_data["excitation_period_ns"] == pytest.approx(tick * 1.0e9)
    assert curve.meta_data["acquisition_time_s"] == pytest.approx(tttr.macro_times[-1] * tick)
    state = SessionState()
    state.add_dataset(curve)
    assert fit_create(state, dataset_index=0, model_name="Lifetime")["ok"]
    model = state.fits[-1].model
    assert model.get_scalar("period") == pytest.approx(tick * 1.0e9), "not a default of 12.5 ns"
    assert get_fit_info(state, fit_index=0)["fit"]["notes"] == []


def test_a_becker_hickl_file_gives_the_measured_sync_and_time():
    group = _reader("Becker-SDT").read(filename=str(DATA / "tcspc/BH_SDT/140507p.sdt"))
    assert [group[i].meta_data["acquisition_time_s"] for i in (0, 1)] == pytest.approx(
        [20.98, 120.1], abs=0.01
    )
    # 4.0512 MHz; the descriptor's display value is 600 ns
    assert group[0].meta_data["excitation_period_ns"] == pytest.approx(246.84, abs=0.01)


def test_a_timeharp_file_gives_its_channel_width_rate_and_time():
    curve = _reader("TXT/CSV").read(filename=str(DATA / "tcspc/PQ_THD/Untitled.thd"))[0]
    assert curve.x[1] - curve.x[0] == pytest.approx(0.02828, abs=1e-5)
    assert curve.meta_data["acquisition_time_s"] == pytest.approx(47.996)
    assert curve.meta_data["excitation_period_ns"] == pytest.approx(99.996, abs=0.001)
    # the header's own check: 4214 counts/s in this time are the counts of the curve
    assert curve.y.sum() / 47.996 == pytest.approx(4214, rel=0.001)
    assert np.all(np.asarray(curve.ey) > 0)


def test_a_project_with_the_second_measurement_time_keeps_its_curve():
    """Saved when pile-up had a time of its own: that time becomes the measurement time."""
    counts, seconds, dead_ns = _piled_up()
    fit = _lifetime_fit(counts)
    model = fit.model
    model.set_dataset("background_pattern", DataCurve(x=T, y=np.full(N, 10.0), name="background"))
    model.corrections.correct_pile_up = True
    _row(fit, "tDead").value = dead_ns
    _row(fit, "tMeas").value = seconds
    _row(fit, "tBg").value = 3.0 * seconds
    model.update()
    curve = np.array(model.y)
    state = model.get_state()
    state["scalars"].update(t_decay=2.0, t_background=6.0, measurement_time=seconds)
    model.set_state(state)
    model.update()
    np.testing.assert_allclose(model.y, curve, rtol=1e-9)


def test_a_parsed_equation_saved_with_the_old_name_of_the_pulse_train_keeps_it():
    from chisurf.core.models.tcspc.parse.tcspc_parse import ParseDecayModel

    counts, _, _ = _piled_up()
    data = DataCurve(x=T, y=counts, ey=np.sqrt(np.maximum(counts, 1.0)))
    model = Fit(data=data, model_class=ParseDecayModel).model
    model.set_dataset("response", _irf())
    model.convolve.mode = "per"
    state = model.get_state()
    switch = model.convolve._periodic_switch
    state["scalars"]["periodic"] = state["scalars"].pop(switch)
    model.convolve.mode = "exp"
    model.set_state(state)
    assert model.convolve.mode == "per"


@pytest.mark.parametrize(
    ("family", "unread"),
    [
        ("tcspc_maxent_lifetime", {"periodic_excitation": 0.0, "fit_start": 3.0}),
        ("tcspc_fret_discrete", {"rda_linear": 1.0, "rda_resolution": 50.0}),
        ("tcspc_fret_acceptor_density", {"convolve": 1.0, "scale_stop": 100.0}),
    ],
)
def test_saved_values_that_nothing_read_do_not_stop_a_project(family, unread):
    counts, _, _ = _piled_up()
    data = DataCurve(x=T, y=counts, ey=np.sqrt(np.maximum(counts, 1.0)))
    model = Fit(data=data, model_class=for_family(family)).model
    model.set_dataset("response", _irf())
    model.update()
    curve, state = np.array(model.y), model.get_state()
    state["scalars"].update(unread)
    model.set_state(state)
    model.update()
    np.testing.assert_allclose(model.y, curve, rtol=1e-9)
    if not set(unread) <= set(model.scalar_names()):
        with pytest.raises(KeyError):
            model.set_scalar(next(iter(unread)), 1.0)
