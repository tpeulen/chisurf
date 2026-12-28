"""A photon measurement with a known background: the example of its Input section.

``<root>/m000.spc`` (SPC-130, 12.5 ns ticks): Poisson background of 2 kHz on the G|G
routing channel 0 and 1 kHz on the R|G channel 1 for 20 s, plus 200 bursts of 1 ms at
100 kHz split 60 : 40 G|G : R|G. A background estimate should return the two rates.
"""

from __future__ import annotations

import pathlib

import numpy as np

TICK = 12.5e-9
DURATION_S = 20.0
BACKGROUND_KHZ = {"G|G": 2.0, "R|G": 1.0}


def build(root: pathlib.Path, seed: int = 5) -> pathlib.Path:
    """Write the measurement under *root*; return its path."""
    import tttrlib

    rng = np.random.default_rng(seed)
    times, channels = [], []
    for channel, rate_khz in ((0, BACKGROUND_KHZ["G|G"]), (1, BACKGROUND_KHZ["R|G"])):
        n = rng.poisson(rate_khz * 1e3 * DURATION_S)
        times.append(rng.uniform(0.0, DURATION_S, n))
        channels.append(np.full(n, channel))
    starts = rng.uniform(0.05, DURATION_S - 0.05, 200)
    for start in starts:
        n = rng.poisson(100.0)  # 100 kHz for 1 ms
        times.append(start + rng.uniform(0.0, 1e-3, n))
        channels.append((rng.random(n) < 0.4).astype(int))  # 40 % red
    t = np.concatenate(times)
    ch = np.concatenate(channels)
    order = np.argsort(t, kind="stable")
    macro = np.unique(np.round(t[order] / TICK).astype(np.uint64), return_index=True)[1]
    ticks = np.round(t[order] / TICK).astype(np.uint64)[macro]
    data = tttrlib.TTTR()
    data.append_events(
        ticks,
        np.zeros(len(ticks), np.uint16),
        ch[order][macro].astype(np.int8),
        np.zeros(len(ticks), np.int8),
        False,
        0,
    )
    data.header.set_macro_time_resolution(TICK)
    root.mkdir(parents=True, exist_ok=True)
    path = root / "m000.spc"
    data.write(str(path))
    return path


def example(folder: pathlib.Path | None = None) -> dict:
    """Add the measurement to the workspace (``accepts[].from_workspace.example``)."""
    from chisurf.core.plugin.workspace_input import register_result
    from chisurf.core.settings import get_path

    root = pathlib.Path(folder) if folder else get_path("settings") / "demos" / "burst_background"
    stream = register_result(str(build(root)), kind="photons", name="example photons")
    return {
        "datasets": [stream.unique_identifier],
        "note": (
            "Example: 20 s of simulated photons, background 2 kHz (G|G) and 1 kHz (R|G) and 200 bursts."
        ),
    }
