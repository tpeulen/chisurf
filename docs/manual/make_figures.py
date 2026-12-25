#!/usr/bin/env python
"""Generate the computed figures of the manual, headlessly.

    python docs/manual/make_figures.py

``fcs_fret_ccf_models.png`` is evaluated with the equations of the shipped FCS model
catalogue (``chisurf/core/models/fcs/models.yaml``), not with a copy of them.
"""

from __future__ import annotations

import pathlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[2]
FIG = pathlib.Path(__file__).parent / "figures"


def model(name: str, x: np.ndarray, **parameters: float) -> np.ndarray:
    """Evaluate the catalogue equation *name* at the lag times *x* (ms)."""
    catalogue = yaml.safe_load((ROOT / "chisurf/core/models/fcs/models.yaml").read_text())
    names = {"x": x, "exp": np.exp, "abs": np.abs, **parameters}
    return eval(catalogue[name]["equation"], {"__builtins__": {}}, names)


def fig_fret_ccf() -> None:
    """Green-red cross-correlation of a two-state FRET exchange, without and with triplet."""
    t = np.logspace(-3.3, 3.5, 500)
    shared = dict(b=1.0, N=2.04, a1=0.677, td1=86.0, td2=0.928)
    one, both = (
        "2x 2D diffusion & 1x anticorrelation",
        "2x 2D diffusion & 1x anticorrelation, 1x relaxation",
    )
    fig, ax = plt.subplots(figsize=(6.4, 3.4), dpi=150)
    ax.semilogx(t, model("2x 2D diffusion", t, **shared), "0.6", ls="--", label="diffusion only")
    curve = model(one, t, aR=0.21, tR=0.0769, **shared)
    ax.semilogx(t, curve, "C0", label=r"$E$ = 0.2 / 0.7: $a_R$ = 0.21")
    curve = model(both, t, aRa=0.21, tRa=0.0769, aR=0.16, tR=0.0055, **shared)
    ax.semilogx(t, curve, "C1", label="the same with 16 % triplet at 5.5 µs")
    curve = model(one, t, aR=0.66, tR=0.0769, **shared)
    ax.semilogx(t, curve, "C2", label=r"$E$ = 0 / 0.95: $a_R$ = 0.66")
    ax.set_xlabel("lag time (ms)")
    ax.set_ylabel("G (FRET-CCF)")
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG / "fcs_fret_ccf_models.png")


if __name__ == "__main__":
    fig_fret_ccf()
