"""Burst cleanup before a population analysis (PDA): photophysics and multi-molecule outliers.

A burst selected by its stoichiometry can still be the wrong kind of event. The cleanup removes,
from the S selection, the bursts whose photophysics or brightness sets them apart from the
population, each by a **Tukey upper fence** (Q3 + 1.5 IQR, measured inside the selection):

``|T_GX - T_RR|``
    Mean macro time of the donor-excitation photons minus that of the acceptor-excitation
    photons (from the gated per-detector mean macro times). An acceptor that bleaches or blinks
    during the burst shifts the two apart.
``ALEX-2CDE``
    The kernel-density burst-dynamics filter on the two excitation streams (Tomov et al. 2012).
``photons``
    Photons per burst, the fence taken on log N: the bright tail (7-20x the median) is
    aggregates and several molecules at once.
``duration``
    Burst duration, the same tail in time.
``SVA``
    Stoichiometry variance analysis (the declared ``sva`` analysis, :mod:`.variance`): bursts whose window-S SD is above their
    static bound (the ``quantile`` the SVA was run with, 95 % by default, scaled by the population's dispersion): S
    changed inside the burst. Untested bursts are kept.

FRET-2CDE is computed and stored but not cut: under conformational dynamics it is the signal.

The cut quantities and the stored columns are declared in ``cleanup_columns.yaml``; the result
goes beside the bursts as ``<run>/cleanup`` (one row per burst: ``Cleanup keep``), the thresholds
in its parameters. The theory page is ``docs/concepts/burst_cleanup.md``.
"""

from __future__ import annotations

import dataclasses
import pathlib
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

__all__ = [
    "CleanupResult",
    "CUTS",
    "COLUMNS",
    "cleanup_mask",
    "compute_cleanup",
    "read_cleanup_mask",
    "tgx_trr_ms",
    "tukey_upper",
    "write_cleanup",
]

RUN_NAME = "cleanup"
OPERATION = "burst_filtering"


def _declaration() -> dict:
    import yaml

    path = pathlib.Path(__file__).with_name("cleanup_columns.yaml")
    return yaml.safe_load(path.read_text(encoding="utf-8"))


_DECLARED = _declaration()
#: The quantities a fence is set on: ``{column, source, scale, cut, term, description}``.
CUTS: list[dict] = list(_DECLARED["cuts"])
#: What a stored cleanup holds (``<run>/cleanup``).
COLUMNS: list[dict] = list(_DECLARED["columns"])


def tgx_trr_ms(table: Mapping) -> np.ndarray:
    """``|T_GX - T_RR|`` in ms: mean macro time of donor-excited minus acceptor-excited photons.

    ``T_GX`` is the photon-weighted mean of the ``G|G`` and ``R|G`` mean macro times; ``T_RR``
    the ``R|R`` one. NaN where a stream has no photons.
    """
    from chisurf.core.fluorescence import detector_names as names

    def col(kind: str, det: str) -> np.ndarray:
        key = f"{kind} ({det})" if kind == "Number of Photons" else f"Mean Macrotime ({det}) (ms)"
        if key not in table:
            raise KeyError(f"the burst table has no {key!r} (needs the {det} detector)")
        return np.asarray(table[key], dtype=float)

    n_gg, n_rg = col("Number of Photons", names.DONOR), col("Number of Photons", names.ACCEPTOR)
    t_gg, t_rg = col("Mean", names.DONOR), col("Mean", names.ACCEPTOR)
    t_rr = col("Mean", names.ACCEPTOR_DIRECT)
    with np.errstate(invalid="ignore", divide="ignore"):
        t_gx = (n_gg * t_gg + n_rg * t_rg) / (n_gg + n_rg)
    return np.abs(t_gx - t_rr)


def tukey_upper(values: np.ndarray, selection: np.ndarray, k: float = 1.5) -> float:
    """``Q3 + k IQR`` of the finite *values* inside *selection* (NaN when none)."""
    v = np.asarray(values, dtype=float)[np.asarray(selection, dtype=bool)]
    v = v[np.isfinite(v)]
    if v.size == 0:
        return float("nan")
    q1, q3 = np.percentile(v, [25, 75])
    return float(q3 + k * (q3 - q1))


@dataclasses.dataclass
class CleanupResult:
    """The cleanup of one run: per-burst keep mask, the S selection, the fences."""

    keep: np.ndarray
    selected: np.ndarray
    values: dict[str, np.ndarray]
    thresholds: dict[str, float]
    removed_by: dict[str, int]
    parameters: dict

    @property
    def kept_of_selected(self) -> float:
        """Fraction of the S selection the cuts keep."""
        return float(self.keep[self.selected].mean()) if self.selected.any() else float("nan")

    def source(self, name: str) -> np.ndarray:
        """The array a declared column's ``source`` names."""
        if name == "keep":
            return self.keep.astype(float)
        if name == "selected":
            return self.selected.astype(float)
        return np.asarray(self.values[name], dtype=float)

    def summary(self) -> dict:
        """The numbers a report prints."""
        return {
            "bursts": int(self.keep.size),
            "selected": int(self.selected.sum()),
            "kept": int((self.keep & self.selected).sum()),
            "kept_of_selected": self.kept_of_selected,
            "thresholds": dict(self.thresholds),
            "removed_by": dict(self.removed_by),
        }


def cleanup_mask(
    values: Mapping[str, np.ndarray],
    selected: np.ndarray,
    *,
    cuts: Sequence[str] | None = None,
    use_sva: bool = True,
    k: float = 1.5,
) -> tuple[np.ndarray, dict[str, float], dict[str, int]]:
    """The keep mask of the fences set inside *selected*.

    Parameters
    ----------
    values : mapping
        Per-burst arrays by cut ``source`` name (``tgx_trr``, ``alex_2cde``, ``photons``,
        ``duration``) and, for the SVA cut, ``sva_static`` (1 inside the static region) with
        ``sva_quantile``, the quantile of that region.
    selected : ndarray of bool
        The population the fences are measured on.
    cuts : sequence of str, optional
        The ``source`` names to cut on (default: every declared cut with ``cut: true``).
    use_sva : bool
        Remove the bursts outside the SVA static region.
    k : float
        The fence: ``Q3 + k IQR``.

    Returns
    -------
    tuple
        The mask (one entry per burst; a burst outside the selection is judged by the same
        fences), the thresholds in the quantities' own units, and how many selected bursts each
        cut removes on its own.
    """
    selected = np.asarray(selected, dtype=bool)
    wanted = [c["source"] for c in CUTS if c.get("cut")] if cuts is None else list(cuts)
    keep = np.ones(selected.shape, dtype=bool)
    thresholds: dict[str, float] = {}
    removed: dict[str, int] = {}
    for entry in CUTS:
        name = entry["source"]
        if name not in wanted or name not in values:
            continue
        v = np.asarray(values[name], dtype=float)
        log = entry.get("scale") == "log"
        with np.errstate(divide="ignore", invalid="ignore"):
            fenced = np.log(v) if log else v
        upper = tukey_upper(fenced, selected, k)
        thresholds[entry["column"]] = float(np.exp(upper)) if log else upper
        passes = (
            np.isfinite(fenced) & (fenced <= upper) if np.isfinite(upper) else np.ones_like(keep)
        )
        removed[entry["column"]] = int((selected & ~passes).sum())
        keep &= passes
    if use_sva and "sva_static" in values:
        static = np.asarray(values["sva_static"], dtype=float)
        passes = ~(np.isfinite(static) & (static < 0.5))
        thresholds["SVA"] = float(values["sva_quantile"])
        removed["SVA"] = int((selected & ~passes).sum())
        keep &= passes
    return keep, thresholds, removed


def _two_cde(run: str, setup: Mapping, table: Mapping, tau: float) -> dict[str, np.ndarray]:
    """ALEX- and FRET-2CDE of every burst, read from the run, else computed and stored."""
    out = {}
    for variant, column in (("alex", "ALEX-2CDE"), ("fret", "FRET-2CDE")):
        if column in table:
            out[column] = np.asarray(table[column], dtype=float)
    if len(out) == 2:
        return out
    from chisurf.core.fluorescence import detector_names as names
    from chisurf.plugins.burst.burst_2cde.core.computation import compute_2cde, write_2cde_container
    from chisurf.plugins.core.formats.address import split_address
    from chisurf.plugins.core.formats.staging import open_tttr

    container, _member = split_address(str(run))
    assert container is not None  # a burst run is in a container
    detectors = setup["detectors"]
    frame = {k: np.asarray(table[k]) for k in ("First Photon", "Last Photon")}
    # A container run indexes one photon stream (the container's): name it explicitly.
    frame["First File"] = np.full(len(frame["First Photon"]), container.name, dtype=object)
    tttrs = {container.name: open_tttr(str(container))}

    def inclusive(det):
        ranges = det.get("micro_time_ranges") or [[0, 2**31]]
        return [(int(a), int(b) - 1) for a, b in ranges]

    gg, rg, rr = (detectors[n] for n in (names.DONOR, names.ACCEPTOR, names.ACCEPTOR_DIRECT))
    for variant, column in (("alex", "ALEX-2CDE"), ("fret", "FRET-2CDE")):
        if column in out:
            continue
        kw = dict(
            donor_channels=gg["chs"],
            donor_micro_time_ranges=inclusive(gg),
            acceptor_channels=rg["chs"],
            acceptor_micro_time_ranges=inclusive(rg),
            tau=tau,
            kernel="laplace",
            variant=variant,
        )
        if variant == "alex":
            kw.update(
                acceptor_excitation_channels=rr["chs"],
                acceptor_excitation_micro_time_ranges=inclusive(rr),
            )
        result = compute_2cde(dict(frame), tttrs, **kw)
        out[column] = np.asarray(result[column], dtype=float)
        if np.isfinite(out[column]).any():  # else there is nothing to store
            write_2cde_container(
                result,
                variant,
                parameters={"tau": tau, "variant": variant},
                analysis_folder=str(run),
            )
    return out


def population_s(table: Mapping, fallback: np.ndarray | None = None) -> tuple[np.ndarray, str]:
    """The stoichiometry a population is selected on: the accurate ``S`` the Accurate-FRET step
    stored beside the bursts, else the raw ``S`` of the gated photon counts of the table, else
    *fallback*.

    Returns
    -------
    tuple of (ndarray, str)
        Per-burst S and which one it is.
    """
    if "S" in table:
        return np.asarray(table["S"], dtype=float), "accurate S (stored calibration)"
    try:
        from chisurf.plugins.burst.accurate_fret.core import guess_columns

        guess = guess_columns(list(table))
        dd, da, aa = (np.asarray(table[guess[k]], dtype=float) for k in ("i_dd", "i_da", "i_aa"))
    except Exception:  # noqa: BLE001 - a table without gated streams: the caller's own S
        if fallback is None:
            raise
        return np.asarray(fallback, dtype=float), "raw S (fallback)"
    with np.errstate(invalid="ignore", divide="ignore"):
        return (dd + da) / (dd + da + aa), "raw S (no stored calibration)"


def compute_cleanup(
    run: str,
    setup: Mapping | None = None,
    *,
    s_range: Sequence[float] = (0.3, 0.75),
    cuts: Sequence[str] | None = None,
    use_sva: bool = True,
    tau: float = 100e-6,
    k: float = 1.5,
    sva_options: Mapping | None = None,
) -> CleanupResult:
    """The cleanup of a container run: every cut quantity read (or computed and stored), fenced.

    Parameters
    ----------
    run : str
        A container run (``m.pto/<run>``).
    setup : mapping, optional
        The detector setup; default: the one the container stores.
    s_range : sequence of float
        The S selection the fences are measured on (accurate S when stored).
    cuts : sequence of str, optional
        Cut ``source`` names (default: the declared ones with ``cut: true``).
    use_sva : bool
        Cut on the SVA static region. SVA is computed and stored when the run has none.
    tau : float
        2CDE kernel time (s), when 2CDE has to be computed.
    k : float
        Fence factor.
    sva_options : mapping, optional
        Overrides of the declared ``sva`` analysis when it has to be computed
        (:func:`.variance.analyse_run`).
    """
    from chisurf.core.fluorescence.burst.table import read_burst_table
    from chisurf.plugins.core.formats.address import split_address

    container, member = split_address(str(run))
    if container is None or not member:
        raise ValueError(f"{run}: the cleanup reads a container run, e.g. m.pto/<run>")
    if setup is None:
        from chisurf.plugins.burst.workspace_io import run_setup

        setup = run_setup(run)
    table = read_burst_table(str(run))
    two_cde = _two_cde(str(run), setup, table, tau)
    values: dict[str, Any] = {
        "tgx_trr": tgx_trr_ms(table),
        "alex_2cde": two_cde["ALEX-2CDE"],
        "fret_2cde": two_cde["FRET-2CDE"],
        "photons": np.asarray(table["Number of Photons"], dtype=float),
        "duration": np.asarray(table["Duration (ms)"], dtype=float),
    }
    if use_sva:
        from . import variance

        columns, settings = variance.stored_run("sva", str(run))
        classes = variance.stored(columns, "sva", "classes")
        if (
            classes is None or classes.size != values["photons"].size
        ):  # the run has no SVA yet: computed (and stored) as the step would
            results, _notes = variance.analyse_run(
                str(run), setup, {"sva": {"population": list(s_range), **dict(sva_options or {})}}
            )
            if "sva" not in results:
                raise ValueError(
                    "the SVA the cleanup cuts on cannot run on this setup: "
                    + str(variance.runnable("sva", setup or {}))
                )
            result = results["sva"][""]
            classes, settings = result.classes, result.parameters
        values["sva_quantile"] = np.float64(settings.get("quantile", np.nan))
        # class 0: S changed inside the burst; static (1) and untested (-1) bursts are kept
        values["sva_static"] = (np.asarray(classes, dtype=float) != 0.0).astype(float)
    s, source = population_s(table)
    lo, hi = float(s_range[0]), float(s_range[1])
    with np.errstate(invalid="ignore"):
        selected = np.isfinite(s) & (s >= lo) & (s <= hi)
    keep, thresholds, removed = cleanup_mask(values, selected, cuts=cuts, use_sva=use_sva, k=k)
    parameters = {
        "s_range": [lo, hi],
        "s_source": source,
        "fence": f"Q3 + {k:g} IQR inside the S selection",
        "cuts": sorted(thresholds),
        "thresholds": thresholds,
        "sva": "inside the SVA static region" if use_sva else "not cut",
        "tau_2cde_s": float(tau),
        "kept_of_selected": float(keep[selected].mean()) if selected.any() else None,
    }
    return CleanupResult(keep, selected, values, thresholds, removed, parameters)


def write_cleanup(run: str, result: CleanupResult) -> list[str]:
    """Store *result* beside the bursts: ``<run>/cleanup`` (one row per burst, thresholds in its
    parameters), so the PDA step, the burst table and ndX read the same mask."""
    from chisurf.plugins.core.formats.fluorescence.burst_container import write_per_source

    n = int(result.keep.size)
    table = {"First File": np.asarray([""] * n, dtype=object)}
    units = {}
    for entry in COLUMNS:
        table[entry["column"]] = result.source(entry["source"])
        units[entry["column"]] = entry.get("units", "dimensionless")
    return write_per_source(
        table,
        container=str(run),
        name=RUN_NAME,
        artifact_kind="burst_table",
        operation_type=OPERATION,
        algorithm="tukey_fence",
        row_grain="burst",
        parameters=result.parameters,
        derived_from="bursts",
        units=units,
    )


def read_cleanup_mask(run: str) -> np.ndarray | None:
    """The stored keep mask of *run* (``None`` when the run has no cleanup)."""
    from chisurf.core.fluorescence.burst.table import read_burst_table

    column = next(e["column"] for e in COLUMNS if e["source"] == "keep")
    table = read_burst_table(str(run))
    if column not in table:
        return None
    return np.asarray(table[column], dtype=float) > 0.5
