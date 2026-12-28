"""The IRF of a lifetime fit comes from a scatter, else a reference dye, else the photons outside
the bursts -- extracted by the IRF Estimation tool, the one implementation every consumer calls.

A reference dye's decay is the IRF convolved with the dye's polarised exponential, so the IRF is
recovered by deconvolving that known kernel (Richardson-Lucy, the dye's lifetime from its tail and
its rotation from its two polarisations); a scatter is the IRF itself, on a background. Both are
tested against a known IRF; the dye recognised by its name (``reference_dyes.yaml``).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from chisurf.plugins.core.formats.reference_files import find_reference_measurements, reference_dye
from chisurf.plugins.fluorescence_decay.irf_estimator.core.extraction import (
    REFERENCE_POOR_DEVIANCE,
    best_irf,
    irf_from_reference,
    irf_from_scatter,
    polarised_kernels,
    reference_fit,
    reference_irf,
    reference_rotation,
    reference_tail_lifetime,
    scatter_irf,
)
from chisurf.plugins.fluorescence_decay.irf_estimator.gui.view_model import reference_dye_remarks

N, DT = 625, 0.064  # bins, ns: a 40 ns period, the reference decays die before the next pulse
OS = 16  # sub-bins of the simulation: photons arrive anywhere in a bin


def _fine_irf(n: int = N, dt: float = DT) -> np.ndarray:
    t = (np.arange(n * OS) + 0.5) * dt / OS
    irf = np.exp(-0.5 * ((t - 2.0) / 0.12) ** 2) + 0.05 * np.exp(-((t - 2.0).clip(0)) / 0.3) * (
        t > 2.0
    )
    return irf / irf.sum()


def _irf(n: int = N, dt: float = DT) -> np.ndarray:
    return _fine_irf(n, dt).reshape(n, OS).sum(1)


def _decay_of(tau: float, rho: float | None = None, n: int = N, dt: float = DT, r0: float = 0.38):
    """VV and VH of a dye (lifetime *tau*, rotation *rho*) excited by the IRF, binned like photons."""
    t = (np.arange(n * OS) + 0.5) * dt / OS
    fine = _fine_irf(n, dt)
    r = r0 * np.exp(-t / rho) if rho else np.zeros_like(t)
    out = []
    for pol in (1 + 2 * r, 1 - r):
        out.append(
            np.real(np.fft.ifft(np.fft.fft(fine) * np.fft.fft(pol * np.exp(-t / tau))))
            .reshape(n, OS)
            .sum(1)
        )
    return out


def _tv(a: np.ndarray, b: np.ndarray) -> float:
    a, b = np.clip(a, 0, None), np.clip(b, 0, None)
    return 0.5 * float(np.abs(a / a.sum() - b / b.sum()).sum())


def test_the_irf_is_recovered_from_a_reference_dye_of_known_lifetime():
    rng = np.random.default_rng(1)
    irf = _irf()
    vv, _ = _decay_of(4.0)
    counts = rng.poisson(vv / vv.max() * 2e5 + 50.0).astype(float)  # + a flat floor
    got = reference_irf(counts, polarised_kernels(N, DT, 4.0, None)[0])
    got /= got.sum()
    assert abs(int(np.argmax(got)) - int(np.argmax(irf))) <= 1
    width = lambda y: int((y > y.max() / 2).sum())  # noqa: E731
    assert abs(width(got) - width(irf)) <= 1
    assert _tv(got, irf) < 0.05


def test_the_wrong_lifetime_is_not_the_irf():
    """The recovery is only as good as the reference lifetime: a decay deconvolved with the
    wrong one keeps a tail (what the photons outside the bursts look like)."""
    irf = _irf()
    vv, _ = _decay_of(4.0)
    counts = vv * 1e6 + 50.0
    right = reference_irf(counts, polarised_kernels(N, DT, 4.0, None)[0])
    wrong = reference_irf(counts, polarised_kernels(N, DT, 1.0, None)[0])
    late = slice(int(np.argmax(irf)) + 20, None)
    assert wrong[late].sum() / wrong.sum() > 10 * right[late].sum() / right.sum()


def test_the_rotation_of_the_dye_is_not_taken_for_the_irf():
    """Each polarisation of a rotating dye is not one exponential. The exact difference used
    before took the rotation for part of the IRF (TV 0.16 on VV, the centre 0.12 ns early, a
    2.5 ns sample fitted at 2.63 ns, on the simulation of the IRF tool's guide); with the
    polarised kernels and the rotation read from the data both halves are the IRF."""
    rng = np.random.default_rng(7)
    irf = _irf()
    vv, vh = _decay_of(4.0, rho=0.2)
    total = vv.sum() + vh.sum()
    vv = rng.poisson(vv / total * 1.2e6 + 300.0).astype(float)
    vh = rng.poisson(vh / total * 1.2e6 + 300.0).astype(float)
    tau = reference_tail_lifetime(vv + 2 * vh, DT)
    assert tau == pytest.approx(4.0, rel=0.04)
    assert reference_rotation(vv, vh, DT, tau) == pytest.approx(0.2, abs=0.06)
    got = irf_from_reference(vv, vh, DT, listed_tau_ns=4.0, name="Rh110.ptu", dye="Rh110")
    assert got.source == "reference" and "Rh110" in got.text and "rotation" in got.text
    for half in got.halves:
        assert _tv(half, irf) < 0.06
        t = np.arange(N) * DT
        assert abs(float((half * t).sum() - (irf * t).sum())) < 0.03  # centre within 30 ps


def _polarised(tau, rho, g, l1=0.0, l2=0.0, *, photons=5e5, flat=9.0, late=0, wide=(), seed=2):
    """Counts of VV and VH of a dye behind an objective that mixes the polarisations (*l1*, *l2*);
    the VH detector *late* sub-bins later. *wide*: the widths (ns) of two Gaussian responses."""
    t = (np.arange(N * OS) + 0.5) * DT / OS
    r = 0.38 * np.exp(-t / rho)
    out = []
    irfs = [np.exp(-0.5 * ((t - 2.0) / w) ** 2) for w in wide] or [_fine_irf()] * 2
    kernels = (1 + (2 - 3 * l1) * r, 0), ((1 - (1 - 3 * l2) * r) / g, late)
    for irf, (pol, shift) in zip(irfs, kernels):
        irf = np.roll(irf / irf.sum(), shift)
        fine = np.fft.fft(irf) * np.fft.fft(pol * np.exp(-t / tau))
        out.append(np.real(np.fft.ifft(fine)).reshape(N, OS).sum(1))
    total = sum(o.sum() for o in out)
    rng = np.random.default_rng(seed)
    return [rng.poisson(np.clip(o, 0, None) / total * photons + flat).astype(float) for o in out]


@pytest.mark.parametrize(
    "tau, rho, g, l1, l2, late",
    [
        (4.0, 0.2, 1.15, 0.0, 0.0, 0),
        (1.0, 0.4, 0.92, 0.0, 0.0, 0),
        (4.0, 1.0, 1.3, 0.0, 0.0, 24),
        (2.0, 0.1, 0.8, 0.0, 0.0, 0),
        (4.0, 0.2, 1.15, 0.0308, 0.0368, 24),
        (1.0, 0.4, 0.92, 0.0308, 0.0368, 0),
    ],
)
def test_the_rotation_of_a_reference_dye_is_the_simulated_one(tau, rho, g, l1, l2, late):
    """Read from how alike the responses of VV and VH looked, it was too long: 0.27 for 0.20 ns,
    0.53 for 0.40 ns, 1.26 for 1.0 ns. The dye then asked for a wrong G in the reference fit."""
    vv, vh = _polarised(tau, rho, g, l1, l2, late=late)
    assert reference_rotation(vv, vh, DT, tau, l1=l1, l2=l2) == pytest.approx(
        rho, abs=max(0.02, 0.06 * rho)
    )
    got = irf_from_reference(vv, vh, DT, tau_ns=tau, g_factor=g, l1=l1, l2=l2)
    fit = reference_fit(
        [vv, vh], got.halves, DT, tau_ns=tau, rho_ns=got.info["rho_ns"], g_factor=g, l1=l1, l2=l2
    )
    assert fit.g_fitted == pytest.approx(g, rel=0.01)


@pytest.mark.parametrize("narrower", [0.7, 0.85])
def test_the_rotation_with_detectors_of_unequal_width(narrower):
    """One response as wide for both detectors gave 0.07 ns (VH 0.7 times as wide) and 0.16 ns."""
    vv, vh = _polarised(4.0, 0.2, 1.15, wide=(0.2, 0.2 * narrower), late=OS)
    assert reference_rotation(vv, vh, DT, 4.0) == pytest.approx(0.2, abs=0.03)


@pytest.mark.parametrize("photons, flat", [(1e4, 0.2), (3e4, 5.0), (1e5, 2.0)])
def test_a_weak_reference_dye_is_not_said_to_fit_badly(photons, flat):
    for seed in range(4):
        vv, vh = _polarised(4.0, 0.2, 1.15, photons=photons, flat=flat, seed=seed)
        got = irf_from_reference(vv, vh, DT, tau_ns=4.0, g_factor=1.15)
        assert not any("not described" in line for line in reference_dye_remarks(got.info))


def test_a_measured_dye_that_does_not_fit_is_said_so():
    """Measured, 8 ps bins, the VH detector 0.1 ns later and narrower than VV. The sample has no
    single lifetime (a few per cent of its light come like scatter): no value of the rotation is
    right, but the fit must not stop at its limit of 0.02 ns, and the user must be told."""
    folder = Path(__file__).parents[1] / "data" / "tcspc" / "Jordi"
    both = np.loadtxt(folder / "02_18-577+7.5uM(577)UP_8ps.dat")
    half = both.size // 2
    # one period of each detector, both cut at their first channel with counts
    vv, vh = (x[k : k + 1528] for x, k in ((both[:half], 250), (both[half:], 285)))
    vv, vh = (np.roll(x, 200).reshape(-1, 4).sum(1) for x in (vv, vh))
    got = irf_from_reference(vv, vh, 0.032, listed_tau_ns=2.4, g_factor=1.28)
    assert 0.1 < got.info["rho_ns"] < 1.0
    assert got.info["fit_deviance"] > REFERENCE_POOR_DEVIANCE
    assert any("not described" in line for line in reference_dye_remarks(got.info))


@pytest.mark.parametrize("seed", [11, 12, 13])
def test_a_low_initial_anisotropy_is_not_taken_for_detectors_of_unequal_width(seed):
    """r0 0.15 behind equal detectors: at r0 0.38 a difference in width hides most of the misfit
    (chi2r 1.8 to 2.0), and the response came out 10 % wrong instead of 2 %."""
    rng = np.random.default_rng(seed)
    vv, vh = _decay_of(1.0, rho=1.0, r0=0.15)
    vv, vh = (rng.poisson(x / (vv + vh).sum() * 8e5 + 100.0).astype(float) for x in (vv, vh))
    got = irf_from_reference(vv, vh, DT, tau_ns=1.0, g_factor=1.0)
    assert got.info["r0"] == 0.15
    assert got.info["rho_ns"] == pytest.approx(1.0, abs=0.15)
    assert max(_tv(half, _irf()) for half in got.halves) < 0.04


def test_unequal_detectors_keep_the_ideal_initial_anisotropy():
    vv, vh = _polarised(4.0, 0.2, 1.15, wide=(0.12, 0.084))
    got = irf_from_reference(vv, vh, DT, tau_ns=4.0, g_factor=1.15)
    assert got.info["r0"] == 0.38
    assert got.info["rho_ns"] == pytest.approx(0.2, abs=0.02)


def test_a_rotation_much_faster_than_the_response_is_not_taken_for_a_slow_one():
    vv, vh = _polarised(4.0, 0.03, 1.0)
    assert reference_rotation(vv, vh, DT, 4.0) < 0.06


def test_a_gate_without_a_decay_gives_no_rotation():
    flat = np.random.default_rng(4).poisson(50.0, (2, N)).astype(float)
    assert reference_rotation(flat[0], flat[1], DT, 4.0) == 0.02
    assert not irf_from_reference(flat[0], flat[1], DT, tau_ns=4.0).irf.any()


def test_the_kernels_mix_the_polarisations_as_the_burst_fit_does():
    """With the weights of l1 and l2 the rotation cancels: what the rotation's fit rests on."""
    l1, l2 = 0.0308, 0.0368
    vv, vh = polarised_kernels(N, DT, 4.0, 0.3, 0.38, l1, l2)
    plain = polarised_kernels(N, DT, 4.0, None)[0]
    np.testing.assert_allclose(
        (1 - 3 * l2) * vv + (2 - 3 * l1) * vh, 3 * (1 - l1 - l2) * plain, rtol=1e-12
    )


def test_one_channel_for_both_halves_takes_the_plain_exponential():
    vv, _ = _decay_of(4.0)
    counts = vv * 1e6 + 50.0
    got = irf_from_reference(counts, counts, DT, tau_ns=4.0)
    assert got.info["rho_ns"] is None
    np.testing.assert_allclose(got.halves[0], got.halves[1])


@pytest.mark.parametrize("tau", [1.15, 4.0])
def test_the_reference_lifetime_is_read_from_its_tail(tau):
    """A listed lifetime is a solvent and a temperature away from the one measured (Alexa647:
    1.0 ns listed, 1.15 ns in a real reference); the tail says which."""
    rng = np.random.default_rng(3)
    n = 625  # a 40 ns period: the decay has died before the next pulse
    t = np.arange(n) * DT
    irf = np.exp(-0.5 * ((t - 2.0) / 0.12) ** 2)
    decay = np.real(np.fft.ifft(np.fft.fft(irf) * np.fft.fft(np.exp(-t / tau))))
    counts = rng.poisson(decay / decay.max() * 2e4 + 30.0).astype(float)
    assert reference_tail_lifetime(counts, DT) == pytest.approx(tau, rel=0.03)


def test_a_flat_decay_has_no_tail_lifetime():
    assert reference_tail_lifetime(np.full(N, 50.0), DT) is None


def test_a_scatter_is_corrected_with_its_buffer_and_floor():
    irf = _irf()
    raman = np.zeros(N)
    raman[int(np.argmax(irf)) + 40] = 3000.0  # a line the buffer carries, not the response
    counts = irf * 1e6 + raman + 80.0
    got = scatter_irf(counts, buffer=raman)
    got /= got.sum()
    assert np.abs(got - irf).sum() < 0.05
    without = scatter_irf(counts)
    assert without[int(np.argmax(irf)) + 40] == 0.0  # off the IRF's peak either way


def test_the_gate_picks_the_pulse():
    """In a PIE period the detector's gate says which pulse the IRF is of."""
    irf = _irf()
    second = np.roll(irf, 120) * 3.0  # a stronger second pulse
    counts = (irf + second) * 1e6 + 10.0
    got = scatter_irf(counts, window=(0, 100))
    assert int(np.argmax(got)) == int(np.argmax(irf))


def test_a_dye_comes_before_a_scatter_and_too_few_photons_is_none():
    """The owner's order (AUTO_ORDER): the reference dye, measured in the same conditions as the
    sample, then the scatter -- which stays the choice when there is no dye."""
    irf = _irf()
    vv, vh = _decay_of(4.0)
    scatter = irf_from_scatter([irf * 1e4 + 5.0, irf * 1e4 + 5.0])
    dye = irf_from_reference(vv * 1e6 + 50.0, vh * 1e6 + 50.0, DT, tau_ns=4.0, rho_ns=0.2)
    assert best_irf([scatter, dye], min_counts=500) is dye
    assert best_irf([scatter, None], min_counts=500) is scatter
    assert best_irf([dye, None], min_counts=500) is dye
    assert best_irf([irf_from_scatter([irf * 10.0, irf * 10.0])], min_counts=500) is None


@pytest.mark.parametrize(
    "name, dye",
    [
        ("Rh110_thick_1", "Rh110"),
        ("rhodamine110", "Rh110"),
        ("Alexa647_thick_1", "Alexa647"),
        ("A488_ref", "Alexa488"),
        ("cy5_2", "Cy5"),
        ("Cy5.5", None),
        ("DNA13bp_3", None),
        ("H2O_1", None),
    ],
)
def test_reference_dyes_are_recognised_by_name(name, dye):
    found = reference_dye(f"{name}.ptu")
    assert (found or {}).get("name") == dye


def test_references_beside_the_data_are_found(tmp_path):
    for name in (
        "DNA13bp_3.ptu",
        "Rh110_thick_1.ptu",
        "Alexa647_thick_1.ptu",
        "H2O.ptu",
        "buffer.ptu",
    ):
        (tmp_path / name).write_bytes(b"")
    found = find_reference_measurements([tmp_path / "DNA13bp_3.ptu"])
    assert [p.name for p in found["irf"]] == ["H2O.ptu"]
    assert [p.name for p in found["dye"]] == ["Alexa647_thick_1.ptu", "Rh110_thick_1.ptu"]
    assert [p.name for p in found["bg"]] == ["buffer.ptu"]


def test_a_gate_without_a_decay_gives_no_irf():
    """A reference dye that a detector does not see (Rh110 in the red detectors after the red
    pulse) leaves only the floor there: no IRF, so the detector falls back to the next source."""
    rng = np.random.default_rng(11)
    floor = rng.poisson(np.full(N, 300.0)).astype(float)
    got = irf_from_reference(floor, floor.copy() + 1.0, DT, tau_ns=4.0, rho_ns=0.2)
    assert got.counts == (0.0, 0.0)
    assert best_irf([got], min_counts=500) is None


def _shifted_reference(shift_bins: float, tau: float = 4.0, rho: float = 0.2, seed: int = 1):
    """A Rh110-like reference measured with the IRF *shift_bins* later (photon-like binning)."""
    t = (np.arange(N * OS) + 0.5) * DT / OS
    fine = np.roll(_fine_irf(), int(round(shift_bins * OS)))
    r = 0.38 * np.exp(-t / rho)
    out = [
        np.real(np.fft.ifft(np.fft.fft(fine) * np.fft.fft(pol * np.exp(-t / tau))))
        .reshape(N, OS)
        .sum(1)
        for pol in (1 + 2 * r, 1 - r)
    ]
    total = sum(o.sum() for o in out)
    rng = np.random.default_rng(seed)
    return [rng.poisson(o / total * 1.2e6 + 300.0).astype(float) for o in out]


@pytest.mark.parametrize("injected", [0.0, 1.25, -2.5])
def test_the_irf_time_shift_is_recovered_against_a_reference_dye(injected):
    """The dye's decay fitted with the IRF, the shift free, its lifetime fixed: the shift the
    dye's measurement had is recovered within a tenth of a bin."""
    from chisurf.plugins.fluorescence_decay.irf_estimator.core.extraction import calibrate_shifts

    vv, vh = _shifted_reference(injected)
    irf = _irf()
    found = calibrate_shifts([vv, vh], [irf, irf], DT, tau_ns=4.0, rho_ns=0.2)
    assert found.tau_known and found.tau_ns == 4.0
    assert found.shift_vv == pytest.approx(injected, abs=0.1)
    assert found.shift_vh == pytest.approx(injected, abs=0.1)


def test_a_dye_without_a_known_lifetime_has_it_fitted_and_says_so():
    from chisurf.plugins.fluorescence_decay.irf_estimator.core.extraction import calibrate_shifts

    vv, vh = _shifted_reference(1.25)
    found = calibrate_shifts([vv, vh], [_irf(), _irf()], DT, tau_ns=None, rho_ns=0.2)
    assert not found.tau_known and found.tau_ns == pytest.approx(4.0, rel=0.03)
    assert "fitted" in found.text
    assert found.shift_vv == pytest.approx(1.25, abs=0.15)


def test_the_dye_lifetime_comes_from_the_dye_database():
    from chisurf.plugins.core.formats.reference_files import dye_lifetime, reference_dye

    tau, info = dye_lifetime("Rh110")
    assert tau == 4.0 and info["sources"] and info["name"] == "Rhodamine 110"
    assert reference_dye("Rh110_ref.ptu")["tau_ns"] == 4.0
    assert reference_dye("A488_ref.ptu")["tau_ns"] is None  # not in the database: fitted


def test_a_database_seeded_without_lifetimes_takes_them_from_the_curated_export(monkeypatch):
    """A configured MMFDB seeded before the lifetimes were curated has D only; the lifetime of
    the same species comes from the exact export of the same set."""
    from chisurf.core.fluorescence import dyes

    portable = dyes._entries_from_package()
    no_tau = [{k: v for k, v in e.items() if not k.startswith("tau_")} for e in portable]
    monkeypatch.setattr(dyes, "_entries_from_database", lambda: no_tau)
    monkeypatch.setattr(dyes, "_CACHE", None)
    try:
        entry = dyes.get_dye("Rh110")
        assert entry["tau_ns"] == 4.0 and entry["tau_sources"]
    finally:
        dyes._CACHE = None


def test_a_database_without_a_seeded_reference_set_reads_the_export(monkeypatch):
    """A configured MMFDB whose reference set was never seeded (read without writes) used to
    leave no dye at all -- no D, no lifetime; the curated export stands in."""
    from chisurf.core.fluorescence import dyes

    monkeypatch.setattr(dyes, "_entries_from_database", lambda: [])
    monkeypatch.setattr(dyes, "_CACHE", None)
    try:
        assert dyes.get_dye("Rh110")["tau_ns"] == 4.0
        assert dyes.diffusion_coefficient_25C("Rh110") > 0
    finally:
        dyes._CACHE = None


def _reference_with_g(g: float, tau: float = 4.0, rho: float = 0.2, seed: int = 3):
    """A Rh110-like bulk reference (photon-like binning) whose VH detector sees 1/g as much."""
    t = (np.arange(N * OS) + 0.5) * DT / OS
    fine = _fine_irf()
    r = 0.38 * np.exp(-t / rho)
    out = [
        np.real(np.fft.ifft(np.fft.fft(fine) * np.fft.fft(pol * np.exp(-t / tau))))
        .reshape(N, OS)
        .sum(1)
        for pol in (1 + 2 * r, (1 - r) / g)
    ]
    total = sum(o.sum() for o in out)
    rng = np.random.default_rng(seed)
    return [rng.poisson(o / total * 3e6 + 120.0).astype(float) for o in out]


def test_the_reference_dye_is_fitted_at_chi2_one_with_its_own_irf_and_the_right_g():
    """The reference fit is the reference dye fitted with the IRF extracted from it and the burst
    model (one amplitude, G, l1, l2, the rotation), its lifetime fixed: with the right G it is
    essentially perfect; with a wrong G it is not, and says which G the dye asks for."""
    from chisurf.plugins.fluorescence_decay.irf_estimator.core.extraction import calibrate_shifts

    vv, vh = _reference_with_g(1.3)
    extracted = irf_from_reference(vv, vh, DT, listed_tau_ns=4.0)
    irf_vv, irf_vh = extracted.halves
    rho = extracted.info["rho_ns"]
    right = calibrate_shifts([vv, vh], [irf_vv, irf_vh], DT, tau_ns=4.0, rho_ns=rho, g_factor=1.3)
    assert right.fit is not None
    assert right.fit.chi2r < 1.2
    assert abs(right.shift_vv) < 0.2 and abs(right.shift_vh) < 0.2
    assert right.fit.g_fitted == pytest.approx(1.3, rel=0.02)
    lo, hi = right.fit.window
    residuals = right.fit.residuals[:N][lo:hi]
    assert np.all(np.isfinite(residuals)) and abs(float(np.mean(residuals))) < 0.2
    wrong = calibrate_shifts([vv, vh], [irf_vv, irf_vh], DT, tau_ns=4.0, rho_ns=rho, g_factor=1.0)
    assert wrong.fit.chi2r > 10 * right.fit.chi2r
    assert wrong.fit.g_fitted == pytest.approx(1.3, rel=0.02)
    assert wrong.shift_vv == pytest.approx(right.shift_vv, abs=0.05)  # a wrong G is not a shift
