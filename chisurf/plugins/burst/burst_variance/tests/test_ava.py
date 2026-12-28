"""The declared ``ava`` analysis on simulated polarisation-resolved data, read the ordinary way.

Static molecules (one rotational correlation time) must land inside their 95 % bound at the
expected rate for the donor (G|G) and the FRET-sensitised acceptor (R|G); a burst whose
anisotropy switches inside the burst must not.
"""

from __future__ import annotations

import numpy as np
import pytest

from chisurf.core.fluorescence.burst import variance


@pytest.fixture(scope="module")
def mfd_folder(tmp_path_factory):
    from chisurf.core.fluorescence.burst.simulate import simulate_smfret

    sim = simulate_smfret(alex=False, polarized=True, n_photons=300_000, rho=1.0, seed=3)
    folder = sim.write_folder(tmp_path_factory.mktemp("ava"), bursts="truth", min_photons=40)
    return str(folder), {"detectors": sim.detectors(), "tttr_reading": {"file_type": "HT3"}}


def test_static_anisotropy_is_inside_its_bound(mfd_folder):
    folder, setup = mfd_folder
    results, notes = variance.analyse_run(
        folder, setup, {"ava": None}, store_results=False, use_background=False
    )
    out = results["ava"]
    assert set(out) == {"G|G", "R|G"}
    assert any("R|R" in n for n in notes)  # not in this single-laser setup
    for det, result in out.items():
        cls = result.classes
        tested = cls >= 0
        assert tested.sum() > 500, det
        assert np.mean(cls[tested] == 0) < 0.08, det  # 95 % bound: ~5 % of static bursts
        r = np.nanmedian(result.pooled)
        assert 0.0 < r < 0.25, (det, r)  # rho 1 ns, tau 4 ns: r = 0.38 / 5 ~ 0.08


def test_a_switching_anisotropy_is_dynamic():
    rng = np.random.default_rng(4)
    a, first, last = [], [], []
    for burst in range(200):
        first.append(len(a))
        for k in range(240):
            # every 30 photons the dye flips between free (r = 0) and stuck (r = 0.38)
            r = 0.38 if (k // 30) % 2 else 0.0
            p_par = (1 + 2 * r) / (3)  # G = 1, l1 = l2 = 0: n_par / N for anisotropy r
            a.append(rng.random() < p_par)
        last.append(len(a) - 1)
    a = np.asarray(a)
    # the anisotropy of a few photons is noisy: slices of 30 resolve the two states
    res = variance.burst_variance(
        first, last, a, ~a, mode="photons", photons_per_slice=30, kind="anisotropy", native=False
    )
    cls = variance.classify(res.sd, variance.static_bound(res))
    assert np.mean(cls == 0) > 0.8


def test_one_channel_is_not_polarisation_resolved(mfd_folder):
    folder, setup = mfd_folder
    one = {**setup, "detectors": {"G|G": {"chs": [0], "micro_time_ranges": []}}}
    results, notes = variance.analyse_run(
        folder, one, {"ava": {"detectors": ["G|G"]}}, store_results=False, use_background=False
    )
    assert "ava" not in results
    # one sentence, not the same reason for each detector
    assert [n.split("skipped: ")[1] for n in notes if "skipped" in n] == [
        "it needs a detector with separate VV and VH channels, which this setup does not have."
    ]
