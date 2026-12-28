"""Support-plane (profile-likelihood) chi2 scans of a single fit parameter."""

from __future__ import annotations

import warnings
from typing import TYPE_CHECKING

import numpy as np

import chisurf as cs
import chisurf.core.math.statistics
from chisurf import typing


def holds_perturbation_lock(function):
    """Run *function* under the models' perturbation lock: a scan moves a live parameter and back."""
    import functools

    @functools.wraps(function)
    def locked(*args, **kwargs):
        from chisurf.core.models.model import PERTURBATION_LOCK

        with PERTURBATION_LOCK:
            return function(*args, **kwargs)

    return locked


if TYPE_CHECKING:
    from chisurf.core.fitting.fit import Fit
    from chisurf.core.fitting.parameter import FittingParameter

EPS = 1e-15


def _default_scan_window(parameter_value: float, rel_range: float) -> typing.Tuple[float, float]:
    """Symmetric scan window around a value for the fixed-grid scan.

    The half width is ``|parameter_value| * rel_range`` so that the window is
    ascending for negative values as well. A value of (numerically) zero has no
    relative scale, so the half width falls back to ``rel_range`` as an absolute
    span instead of collapsing the window onto a single point.

    Parameters
    ----------
    parameter_value : float
        Value the window is centred on.
    rel_range : float
        Half width of the window as a fraction of ``|parameter_value|``.

    Returns
    -------
    tuple of float
        ``(p_min, p_max)`` with ``p_min < p_max``.
    """
    span = abs(float(parameter_value)) * abs(float(rel_range))
    if span <= EPS:
        span = max(abs(float(rel_range)), EPS)
    return parameter_value - span, parameter_value + span


class _Scan:
    """A fit whose chi2 is asked for with one parameter held.

    Every point starts from the optimum, holds the parameter, re-optimises the
    others and is reported on the scale of the fit itself: chi2 over the degrees
    of freedom of the fit with the parameter *free*. ``fit.chi2r`` at a scan
    point divides by one more, because the held parameter no longer counts. That
    lowered the whole curve by ``chi2r / nu`` against the minimum, which is as
    much as the rise that marks one standard deviation: 68 % intervals came out
    1.4 times too wide, 95 % intervals 1.1 times.

    A group is optimised as a whole, so its chi2 is that of all members.
    """

    def __init__(self, fit: Fit, parameter_name: str | FittingParameter) -> None:
        self.fit = fit
        #: The model whose residuals and free parameters the runs optimise.
        self.model = fit._error_model()
        parameter: typing.Any = fit.parameter_named(parameter_name)
        # Holding a follower of a link holds nothing: its master is what varies.
        while parameter.is_linked and parameter.link is not None:
            parameter = parameter.link
        self.parameter = parameter
        self.is_fixed = bool(parameter.fixed)
        self.start = list(self.model.parameter_values)
        self.optimum = float(parameter.value)
        n_free = int(self.model.n_free) + (1 if self.is_fixed else 0)
        #: Degrees of freedom with the parameter free, as ``chi2r`` counts them.
        self.nu = int(self.model.n_points) - n_free - 1

    def chi2r(self) -> float:
        """The chi2 of the present parameters over the fit's own degrees of freedom."""
        from chisurf.core.fitting.fit import get_chi2

        chi2 = float(get_chi2([], self.model, reduced=False))
        return chi2 / float(self.nu) if self.nu > 0 else float("nan")

    def at(self, value: float) -> float:
        """Hold the parameter at *value*, re-optimise the rest, return the chi2r."""
        self._to_start()
        self.parameter.fixed = True
        self.parameter.value = value
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            # Not a result: no stored result, no error bars, no announcement per point. A
            # group starts from its joint optimum, not from the optimum of each member.
            self.fit.run(
                record_result=False,
                estimate_errors=False,
                finalize=False,
                notify=False,
                local_first=False,
            )
        return self.chi2r()

    def _to_start(self) -> None:
        self.parameter.fixed = self.is_fixed
        self.model.parameter_values = self.start
        self.parameter.value = self.optimum

    def __enter__(self) -> _Scan:
        self._trial = self.fit.trial_runs()
        self._trial.__enter__()
        return self

    def __exit__(self, *exc) -> None:
        # Also when a point raised: the parameter must not stay held at it.
        self._to_start()
        self.fit.update()
        self._trial.__exit__(*exc)


@holds_perturbation_lock
def scan_parameter(
    fit: Fit,
    parameter_name: str | FittingParameter,
    scan_range=(None, None),
    rel_range: float = 0.2,
    n_steps: int = 30,
    progress: typing.Callable[[int, int], bool] | None = None,
) -> typing.Dict | None:
    """Perform a fixed-grid chi2-scan for a parameter.

    Parameters
    ----------
    fit : Fit
        The fit whose model carries the parameter.
    parameter_name : str or FittingParameter
        The parameter, or its name (``2:t0`` in a joint fit).
    scan_range : tuple, optional
        ``(p_min, p_max)`` absolute scan limits. Each end is optional and is
        filled independently from ``rel_range`` when it is ``None``, so pinning
        one end keeps the other relative. The endpoints are ordered ascending.
    rel_range : float, optional
        Half width of the default window as a fraction of the parameter value.
    n_steps : int, optional
        Number of grid points between the limits.
    progress : callable, optional
        Called ``(points done, points)`` after each point; returning ``False``
        ends the scan.

    Returns
    -------
    dict or None
        Keys ``chi2r``, ``parameter_values``, ``parameter_names`` and ``nu`` (the
        degrees of freedom of ``chi2r``); ``None`` when *progress* ended the scan.
    """
    chi2r_array = np.empty(n_steps, dtype=float)

    # Determine range within the parameter is varied. Each end of scan_range is
    # honoured on its own; only the missing ends come from rel_range.
    parameter_value = fit.parameter_named(parameter_name).value
    p_min, p_max = scan_range if scan_range is not None else (None, None)
    default_min, default_max = _default_scan_window(parameter_value, rel_range)
    if p_min is None:
        p_min = default_min
    if p_max is None:
        p_max = default_max
    if p_min > p_max:
        p_min, p_max = p_max, p_min
    parameter_array = np.linspace(p_min, p_max, n_steps)

    with _Scan(fit, parameter_name) as scan:
        for i, p in enumerate(parameter_array):
            chi2r_array[i] = scan.at(float(p))
            if progress is not None and progress(i + 1, len(parameter_array)) is False:
                return None

    return {
        "chi2r": chi2r_array,
        "parameter_values": parameter_array,
        "nu": scan.nu,
        "parameter_names": [str(getattr(parameter_name, "name", parameter_name))],
    }


def _finite_parameter_bound(value) -> typing.Optional[float]:
    """Return a finite parameter bound or ``None``.

    Parameters
    ----------
    value : object
        Candidate bound value.

    Returns
    -------
    float or None
        Finite bound converted to float, otherwise ``None``.
    """
    try:
        bound = float(value)
    except Exception:
        return None
    return bound if np.isfinite(bound) else None


def _interpolate_threshold_crossing(
    x0: float, y0: float, x1: float, y1: float, threshold: float
) -> typing.Optional[float]:
    """Interpolate an x-position where a segment crosses a threshold.

    Parameters
    ----------
    x0, y0, x1, y1 : float
        Segment endpoints.
    threshold : float
        Target y-value.

    Returns
    -------
    float or None
        Interpolated x crossing if the segment spans the threshold.
    """
    try:
        x0 = float(x0)
        y0 = float(y0)
        x1 = float(x1)
        y1 = float(y1)
        threshold = float(threshold)
    except Exception:
        return None
    if not all(np.isfinite(v) for v in (x0, y0, x1, y1, threshold)):
        return None
    d0 = y0 - threshold
    d1 = y1 - threshold
    # A segment that merely *touches* the threshold at its far end is not a
    # crossing: BUG-10's second fault was a scan whose maximum sat exactly at
    # the threshold without exceeding it, reported as an interval that was
    # really the scan's own grid edge. A touch counts only once the *next*
    # segment confirms it by strictly exceeding (d0 == 0, d1 > 0 below);
    # a terminal graze returns None and the scan keeps widening.
    if d0 == 0.0:
        return x0 if d1 > 0.0 else None
    if d0 * d1 >= 0.0:
        return None
    denom = y1 - y0
    if abs(denom) <= EPS:
        return None
    return x0 + (threshold - y0) * (x1 - x0) / denom


def _find_side_crossing(
    values, chi2r, threshold: float, v0: float, sign: int
) -> typing.Optional[float]:
    """Find the first threshold crossing on one side of the minimum.

    Parameters
    ----------
    values : array_like
        Parameter values from a completed scan.
    chi2r : array_like
        Reduced chi-squared values for ``values``.
    threshold : float
        F-test threshold.
    v0 : float
        Best-fit parameter value.
    sign : int
        ``-1`` for the lower side, ``+1`` for the upper side.

    Returns
    -------
    float or None
        First threshold crossing away from ``v0``.
    """
    pairs = []
    for x, y in zip(values, chi2r):
        try:
            x = float(x)
            y = float(y)
        except Exception:
            continue
        if np.isfinite(x) and np.isfinite(y):
            pairs.append((x, y))
    if sign < 0:
        side = sorted((p for p in pairs if p[0] <= v0), key=lambda p: p[0], reverse=True)
    else:
        side = sorted((p for p in pairs if p[0] >= v0), key=lambda p: p[0])
    for first, second in zip(side, side[1:]):
        crossing = _interpolate_threshold_crossing(
            first[0], first[1], second[0], second[1], threshold
        )
        if crossing is not None:
            return float(crossing)
    return None


def confidence_intervals_from_scan_result(
    result: typing.Dict, p_values=(0.68, 0.95, 0.99)
) -> typing.List[typing.Dict]:
    """Calculate p-value thresholds and crossings for a scan result.

    Parameters
    ----------
    result : dict
        Adaptive scan result containing ``parameter_values``, ``chi2r``,
        ``chi2r_min``, ``v0``, ``nu``, and ``n_extra_params``.
    p_values : iterable of float, optional
        F-test p-values for which thresholds and crossing ranges should be
        calculated.

    Returns
    -------
    list of dict
        One dictionary per p-value with ``p_value``, ``threshold`` and
        ``crossings`` entries.
    """
    values = result.get("parameter_values", [])
    chi2r = result.get("chi2r", [])
    chi2r_min = float(result.get("chi2r_min", np.nan))
    v0 = float(result.get("v0", np.nan))
    nu = int(result.get("nu", 1))
    n_extra_params = int(result.get("n_extra_params", 1))
    objective = str(result.get("objective", "least_squares"))
    intervals: typing.List[typing.Dict[str, typing.Any]] = []
    if not np.isfinite(chi2r_min) or not np.isfinite(v0) or nu <= 0:
        return intervals

    for p_value in p_values:
        try:
            p_value = float(p_value)
            threshold = cs.core.math.statistics.chi2_threshold(
                chi2_min=chi2r_min,
                n_extra_params=n_extra_params,
                nu=nu,
                p_value=p_value,
                objective=objective,
            )
        except Exception:
            continue
        crossings = (
            _find_side_crossing(values, chi2r, threshold, v0, -1),
            _find_side_crossing(values, chi2r, threshold, v0, +1),
        )
        intervals.append(
            {
                "p_value": p_value,
                "threshold": float(threshold),
                "crossings": crossings,
            }
        )
    return intervals


def _scan_one_side(
    scan: _Scan,
    v0: float,
    chi2r_min: float,
    sign: int,
    threshold: float,
    max_points: int,
    target_dchi2: float,
    p_boundary: float | None = None,
):
    """Scan in one direction from v0, using adaptive step sizes.

    Expands outward until the chi² crosses the F-test threshold.
    When *p_boundary* is provided, the scan is clamped to that
    boundary as a hard limit; the step geometry is unchanged, so a
    bounded side resolves the region next to *v0* exactly as finely
    as an unbounded one and simply stops early.  Without a boundary
    the scan is unbounded — it only stops on threshold crossing,
    max_points exhaustion, or numerical failure.

    Step sizes start small and grow to keep the curve smooth.
    A short warmup with geometric growth is followed by
    delta-chi² guided adaptation (step sized to produce roughly
    *target_dchi2* change in chi² per step).

    Parameters
    ----------
    sign : +1 for increasing values, -1 for decreasing.
    target_dchi2 : desired chi2r increment per step (controls smoothness).
    p_boundary : float or None, optional
        Hard limit in the scan direction.  None = unbounded.
    """
    min_step = max(abs(v0) * 1e-10, 1e-14)
    xs = [v0]
    ys = [chi2r_min]
    v_cross = None

    span = max(abs(v0) * 0.02, 1e-4, min_step * 10.0)

    segment_points = max(int(max_points), 25)
    max_expansions = 10
    previous_x = v0
    previous_y = chi2r_min

    for expansion in range(max_expansions):
        end_x = v0 + sign * span * (2.0**expansion)
        if p_boundary is not None:
            # The boundary only truncates the segment; it must not become the
            # segment, or the first step away from v0 would be the whole side.
            end_x = max(end_x, float(p_boundary)) if sign < 0 else min(end_x, float(p_boundary))

        if sign < 0 and end_x < 0.0 <= v0:
            end_x = 0.0
        if abs(end_x - previous_x) < EPS:
            break

        values = np.linspace(previous_x, end_x, segment_points + 1)[1:]
        for v_next in values:
            try:
                chi2_next = scan.at(float(v_next))
            except Exception:
                return xs, ys, v_cross
            if not np.isfinite(chi2_next):
                return xs, ys, v_cross

            crossing = _interpolate_threshold_crossing(
                previous_x, previous_y, float(v_next), float(chi2_next), threshold
            )
            # The *evaluated* point is what the scan records, crossed or
            # not: appending a fabricated (crossing, threshold) point in its
            # place -- the old behaviour -- discarded the exceedance, so the
            # stored curve ended exactly AT the threshold and a later reader
            # could not tell a genuine crossing from the terminal graze
            # BUG-10 forbids reporting.
            xs.append(float(v_next))
            ys.append(float(chi2_next))
            if crossing is not None:
                v_cross = float(crossing)
                return xs, ys, v_cross
            previous_x = float(v_next)
            previous_y = float(chi2_next)

        if p_boundary is not None and abs(end_x - float(p_boundary)) < EPS:
            break

    return xs, ys, v_cross


@holds_perturbation_lock
def adaptive_scan_parameter(
    fit: Fit,
    parameter_name: str | FittingParameter,
    scan_range: typing.Tuple[float | None, float | None] = (None, None),
    p_value: float = 0.99,
    max_points_per_side: int = 50,
) -> typing.Dict:
    """Adaptive F-test-driven chi² scan for a parameter.

    Starts from the best-fit value and expands outward in both
    directions until the chi² crosses the F-test threshold for the
    given p-value. Step sizes are adjusted dynamically so that the
    resulting curve is smooth (roughly equal chi² increments per
    step). A secant (Newton-like) step refines the exact threshold
    crossing.

    Parameters
    ----------
    fit : Fit
        The fit object.
    parameter_name : str or FittingParameter
        The parameter to scan, or its name (``2:t0`` in a joint fit).
    scan_range : tuple, optional
        (p_min, p_max) absolute range.  When both entries are finite
        the scan is clamped to these limits.  Pass (None, None)
        (default) for an unbounded scan that expands until the
        threshold is crossed.
    p_value : float, optional
        F-test p-value threshold (default 0.99).
    max_points_per_side : int, optional
        Soft cap on the number of evaluations per direction (default 50).

    Returns
    -------
    dict with keys:
        chi2r, parameter_values, parameter_names,
        threshold, chi2r_min, v0, p_value, crossings, nu, n_extra_params
    """
    scan = _Scan(fit, parameter_name)
    varied_parameter = scan.parameter
    v0 = scan.optimum
    chi2r_min = scan.chi2r()
    nu = scan.nu

    # Likelihood objectives take the likelihood-ratio level, least squares
    # the F-test form -- using the F-form on a deviance inflated every
    # interval by sqrt(chi2r) (BUG-10, fault 1).
    objective = cs.core.fitting.objective_type(fit)
    threshold = cs.core.math.statistics.chi2_threshold(
        chi2r_min,
        n_extra_params=1,
        nu=nu,
        p_value=p_value,
        objective=objective,
    )

    # Desired chi² increment per step for smoothness. The UI point count is a
    # density request, not only a stop limit.
    target_dchi2 = max((threshold - chi2r_min) / max(float(max_points_per_side), 10.0), 1e-10)

    # Parse optional scan_range: (None, None) means unbounded
    p_min, p_max = scan_range if scan_range is not None else (None, None)
    if bool(getattr(varied_parameter, "bounds_on", False)) and isinstance(
        getattr(varied_parameter, "bounds", None), (tuple, list)
    ):
        bounds = varied_parameter.bounds
        if len(bounds) == 2:
            p_min = _finite_parameter_bound(bounds[0]) if p_min is None else p_min
            p_max = _finite_parameter_bound(bounds[1]) if p_max is None else p_max

    if p_min is None and v0 >= 0:
        p_min = max(0.0, v0 * 1e-6)

    # A limit that coincides with v0 is still a limit: the side has no room and
    # must not be scanned, rather than be scanned as if unbounded.
    neg_boundary = p_min if p_min is not None and p_min <= v0 else None
    pos_boundary = p_max if p_max is not None and p_max >= v0 else None

    # Scan in both directions
    sides = []
    with scan:
        for sign, boundary in ((-1, neg_boundary), (+1, pos_boundary)):
            xs, ys, _crossing = _scan_one_side(
                scan,
                v0,
                chi2r_min,
                sign,
                threshold,
                max_points_per_side,
                target_dchi2,
                p_boundary=boundary,
            )
            sides.append((xs, ys))
    (neg_xs, neg_ys), (pos_xs, pos_ys) = sides

    # Merge: neg (excl v0) + v0 + pos (excl v0)
    all_x = list(reversed(neg_xs[1:])) + [v0] + pos_xs[1:]
    all_y = list(reversed(neg_ys[1:])) + [chi2r_min] + pos_ys[1:]
    neg_cross = _find_side_crossing(all_x, all_y, threshold, v0, -1)
    pos_cross = _find_side_crossing(all_x, all_y, threshold, v0, +1)

    return {
        "chi2r": np.array(all_y),
        "parameter_values": np.array(all_x),
        "parameter_names": [str(getattr(parameter_name, "name", parameter_name))],
        "threshold": threshold,
        "chi2r_min": chi2r_min,
        "v0": v0,
        "p_value": p_value,
        "crossings": (neg_cross, pos_cross),
        "nu": nu,
        "n_extra_params": 1,
        "objective": objective,
    }
