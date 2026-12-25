"""BVA slices the gated donor + acceptor photons, not every photon of the burst.

tttrlib's ``BVA`` engine cuts a burst into slices of ``n`` of *all* its photons and then counts
the donor and acceptor ones inside. Under PIE / µs-ALEX half of a burst's photons are
acceptor-excitation photons (or outside the gates), so a "5-photon" slice held about 2.5 FRET
photons, an empty slice counted as PR = 0 and the SD came out 1.5-3x the shot noise: on a real
µs-ALEX measurement (BmrA C436A-L62C) 85 % of the population looked dynamic. ``compute_bva`` hands
the engine the gated photons only and whole slices; this pins it against a direct computation.
"""

from __future__ import annotations

import numpy as np
import pytest

tttrlib = pytest.importorskip("tttrlib")
if not hasattr(tttrlib, "BVA"):
    pytest.skip("tttrlib has no BVA engine", allow_module_level=True)


def _stream(rng, n_bursts=60):
    """Bursts of alternating excitation: donor gate 0-99, acceptor gate 100-199 (micro time)."""
    macro, micro, routing, first, last = [], [], [], [], []
    t, index = 0, 0
    for _ in range(n_bursts):
        n = int(rng.integers(40, 120))
        times = t + np.cumsum(rng.integers(1, 50, n))
        acceptor_excitation = rng.random(n) < 0.5
        mt = np.where(acceptor_excitation, rng.integers(100, 200, n), rng.integers(0, 100, n))
        # donor excitation: acceptor detector (ch 1) with p = 0.6; acceptor excitation: ch 1 mostly
        ch = np.where(
            acceptor_excitation,
            (rng.random(n) < 0.95).astype(int),
            (rng.random(n) < 0.6).astype(int),
        )
        macro.append(times)
        micro.append(mt)
        routing.append(ch)
        first.append(index)
        last.append(index + n - 1)
        index += n
        t = int(times[-1]) + 10_000
    stream = tttrlib.TTTR()
    stream.append_events(
        np.concatenate(macro).astype(np.uint64),
        np.concatenate(micro).astype(np.uint16),
        np.concatenate(routing).astype(np.int8),
        np.zeros(index, dtype=np.int8),
    )
    return stream, np.asarray(first), np.asarray(last)


def test_bva_agrees_with_slices_of_the_gated_photons():
    from chisurf.plugins.burst.burst_bva.core.computation import compute_bva

    rng = np.random.default_rng(1)
    stream, first, last = _stream(rng)
    table = {
        "First Photon": first,
        "Last Photon": last,
        "First File": np.array(["m"] * first.size, dtype=object),
    }
    out = compute_bva(
        table,
        {"m": stream},
        [0],
        [(0, 99)],
        [1],
        [(0, 99)],
        minimum_window_length=0.0,
        number_of_photons_per_slice=5,
    )
    mean = np.asarray(out["Proximity Ratio Mean"], dtype=float)
    sd = np.asarray(out["SD(Proximity Ratio)"], dtype=float)
    micro, routing = np.asarray(stream.micro_times), np.asarray(stream.routing_channels)
    gated = micro <= 99
    for b in range(first.size):
        sl = slice(first[b], last[b] + 1)
        is_acceptor = (routing[sl] == 1)[gated[sl]].astype(float)
        m = is_acceptor.size // 5
        seg = is_acceptor[: m * 5].reshape(m, 5).mean(axis=1)
        assert mean[b] == pytest.approx(is_acceptor[: m * 5].mean(), abs=1e-12)
        assert sd[b] == pytest.approx(seg.std(), abs=1e-12)
    # a static molecule sits on the shot-noise line, not 1.5-3x above it
    assert np.median(sd) == pytest.approx(np.sqrt(0.6 * 0.4 / 5), rel=0.15)
