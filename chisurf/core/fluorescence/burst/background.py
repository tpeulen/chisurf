"""Background estimation for TTTR burst experiments.

This module implements an exponential tail fit to the interphoton time
histogram to estimate background count rates, following the approach used
in PAM's `Estimate_Background_From_Burst.m` and the methodology
of Ingargiola et al., PLoS ONE (2016).

The main public entry point is :func:`estimate_background_from_bursts`,
which is also re-exported via :mod:`chisurf.core.fluorescence.burst`.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import tttrlib
from tttrlib import micro_time_mask

import chisurf.logging
from chisurf.core.fluorescence.channels import channel_mask

#: Where the tail fit starts when no window is given, as a fraction of the longest interval:
#: PAM's ``dt > max(dt)/5``. The longest interval is one outlier, so a fit from 80 % of it on
#: sees a few bins of one count each: 0.28 kHz for a simulated background of 2 kHz.
TAIL_FRACTION = 0.2


@dataclass
class BackgroundDiagnostics:
    """Inter-photon-time histogram and exponential tail fit for one detector.

    Everything a diagnostic plot needs: the histogram, the fitted background
    model, the tail region used, and the resulting rate.  See
    :func:`interphoton_time_diagnostics`.

    Attributes
    ----------
    centers : numpy.ndarray
        Inter-photon-time histogram bin centres (ms).
    counts : numpy.ndarray
        Histogram counts per bin.
    tail_mask : numpy.ndarray
        Boolean mask of the bins used for the tail fit.
    model : numpy.ndarray
        Fitted background model ``A·exp(-rate·centers)`` over every bin (counts).
    rate_khz : float
        Fitted background rate (kHz == 1/ms), NaN when the fit has none. Without any
        inter-photon time there is no histogram and this is 0; :attr:`estimate_khz` is
        NaN in both cases.
    amplitude : float
        Fitted pre-exponential amplitude ``A``.
    """

    centers: np.ndarray = field(default_factory=lambda: np.empty(0))
    counts: np.ndarray = field(default_factory=lambda: np.empty(0))
    tail_mask: np.ndarray = field(default_factory=lambda: np.empty(0, dtype=bool))
    model: np.ndarray = field(default_factory=lambda: np.empty(0))
    rate_khz: float = 0.0
    amplitude: float = 0.0

    @property
    def estimate_khz(self) -> float:
        """The background rate (kHz), NaN when there is no estimate."""
        return float(self.rate_khz) if self.centers.size else float("nan")


#: Lower bound used in place of zero for strictly positive fit parameters. Small
#: enough to be no constraint on any physical amplitude or rate, large enough that
#: the objective stays finite on the boundary the optimiser is allowed to visit.
_POSITIVE = 1e-12


def _fit_exponential_tail(centers, counts, max_dt, tail_fraction, min_counts, tail_range_ms=None):
    """Poisson-MLE exponential fit of the inter-photon-time tail.

    Returns ``(amplitude, rate, tail_mask, success)``. Without an estimate -- fewer
    than two populated bins, which leave an amplitude and a rate undetermined, or a
    fit that did not converge -- ``success`` is False and the rate is NaN: a rate of
    0 would say that there is no background.  Shared by
    :func:`estimate_background_from_interphoton_times` and
    :func:`interphoton_time_diagnostics` so both give identical rates.

    ``tail_range_ms`` is an explicit ``(low, high)`` window in milliseconds and
    replaces the ``tail_fraction`` rule when given. It exists because the
    fraction rule has no *upper* edge: the far tail of a real measurement is a
    handful of bins holding one count each, and an unbounded window lets that
    sparse end pull the fitted rate while contributing almost no information.
    """
    if tail_range_ms is not None:
        low, high = float(tail_range_ms[0]), float(tail_range_ms[1])
        valid = (centers >= low) & (centers <= high) & (counts >= min_counts)
    else:
        tail_threshold = tail_fraction * float(centers.max())
        valid = (centers > tail_threshold) & (counts >= min_counts)
    if np.count_nonzero(valid) < 2:
        return 0.0, float("nan"), valid, False

    xdata = centers[valid]
    ydata = counts[valid].astype(np.float64)
    # The amplitude is fitted at the window's first bin, B = A·exp(-lam·x0), not
    # at dt = 0. Anchored at zero, a window far out in the tail makes A and lam
    # almost perfectly correlated (A ~ y·exp(lam·x)); started from the first
    # histogram bin, L-BFGS-B stopped near its start and reported success with
    # a biased rate -- 1.64 kHz for a 1 kHz background in a 1.96-3.31 ms window.
    x0 = float(xdata[0])

    def neg_log_likelihood(params: np.ndarray) -> float:
        B, lam = params
        if B <= 0.0 or lam <= 0.0:
            return np.inf
        model = B * np.exp(-lam * (xdata - x0))
        eps = 1e-12
        model_safe = model + eps
        ratio = ydata / model_safe
        term = ydata * np.log(np.maximum(ratio, eps)) - ydata + model_safe
        return float(np.sum(term))

    B0 = max(float(ydata[0]), 1.0)
    # The exponential's own estimate from the window: 1 / mean distance from x0.
    spread = float(np.average(xdata - x0, weights=ydata)) if ydata.sum() > 0 else 0.0
    lam0 = 1.0 / spread if spread > 0.0 else 3.0 / max_dt
    # The bounds must exclude zero. The objective is ``+inf`` at ``A == 0`` or
    # ``lam == 0``, and L-BFGS-B evaluates *on* its bounds while building the
    # finite-difference gradient — so a closed bound at zero yields ``inf - inf``,
    # a NaN gradient, and an early stop reported as failure.
    # Imported here: IMP.bff loads behind it on first use, and this module is
    # reached from the burst RPC registration every server start-up runs.
    from chisurf.core.math.numerics import minimize

    result = minimize(
        neg_log_likelihood,
        np.array([B0, lam0], dtype=float),
        method="L-BFGS-B",
        bounds=((_POSITIVE, None), (_POSITIVE, None)),
    )
    if not result.success:
        return 0.0, float("nan"), valid, False
    B, lam = float(result.x[0]), float(result.x[1])
    return B * np.exp(lam * x0), max(lam, 0.0), valid, True


#: Candidate tail-window edges, as quantiles of each detector's own inter-photon
#: times, tried in order until one leaves every detector something to fit.
#:
#: The first pair is the one that should normally win: ~q90 is past the
#: burst-dominated short intervals, and q99.9 stops before the far tail thins
#: out to bins holding one count, which carry no information and visibly pull
#: the fitted line. But the window is **shared** by every detector, so it has to
#: live in the *intersection* of their useful ranges -- and detectors whose
#: count rates differ by more than about a factor of four have no such
#: intersection at these quantiles. Rather than seed a window that is empty for
#: one of them, the seed widens: a start that is slightly too early costs some
#: bias in the fitted rate, while a window with no bins costs the whole
#: estimate, silently.
SEED_QUANTILES = ((0.90, 0.999), (0.75, 0.9999), (0.50, 1.0))
#: Fewer populated bins than this cannot constrain an amplitude and a rate.
MIN_TAIL_BINS = 3


def seed_tail_window(
    arrays, binsize_ms: float = 0.1, min_counts: int = 1, min_tail_bins: int = MIN_TAIL_BINS
):
    """A fit window ``(low, high)`` in ms that every inter-photon-time stream can be fitted in.

    The seed is a pair of quantiles, not a fraction of the longest gap: that gap is one
    outlier of one stream, and 80 % of it put windows where a detector had no bins at all
    (a rate of 0.0 kHz) or one bin (a coincidence, not a fit). Returns ``None`` when no
    quantile pair gives ``min_tail_bins`` populated bins in every stream.

    Parameters
    ----------
    arrays : iterable of numpy.ndarray
        Inter-photon times (ms), one array per detector stream.
    binsize_ms : float
        Histogram bin width the fit will use.
    min_counts : int
        A bin counts as populated from this many intervals.
    min_tail_bins : int
        Populated bins every stream needs inside the window.

    Returns
    -------
    tuple of float or None
    """
    arrays = [np.asarray(a, dtype=float) for a in arrays]
    arrays = [a for a in arrays if a.size > 1 and np.isfinite(a).all()]
    if not arrays:
        return None
    binsize = max(float(binsize_ms), 1e-9)
    for q_low, q_high in SEED_QUANTILES:
        low = max(float(np.quantile(a, q_low)) for a in arrays)
        high = (
            min(float(np.max(a)) for a in arrays)
            if q_high >= 1.0
            else min(float(np.quantile(a, q_high)) for a in arrays)
        )
        if high <= low:
            continue
        edges = np.arange(low, high + binsize, binsize)
        if edges.size < min_tail_bins + 1:
            continue
        if all(
            int((np.histogram(a, bins=edges)[0] >= int(min_counts)).sum()) >= min_tail_bins
            for a in arrays
        ):
            return low, high
    return None


def _histogram_interphoton(dt_ms, binsize_ms):
    """Return ``(centers, counts, max_dt)`` of the inter-photon-time histogram."""
    dt_ms = np.asarray(dt_ms, dtype=np.float64)
    dt_ms = dt_ms[dt_ms > 0.0]
    if dt_ms.size == 0:
        return None
    max_dt = float(dt_ms.max())
    if max_dt <= 0.0:
        return None
    edges = np.arange(0.0, max_dt + binsize_ms, binsize_ms, dtype=np.float64)
    if edges.size < 2:
        return None
    counts, edges = np.histogram(dt_ms, bins=edges)
    centers = 0.5 * (edges[:-1] + edges[1:])
    if centers.size == 0:
        return None
    return centers, counts, max_dt


def interphoton_time_diagnostics(
    dt_ms: np.ndarray,
    *,
    binsize_ms: float = 0.1,
    tail_fraction: float = TAIL_FRACTION,
    min_counts: int = 1,
    tail_range_ms=None,
) -> BackgroundDiagnostics:
    """Inter-photon-time histogram + tail fit for plotting (same rate as the estimator).

    Parameters mirror :func:`estimate_background_from_interphoton_times`.
    """
    hist = _histogram_interphoton(dt_ms, binsize_ms)
    if hist is None:
        return BackgroundDiagnostics()
    centers, counts, max_dt = hist
    A, lam, tail_mask, _ = _fit_exponential_tail(
        centers, counts, max_dt, tail_fraction, min_counts, tail_range_ms=tail_range_ms
    )
    model = A * np.exp(-lam * centers) if A > 0 and lam > 0 else np.zeros_like(centers)
    return BackgroundDiagnostics(
        centers=centers, counts=counts, tail_mask=tail_mask, model=model, rate_khz=lam, amplitude=A
    )


def estimate_background_from_interphoton_times(
    dt_ms: np.ndarray,
    *,
    binsize_ms: float = 0.1,
    tail_fraction: float = TAIL_FRACTION,
    min_counts: int = 1,
    tail_range_ms=None,
) -> float:
    """Estimate a background count rate (in kHz) from interphoton times.

    Parameters
    ----------
    dt_ms : np.ndarray
        One-dimensional array of interphoton times in **milliseconds**.
    binsize_ms : float, optional
        Histogram bin width in milliseconds. Default is 0.1 ms, matching
        the PAM implementation (``0:.1:max(MT)``).
    tail_fraction : float, optional
        Fraction of the histogram range used for the tail fit. Bins with
        centers strictly greater than ``tail_fraction * max(center)`` and
        at least ``min_counts`` counts are considered. A value of 0.2
        reproduces the PAM criterion ``dt > max(dt)/5`` (i.e. use the
        last ~80% of the range).
    min_counts : int, optional
        Minimum number of counts per histogram bin for inclusion in the
        fit. Default is 1.
    tail_range_ms : tuple of float, optional
        Explicit ``(low, high)`` fit window in milliseconds. Given, it replaces
        ``tail_fraction`` — which has no upper edge, so the sparse far tail is
        always in the fit whether or not it carries information.

    Returns
    -------
    float
        Estimated background count rate in **kHz**, NaN with a logged
        warning if it cannot be obtained (e.g. too few photons).
    """
    hist = _histogram_interphoton(dt_ms, binsize_ms)
    if hist is None:
        chisurf.logging.warning("No background rate: no inter-photon times.")
        return float("nan")
    centers, counts, max_dt = hist
    # lambda has units 1/ms, treated as kHz (1/ms == kHz).
    _, lam, _, _ = _fit_exponential_tail(
        centers, counts, max_dt, tail_fraction, min_counts, tail_range_ms=tail_range_ms
    )
    if np.isnan(lam):
        chisurf.logging.warning(
            f"No background rate: the tail of {counts.sum():.0f} inter-photon times could not be fitted."
        )
    return float(lam)


def estimate_background_from_bursts(
    tttr: tttrlib.TTTR,
    detectors: Mapping[str, Mapping[str, Any]],
    *,
    binsize_ms: float = 0.1,
    tail_fraction: float = TAIL_FRACTION,
    min_counts: int = 1,
    warnings: list[str] | None = None,
    micro_time_resolution_ps: float | None = None,
) -> dict[str, float]:
    """Estimate background count rates (kHz) for multiple detector definitions.

    Parameters
    ----------
    tttr : tttrlib.TTTR
        TTTR object containing the photon data. The object must provide
        ``macro_times``, ``micro_times``, ``routing_channel``, and a
        ``header.macro_time_resolution`` attribute (in seconds).
    detectors : Mapping[str, Mapping[str, Any]]
        Detector definitions, typically obtained from
        :meth:`DetectorWizardPage.get_settings` as
        ``settings["detectors"]``. Each detector configuration should
        contain at least:

        - ``"chs"``: list of routing-channel integers.
        - ``"micro_time_ranges"``: list of ``(start_bin, stop_bin)``
          micro-time ranges. If omitted or empty, all micro-times are used.

    binsize_ms : float, optional
        Histogram bin width in milliseconds. Default is 0.1 ms.
    tail_fraction : float, optional
        Where the tail fit starts, as a fraction of the longest interval
        (:data:`TAIL_FRACTION`).
    min_counts : int, optional
        Minimum number of counts per histogram bin for inclusion in the
        fit.
    warnings : list of str, optional
        When given, the excitation-window pre-flight of the detectors'
        micro-time gates (:func:`_check_gates`) is appended to it: a gate
        that leaves out an excitation pulse its detector sees counts the
        wrong photons as background.

    Returns
    -------
    Dict[str, float]
        Mapping from detector name to estimated background rate in kHz.
        Detectors for which no estimate can be obtained are assigned NaN.
    """
    _check_gates(tttr, detectors, warnings, micro_time_resolution_ps)
    detectors = _applied_detectors(tttr, detectors, micro_time_resolution_ps)
    macro = np.asarray(tttr.macro_times, dtype=np.int64)
    if macro.size < 2:
        return {name: float("nan") for name in detectors.keys()}

    rout = np.asarray(tttr.routing_channel)
    micro = np.asarray(tttr.micro_times)

    header = tttr.header
    # macro_time_resolution is in seconds; convert dt to milliseconds
    dt_scale = float(getattr(header, "macro_time_resolution", 1.0)) * 1000.0

    results: dict[str, float] = {}

    for det_name, det_info in detectors.items():
        chs = np.asarray(det_info.get("chs", []), dtype=int)
        if chs.size == 0:
            results[det_name] = float("nan")
            continue

        # Channel selection
        mask = channel_mask(rout, chs)

        # Optional micro-time windowing (the setup's [start, stop) gates)
        mask &= micro_time_mask(micro, det_info.get("micro_time_ranges"))

        times = macro[mask]
        if times.size < 2:
            results[det_name] = float("nan")
            continue

        dt_ms = np.diff(times.astype(np.float64)) * dt_scale
        bg_khz = estimate_background_from_interphoton_times(
            dt_ms,
            binsize_ms=binsize_ms,
            tail_fraction=tail_fraction,
            min_counts=min_counts,
        )
        results[det_name] = float(bg_khz)

    return results


def _check_gates(tttr, detectors, warnings, micro_time_resolution_ps=None) -> None:
    """Append the excitation-window pre-flight of the detectors' micro-time gates to *warnings*
    (nothing when *warnings* is ``None``).

    The background rates take a detector's photons inside its gates (the setup's
    ``[start, stop)``), so the gates are held against the excitation pulses *tttr* shows
    (:func:`chisurf.core.fluorescence.burst.streams.window_warnings`); detectors on one routing
    channel split by their gates (PIE's prompt ``red`` and delayed ``yellow``) are understood.
    """
    if warnings is None:
        return
    from chisurf.core.fluorescence.burst.streams import gates_record, window_warnings

    warnings.extend(
        window_warnings({"": tttr}, gates_record(detectors, micro_time_resolution_ps), detectors)
    )


def _applied_detectors(tttr, detectors, micro_time_resolution_ps):
    from chisurf.core.fluorescence.burst.streams import gates_record
    from chisurf.core.fluorescence.excitation import applied_windows

    return applied_windows(gates_record(detectors, micro_time_resolution_ps), detectors, tttr)[
        "detectors"
    ]


def _detector_interphoton_times(tttr, det_info, dt_scale):
    """Return the inter-photon times (ms) of one detector's photon stream."""
    from chisurf.plugins.core.formats.photon_views import photon_column

    rout = photon_column(tttr, "routing_channels")  # views of the stream, not copies
    micro = photon_column(tttr, "micro_times")
    chs = np.asarray(det_info.get("chs", []), dtype=int)
    if chs.size == 0:
        return np.empty(0)
    mask = channel_mask(rout, chs) & micro_time_mask(micro, det_info.get("micro_time_ranges"))
    # the detector's photons only, then int64 (was: all 12 M macro times copied as int64 first)
    times = photon_column(tttr, "macro_times")[mask].astype(np.int64)
    if times.size < 2:
        return np.empty(0)
    return np.diff(times.astype(np.float64)) * dt_scale


def background_diagnostics_from_bursts(
    tttr: tttrlib.TTTR,
    detectors: Mapping[str, Mapping[str, Any]],
    *,
    binsize_ms: float = 0.1,
    tail_fraction: float = TAIL_FRACTION,
    min_counts: int = 1,
    warnings: list[str] | None = None,
    micro_time_resolution_ps: float | None = None,
) -> dict[str, BackgroundDiagnostics]:
    """Per-detector inter-photon-time histogram + tail fit for diagnostic plots.

    The plotting companion of :func:`estimate_background_from_bursts`: returns a
    :class:`BackgroundDiagnostics` per detector (identical rate), carrying the
    histogram, the fitted model and the tail region. *warnings*, when given,
    receives the gate pre-flight (:func:`_check_gates`), as there.
    """
    _check_gates(tttr, detectors, warnings, micro_time_resolution_ps)
    detectors = _applied_detectors(tttr, detectors, micro_time_resolution_ps)
    header = tttr.header
    dt_scale = float(getattr(header, "macro_time_resolution", 1.0)) * 1000.0
    out: dict[str, BackgroundDiagnostics] = {}
    for det_name, det_info in detectors.items():
        dt_ms = _detector_interphoton_times(tttr, det_info, dt_scale)
        out[det_name] = interphoton_time_diagnostics(
            dt_ms, binsize_ms=binsize_ms, tail_fraction=tail_fraction, min_counts=min_counts
        )
    return out
