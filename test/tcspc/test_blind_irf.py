"""The blind estimate of an instrument response: known answers from simulated decays, and one
measured decay whose response was measured too.

The estimate it replaces fitted one exponential between two channels it took from the noise. A
2.5 ns decay read 0.99 to 2.49 ns depending on the photons, and a mixture of 1.1 and 3.9 ns came
out as 1.1 ns on a background of a thousand counts that were not there.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from chisurf.core.fluorescence.tcspc.blind_irf import (
    blind_irf,
    find_pulses,
    fit_tail,
    lifetime_text,
)

MEASURED = Path(__file__).resolve().parents[1] / "data" / "tcspc" / "ibh_sample"


def simulated(
    lifetimes,
    fractions=(1.0,),
    *,
    seed=0,
    n=512,
    dt=0.02,
    centre=0.4,
    fwhm=0.18,
    peak=1e4,
    background=2.0,
    periodic=False,
    tail=0.0,
):
    """``(counts, response)`` of a decay behind a Gaussian response, Poisson noised.

    ``periodic`` folds the decay's end into the next pulse's window; ``tail`` gives the response
    a slower exponential side of that length in ns. Photons arrive at any time and are counted
    into bins: the curves are computed eight times finer and summed.
    """
    fine = 8
    t = (np.arange(n * fine) + 0.5) * dt / fine
    sigma = fwhm / np.sqrt(8.0 * np.log(2.0))
    irf = np.exp(-0.5 * ((t - centre) / sigma) ** 2)
    if tail:
        irf = np.convolve(irf, np.exp(-t / tail))[: t.size]
    irf /= irf.sum()
    long = (np.arange(t.size * (8 if periodic else 1)) + 0.5) * dt / fine
    decay = sum(a * np.exp(-long / tau) for a, tau in zip(fractions, lifetimes))
    curve = np.convolve(irf, decay)[: long.size].reshape(-1, fine).sum(axis=1)
    if periodic:
        curve = curve.reshape(-1, n).sum(axis=0)
    irf = irf.reshape(-1, fine).sum(axis=1)
    counts = np.random.default_rng(seed).poisson(peak * curve / curve.max() + background)
    return counts.astype(float), irf


def mismatch(found, true):
    """Half the summed difference of the two normalised responses: 0 the same, 1 disjoint."""
    return 0.5 * float(np.abs(found / found.sum() - true / true.sum()).sum())


def centre(curve):
    return float(np.arange(curve.size) @ curve / curve.sum())


@pytest.mark.parametrize("seed", range(5))
@pytest.mark.parametrize("tau", [2.5, 3.9])
def test_one_lifetime_is_found_even_in_a_window_it_does_not_decay_in(tau, seed):
    """10 ns hold two and a half lifetimes of 3.9 ns: nothing in them is background alone."""
    counts, true = simulated((tau,), seed=seed)
    found = blind_irf(counts)
    assert found.lifetimes * 0.02 == pytest.approx([tau], rel=0.025)
    assert found.background < 40.0
    assert mismatch(found.irf, true) < 0.08
    assert abs(centre(found.irf) - centre(true)) * 0.02 < 0.01
    assert 0.8 < found.chi2r < 1.25


@pytest.mark.parametrize("seed", range(5))
def test_two_lifetimes_are_found_with_their_shares(seed):
    counts, true = simulated((1.1, 3.9), (0.7, 0.3), seed=seed)
    found = blind_irf(counts)
    assert found.lifetimes * 0.02 == pytest.approx([1.1, 3.9], rel=0.08)
    assert found.fractions == pytest.approx([0.7, 0.3], abs=0.05)
    assert mismatch(found.irf, true) < 0.08


def test_three_lifetimes_are_found_when_the_counts_carry_them():
    counts, _true = simulated(
        (0.3, 1.5, 4.0), (0.4, 0.3, 0.3), n=4096, dt=0.008, fwhm=0.1, peak=2e5, centre=1.0
    )
    found = blind_irf(counts)
    assert found.lifetimes * 0.008 == pytest.approx([0.3, 1.5, 4.0], rel=0.25)
    assert blind_irf(counts, max_lifetimes=1).lifetimes.size == 1
    assert blind_irf(counts, max_lifetimes=1).chi2r > 2.0, "too few lifetimes are not hidden"


def test_no_lifetime_is_invented():
    """Six decays of one lifetime: none of them gets a second."""
    assert [blind_irf(simulated((2.5,), seed=seed)[0]).lifetimes.size for seed in range(6)] == [
        1
    ] * 6


def test_a_window_of_the_pulse_period_wraps():
    """At 40 MHz a 4 ns decay is not over when the next pulse comes: the channels before the
    rise hold its end, not a background."""
    counts, true = simulated((4.0,), n=512, dt=25.0 / 512, centre=3.0, fwhm=0.3, periodic=True)
    found = blind_irf(counts)
    assert found.tail.periodic
    assert found.lifetimes * 25.0 / 512 == pytest.approx([4.0], rel=0.03)
    assert found.background < 15.0
    assert mismatch(found.irf, true) < 0.08


def test_a_response_with_a_side_keeps_it():
    """The response is read from the data, not drawn as a Gaussian."""
    counts, true = simulated((3.5,), n=1024, dt=0.025, centre=2.0, fwhm=0.25, tail=0.35, peak=2e4)
    found = blind_irf(counts)
    assert mismatch(found.irf, true) < 0.08
    after = np.arange(1024) > np.argmax(true) + 12
    share = found.irf[after].sum() / found.irf.sum()
    assert share == pytest.approx(true[after].sum(), abs=0.05) and share > 0.2


def test_few_counts_give_a_wider_answer_not_another_one():
    """A single-molecule decay of 300 counts at its peak."""
    for seed in range(4):
        counts, true = simulated((3.5,), n=512, dt=0.05, centre=3.0, fwhm=0.35, peak=300, seed=seed)
        found = blind_irf(counts)
        assert found.lifetimes[-1] * 0.05 == pytest.approx(3.5, rel=0.12), seed
        assert abs(centre(found.irf) - centre(true)) * 0.05 < 0.12, seed


def test_channels_without_counts_do_not_matter():
    """A gated detector: nothing before the gate opens and nothing after it closes."""
    counts, true = simulated((2.5,), n=1024, dt=0.02, centre=3.0, fwhm=0.2, background=3.0)
    counts[:60] = 0.0
    counts[-120:] = 0.0
    found = blind_irf(counts)
    assert found.lifetimes * 0.02 == pytest.approx([2.5], rel=0.03)
    assert mismatch(found.irf, true) < 0.08


def test_the_climb_at_the_edge_of_the_time_window_is_no_decay():
    """The counts of many recordings rise over their last channels. A twentieth of the peak is
    enough to turn a 2.5 ns decay into one with a 250 ns part."""
    counts, true = simulated((2.5,), n=2048, dt=0.008, centre=2.5, fwhm=0.2, background=30.0)
    edge = 400.0 * np.exp((np.arange(120) - 119.0) / 40.0)
    counts[1700:1820] += np.random.default_rng(3).poisson(edge)
    counts[1820:] = 0.0
    found = blind_irf(counts)
    assert found.tail.stop <= 1760
    assert found.lifetimes * 0.008 == pytest.approx([2.5], rel=0.03)
    assert found.background == pytest.approx(30.0, abs=15.0)
    assert found.chi2r < 1.2
    assert mismatch(found.irf, true) < 0.08


def test_a_known_background_is_kept():
    counts, _true = simulated((2.5,), n=1024, dt=0.02, centre=3.0, background=20.0)
    assert blind_irf(counts, background=20.0).background == 20.0
    assert blind_irf(counts).background == pytest.approx(20.0, abs=2.0)


@pytest.mark.parametrize("centre_ns", (0.5, 3.0, 13.0, 48.0))
def test_a_pulse_late_in_the_window(centre_ns):
    """Channels far before the tail overflowed its exponentials: 8 ps channels, 64 ns."""
    counts, true = simulated((3.0,), n=8000, dt=0.008, centre=centre_ns, peak=2e3)
    found = blind_irf(counts)
    assert found.lifetimes @ found.fractions * 0.008 == pytest.approx(3.0, rel=0.02)
    assert abs(centre(found.irf) - centre(true)) * 0.008 < 0.02
    assert found.chi2r < 1.1 and len(found.pulses) == 1


#: Pulsed interleaved excitation, 64 ns: (centre in ns, lifetime in ns, height at the peak)
INTERLEAVED = {
    "the first is the highest": ((5.0, 2.5, 9e3), (37.0, 3.8, 3e3)),
    "the last is the highest": ((5.0, 2.5, 3e3), (37.0, 3.8, 9e3)),
    "three pulses": ((5.0, 2.5, 3e3), (26.0, 3.8, 9e3), (47.0, 2.0, 3e3)),
    "12.5 ns apart": ((5.0, 4.0, 5e3), (17.5, 3.0, 9e3)),
}


@pytest.mark.parametrize("scale", (1.0, 0.01), ids=("bright", "dim"))
@pytest.mark.parametrize("pulses", INTERLEAVED.values(), ids=INTERLEAVED)
def test_of_several_pulses_the_highest_is_described(pulses, scale):
    """An earlier pulse was taken for the level before the rise and the estimate failed."""
    dt = 0.0625
    made = [
        simulated((tau,), n=1024, dt=dt, centre=at, fwhm=0.3, peak=height * scale, seed=i)
        for i, (at, tau, height) in enumerate(pulses)
    ]
    found = blind_irf(sum(counts for counts, _true in made))
    highest = max(range(len(pulses)), key=lambda i: pulses[i][2])
    at, tau, _height = pulses[highest]
    assert found.lifetimes @ found.fractions * dt == pytest.approx(
        tau, rel=0.02 if scale == 1.0 else 0.1
    )
    assert abs(centre(found.irf) - centre(made[highest][1])) * dt < 0.1
    assert [p * dt for p in found.pulses] == pytest.approx([p[0] for p in pulses], abs=1.0)


def test_the_decay_of_an_earlier_pulse_runs_on_beneath_the_described_one():
    """In a window that begins in an earlier pulse's decay 1.74 ns were read for 2.0."""
    dt = 0.0625
    before, _true = simulated((3.8,), n=1024, dt=dt, centre=26.0, fwhm=0.3, peak=9e3, seed=1)
    counts, true = simulated((2.0,), n=1024, dt=dt, centre=47.0, fwhm=0.3, peak=3e3, seed=2)
    window = slice(int(40.0 / dt), None)
    found = blind_irf((before + counts)[window])
    assert found.lifetimes @ found.fractions * dt == pytest.approx(2.0, rel=0.03)
    assert abs(centre(found.irf) - centre(true[window])) * dt < 0.05
    height, lifetime = found.tail.carried
    assert height == pytest.approx(9e3 * np.exp(-14.0 / 3.8), rel=0.1)
    assert lifetime * dt == pytest.approx(3.8, rel=0.1)
    assert found.chi2r < 1.2


@pytest.mark.parametrize("fwhm", (0.03, 0.05, 0.1, 0.4))
def test_the_smoothing_leaves_a_narrow_response(fwhm):
    """A median over 3 bins of 32 ps erased a response of 50 ps: a quarter of the photons, chi2 80."""
    counts, true = simulated((3.8,), n=1024, dt=0.032, centre=5.0, fwhm=fwhm)
    plain, smoothed = blind_irf(counts), blind_irf(counts, smooth=9)
    assert smoothed.irf.sum() == pytest.approx(plain.irf.sum(), rel=1e-6)
    assert smoothed.chi2r < plain.chi2r + 0.1
    assert mismatch(smoothed.irf, true) < 0.15
    assert (smoothed.info["smooth"] == 9) == (fwhm == 0.4)


def test_noise_and_the_previous_period_are_no_pulses():
    for seed in range(40):
        dim, _true = simulated((3.8,), n=2048, dt=0.03125, centre=5.0, peak=8.0, seed=seed)
        assert len(find_pulses(dim)) == 1
        wrapped, _true = simulated((4.0,), n=512, dt=0.025, centre=6.0, periodic=True, seed=seed)
        assert len(find_pulses(wrapped)) == 1


def test_what_holds_no_tail_is_refused():
    with pytest.raises(ValueError):
        blind_irf(np.zeros(256))
    with pytest.raises(ValueError):
        blind_irf(np.arange(256.0) + 1.0)  # it only rises


def test_the_measured_decay_gives_its_measured_response():
    """IBH time-resolved, 14.1 ps channels: a donor's decay and the lamp prompt beside it."""
    decay = np.loadtxt(MEASURED / "Decay_577D.txt", skiprows=9, usecols=1)
    prompt = np.loadtxt(MEASURED / "Prompt.txt", skiprows=9, usecols=1)
    prompt = np.clip(prompt - np.median(prompt[-500:]), 0.0, None)
    found = blind_irf(decay)
    assert found.chi2r < 2.0  # 50 000 counts at the peak show the detector's own floor
    assert mismatch(found.irf, prompt) < 0.06
    peaks = [np.where(c > 0.02 * c.max(), c, 0.0) for c in (found.irf, prompt)]  # no floor
    assert abs(centre(peaks[0]) - centre(peaks[1])) * 0.0141 < 0.02
    tail = fit_tail(decay)
    main = tail.lifetimes[np.argmax(tail.amplitudes)] * 0.0141
    assert main == pytest.approx(4.2, rel=0.05), "what a fit with the measured prompt gives"


def test_the_text_of_the_lifetimes():
    assert lifetime_text([4.0], [1.0]) == "4.000 ns"
    assert lifetime_text([1.1, 3.9], [0.7, 0.3]) == "1.10 ns (70 %) + 3.90 ns (30 %)"
