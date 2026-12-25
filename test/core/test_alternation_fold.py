"""µs-ALEX alternation fold: the default clock of every time-resolved burst analysis.

Guardrail: an H2MM of a simulated µs-ALEX burst population of two *static* species (no
interconversion) finds the two species and no fast states on the default (folded) clock, and the
alternation artefact -- states cycling at the laser rate -- on the raw clock. That artefact is
what a BmrA µs-ALEX H2MM showed in 2026-11 (six states at ~60 000/s); see
``docs/concepts/alternation_fold.md``.
"""

from __future__ import annotations

import numpy as np
import pytest
import tttrlib

from chisurf.core.fluorescence.burst.photons import (
    StreamDef,
    alternation_folds,
    extract_burst_photons,
    fold_tick_scale,
)
from chisurf.core.fluorescence.excitation.alternation_fold import (
    AlternationFold,
    alternation_fold_for,
    alternation_period_of,
    setup_windows,
)

P = 8000
TICK = 12.5e-9
SHIFT = 4000
#: 2026-11 BmrA container layout (phase = micro time after the ALEX conversion with shift 4000)
PROMPT = (4616, 7784)
DELAYED = (280, 3800)
STREAMS = [
    StreamDef("DD", [1], [PROMPT]),
    StreamDef("DA", [0], [PROMPT]),
    StreamDef("AA", [0], [DELAYED]),
]


def simulate(n_bursts=160, efficiencies=(0.25, 0.75), seed=5, rate_hz=120e3, burst_ms=1.5):
    """Static species, one per burst: every photon's colour is set by the burst's E only.

    Returns the ALEX-converted TTTR (micro time = phase, header contract) and the burst table.
    """
    rng = np.random.default_rng(seed)
    times, micro, chan, first, last = [], [], [], [], []
    t0, n = 10**6, 0
    for b in range(n_bursts):
        e = efficiencies[b % len(efficiencies)]
        dur = int(burst_ms * 1e-3 / TICK)
        k = rng.poisson(rate_hz * burst_ms * 1e-3)
        t = np.sort(t0 + rng.integers(0, dur, k))
        phase = (t - SHIFT) % P
        donor = (phase >= PROMPT[0]) & (phase <= PROMPT[1])
        accept = (phase >= DELAYED[0]) & (phase <= DELAYED[1])
        keep = donor | accept
        t, phase, donor = t[keep], phase[keep], donor[keep]
        ch = np.where(donor, np.where(rng.random(t.size) < e, 0, 1), 0)
        times.append(t)
        micro.append(phase)
        chan.append(ch)
        first.append(n)
        last.append(n + t.size - 1)
        n += t.size
        t0 += dur + int(20e-3 / TICK) + int(rng.integers(0, P))
    stream = tttrlib.TTTR()
    stream.append_events(
        np.concatenate(times).astype(np.uint64),
        np.concatenate(micro).astype(np.uint16),
        np.concatenate(chan).astype(np.int8),
        np.zeros(n, np.int8),
        False,
        0,
    )
    stream.header.set_macro_time_resolution(TICK)
    stream.header.set_micro_time_resolution(TICK)
    stream.header.set_number_of_micro_time_channels(P)
    table = {
        "First File": np.array(["m"] * n_bursts, dtype=object),
        "First Photon": np.array(first, float),
        "Last Photon": np.array(last, float),
    }
    return stream, table


def reference_fold(t):
    """The BmrA numpy fold (two equal slots at phase 0), plus the one-folded-period origin."""
    t = np.asarray(t, np.int64)
    return (t // P) * (P // 2) + (t % P) % (P // 2) + P // 2


# -- the fold itself --------------------------------------------------------------------------- #
def test_equal_slots_reproduce_the_reference_fold():
    rng = np.random.default_rng(1)
    t = np.sort(rng.integers(0, 10**10, 20000))
    fold = AlternationFold.equal(P, 2, 0)
    assert fold.tick_scale == 2.0
    np.testing.assert_array_equal(fold._fold_numpy(t, t % P), reference_fold(t))
    np.testing.assert_array_equal(fold.fold(t, t % P), reference_fold(t))


def test_windows_place_the_slots_in_the_gaps():
    fold = AlternationFold.from_windows(P, [PROMPT, DELAYED, PROMPT])
    assert fold.slot_length == 4000 and fold.tick_scale == 2.0
    s0, s1 = fold.slot_starts
    assert s0 <= DELAYED[0] and DELAYED[1] < s0 + 4000
    assert s1 <= PROMPT[0] and PROMPT[1] < s1 + 4000
    # an unequal duty cycle folds onto its longest slot
    uneven = AlternationFold.from_windows(10000, [(100, 6900), (7100, 9900)])
    assert uneven.slot_starts == (0, 7000) and uneven.slot_length == 7000
    assert uneven.tick_scale == pytest.approx(10000 / 7000)
    # one known window (one laser's streams): centred in one of two equal slots
    one = AlternationFold.from_windows(P, [PROMPT])
    assert one.slot_length == 4000
    assert any(s <= PROMPT[0] and PROMPT[1] < s + 4000 for s in one.slot_starts)


def test_aligned_windows_overlay_on_one_common_window():
    fold = AlternationFold.from_windows(P, [PROMPT, DELAYED])
    assert fold.common_window_length == PROMPT[1] - PROMPT[0] + 1  # the shorter gate
    lo_delayed = DELAYED[0] + ((DELAYED[1] - DELAYED[0] + 1) - fold.common_window_length) // 2
    t = np.array([8000 * 99 + lo_delayed, 8000 * 99 + PROMPT[0]])
    folded = fold._fold_numpy(t, t % P)
    assert folded[0] == folded[1]
    inside = fold.in_common_window(np.array([lo_delayed - 1, lo_delayed, PROMPT[0], PROMPT[1]]))
    assert inside.tolist() == [False, True, True, True]


def test_native_and_numpy_folds_agree():
    if not hasattr(tttrlib, "AlternationFold"):
        pytest.skip("installed tttrlib predates AlternationFold")
    stream, _ = simulate(n_bursts=20)
    fold = AlternationFold.from_windows(P, [PROMPT, DELAYED])
    native = tttrlib.AlternationFold.from_windows(P, [*PROMPT, *DELAYED])
    assert list(native.slot_starts) == list(fold.slot_starts)
    assert native.common_window_length == fold.common_window_length
    assert fold.native_fold() is not None
    t, phase = np.asarray(stream.macro_times), np.asarray(stream.micro_times)
    np.testing.assert_array_equal(
        fold.fold_tttr(stream), fold._fold_numpy(t, phase.astype(np.int64))
    )


def test_only_alex_converted_data_are_folded():
    stream, _ = simulate(n_bursts=4)
    assert alternation_period_of(stream) == P
    assert alternation_fold_for(stream, [PROMPT, DELAYED]) is not None
    assert alternation_fold_for(stream, [PROMPT, DELAYED], enabled=False) is None
    stream.header.set_micro_time_resolution(16e-12)  # TCSPC
    assert alternation_period_of(stream) == 0
    assert alternation_fold_for(stream, [PROMPT, DELAYED]) is None


def test_setup_windows_read_gates_and_named_windows():
    setup = {
        "windows": {"prompt": [4616, 7785]},
        "detectors": {
            "R|R": {"chs": [0], "micro_time_ranges": [[280, 3800]]},
            "X": {"chs": [3], "micro_time_ranges": [[0, 32768]]},
        },
    }
    assert sorted(setup_windows(setup)) == [(280, 3800), (4616, 7784)]


def test_extraction_folds_and_reports_real_time():
    stream, table = simulate(n_bursts=30)
    tttrs = {"m": stream}
    folds = alternation_folds(tttrs, STREAMS)
    assert fold_tick_scale(folds) == 2.0
    folded, _ = extract_burst_photons(table, tttrs, STREAMS, folds=folds)
    raw, _ = extract_burst_photons(table, tttrs, STREAMS, fold_alternation=False)
    for f, r in zip(folded, raw):
        assert np.all(np.diff(f) >= 0)  # sorted per burst
        # burst span: half on the folded clock, the same real time after the tick scale, less
        # the partial first and last period
        assert 0 <= (r[-1] - r[0]) - (f[-1] - f[0]) * 2 <= 3 * P


def test_pda_windows_hold_constant_donor_time_on_the_folded_clock():
    """A window of 2.5 periods holds two or three donor half-periods on the raw clock."""
    from chisurf.core.experiments.pda2c import burstwise as bw

    stream, table = simulate(n_bursts=200, efficiencies=(0.5,), rate_hz=200e3, burst_ms=3.0)
    population = bw.BurstPopulation(
        table["First Photon"].astype(int),
        table["Last Photon"].astype(int),
        np.arange(200),
        200,
        "test",
    )
    green, red = bw.Stream((1,), PROMPT), bw.Stream((0,), PROMPT)
    fold = AlternationFold.from_windows(P, [PROMPT, DELAYED])
    window = 2.5 * P * TICK
    g_raw, r_raw, _ = bw.window_counts(stream, population, green, red, window)
    g_f, r_f, _ = bw.window_counts(stream, population, green, red, window, fold=fold)
    n_raw, n_f = g_raw + r_raw, g_f + r_f
    # Poisson: var/mean ~ 1 on the folded clock; the raw clock adds the 2-vs-3 exposure spread
    assert n_f.var() / n_f.mean() < 1.15
    assert n_raw.var() / n_raw.mean() > 1.3


def test_whole_period_windows_skip_the_partial_edges():
    from chisurf.core.fluorescence.burst import variance

    cycles = np.array([10, 11, 11, 12, 12, 13, 13, 14])
    green = np.array([1, 1, 0, 1, 0, 1, 0, 1], bool)
    out = variance.burst_variance(
        [0],
        [7],
        green,
        ~green,
        time_axis=cycles,
        mode="time",
        window_ticks=1.0,
        align_ticks=1.0,
        min_photons=1,
        native=False,
    )
    assert out.n_slices[0] == 3  # periods 11, 12, 13; 10 and 14 are partial


def test_cross_correlation_of_the_two_excitations_on_the_folded_clock():
    """DD x AA never coincide within half a period on the raw clock; folded they overlay."""
    from chisurf.plugins.burst.burst_fcs_correlator.core.algorithms import correlate_single_burst

    stream, _ = simulate(n_bursts=60, efficiencies=(0.5,), rate_hz=400e3, burst_ms=20.0)
    fold = AlternationFold.from_windows(P, [PROMPT, DELAYED])
    folded = fold.fold_tttr(stream)
    args = dict(
        chs_a=[1],
        chs_b=[0],
        micro_a=[[PROMPT[0], PROMPT[1] + 1]],
        micro_b=[[DELAYED[0], DELAYED[1] + 1]],
        n_bins=4,
        n_casc=12,
        make_fine=False,
    )
    tau_r, g_r = correlate_single_burst(stream, **args)
    tau_f, g_f = correlate_single_burst(stream, **args, folded=folded, tick_scale=fold.tick_scale)
    short_r = (tau_r > 0) & (tau_r < 0.01)  # ms: below a fifth of the period
    short_f = (tau_f > 0) & (tau_f < 0.01)
    assert np.nanmean(g_r[short_r]) < 0.2 * np.nanmean(g_f[short_f])


def test_bva_time_windows_run_on_the_folded_clock(monkeypatch):
    """BVA cuts its time windows on the folded clock, in folded ticks of real seconds."""
    from chisurf.core.fluorescence.burst import variance
    from chisurf.plugins.burst.burst_bva.core.computation import compute_bva

    stream, table = simulate(n_bursts=10, efficiencies=(0.5,))
    seen = {}
    real = variance.burst_variance

    def spy(*args, **kwargs):
        seen.update(kwargs)
        return real(*args, **kwargs)

    monkeypatch.setattr(variance, "burst_variance", spy)
    window_s = 0.2 * P * TICK  # a fifth of the period: empty on the raw clock half the time
    out = compute_bva(
        table,
        {"m": stream},
        donor_channels=[1],
        donor_micro_time_ranges=[PROMPT],
        acceptor_channels=[0],
        acceptor_micro_time_ranges=[PROMPT],
        minimum_window_length=window_s,
        number_of_photons_per_slice=-1,
    )
    fold = AlternationFold.from_windows(P, [PROMPT])
    np.testing.assert_array_equal(seen["time_axis"], fold.fold_tttr(stream))
    assert seen["window_ticks"] == pytest.approx(window_s / (TICK * fold.tick_scale))
    assert np.isfinite(np.asarray(out["SD(Proximity Ratio)"], float)).any()


# -- guardrail: no alternation states by default ------------------------------------------------ #
def _h2mm(fold_alternation):
    pytest.importorskip("numba")
    from chisurf.plugins.burst.burst_h2mm.core.analysis import analyze
    from chisurf.plugins.burst.burst_h2mm.core.photons import bursts_from_dataframe

    stream, table = simulate()
    tttrs = {"m": stream}
    folds = alternation_folds(tttrs, STREAMS, enabled=fold_alternation)
    data = bursts_from_dataframe(table, tttrs, STREAMS, min_photons=5, folds=folds)
    return analyze(
        data,
        state_counts=(1, 2, 3, 4),
        criterion="bic",
        base_time_s=TICK * fold_tick_scale(folds),
        acceptor_stream=1,
        donor_stream=0,
        n_restarts=2,
        max_iter=300,
        seed=0,
    )


def _fastest_rate(ana):
    rates = np.asarray(ana.trans_rates, float)
    off = rates[~np.eye(rates.shape[0], dtype=bool)] if rates.size > 1 else np.zeros(0)
    return float(off.max()) if off.size else 0.0


def test_static_species_give_no_alternation_states_on_the_default_clock():
    """Two static species: two states, no transitions (7/7 seeds, 2026-11-16)."""
    alternation_hz = 1.0 / (P * TICK)  # 10 kHz
    folded = _h2mm(True)
    assert folded.best.n_states == 2
    assert _fastest_rate(folded) < 0.05 * alternation_hz
    assert np.ptp(folded.fret) > 0.4  # the two species, not a split of one


def test_raw_clock_reproduces_the_alternation_artefact():
    alternation_hz = 1.0 / (P * TICK)
    raw = _h2mm(False)
    assert raw.best.n_states > 2
    assert _fastest_rate(raw) > 0.5 * alternation_hz
