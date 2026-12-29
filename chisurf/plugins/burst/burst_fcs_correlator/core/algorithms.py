"""GUI-free core for the burst-wise FCS correlator.

Everything here is pure computation (numpy + tttrlib + the ChiSurf MaxEnt
model) with no GUI dependency, so it can be driven from the backend services /
RPC layer as well as directly from the GUI. The parsing/correlation/fitting
primitives were lifted verbatim from the old ``helpers.py`` (which now re-exports
from here) and wrapped with declarative settings and a file-level orchestrator.
"""

from __future__ import annotations

import dataclasses
import logging
import pathlib
from typing import Any

import numpy as np
import tttrlib
from tttrlib import micro_time_mask

from chisurf.core.models.fcs.maxent import fcs_maxent

# ----------------------------------------------------------------------
# Parsing helpers for BUR/BST and TTTR files
# ----------------------------------------------------------------------


def parse_bst_file(path: pathlib.Path) -> tuple[pathlib.Path | None, list[tuple[int, int]]]:
    """Return ``(tttr_path, [(start, end), ...])`` for a Burst-ID ``.bst`` file.

    The underlying TTTR file is searched in the ``.bst`` folder and up to three
    parent folders by stripping the trailing ``.bst`` from the filename.
    """
    path = pathlib.Path(path)
    if not path.exists() or not path.is_file():
        return None, []

    base_with_ext = path.name[:-4]  # strip '.bst'
    candidates = [path.parent]
    try:
        if path.parent.parent:
            candidates.append(path.parent.parent)
        if path.parent.parent.parent:
            candidates.append(path.parent.parent.parent)
        if path.parent.parent.parent.parent:
            candidates.append(path.parent.parent.parent.parent)
    except Exception:
        pass

    tttr_path: pathlib.Path | None = None
    for folder in candidates:
        cand = folder / base_with_ext
        if cand.exists() and cand.is_file():
            tttr_path = cand
            break

    ranges: list[tuple[int, int]] = []
    try:
        with path.open("r", encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                line = line.strip()
                if not line or line.startswith("#") or line.startswith("//"):
                    continue
                parts = line.replace(",", " ").split()
                if len(parts) < 2:
                    continue
                try:
                    s = int(float(parts[0]))
                    e = int(float(parts[1]))
                    if e >= s:
                        ranges.append((s, e))
                except Exception:
                    continue
    except Exception:
        ranges = []

    return tttr_path, ranges


def parse_bur_file(
    path: pathlib.Path, analysis_root: pathlib.Path
) -> tuple[pathlib.Path | None, list[tuple[int, int]]]:
    """Return ``(tttr_path, [(start, end), ...])`` for a BUR file."""
    path = pathlib.Path(path)
    if not path.exists() or not path.is_file():
        return None, []

    try:
        with path.open("r", encoding="utf-8", errors="ignore") as fh:
            header = fh.readline().strip()
            if not header:
                return None, []
            cols = [c.strip() for c in header.split("\t") if c.strip()]
            name_to_idx = {c.lower(): i for i, c in enumerate(cols)}

            def _idx(label: str) -> int | None:
                return name_to_idx.get(label.lower(), None)

            idx_first_photon = _idx("first photon")
            idx_last_photon = _idx("last photon")
            idx_first_file = _idx("first file")
            if idx_first_photon is None or idx_last_photon is None or idx_first_file is None:
                return None, []

            ranges: list[tuple[int, int]] = []
            first_file_name: str | None = None

            for line in fh:
                line = line.strip()
                if not line:
                    continue
                parts = line.split("\t")
                max_idx = max(idx_first_photon, idx_last_photon, idx_first_file)
                if len(parts) <= max_idx:
                    continue
                s_txt = parts[idx_first_photon].strip()
                e_txt = parts[idx_last_photon].strip()
                f_txt = parts[idx_first_file].strip()
                if not s_txt or not e_txt:
                    continue
                try:
                    s = int(float(s_txt))
                    e = int(float(e_txt))
                except Exception:
                    continue
                if s == 0 and e == 0:
                    continue
                if e < s:
                    continue
                ranges.append((s, e))
                if first_file_name is None and f_txt:
                    first_file_name = f_txt
    except Exception:
        return None, []

    if not ranges or not first_file_name:
        return None, []

    tttr_path: pathlib.Path | None = None
    name_path = pathlib.Path(first_file_name)
    if name_path.is_absolute() and name_path.exists():
        tttr_path = name_path
    else:
        base = analysis_root.parent if analysis_root is not None else path.parent
        candidates: list[pathlib.Path] = []
        try:
            if base is not None:
                candidates.append(base)
                if base.parent is not None:
                    candidates.append(base.parent)
                    if base.parent.parent is not None:
                        candidates.append(base.parent.parent)
        except Exception:
            pass
        if analysis_root is not None:
            candidates.append(analysis_root)
        for folder in candidates:
            try:
                cand = folder / name_path.name
            except Exception:
                continue
            if cand.exists() and cand.is_file():
                tttr_path = cand
                break

    return tttr_path, ranges


def parse_burst_container(path: pathlib.Path) -> tuple[pathlib.Path | None, list[tuple[int, int]]]:
    """Return ``(container, [(start, end), ...])`` for a run in a measurement's ``.pto``.

    The container twin of :func:`parse_bur_file`: the photons are in the container itself, so the "TTTR path" is the
    container. One range per row of the run's burst table, **in row order** -- a row that is not a usable range (no
    photons, or last before first) keeps its slot as an empty range ``(0, -1)`` instead of being dropped, because the
    ``Burst Index`` the results are joined on is the row position.

    Parameters
    ----------
    path : pathlib.Path
        A ``.pto``, or a run in one (``m000.pto/<run>``); without a run the newest burst search is read.

    Returns
    -------
    container : pathlib.Path or None
        The resolved container; ``None`` when *path* holds no burst table.
    ranges : list of tuple of int
    """
    from chisurf.core.datastore import column_names, numeric_column
    from chisurf.plugins.core.formats.analysis_path import split_container_path
    from chisurf.plugins.core.formats.fluorescence.burst import _read_burst_analysis_from_container

    container, _run = split_container_path(pathlib.Path(path))
    if container is None or not container.exists():
        return None, []
    try:
        table, _tttrs = _read_burst_analysis_from_container(pathlib.Path(path))
    except (FileNotFoundError, KeyError, OSError):
        return None, []
    names = column_names(table)
    if "First Photon" not in names or "Last Photon" not in names:
        return None, []
    first = numeric_column(table, "First Photon")
    last = numeric_column(table, "Last Photon")
    ranges: list[tuple[int, int]] = []
    for s, e in zip(first, last):
        if not (np.isfinite(s) and np.isfinite(e)) or e < s or (s == 0 and e == 0):
            ranges.append((0, -1))
        else:
            ranges.append((int(s), int(e)))
    return container.resolve(), ranges


def open_tttr(path: pathlib.Path, filetype=None) -> tttrlib.TTTR | None:
    """Open a TTTR file through the project's single TTTR-opening seam.

    This used to be a private opener with extension-aware fallbacks, including
    ``tttrlib.TTTR(path, "SPC")`` for ``.spc`` files. ``"SPC"`` is not a
    container type ``tttrlib`` accepts — the real names are ``SPC-130`` and
    ``SPC-600_*`` — and, worse, passing an unknown one does not raise. The
    library prints "Container type SPC not supported" to stderr and returns an
    object with **zero photons**, so the ``except`` never fired, the fallback
    never ran, and the correlator silently received empty measurements.

    :func:`chisurf.plugins.core.formats.staging.open_tttr` resolves the container type (or
    lets ``tttrlib`` detect it, which works on ``.spc``) and adds staging and
    LUT-awareness that this opener never had.
    """
    from chisurf.plugins.core.formats.staging import open_tttr as _open

    try:
        return _open(pathlib.Path(path), filetype)
    except Exception:
        logging.exception("could not open %s", path)
        return None


def parse_channel_list(text: str) -> list[int]:
    """Parse a comma / semicolon separated channel list into ints."""
    vals: list[int] = []
    if not text:
        return vals
    for part in str(text).replace(";", ",").split(","):
        part = part.strip()
        if not part:
            continue
        try:
            vals.append(int(part))
        except Exception:
            continue
    return vals


# ----------------------------------------------------------------------
# Correlation and fitting primitives
# ----------------------------------------------------------------------


def correlate_masked(
    times: np.ndarray,
    mask_a: np.ndarray,
    mask_b: np.ndarray,
    n_bins: int,
    n_casc: int,
) -> tuple[np.ndarray, np.ndarray] | tuple[None, None]:
    """The correlation of the photons *mask_a* selects of *times* with those *mask_b* selects.

    What weighting every photon by its mask gives (``set_weights(mask_a, mask_b)`` over all of
    *times*), bit for bit, but the correlator only walks the selected photons: a photon of
    weight 0 adds 0.0 to every sum it enters, so it can be left out -- except the first and the
    last, which stay in (weight 0) because the stream's span is the normalisation's time. On a
    reference dye whose detector holds a third of the photons this is a third of the work, and
    no full-length float weight arrays.

    Parameters
    ----------
    times : numpy.ndarray
        Macro times of the photons, ascending.
    mask_a, mask_b : numpy.ndarray of bool
        The photons of the two channels.
    n_bins, n_casc : int
        Bins per cascade and cascades of the multi-tau correlator.

    Returns
    -------
    tuple
        ``(lag ticks, G(tau))``, or ``(None, None)`` when a channel has no photon.
    """
    times = np.asarray(times)
    n = times.size
    if n == 0:
        return None, None
    streams = []
    for mask in (np.asarray(mask_a, dtype=bool), np.asarray(mask_b, dtype=bool)):
        keep = mask.copy()
        if not keep.any():
            return None, None
        keep[0] = keep[-1] = True
        index = np.flatnonzero(keep)
        streams.append((np.ascontiguousarray(times[index]), mask[index].astype(np.float64)))
    correlator = tttrlib.Correlator(n_bins=int(n_bins), n_casc=int(n_casc), make_fine=False)
    correlator.set_macrotimes(streams[0][0], streams[1][0])
    correlator.set_weights(streams[0][1], streams[1][1])
    return np.asarray(correlator.x_axis), np.asarray(correlator.correlation, dtype=float)


def correlate_single_burst(
    tttr: tttrlib.TTTR,
    chs_a: list[int],
    chs_b: list[int],
    micro_a,
    micro_b,
    n_bins: int,
    n_casc: int,
    make_fine: bool,
    folded=None,
    tick_scale: float = 1.0,
):
    """Compute a single FCS correlation curve for one burst.

    Returns ``(tau_ms, G(tau))`` or ``(None, None)`` if the burst does not
    contain enough photons in either channel. Microtime windows are half-open
    (lower bound included, upper bound excluded), matching the detector windows
    used to produce the input burst table. An empty window list is ungated.

    *folded* are the burst's macro times on the folded µs-ALEX clock
    (:mod:`chisurf.core.fluorescence.excitation.alternation_fold`), *tick_scale* the real macro
    ticks per folded tick: the photons are correlated in folded order and the lags converted back
    to real milliseconds, so the curve does not oscillate with the alternation period. Not used
    for the fine (micro-time) grid.
    """
    try:
        t = tttr.macro_times
    except Exception:
        return None, None
    if t is None or len(t) == 0:
        return None, None

    mask_a = tttrlib.TTTRMask()
    mask_b = tttrlib.TTTRMask()
    mask_a.select_channels(tttr, chs_a, mask=True)
    mask_b.select_channels(tttr, chs_b, mask=True)
    m_a = mask_a.mask.astype(bool)
    m_b = mask_b.mask.astype(bool)

    if micro_a:
        m_a = np.logical_and(m_a, micro_time_mask(tttr.micro_times, micro_a))
    if micro_b:
        m_b = np.logical_and(m_b, micro_time_mask(tttr.micro_times, micro_b))

    if not m_a.any() or not m_b.any():
        return None, None

    try:
        dT_ms = tttr.header.macro_time_resolution * 1000.0
    except Exception:
        dT_ms = 1.0

    if folded is not None and not make_fine:
        # folded times are not monotonic within a period
        order = np.argsort(np.asarray(folded), kind="stable")
        t = np.asarray(folded)[order].astype(np.uint64)
        m_a, m_b = m_a[order], m_b[order]
        dT_ms *= float(tick_scale)

    if not make_fine:
        lags, g = correlate_masked(t, m_a, m_b, n_bins, n_casc)
        if lags is None or g is None:
            return None, None
        lags, g = measured_lags(np.asarray(lags, dtype=float), g, float(np.ptp(t)))
        return lags * dT_ms, g

    w1 = np.array(m_a, dtype=np.float64)
    w2 = np.array(m_b, dtype=np.float64)
    settings = {"n_bins": int(n_bins), "n_casc": int(n_casc), "make_fine": bool(make_fine)}
    correlator = tttrlib.Correlator(**settings)
    correlator.set_macrotimes(t, t)
    correlator.set_weights(w1, w2)
    dt_ms = dT_ms
    duration = float(np.ptp(t))
    if make_fine:
        # A refined time is ``macro_time * n_micro_channels + micro_time``, so one
        # fine tick is one micro-time unit: the lag axis is scaled by the micro-time
        # resolution instead of the macro-time one. A fine correlation that cannot
        # read the micro-times is an error, not a silently coarse curve.
        try:
            n_mt = int(tttr.get_number_of_micro_time_channels())
            mt = tttr.micro_times
            dt_ms = tttr.header.micro_time_resolution * 1000.0
        except Exception as e:
            raise ValueError(
                f"fine correlation requested but the file exposes no micro-time information: {e}"
            ) from e
        correlator.set_microtimes(mt, mt, n_mt)
        duration *= n_mt
    lags, g = measured_lags(
        np.asarray(correlator.x_axis), np.asarray(correlator.correlation), duration
    )
    return lags * dt_ms, g


def measured_lags(tau: np.ndarray, g: np.ndarray, duration: float):
    """Leave out the lags beyond the *duration* of the correlated photons (same unit).

    No photon pair has such a lag: the correlation is 0 there whatever the molecule did, and
    a fit takes these points for the baseline.
    """
    measured = tau <= duration
    return tau[measured], np.asarray(g, dtype=float)[measured]


def fit_diffusion_time(tau: np.ndarray, g: np.ndarray) -> tuple[float, float]:
    """Fit a MaxEnt diffusion-time distribution and summarize it.

    Returns ``(td_mean_ms, td_peak_ms)``; both NaN on failure.
    """
    tau = np.asarray(tau, dtype=float)
    g = np.asarray(g, dtype=float)
    mask = np.isfinite(tau) & np.isfinite(g) & (tau > 0)
    tau = tau[mask]
    g = g[mask]
    if tau.size < 5:
        return float("nan"), float("nan")
    try:
        result = fcs_maxent(tau=tau, g=g)
    except Exception:
        return float("nan"), float("nan")
    td_grid = np.asarray(result.get("td_grid", []), dtype=float)
    p = np.asarray(result.get("p", []), dtype=float)
    if td_grid.size == 0 or p.size == 0:
        return float("nan"), float("nan")
    p = np.clip(p, 0.0, np.inf)
    if not np.any(p > 0.0):
        td_peak = float(td_grid[np.argmax(p)])
        return float("nan"), td_peak
    td_mean = float(np.sum(td_grid * p) / np.sum(p))
    td_peak = float(td_grid[np.argmax(p)])
    return td_mean, td_peak


def fit_simple_diffusion(
    tau: np.ndarray, g: np.ndarray
) -> tuple[float, np.ndarray, np.ndarray, np.ndarray]:
    """Approximate single-component diffusion time with a 3D Gaussian FCS model.

    Returns ``(td_ms, tau_used, g_used, g_fit)``; ``(NaN, [], [], [])`` on failure. The time
    is NaN as well when the curve does not fall within the lags: the best time is then the
    first or last one tried, or the amplitude is negative.
    """
    tau = np.asarray(tau, dtype=float).ravel()
    g = np.asarray(g, dtype=float).ravel()
    mask = np.isfinite(tau) & np.isfinite(g) & (tau > 0)
    tau = tau[mask]
    g = g[mask]
    empty = np.asarray([], dtype=float)
    if tau.size < 5:
        return float("nan"), empty, empty, empty

    s = 3.5

    def _shape(td_val: float) -> np.ndarray:
        x = tau / td_val
        return (1.0 / (1.0 + x)) / np.sqrt(1.0 + x / (s**2))

    try:
        order = np.argsort(tau)
        tau = tau[order]
        g = g[order]
    except Exception:
        pass

    try:
        tau_min = float(np.min(tau))
        tau_max = float(np.max(tau))
    except Exception:
        return float("nan"), empty, empty, empty
    if not np.isfinite(tau_min) or not np.isfinite(tau_max) or tau_min <= 0.0:
        return float("nan"), empty, empty, empty

    td_min = max(tau_min * 0.1, 1e-6)
    td_max = max(tau_max * 10.0, td_min * 1.1)

    try:
        td_grid = np.logspace(np.log10(td_min), np.log10(td_max), 60)
    except Exception:
        return float("nan"), empty, empty, empty

    best_td = float("nan")
    best_sse = np.inf
    best_g_fit: np.ndarray | None = None
    best_amplitude = 0.0

    def scan(td_values) -> None:
        nonlocal best_td, best_sse, best_g_fit, best_amplitude
        for td_val in td_values:
            try:
                f = _shape(float(td_val))
                X = np.column_stack([np.ones_like(f), f])
                beta, _, _, _ = np.linalg.lstsq(X, g, rcond=None)
                g_model = float(beta[0]) + float(beta[1]) * f
                sse = float(np.sum((g - g_model) ** 2))
            except Exception:
                continue
            if np.isfinite(sse) and sse < best_sse:
                best_sse, best_td, best_g_fit = sse, float(td_val), g_model
                best_amplitude = float(beta[1])

    scan(td_grid)
    at_edge = best_td in (float(td_grid[0]), float(td_grid[-1]))
    # The grid's steps are about 30 %: narrowed twice around its best point to below 1 %, else the
    # diffusion times of all bursts fall onto the same few values.
    step = float(np.log(td_grid[1] / td_grid[0]))
    for _ in range(2):
        if np.isfinite(best_td):
            scan(best_td * np.exp(step * np.linspace(-1.0, 1.0, 13)))
        step /= 6.0

    if not np.isfinite(best_td):
        return float("nan"), empty, empty, empty
    if at_edge or best_amplitude <= 0.0:
        best_td = float("nan")
    if best_g_fit is None:
        return best_td, tau, g, empty
    return best_td, tau, g, np.asarray(best_g_fit, dtype=float)


# ----------------------------------------------------------------------
# Declarative settings + file-level orchestration
# ----------------------------------------------------------------------


@dataclasses.dataclass
class BurstFcsSettings:
    """Correlator + fitting settings for a burst-wise FCS run."""

    n_bins: int = 3
    n_casc: int = 20
    make_fine: bool = False
    padding_ms: float = 100.0
    fit_mode: str = "simple"  # "simple" | "maxent" | "none"
    maxent_reg: float = 0.1
    maxent_td_min: float | None = None
    maxent_td_max: float | None = None
    tmin_fit: float | None = None
    tmax_fit: float | None = None
    #: µs-ALEX: correlate on the folded clock (alternation overlaid; lags in real time). No effect
    #: on PIE/TCSPC data or on the fine grid.
    fold_alternation: bool = True

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> BurstFcsSettings:
        fields = {f.name for f in dataclasses.fields(cls)}
        return cls(**{k: v for k, v in (d or {}).items() if k in fields})

    def to_dict(self) -> dict[str, Any]:
        return dataclasses.asdict(self)


@dataclasses.dataclass
class PairConfig:
    """One FCS channel pair (cross- or auto-correlation)."""

    pair_name: str
    chs_a: list[int]
    chs_b: list[int]
    micro_a: list[Any] = dataclasses.field(default_factory=list)
    micro_b: list[Any] = dataclasses.field(default_factory=list)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> PairConfig:
        """Build a pair from ``{"name", "chs_a", "chs_b", "micro_a", "micro_b"}``.

        A pair without channels on either side correlates nothing; it is refused
        (``ValueError``) rather than answered with an empty curve list -- the
        burst-consumer default spelled the keys ``ch1``/``ch2`` and every FCS sent
        from ndX came back empty without a word.
        """
        chs_a, chs_b = list(d.get("chs_a", [])), list(d.get("chs_b", []))
        if not chs_a or not chs_b:
            raise ValueError(
                f"FCS pair {d!r} names no channels: give 'chs_a' and 'chs_b' "
                "(routing channels, e.g. {'chs_a': [0], 'chs_b': [1]})"
            )
        return cls(
            pair_name=str(d.get("pair_name") or d.get("name") or ""),
            chs_a=chs_a,
            chs_b=chs_b,
            micro_a=list(d.get("micro_a", []) or []),
            micro_b=list(d.get("micro_b", []) or []),
        )


def fit_curve(tau: np.ndarray, g: np.ndarray, settings: BurstFcsSettings) -> dict[str, Any]:
    """Fit one correlation curve per ``settings.fit_mode``.

    Returns a dict with ``tau``, ``g`` (used data), ``g_fit``, ``td_grid``,
    ``p`` (MaxEnt distribution), ``td_mean`` and ``td_peak`` — all as plain
    lists / floats so the result is transport friendly.
    """
    tau_arr = np.asarray(tau, dtype=float)
    g_arr = np.asarray(g, dtype=float)

    if settings.tmin_fit is not None or settings.tmax_fit is not None:
        mask = np.isfinite(tau_arr) & np.isfinite(g_arr)
        if settings.tmin_fit is not None:
            mask &= tau_arr >= settings.tmin_fit
        if settings.tmax_fit is not None:
            mask &= tau_arr <= settings.tmax_fit
        tau_arr = tau_arr[mask]
        g_arr = g_arr[mask]

    out: dict[str, Any] = {
        "tau": tau_arr.tolist(),
        "g": g_arr.tolist(),
        "g_fit": [],
        "td_grid": [],
        "p": [],
        "td_mean": float("nan"),
        "td_peak": float("nan"),
        "fit_mode": settings.fit_mode,
    }

    if settings.fit_mode == "maxent":
        try:
            res = fcs_maxent(
                tau=tau_arr,
                g=g_arr,
                td_min=settings.maxent_td_min,
                td_max=settings.maxent_td_max,
                reg=settings.maxent_reg,
            )
        except Exception:
            res = None
        if isinstance(res, dict):
            td_grid = np.asarray(res.get("td_grid", []), dtype=float)
            p = np.clip(np.asarray(res.get("p", []), dtype=float), 0.0, np.inf)
            out["tau"] = np.asarray(res.get("tau", tau_arr), dtype=float).tolist()
            out["g"] = np.asarray(res.get("g", g_arr), dtype=float).tolist()
            out["g_fit"] = np.asarray(res.get("g_fit", []), dtype=float).tolist()
            out["td_grid"] = td_grid.tolist()
            out["p"] = p.tolist()
            if td_grid.size and p.size and np.any(p > 0):
                out["td_mean"] = float(np.sum(td_grid * p) / np.sum(p))
                out["td_peak"] = float(td_grid[np.argmax(p)])
    elif settings.fit_mode == "simple":
        td, tau_used, g_used, g_fit = fit_simple_diffusion(tau_arr, g_arr)
        out["tau"] = np.asarray(tau_used, dtype=float).tolist()
        out["g"] = np.asarray(g_used, dtype=float).tolist()
        out["g_fit"] = np.asarray(g_fit, dtype=float).tolist()
        out["td_mean"] = float(td)
        out["td_peak"] = float(td)

    return out


def correlate_burst_file(
    tttr_path: pathlib.Path,
    ranges: list[tuple[int, int]],
    pairs: list[PairConfig],
    settings: BurstFcsSettings,
    filetype=None,
    cancel_check=None,
) -> list[dict[str, Any]]:
    """Correlate every (burst × pair) for one TTTR file.

    Opens the TTTR once, applies optional time padding around each burst, slices
    the burst photons, correlates each channel pair and (optionally) fits the
    curve. Returns one transport-friendly dict per produced curve.

    An empty list means *no curve was produced* — no bursts, no pairs, or every
    burst too short. A file that cannot be opened at all raises instead, because
    the two are not the same answer and a caller that reports "done, no curves"
    for an unreadable input announces a failed analysis as a success.

    Raises
    ------
    FileNotFoundError
        The TTTR file does not exist.
    OSError
        The file exists but could not be read as TTTR data.
    """
    tttr = open_tttr(pathlib.Path(tttr_path), filetype)
    if tttr is None:
        if not pathlib.Path(tttr_path).exists():
            raise FileNotFoundError(f"TTTR file does not exist: {tttr_path}")
        raise OSError(f"TTTR file could not be read: {tttr_path}")

    try:
        n_events = len(tttr)
    except Exception:
        n_events = None

    pad_ms = float(settings.padding_ms or 0.0)
    mt = None
    pad_ticks = 0.0
    if pad_ms > 0.0:
        try:
            macro_res_s = float(tttr.header.macro_time_resolution)
        except Exception:
            macro_res_s = 0.0
        if macro_res_s > 0.0:
            try:
                mt = np.asarray(tttr.macro_times, dtype=float)
            except Exception:
                mt = None
            if mt is not None and mt.size > 0:
                pad_ticks = (pad_ms / 1000.0) / macro_res_s

    from chisurf.core.fluorescence.excitation.alternation_fold import alternation_fold_for

    windows = [
        (int(r[0]), int(r[1]) - 1)
        for p in pairs
        for r in (p.micro_a or []) + (p.micro_b or [])
        if len(r) >= 2
    ]
    fold = alternation_fold_for(
        tttr, windows, enabled=bool(getattr(settings, "fold_alternation", True))
    )
    folded_all = fold.fold_tttr(tttr) if fold is not None and not settings.make_fine else None

    curves: list[dict[str, Any]] = []
    for burst_index, (start, stop) in enumerate(ranges):
        if callable(cancel_check):
            cancel_check()
        try:
            s = int(start)
            e = int(stop)
        except Exception:
            continue
        if n_events is not None:
            s = max(0, s)
            e = min(e, n_events - 1)
            if e < s:
                continue

        if pad_ms > 0.0 and mt is not None and mt.size > 0 and pad_ticks > 0.0:
            try:
                t_min = max(0.0, float(mt[s]) - pad_ticks)
                t_max = float(mt[e]) + pad_ticks
                s_pad = max(0, int(np.searchsorted(mt, t_min, side="left")))
                e_pad = min(mt.size - 1, int(np.searchsorted(mt, t_max, side="right") - 1))
                if e_pad >= s_pad:
                    s, e = s_pad, e_pad
            except Exception:
                pass

        try:
            tttr_burst = tttr[s : e + 1]
        except Exception:
            continue

        for pair in pairs:
            if callable(cancel_check):
                cancel_check()
            tau, g = correlate_single_burst(
                tttr_burst,
                chs_a=pair.chs_a,
                chs_b=pair.chs_b,
                micro_a=pair.micro_a,
                micro_b=pair.micro_b,
                n_bins=settings.n_bins,
                n_casc=settings.n_casc,
                make_fine=settings.make_fine,
                folded=None if folded_all is None else folded_all[s : e + 1],
                tick_scale=fold.tick_scale if fold is not None else 1.0,
            )
            if tau is None or g is None:
                continue
            fit = fit_curve(tau, g, settings)
            curves.append(
                {
                    "file": pathlib.Path(tttr_path).name,
                    "burst_index": burst_index,
                    "pair_name": pair.pair_name,
                    "alternation_folded": folded_all is not None,
                    "tau_raw": np.asarray(tau, dtype=float).tolist(),
                    "g_raw": np.asarray(g, dtype=float).tolist(),
                    **fit,
                }
            )

    return curves
