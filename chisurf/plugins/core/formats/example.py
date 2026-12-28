"""The example of the curve import: one decay file and the info file of its measurement, simulated.

A dye with one lifetime (4 ns) that rotates with 1.5 ns, seen by a parallel and a perpendicular
detector. As such programs write it, the file holds one column of counts: first VV, then VH. Neither
the layout nor the width of a channel can be read from it.
"""

from __future__ import annotations

import pathlib

import numpy as np

CHANNELS = 512
CHANNEL_WIDTH = 0.032  #: ns
LIFETIME = 4.0  #: ns
ROTATION = 1.5  #: ns
R0 = 0.38
DETECTOR = "G|G"
PARALLEL, PERPENDICULAR = 0, 8  #: routing channels

INFO = f"""\tExample\tExperiment:\t2 channels
\toutput setup\tTAC cal.:\t{CHANNEL_WIDTH * 1e3:.8f}E-3
\toutput setup\tgreen ch#.[0]:\t{PARALLEL}
\toutput setup\tgreen ch#.[1]:\t{PERPENDICULAR}
\t:\tGreen fit parameters
\tcolour fit parameters\tG-factor:\t1.00000000E+0
"""


def write_example(folder: pathlib.Path) -> tuple[pathlib.Path, pathlib.Path]:
    """Write the decay file and the info file into *folder* and return their paths."""
    folder = pathlib.Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    t = np.arange(CHANNELS) * CHANNEL_WIDTH
    irf = np.exp(-0.5 * ((t - 1.6) / 0.12) ** 2)
    r = R0 * np.exp(-t / ROTATION)
    rng = np.random.default_rng(7)
    vv, vh = (
        np.convolve(irf, np.exp(-t / LIFETIME) * polarized)[:CHANNELS]
        for polarized in (1.0 + 2.0 * r, 1.0 - r)
    )
    scale = 3.0e5 / (vv + 2.0 * vh).sum()  # one scale for both: VV starts higher than VH
    halves = [rng.poisson(4.0 + scale * decay) for decay in (vv, vh)]
    curve, info = folder / "example_dye.dat", folder / "example_info.txt"
    np.savetxt(curve, np.concatenate(halves), fmt="%d")
    info.write_text(INFO, encoding="latin-1")
    return curve, info


def free_name(folder: pathlib.Path, stem: str = "example_dye", suffix: str = ".curves.pto"):
    """The first name in *folder* that no file has yet (a curve set is never replaced)."""
    folder = pathlib.Path(folder)
    n, path = 2, folder / f"{stem}{suffix}"
    while path.exists():
        n, path = n + 1, folder / f"{stem}_{n}{suffix}"
    return path
