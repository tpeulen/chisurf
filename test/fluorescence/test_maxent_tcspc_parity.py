"""The maximum-entropy design matrices, now TCSPCDecay's basis, against the numba recording.

``maxent_decay``'s solver once built its design matrix from three numba kernels,
then from tttrlib's builders; the MaxEnt analysis now runs in BFF
(``tcspc_maxent_lifetime`` / ``tcspc_maxent_fret``) and a column is the
instrument's own basis. ``test/data/numba_parity/maxent_tcspc.npz`` holds the
inputs and the matrices the numba solver produced, recorded before the first
port, and stays the reference.

The recording was made with the trapezoid rule for the convolution, so it is not
what the program has to give: the rule gives a column with a lifetime below a
channel far too much light. The matrices are calculated here in NumPy, and

* with the trapezoid rule they are the recorded ones, to rounding: the lamp, its
  shift, the lifetimes of a distance and the donor-only part are understood;
* with the integral over the channels they are BFF's, for a single and for a
  periodic excitation. BFF convolves a response of unit area, the matrices here the
  lamp as measured (background taken off), so the lamp's area is taken out.

* The tool's ``timeshift`` moves the lamp the other way from TCSPCDecay's; the
  solver translates, so the tool's numbers keep their meaning.
"""

from __future__ import annotations

import pathlib

import numpy as np
import pytest

pytest.importorskip("IMP.bff")

from chisurf.plugins.fluorescence_decay.maxent_decay.core import solver

_FIXTURE = (
    pathlib.Path(__file__).resolve().parents[1] / "data" / "numba_parity" / "maxent_tcspc.npz"
)


@pytest.fixture(scope="module")
def reference():
    with np.load(_FIXTURE) as data:
        return {key: data[key] for key in data.files}


def _cases(reference):
    for i in range(int(reference["n_design"])):
        prefix = f"design{i}_"
        yield {k[len(prefix) :]: reference[k] for k in reference if k.startswith(prefix)}


def _design(reference, case):
    period = float(case["period"])
    common = dict(
        dt=float(case["dt"]),
        fitrange=(int(case["fitstart"]), int(case["fitstop"])),
        timeshift=float(case["timeshift"]),
        background=float(case["background"]),
        lamp_scatter=float(case["lamp_scatter"]),
        period=period if period > 0 else None,
        max_iter=5,
    )
    if str(case["kind"]) == "life":
        result = solver.solve_lifetime_mem(
            reference["decay"], reference["irf"], tau=case["tau"], irf_background=0.0, **common
        )
        lamp_background = 0.0
    else:
        result = solver.solve_fret_mem(
            reference["decay"],
            reference["irf"],
            R=case["R"],
            tau0=float(case["tau0"]),
            R0=float(case["R0"]),
            donly=case["donly"],
            x_donly=float(case["x_donly"]),
            irf_background=float(case["irf_background"]),
            **common,
        )
        lamp_background = float(case["irf_background"])
    lamp_area = float(np.clip(reference["irf"] - lamp_background, 0.0, None).sum())
    return (
        result["Fi"] * result["sigma"][:, None] * lamp_area,
        case["Fi"] * case["sigma"][:, None],
        result,
    )


def test_the_fixture_covers_both_axes_and_both_convolutions(reference):
    cases = list(_cases(reference))
    assert {str(c["kind"]) for c in cases} == {"life", "dist"}
    assert {float(c["period"]) for c in cases} == {0.0, 16.0}


def _trapezoid(tau, dt, n, period):
    """The rule of the recording, for a single excitation."""
    lag = dt * np.exp(-np.arange(n) * dt / tau)
    lag[0] *= 0.5
    return lag


def _channel_integral(tau, dt, n, period):
    """What a channel collects of light spread over an earlier one, by the lag."""
    v = dt / tau
    lag = dt * (np.expm1(-v) / v) ** 2 * np.exp(-(np.arange(n) - 1.0) * v)
    lag[0] = dt * (v + np.expm1(-v)) / v**2
    if period > 0:  # all earlier pulses; the period is longer than the window
        lag += (
            dt * (2 * np.sinh(v / 2) / v) ** 2 * np.exp(-np.arange(n) * v) / np.expm1(period / tau)
        )
    return lag


def _matrix(reference, case, rule):
    """The design matrix in NumPy, one column per lifetime or distance."""
    dt, period = float(case["dt"]), float(case["period"])
    lamp = np.clip(reference["irf"] - float(case.get("irf_background", 0.0)), 0.0, None)
    n = lamp.size
    lamp = np.interp(np.arange(n) + float(case["timeshift"]), np.arange(n), lamp, left=0, right=0)

    def curve(tau):
        out = np.convolve(lamp, rule(tau, dt, n, period))[:n]
        if period > 0:  # light later in the period than the channel comes from the pulse before
            v = dt / tau
            before = (2 * np.sinh(v / 2) / v) ** 2 / -np.expm1(-period / tau)
            for j in np.flatnonzero(lamp):
                out[:j] += lamp[j] * dt * before * np.exp(-(period - (j - np.arange(j)) * dt) / tau)
        return out

    if str(case["kind"]) == "life":
        columns = [curve(tau) for tau in case["tau"]]
    else:
        donor, x = case["donly"].reshape(-1, 2), float(case["x_donly"])
        rates = (float(case["R0"]) / case["R"]) ** 6 / float(case["tau0"])
        columns = [
            sum(a * ((1 - x) * curve(1 / (1 / t + k)) + x * curve(t)) for a, t in donor)
            for k in rates
        ]
    return np.stack(columns, axis=1)[int(case["fitstart"]) : int(case["fitstop"]) + 1]


def test_the_recorded_matrix_is_the_trapezoid_rule(reference):
    for case in _cases(reference):
        if float(case["period"]) > 0:  # its tail of the earlier pulses starts at the wrong channel
            continue
        want = case["Fi"] * case["sigma"][:, None]
        np.testing.assert_allclose(
            _matrix(reference, case, _trapezoid), want, rtol=0, atol=1e-13 * want.max()
        )


@pytest.mark.parametrize("period", [0.0, 16.0])
def test_the_basis_is_the_integral_over_the_channels(reference, period):
    seen = 0
    for case in _cases(reference):
        if float(case["period"]) != period:
            continue
        seen += 1
        got, _, _ = _design(reference, case)
        want = _matrix(reference, case, _channel_integral)
        np.testing.assert_allclose(
            got, want, rtol=0, atol=1e-12 * want.max(), err_msg=str(case["kind"])
        )
    assert seen == 3


def test_the_fitted_window_and_the_weights_are_the_recorded_ones(reference):
    for case in _cases(reference):
        _, _, result = _design(reference, case)
        np.testing.assert_array_equal(result["y"], case["y"])
        assert result["fitrange"] == (int(case["fitstart"]), int(case["fitstop"]))
        assert result["timeshift"] == pytest.approx(float(case["timeshift"]))
