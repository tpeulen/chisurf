"""Burst variance of a container run: BVA and SVA on the shared engine, stored beside the bursts.

:func:`compute_variance` runs both analyses of
:mod:`chisurf.core.fluorescence.burst.variance` on one burst run:

* **FRET variance (BVA)** -- slices of the donor-excitation photons (``G|G`` donor, ``R|G``
  acceptor), by photon number or by time, the SD of the slice proximity ratio and ``BVA Class``;
  stored as ``<run>/bva``.
* **Stoichiometry variance (SVA)** -- windows of whole alternation periods (µs-ALEX) or of a
  fixed time (PIE), the SD of the window stoichiometry and ``SVA Class``; stored as
  ``<run>/sva``. Needs the acceptor-excitation detector ``R|R``.

Each stored run holds two columns per analysis (``variance_columns.yaml``). The diagnostics (the
dynamic fraction, phi0, the quantile, the slice settings) are the operations' parameters.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import numpy as np

from chisurf.core.fluorescence import detector_names as names
from chisurf.core.fluorescence.burst import variance

__all__ = ["VarianceRun", "bva_of_run", "compute_variance", "detector_streams"]

#: BVA defaults: photons per slice (Torella et al. 2011 use 5-10), else time windows of this length.
BVA_DEFAULTS = {"photons_per_slice": 5, "window_ms": 1.0, "by_photons": True, "quantile": 0.95}
#: SVA defaults (``sva.compute_sva``): every burst, 95 % static region, 1 ms (whole periods).
SVA_DEFAULTS = {"periods": 2, "window_ms": 1.0, "n_min": 5, "s_range": (-0.2, 1.2),
                "quantile": 0.95, "fold_alternation": True}


def detector_streams(setup: Mapping, name: str) -> tuple[list[int], list[tuple[int, int]]]:
    """Routing channels and inclusive micro-time ranges of the detector *name* of *setup*."""
    detector = ((setup or {}).get("detectors") or {}).get(name)
    if not detector:
        raise ValueError(f"the detector setup has no {name} detector")
    ranges = [(int(a), int(b) - 1) for a, b in (detector.get("micro_time_ranges") or [])]
    return [int(c) for c in detector["chs"]], ranges


def bva_of_run(
    run: str,
    setup: Mapping,
    *,
    photons_per_slice: int = 5,
    window_ms: float = 1.0,
    by_photons: bool = True,
    quantile: float = 0.95,
    fold_alternation: bool = True,
    store: bool = True,
) -> Any:
    """BVA of every burst of a container *run*; the result table (and stored as ``<run>/bva``)."""
    from chisurf.plugins.burst.burst_bva.core import computation as core

    donor_ch, donor_rng = detector_streams(setup, names.DONOR)
    acceptor_ch, acceptor_rng = detector_streams(setup, names.ACCEPTOR)
    table, tttrs = core.read_burst_analysis(Path(run), "PTO", pattern="bi4_bur")
    settings = {
        "donor_channels": donor_ch,
        "donor_micro_time_ranges": donor_rng,
        "acceptor_channels": acceptor_ch,
        "acceptor_micro_time_ranges": acceptor_rng,
        "minimum_window_length": float(window_ms) * 1e-3,
        "number_of_photons_per_slice": int(photons_per_slice) if by_photons else -1,
        "fold_alternation": bool(fold_alternation),
        "quantile": float(quantile),
    }
    result = core.compute_bva(table, tttrs, **settings)
    if store:
        core.write_bva_container(result, parameters=settings, analysis_folder=run)
    return result


@dataclasses.dataclass
class VarianceRun:
    """Both variance analyses of one burst run (``bva`` / ``sva``: None when not run)."""

    bva: Any = None
    sva: Any = None
    notes: list[str] = dataclasses.field(default_factory=list)

    def bva_columns(self) -> dict[str, np.ndarray]:
        if self.bva is None:
            return {}
        return {c["column"]: np.asarray(self.bva[c["column"]], dtype=float)
                for c in variance.columns_of("bva")}

    def sva_columns(self) -> dict[str, np.ndarray]:
        if self.sva is None:
            return {}
        return {c["column"]: self.sva.source(c["source"]) for c in variance.columns_of("sva")}

    def summary(self) -> dict:
        """Per analysis: bursts, tested, static, dynamic, dynamic fraction."""
        out = {}
        if self.bva is not None:
            out["bva"] = variance.summary(self.bva_columns()[variance.BVA_CLASS])
        if self.sva is not None:
            out["sva"] = variance.summary(self.sva.sva_class)
            out["sva"]["phi0"] = float(self.sva.phi0)
        return out

    def joint(self) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """``SD(Proximity Ratio)``, ``SD(Sapp)``, ``BVA Class``, ``SVA Class`` of the bursts both tested.

        Row-aligned: BVA and SVA both report one entry per burst of the run's table.
        """
        b, s = self.bva_columns(), self.sva_columns()
        if not b or not s:
            empty = np.zeros(0)
            return empty, empty, empty, empty
        sd_e, cls_e = b[variance.BVA_SD], b[variance.BVA_CLASS]
        sd_s, cls_s = s[variance.SVA_SD], s[variance.SVA_CLASS]
        n = min(sd_e.size, sd_s.size)
        ok = np.isfinite(sd_e[:n]) & np.isfinite(sd_s[:n])
        return sd_e[:n][ok], sd_s[:n][ok], cls_e[:n][ok], cls_s[:n][ok]


def compute_variance(
    run: str,
    setup: Mapping | None = None,
    *,
    bva: Mapping | None = None,
    sva: Mapping | None = None,
    do_bva: bool = True,
    do_sva: bool = True,
    store: bool = True,
) -> VarianceRun:
    """BVA and SVA of a container *run*, each stored beside the bursts when *store*.

    SVA is skipped (with a note) when the setup has no acceptor-excitation detector.
    """
    from chisurf.core.fluorescence.burst import sva as sva_mod

    if setup is None:
        from chisurf.plugins.burst.alex_suite.gui.alternation_model import container_setup
        from chisurf.plugins.core.formats.address import split_address

        container, _member = split_address(str(run))
        setup = container_setup(container) if container is not None else {}
    out = VarianceRun()
    detectors = (setup or {}).get("detectors") or {}
    if do_bva:
        opts = {**BVA_DEFAULTS, **(bva or {})}
        out.bva = bva_of_run(str(run), setup, store=store, **opts)
    if do_sva:
        if names.ACCEPTOR_DIRECT not in detectors:
            out.notes.append(f"SVA skipped: the setup has no {names.ACCEPTOR_DIRECT} detector (PIE / ALEX).")
        else:
            opts = {**SVA_DEFAULTS, **(sva or {})}
            opts["s_range"] = tuple(opts["s_range"])
            out.sva = sva_mod.compute_sva(str(run), setup, **opts)
            if store:
                sva_mod.write_sva(str(run), out.sva)
    return out
