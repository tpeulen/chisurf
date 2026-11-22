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

__all__ = ["VarianceRun", "ava_of_run", "bva_of_run", "compute_variance", "detector_streams",
           "stored_background_khz"]

#: BVA defaults: photons per slice (Torella et al. 2011 use 5-10), else time windows of this length.
BVA_DEFAULTS = {"photons_per_slice": 5, "window_ms": 1.0, "by_photons": True, "quantile": 0.95}
#: AVA defaults: anisotropy needs more photons per slice than a ratio (its slope at r is steeper).
AVA_DEFAULTS = {"photons_per_slice": 10, "window_ms": 1.0, "by_photons": True, "quantile": 0.95,
                "detectors": ("G|G", "R|G", "R|R")}
#: SVA defaults (``sva.compute_sva``): every burst, 95 % static region, 1 ms (whole periods).
SVA_DEFAULTS = {"periods": 2, "window_ms": 1.0, "n_min": 5, "s_range": (-0.2, 1.2),
                "quantile": 0.95, "fold_alternation": True}


def detector_streams(setup: Mapping, role: str) -> tuple[list[int], list[tuple[int, int]]]:
    """Routing channels and inclusive micro-time ranges (setup channels) of the FRET *role*.

    *role* is ``"donor"`` (``G|G``) or ``"acceptor"`` (``R|G``), found as BVA finds them
    (:func:`chisurf.core.fluorescence.burst.table.fret_detectors`); the setup's gates are
    ``[start, stop)``, BVA applies inclusive ranges.
    """
    from chisurf.core.fluorescence.burst.streams import FULL_MICRO_TIME, ranges_to_inclusive
    from chisurf.core.fluorescence.burst.table import fret_detectors

    detector = fret_detectors(dict(setup or {})).get(role)
    if not detector:
        raise ValueError(f"the detector setup has no {role} detector (G|G / R|G)")
    ranges = ranges_to_inclusive(detector.get("micro_time_ranges")) or [FULL_MICRO_TIME]
    return [int(c) for c in detector["chs"]], [(int(a), int(b)) for a, b in ranges]


def runnable(setup: Mapping, *, do_bva: bool = True, do_sva: bool = True, do_ava: bool = True,
             ava_detectors=AVA_DEFAULTS["detectors"]) -> bool:
    """Whether *setup* lets at least one of the requested analyses run.

    BVA needs a donor and an acceptor detector under donor excitation, SVA also the acceptor under
    acceptor excitation, AVA a detector with separate parallel and perpendicular channels.
    """
    import tttrlib

    from chisurf.core.fluorescence.burst.table import fret_detectors

    setup = dict(setup or {})
    detectors = setup.get("detectors") or {}
    pair = len(fret_detectors(setup)) == 2
    if do_bva and pair:
        return True
    if do_sva and pair and names.ACCEPTOR_DIRECT in detectors:
        return True
    if do_ava:
        for det in ava_detectors:
            spec = detectors.get(det)
            if spec:
                ch_p, ch_s = tttrlib.polarization_channels(dict(spec))
                if ch_p and ch_s and not set(ch_p) & set(ch_s):
                    return True
    return False


def stored_background_khz(run: str) -> dict[str, float]:
    """The background the pipeline stored for *run* (``{detector: kHz}``; ``{}``: none or a folder).

    The same rates ndX reads (:func:`ndxplorer.analysis.fret_background.stored_rates`: a buffer
    measurement, the run's own record, else the inter-photon times of all photons).
    """
    from chisurf.plugins.core.formats.address import split_address

    container, member = split_address(str(run))
    if container is None:
        return {}
    try:
        from ndxplorer.analysis.fret_background import stored_rates

        return {str(k): float(v) for k, v in stored_rates(str(container), member or "").items()
                if np.isfinite(v) and v > 0}
    except Exception:  # noqa: BLE001 - no stored background: the plain binomial bound
        return {}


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
    background_khz: Mapping[str, float] | None = None,
) -> Any:
    """BVA of every burst of a container *run*; the result table (and stored as ``<run>/bva``).

    With *background_khz* (per detector) the static bound mixes the acceptor (``R|G``) and donor
    (``G|G``) background into the simulated slices.
    """
    from chisurf.plugins.burst.burst_bva.core import computation as core

    from tttrlib import setup_micro_time_resolution

    donor_ch, donor_rng = detector_streams(setup, "donor")
    acceptor_ch, acceptor_rng = detector_streams(setup, "acceptor")
    width = setup_micro_time_resolution(dict(setup or {}))
    file_type = (dict(setup or {}).get("tttr_reading") or {}).get("file_type") or "PTO"
    table, tttrs = core.read_burst_analysis(Path(run), file_type, pattern="bi4_bur")
    settings = {
        # the setup's gates are in its own micro-time channels; compute_bva converts them
        "micro_time_resolution_ps": width * 1e12 if width else None,
        "donor_channels": donor_ch,
        "donor_micro_time_ranges": donor_rng,
        "acceptor_channels": acceptor_ch,
        "acceptor_micro_time_ranges": acceptor_rng,
        "minimum_window_length": float(window_ms) * 1e-3,
        "number_of_photons_per_slice": int(photons_per_slice) if by_photons else -1,
        "fold_alternation": bool(fold_alternation),
        "quantile": float(quantile),
    }
    if background_khz:
        settings["background_khz"] = (float(background_khz.get(names.ACCEPTOR, 0.0)),
                                      float(background_khz.get(names.DONOR, 0.0)))
    result = core.compute_bva(table, tttrs, **settings)
    if store:
        core.write_bva_container(result, parameters=settings, analysis_folder=run)
    return result


def ava_of_run(
    run: str,
    setup: Mapping,
    *,
    detectors=AVA_DEFAULTS["detectors"],
    photons_per_slice: int = 10,
    window_ms: float = 1.0,
    by_photons: bool = True,
    quantile: float = 0.95,
    store: bool = True,
    background_khz: Mapping[str, float] | None = None,
    n_mc: int = 300,
    seed: int = 11,
) -> tuple[dict[str, dict[str, np.ndarray]], list[str]]:
    """Anisotropy variance of every burst for each polarisation-resolved detector of *setup*.

    Per detector (``G|G`` green, ``R|G`` FRET-sensitised, ``R|R`` red) A = its parallel and
    B = its perpendicular channels (:func:`tttrlib.polarization_channels`), gated as the
    detector, with its ``g_factor``, ``l1``, ``l2``. Stored as ``<run>/ava``: ``SD(r <det>)`` and
    ``AVA Class <det>`` per burst. Background (kHz per detector) is taken as unpolarised, half
    in each polarisation.

    Returns
    -------
    tuple
        ``{detector: {"sd", "classes", "r"}}`` (per-burst arrays aligned with the burst table)
        and notes (detectors skipped and why).
    """
    import tttrlib

    from chisurf.core.fluorescence.burst.streams import FULL_MICRO_TIME, ranges_in_data, ranges_to_inclusive
    from chisurf.plugins.burst.burst_bva.core import computation as bva_core

    setup = dict(setup or {})
    width = tttrlib.setup_micro_time_resolution(setup)
    file_type = (setup.get("tttr_reading") or {}).get("file_type") or "PTO"
    table, tttrs = bva_core.read_burst_analysis(Path(run), file_type, pattern="bi4_bur")
    files = np.asarray(table["First File"])
    firsts = np.asarray(table["First Photon"]).astype(np.int64)
    lasts = np.asarray(table["Last Photon"]).astype(np.int64)
    n_rows = files.size
    defined = (setup.get("detectors") or {})
    out: dict[str, dict[str, np.ndarray]] = {}
    notes: list[str] = []
    for det in detectors:
        spec = defined.get(det)
        if not spec:
            notes.append(f"AVA {det}: not in the setup.")
            continue
        ch_p, ch_s = tttrlib.polarization_channels(dict(spec))
        if not ch_p or not ch_s or set(ch_p) & set(ch_s):
            notes.append(f"AVA {det}: not polarisation resolved (no separate parallel and "
                         "perpendicular channels).")
            continue
        g = float(spec.get("g_factor", 1.0) or 1.0)
        l1, l2 = float(spec.get("l1", 0.0) or 0.0), float(spec.get("l2", 0.0) or 0.0)
        sd = np.full(n_rows, np.nan)
        cls = np.full(n_rows, -1.0)
        r = np.full(n_rows, np.nan)
        gates = ranges_to_inclusive(spec.get("micro_time_ranges")) or [FULL_MICRO_TIME]
        for ff in dict.fromkeys(files.tolist()):
            tttr = tttrs.get(ff)
            if tttr is None:
                continue
            rows = np.flatnonzero(files == ff)
            routing = np.asarray(tttr.routing_channels)
            micro = np.asarray(tttr.micro_times)
            inside = np.zeros(routing.size, dtype=bool)
            for lo, hi in ranges_in_data(gates, width * 1e12 if width else None, tttr):
                inside |= (micro >= lo) & (micro <= hi)
            mask_a = np.isin(routing, list(ch_p)) & inside
            mask_b = np.isin(routing, list(ch_s)) & inside
            resolution = float(tttr.header.macro_time_resolution)
            axis = np.asarray(tttr.macro_times, dtype=np.int64)
            kwargs = ({"mode": "photons", "photons_per_slice": int(photons_per_slice)} if by_photons
                      else {"mode": "time", "window_ticks": float(window_ms) * 1e-3 / resolution})
            res = variance.burst_variance(
                firsts[rows], lasts[rows], mask_a, mask_b, time_axis=axis,
                tttr=tttr if variance.native_engine() is not None else None,
                kind="anisotropy", g_factor=g, l1=l1, l2=l2, min_slices=2, ddof=1, **kwargs,
            )
            background = None
            rate = float((background_khz or {}).get(det, 0.0))
            if rate > 0:
                half = 0.5 * rate * 1e3 * resolution
                background = (half, half)
            bound = variance.static_bound(res, quantile=quantile, n_mc=n_mc, seed=seed,
                                          background=background)
            sd[rows], cls[rows], r[rows] = res.sd, variance.classify(res.sd, bound), res.pooled
        out[det] = {"sd": sd, "classes": cls, "r": r}
    if store and out:
        _write_ava(run, table, out, {
            "photons_per_slice": int(photons_per_slice), "window_ms": float(window_ms),
            "by_photons": bool(by_photons), "quantile": float(quantile), "n_mc": int(n_mc),
            "seed": int(seed), "background_khz": dict(background_khz or {}),
            **{f"class_{det}": variance.summary(v["classes"]) for det, v in out.items()},
        })
    return out, notes


def _write_ava(run: str, table: Any, results: Mapping[str, Mapping[str, np.ndarray]], parameters: dict) -> list[str]:
    """``<run>/ava``: the declared AVA columns of every detector that was computed."""
    from chisurf.plugins.core.formats.fluorescence.burst_container import (
        as_table,
        destination_for,
        run_column,
        write_per_source,
    )
    from chisurf.core.datastore import as_store, store_from_arrays, take_columns

    columns = {}
    units = {}
    for det, values in results.items():
        for entry in variance.ava_columns(det):
            columns[entry["column"]] = np.asarray(values[entry["source"]], dtype=float)
            units[entry["column"]] = entry.get("units", "dimensionless")
    store = as_store(table).copy()
    store = take_columns(as_table(store), ["First File", *run_column(store)])
    store.append_columns(store_from_arrays(columns))
    container, search_from = destination_for(run)
    return write_per_source(
        store, name="ava", artifact_kind="burst_table", operation_type=OPERATION_AVA,
        row_grain="burst", parameters=parameters, derived_from="bursts", container=container,
        search_from=search_from, units=units,
    )


#: The operation type an AVA result is recorded under (``mmfdb_flr_ext.dic``).
OPERATION_AVA = "anisotropy_variance_analysis"


@dataclasses.dataclass
class VarianceRun:
    """Both variance analyses of one burst run (``bva`` / ``sva``: None when not run)."""

    bva: Any = None
    sva: Any = None
    #: ``{detector: {"sd", "classes", "r"}}`` of the anisotropy variance (empty: not run).
    ava: dict = dataclasses.field(default_factory=dict)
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
        for det, values in self.ava.items():
            out[f"ava {det}"] = variance.summary(values["classes"])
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
    ava: Mapping | None = None,
    do_bva: bool = True,
    do_sva: bool = True,
    do_ava: bool = True,
    use_background: bool = True,
    store: bool = True,
) -> VarianceRun:
    """BVA, SVA and AVA of a burst *run*, each stored beside the bursts when *store*.

    SVA is skipped (with a note) without an acceptor-excitation detector or on a legacy folder;
    AVA for every detector that is not polarisation resolved. With *use_background* the stored
    background of the run (:func:`stored_background_khz`) widens every static bound.
    """
    from chisurf.plugins.core.formats.pto import queue_writers

    # the variance results go into containers 2CDE and the background estimate write too, often
    # at the same moment in Burst Analysis: wait for them instead of losing the result
    with queue_writers(120.0):
        return _compute_variance(run, setup, bva=bva, sva=sva, ava=ava, do_bva=do_bva,
                                 do_sva=do_sva, do_ava=do_ava, use_background=use_background,
                                 store=store)


def _compute_variance(run, setup, *, bva, sva, ava, do_bva, do_sva, do_ava, use_background,
                      store) -> VarianceRun:
    """:func:`compute_variance` without the writer queue."""
    from chisurf.core.fluorescence.burst import sva as sva_mod

    if not setup:
        from chisurf.plugins.burst.alex_suite.gui.alternation_model import container_setup
        from chisurf.plugins.core.formats.address import split_address

        container, _member = split_address(str(run))
        setup = container_setup(container) if container is not None else {}
    out = VarianceRun()
    detectors = (setup or {}).get("detectors") or {}
    background = stored_background_khz(str(run)) if use_background else {}
    if use_background and not background:
        out.notes.append("No stored background: the static bounds are shot noise only.")
    from chisurf.core.fluorescence.burst.table import fret_detectors

    pair = len(fret_detectors(dict(setup or {}))) == 2
    if do_bva and not pair:
        out.notes.append("BVA skipped: the setup has no donor and acceptor detector (G|G, R|G).")
    elif do_bva:
        opts = {**BVA_DEFAULTS, **(bva or {})}
        out.bva = bva_of_run(str(run), setup, store=store, background_khz=background or None, **opts)
    if do_sva:
        from chisurf.plugins.core.formats.fluorescence.burst_tree import is_container_path

        if not is_container_path(Path(str(run))):
            out.notes.append("SVA skipped: it reads a run of a measurement container; these bursts are a folder.")
        elif not pair or names.ACCEPTOR_DIRECT not in detectors:
            out.notes.append("SVA skipped: it needs the donor, the acceptor and the acceptor-excitation "
                             f"detector ({names.ACCEPTOR_DIRECT}, PIE / ALEX).")
        else:
            opts = {**SVA_DEFAULTS, **(sva or {})}
            opts["s_range"] = tuple(opts["s_range"])
            out.sva = sva_mod.compute_sva(str(run), setup, background_khz=background or None, **opts)
            if store:
                sva_mod.write_sva(str(run), out.sva)
    if do_ava:
        opts = {**AVA_DEFAULTS, **(ava or {})}
        opts["detectors"] = tuple(opts["detectors"])
        out.ava, notes = ava_of_run(str(run), setup, store=store, background_khz=background or None, **opts)
        out.notes.extend(notes)
    return out
