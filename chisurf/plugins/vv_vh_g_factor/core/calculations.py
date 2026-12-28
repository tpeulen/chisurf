"""Core mathematical functions for VV/VH G-Factor calculations."""

from __future__ import annotations

import logging

import numpy as np

logger = logging.getLogger(__name__)


def shift_interp_on_axis(t: np.ndarray, y: np.ndarray, shift: float) -> np.ndarray:
    """Interpolate ``y`` onto the time axis ``t`` after shifting by ``shift``.

    Parameters
    ----------
    t : np.ndarray
        Reference time axis.
    y : np.ndarray
        Intensity values aligned with ``t``.
    shift : float
        Shift to apply to ``t`` before interpolation.

    Returns
    -------
    np.ndarray
        Interpolated values aligned with ``t`` (NaN outside the range).
    """
    if shift == 0.0:
        return np.asarray(y, dtype=float).copy()
    xq = t - shift
    out = np.full_like(y, np.nan, dtype=float)
    mask = (xq >= t[0]) & (xq <= t[-1])
    if np.any(mask):
        out[mask] = np.interp(xq[mask], t, y)
    return out


def compute_rt(
    par: np.ndarray, perp: np.ndarray, g_factor: float, l1: float = 0.0, l2: float = 0.0
) -> np.ndarray:
    """Compute the anisotropy r(t) for given parallel/perpendicular traces.

    Parameters
    ----------
    par : array-like
        Parallel (VV) intensities.
    perp : array-like
        Perpendicular (VH) intensities.
    g_factor : float
        Tail ratio VV/VH; multiplies the VH signal.
    l1 : float, optional
        L1 correction factor.
    l2 : float, optional
        L2 correction factor.

    Returns
    -------
    np.ndarray
        Anisotropy values (NaN where invalid).
    """
    g = float(g_factor)
    if not np.isfinite(g) or g <= 0.0:
        return np.full_like(np.asarray(par, dtype=float), np.nan, dtype=float)
    p = np.asarray(par, dtype=float)
    s = np.asarray(perp, dtype=float)
    # Tail matching returns G = VV/VH, so G corrects the VH signal.
    corrected_perp = g * s
    num = p - corrected_perp
    den = (1.0 - 3.0 * float(l2)) * p + (2.0 - 3.0 * float(l1)) * corrected_perp
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.divide(
            num, den, out=np.full_like(num, np.nan), where=(np.isfinite(den) & (den != 0.0))
        )


def compute_r_infinity(
    time_axis: np.ndarray,
    r_t: np.ndarray,
    region_bounds: list[float] | tuple[float, float],
) -> float:
    """Compute the mean anisotropy over the specified region.

    Parameters
    ----------
    time_axis : np.ndarray
        Time or channel axis.
    r_t : np.ndarray
        Anisotropy curve.
    region_bounds : tuple or list of float
        [region_min, region_max] channel bounds.

    Returns
    -------
    float
        Average r_infinity value, or NaN if no valid points.
    """
    if r_t is None or len(r_t) == 0:
        return float("nan")
    lo, hi = sorted(region_bounds)
    left = int(np.argmin(np.abs(time_axis - lo)))
    right = int(np.argmin(np.abs(time_axis - hi)))
    if right <= left:
        right = min(len(r_t), left + 1)
    selection = r_t[left:right]
    selection = selection[np.isfinite(selection)]
    return float(np.mean(selection)) if len(selection) else float("nan")


def compute_background_levels(
    par_raw: np.ndarray,
    perp_raw: np.ndarray,
    time_axis: np.ndarray,
    shifted_time_axis: np.ndarray,
    bg_region_bounds: list[float] | tuple[float, float],
) -> tuple[float, float]:
    """Compute the mean background level of the VV and VH channels.

    Parameters
    ----------
    par_raw : np.ndarray
        Raw parallel (VV) intensities.
    perp_raw : np.ndarray
        Raw perpendicular (VH) intensities.
    time_axis : np.ndarray
        Time axis for the VV channel.
    shifted_time_axis : np.ndarray
        Time axis shifted for the VH channel.
    bg_region_bounds : tuple/list of float
        The [bg_min, bg_max] bounds.

    Returns
    -------
    tuple of float
        ``(bg_parallel_avg, bg_perpendicular_avg)``.
    """
    bg_min_time, bg_max_time = bg_region_bounds
    bg_min_idx_parallel = np.argmin(np.abs(time_axis - bg_min_time))
    bg_max_idx_parallel = np.argmin(np.abs(time_axis - bg_max_time))
    bg_min_idx_perp = np.argmin(np.abs(shifted_time_axis - bg_min_time))
    bg_max_idx_perp = np.argmin(np.abs(shifted_time_axis - bg_max_time))
    bg_parallel = par_raw[bg_min_idx_parallel:bg_max_idx_parallel]
    bg_perpendicular = perp_raw[bg_min_idx_perp:bg_max_idx_perp]
    bg_parallel_avg = float(np.mean(bg_parallel)) if bg_parallel.size else 0.0
    bg_perpendicular_avg = float(np.mean(bg_perpendicular)) if bg_perpendicular.size else 0.0
    return bg_parallel_avg, bg_perpendicular_avg


def _ratio_of_sums(parallel: np.ndarray, perpendicular: np.ndarray) -> float | None:
    """The G factor of a tail region: the ratio of its summed VV and VH counts.

    Not the mean of the per-bin ratios: where the tail approaches the background a bin's VH
    count is a few photons, its ratio scatters by a factor of several, and the mean of such
    ratios is biased high (a reference dye whose summed ratio is 1.6 averaged to 2.3).

    Parameters
    ----------
    parallel, perpendicular : np.ndarray
        The VV and VH counts of the tail region, background-subtracted where requested.

    Returns
    -------
    float or None
        ``sum(parallel) / sum(perpendicular)``; ``None`` when the VH sum is not positive.
    """
    den = float(np.sum(perpendicular))
    if not np.isfinite(den) or den <= 0:
        return None
    value = float(np.sum(parallel)) / den
    return value if np.isfinite(value) and value > 0 else None


def default_background_region(parallel, perpendicular) -> list[float]:
    """The channels before the decay rises: where the background is read unless a region is given.

    At most a tenth of the record, ending in front of the rise. A window at a fixed share of the
    record lies inside the decay wherever the pulse comes early. Without channels before the
    rise it is the twentieth of the record with the fewest counts.

    Parameters
    ----------
    parallel, perpendicular : array-like
        The two decays, channel by channel.

    Returns
    -------
    list of float
        First and last channel.
    """
    total = np.asarray(parallel, dtype=float) + np.asarray(perpendicular, dtype=float)
    peak = int(np.argmax(total))
    level = float(np.median(total[: max(1, peak // 2)]))
    signal = level + 5.0 * np.sqrt(level + 1.0) + 1e-3 * (total[peak] - level)
    before = np.flatnonzero(total[:peak] <= signal)
    end = 0.95 * float(before[-1]) - 2.0 if before.size else 0.0
    start = max(0.1 * end, end - total.size / 10.0)
    if end - start < 5.0:
        width = min(total.size, max(5, total.size // 20))
        start = float(np.argmin(np.convolve(total, np.ones(width), mode="valid")))
        end = start + width - 1.0
    return [float(int(start)), float(int(end))]


def calculate_g_factor_core(
    parallel_data: list[float] | np.ndarray,
    perpendicular_data: list[float] | np.ndarray,
    region_bounds: list[float] | tuple[float, float],
    decay_shift: float = 0.0,
    use_bg: bool = False,
    bg_region_bounds: list[float] | tuple[float, float] | None = None,
    flip: bool = False,
) -> dict:
    """Calculate G-factor based on tail matching for VV/VH decays.

    Parameters
    ----------
    parallel_data : list of float or np.ndarray
        Parallel (VV) decay curve.
    perpendicular_data : list of float or np.ndarray
        Perpendicular (VH) decay curve.
    region_bounds : list or tuple of float
        The tail-matching [min_time, max_time] bounds.
    decay_shift : float, optional
        The time shift applied to perpendicular trace.
    use_bg : bool, optional
        Whether background correction is enabled.
    bg_region_bounds : list or tuple of float, optional
        The background subtraction [min_time, max_time] bounds.
    flip : bool, optional
        Whether to swap parallel and perpendicular arrays.

    Returns
    -------
    dict
        Dictionary containing calculated G-factors, stddevs, background averages, etc.
    """
    logger.debug(
        "calculate_g_factor_core: region_bounds=%s, decay_shift=%f, use_bg=%s, bg_region_bounds=%s, flip=%s",
        region_bounds,
        decay_shift,
        use_bg,
        bg_region_bounds,
        flip,
    )
    if flip:
        parallel_data, perpendicular_data = perpendicular_data, parallel_data

    n = min(len(parallel_data), len(perpendicular_data))
    par_full = np.asarray(parallel_data[:n], dtype=float)
    perp_full = np.asarray(perpendicular_data[:n], dtype=float)
    time_axis = np.arange(n, dtype=float)

    # Get region bounds for tail matching
    min_time, max_time = region_bounds

    # Find indices corresponding to the region for parallel data
    min_idx_parallel = int(np.argmin(np.abs(time_axis - min_time)))
    max_idx_parallel = int(np.argmin(np.abs(time_axis - max_time)))
    if max_idx_parallel < min_idx_parallel:
        min_idx_parallel, max_idx_parallel = max_idx_parallel, min_idx_parallel
    if max_idx_parallel == min_idx_parallel:
        max_idx_parallel = min(n, min_idx_parallel + 1)

    # Create shifted time axis for perpendicular data
    shifted_time_axis = time_axis + decay_shift

    # Find indices corresponding to the region for perpendicular data (accounting for shift)
    min_idx_perp = int(np.argmin(np.abs(shifted_time_axis - min_time)))
    max_idx_perp = int(np.argmin(np.abs(shifted_time_axis - max_time)))
    if max_idx_perp < min_idx_perp:
        min_idx_perp, max_idx_perp = max_idx_perp, min_idx_perp
    if max_idx_perp == min_idx_perp:
        max_idx_perp = min(n, min_idx_perp + 1)

    # Extract data in the region
    parallel_region = par_full[min_idx_parallel:max_idx_parallel]
    perpendicular_region = perp_full[min_idx_perp:max_idx_perp]
    time_region = time_axis[min_idx_parallel:max_idx_parallel]

    # If the shifted indices result in different array lengths, interpolate to match
    if len(parallel_region) != len(perpendicular_region):
        src_t = shifted_time_axis[min_idx_perp:max_idx_perp]
        if len(src_t) >= 2:
            perpendicular_region = np.interp(
                time_region,
                src_t,
                perpendicular_region,
                left=perpendicular_region[0],
                right=perpendicular_region[-1],
            )
        else:
            perpendicular_region = np.resize(perpendicular_region, len(parallel_region))

    # Calculate uncorrected g-factor
    with np.errstate(divide="ignore", invalid="ignore"):
        g_factors_uncorrected = np.divide(
            parallel_region,
            perpendicular_region,
            out=np.full_like(parallel_region, np.nan, dtype=float),
            where=(np.isfinite(perpendicular_region) & (perpendicular_region != 0)),
        )
    valid_indices_uncorrected = (
        ~np.isnan(g_factors_uncorrected)
        & ~np.isinf(g_factors_uncorrected)
        & (g_factors_uncorrected > 0)
    )
    valid_g_factors_uncorrected = g_factors_uncorrected[valid_indices_uncorrected]

    if len(valid_g_factors_uncorrected) > 0:
        g_factor_uncorrected = _ratio_of_sums(parallel_region, perpendicular_region)
        g_factor_stddev_uncorrected = float(np.std(valid_g_factors_uncorrected))
    else:
        g_factor_uncorrected = None
        g_factor_stddev_uncorrected = None

    logger.debug(
        "calculate_g_factor_core: uncorrected G-factor=%s (stddev=%s, valid points=%d/%d)",
        g_factor_uncorrected,
        g_factor_stddev_uncorrected,
        len(valid_g_factors_uncorrected),
        len(parallel_region),
    )

    bg_parallel_avg = 0.0
    bg_perpendicular_avg = 0.0
    g_factor_corrected = None
    g_factor_stddev_corrected = None

    if use_bg and bg_region_bounds is not None:
        bg_min_time, bg_max_time = bg_region_bounds
        bg_min_idx = int(np.argmin(np.abs(time_axis - bg_min_time)))
        bg_max_idx = int(np.argmin(np.abs(time_axis - bg_max_time)))
        if bg_max_idx < bg_min_idx:
            bg_min_idx, bg_max_idx = bg_max_idx, bg_min_idx
        if bg_max_idx == bg_min_idx:
            bg_max_idx = min(n, bg_min_idx + 1)

        bg_min_idx_perp = int(np.argmin(np.abs(shifted_time_axis - bg_min_time)))
        bg_max_idx_perp = int(np.argmin(np.abs(shifted_time_axis - bg_max_time)))
        if bg_max_idx_perp < bg_min_idx_perp:
            bg_min_idx_perp, bg_max_idx_perp = bg_max_idx_perp, bg_min_idx_perp
        if bg_max_idx_perp == bg_min_idx_perp:
            bg_max_idx_perp = min(n, bg_min_idx_perp + 1)

        bg_parallel = par_full[bg_min_idx:bg_max_idx]
        bg_perpendicular = perp_full[bg_min_idx_perp:bg_max_idx_perp]

        bg_parallel_avg = float(np.mean(bg_parallel)) if bg_parallel.size else 0.0
        bg_perpendicular_avg = float(np.mean(bg_perpendicular)) if bg_perpendicular.size else 0.0

        parallel_region_corrected = np.maximum(parallel_region - bg_parallel_avg, 0.0)
        perpendicular_region_corrected = np.maximum(
            perpendicular_region - bg_perpendicular_avg, 0.0
        )

        with np.errstate(divide="ignore", invalid="ignore"):
            g_factors_corrected = np.divide(
                parallel_region_corrected,
                perpendicular_region_corrected,
                out=np.full_like(parallel_region_corrected, np.nan, dtype=float),
                where=(
                    np.isfinite(perpendicular_region_corrected)
                    & (perpendicular_region_corrected != 0)
                ),
            )

        valid_indices_corrected = (
            ~np.isnan(g_factors_corrected)
            & ~np.isinf(g_factors_corrected)
            & (g_factors_corrected > 0)
        )
        valid_g_factors_corrected = g_factors_corrected[valid_indices_corrected]

        if len(valid_g_factors_corrected) > 0:
            # the unclipped background-subtracted counts: clipping the noisy tail bins at zero
            # biases the sums up, and the bins that went negative count as much as the others
            g_factor_corrected = _ratio_of_sums(
                parallel_region - bg_parallel_avg, perpendicular_region - bg_perpendicular_avg
            )
            g_factor_stddev_corrected = float(np.std(valid_g_factors_corrected))

        logger.debug(
            "calculate_g_factor_core: bg_parallel_avg=%f, bg_perpendicular_avg=%f",
            bg_parallel_avg,
            bg_perpendicular_avg,
        )
        logger.debug(
            "calculate_g_factor_core: corrected G-factor=%s (stddev=%s, valid points=%d/%d)",
            g_factor_corrected,
            g_factor_stddev_corrected,
            len(valid_g_factors_corrected),
            len(parallel_region),
        )

    # Counting statistics of the two sums and of the subtracted background levels
    n_tail = len(parallel_region)
    subtract = use_bg and g_factor_corrected is not None
    relative_variance = 0.0
    for counts, level, level_bins in (
        (parallel_region, bg_parallel_avg, bg_parallel.size if subtract else 1),
        (perpendicular_region, bg_perpendicular_avg, bg_perpendicular.size if subtract else 1),
    ):
        net = float(np.sum(counts)) - (n_tail * level if subtract else 0.0)
        variance = float(np.sum(counts))
        if subtract:
            variance += n_tail**2 * level / max(level_bins, 1)
        relative_variance += variance / net**2 if net > 0 else np.inf

    # Determine final g-factor
    g_factor: float | None
    if use_bg and g_factor_corrected is not None:
        g_factor = g_factor_corrected
    else:
        g_factor = g_factor_uncorrected

    logger.info("calculate_g_factor_core: final G-factor calculated: %s", g_factor)

    return {
        "g_factor": g_factor,
        "g_factor_sem": g_factor * float(np.sqrt(relative_variance)) if g_factor else None,
        "g_factor_uncorrected": g_factor_uncorrected,
        "g_factor_stddev_uncorrected": g_factor_stddev_uncorrected,
        "g_factor_corrected": g_factor_corrected,
        "g_factor_stddev_corrected": g_factor_stddev_corrected,
        "bg_parallel_avg": bg_parallel_avg,
        "bg_perpendicular_avg": bg_perpendicular_avg,
    }


def perrin_steady_state_anisotropy(tau_ns: float, rho_ns: float, r0: float = 0.38) -> float:
    """Perrin steady-state anisotropy for a sphere with rotational correlation time ``rho``.

    Parameters
    ----------
    tau_ns : float
        Fluorescence lifetime in nanoseconds.
    rho_ns : float
        Rotational correlation time in nanoseconds.
    r0 : float, optional
        Fundamental anisotropy (default 0.38).

    Returns
    -------
    float
        Steady-state anisotropy, or NaN if ``rho`` is non-positive.
    """
    tau = float(tau_ns)
    rho = float(rho_ns)
    if rho <= 0.0:
        return np.nan
    return float(r0 / (1.0 + tau / rho))


def estimate_lifetime_first_moment(time_axis: np.ndarray, intensity: np.ndarray) -> float:
    """Estimate the fluorescence lifetime from the first moment of the decay after its maximum.

    Behind a short pulse a decay is exponential, so its mean time after any channel is the
    lifetime. It is counted from the maximum, which leaves out the delay of the pulse in the
    window, and corrected for the end of the window: over a length ``T`` the mean of an
    exponential is ``tau - T / (exp(T / tau) - 1)``.

    Parameters
    ----------
    time_axis : array-like
        Channel time axis.
    intensity : array-like
        Background-corrected intensity aligned with ``time_axis`` (negative noise included:
        clipping it at zero would add a tail).

    Returns
    -------
    float
        Lifetime in the units of ``time_axis``, or NaN when the signal does not decay.
    """
    t = np.asarray(time_axis, dtype=float)
    i = np.asarray(intensity, dtype=float)
    valid = np.isfinite(t) & np.isfinite(i)
    t, i = t[valid], i[valid]
    if t.size == 0 or i.max() <= 0.0:
        return np.nan
    start = int(np.argmax(i))
    t, i = t[start:] - t[start], i[start:]
    total = float(np.sum(i))
    if total <= 0.0:
        return np.nan
    mean = float(np.sum(t * i) / total)
    window = float(t[-1])
    if not 0.0 < mean < 0.5 * window:
        return np.nan
    tau = mean
    for _ in range(200):
        tau = mean + window / np.expm1(min(window / tau, 700.0))
    return float(tau)


def solve_linked_l_from_steady_state(
    sp: float, ss: float, g_factor: float, r_target: float
) -> float:
    """Solve for the linked l1=l2 mixing parameter from a target steady-state r.

    Parameters
    ----------
    sp : float
        Sum of VV channel counts (background corrected).
    ss : float
        Sum of VH channel counts (background corrected).
    g_factor : float
        Detector tail ratio VV/VH.
    r_target : float
        Target steady-state anisotropy (e.g. from Perrin).

    Returns
    -------
    float
        Estimated l1=l2, or NaN on degenerate input.
    """
    sp = float(sp)
    ss = float(ss)
    g = float(g_factor)
    r = float(r_target)
    if not np.isfinite(sp) or not np.isfinite(ss) or not np.isfinite(g) or not np.isfinite(r):
        return np.nan
    if abs(r) < 1e-15:
        if abs(sp - g * ss) < 1e-15:
            return 0.0
        return np.nan
    den_ss = sp + g * ss
    if abs(den_ss) < 1e-15:
        return np.nan
    d = sp + 2.0 * g * ss
    num_val = sp - g * ss
    val = d - num_val / r
    return float(val / (3.0 * den_ss))


def solve_mixing_factors(
    sums: np.ndarray, r_expected: np.ndarray, g_factor: float, separate: bool
) -> tuple[float, float]:
    """Solve l1 and l2 from the summed counts of references with known anisotropy.

    Every reference gives one equation, ``l1 g S_VH + l2 S_VV = (S_VV + 2 g S_VH -
    (S_VV - g S_VH) / r) / 3``.

    Parameters
    ----------
    sums : numpy.ndarray
        Background-corrected ``(S_VV, S_VH)`` per reference, shape ``(n, 2)``.
    r_expected : numpy.ndarray
        Steady-state anisotropy of each reference.
    g_factor : float
        Detector tail ratio VV/VH.
    separate : bool
        Solve l1 and l2 by least squares (at least two references); else set them equal and
        average the physical estimates (0 to 0.5) of the references.

    Returns
    -------
    tuple of float
        ``(l1, l2)``.
    """
    if separate:
        weighted = np.array([[g_factor * ss, sp] for sp, ss in sums])
        right = [
            (sp + 2.0 * g_factor * ss - (sp - g_factor * ss) / r) / 3.0
            for (sp, ss), r in zip(sums, r_expected)
        ]
        norm = weighted.sum(axis=1)
        l1, l2 = np.linalg.lstsq(weighted / norm[:, None], right / norm, rcond=None)[0]
        return float(l1), float(l2)
    estimates = [
        solve_linked_l_from_steady_state(sp, ss, g_factor, r)
        for (sp, ss), r in zip(sums, r_expected)
    ]
    physical = [value for value in estimates if np.isfinite(value) and 0 <= value <= 0.5]
    linked = float(np.mean(physical)) if physical else estimates[0]
    return linked, linked


def mixing_factor_errors(
    sums: np.ndarray,
    variances: np.ndarray,
    r_expected: np.ndarray,
    g_factor: float,
    g_error: float,
    separate: bool,
) -> tuple[float, float]:
    """Standard errors of :func:`solve_mixing_factors` from the counts and the error of G.

    The error of G is common to all references and usually the larger part. Errors of the
    expected anisotropies (lifetime, rotation time, r0) are not included.

    Parameters
    ----------
    sums, r_expected, g_factor, separate
        As for :func:`solve_mixing_factors`.
    variances : numpy.ndarray
        Variances of ``sums``, same shape.
    g_error : float
        Standard error of ``g_factor``.

    Returns
    -------
    tuple of float
        Standard errors of ``(l1, l2)``.
    """
    sums = np.asarray(sums, dtype=float)
    total = np.zeros(2)
    for index in np.ndindex(sums.shape):
        step = float(np.sqrt(variances[index]))
        shifted = [sums.copy(), sums.copy()]
        shifted[0][index] += step
        shifted[1][index] -= step
        up, down = (solve_mixing_factors(x, r_expected, g_factor, separate) for x in shifted)
        total += ((np.array(up) - np.array(down)) / 2.0) ** 2
    up, down = (
        solve_mixing_factors(sums, r_expected, g_factor + sign * g_error, separate)
        for sign in (1.0, -1.0)
    )
    total += ((np.array(up) - np.array(down)) / 2.0) ** 2
    return float(np.sqrt(total[0])), float(np.sqrt(total[1]))


def compute_steady_state_anisotropy(
    sp: float,
    ss: float,
    g_factor: float,
    l1: float = 0.0,
    l2: float = 0.0,
) -> float:
    """Compute steady-state anisotropy r_SS from integrated channel intensities.

    Parameters
    ----------
    sp : float
        Sum of VV channel counts (background corrected).
    ss : float
        Sum of VH channel counts (background corrected and time-shifted).
    g_factor : float
        Detector sensitivity ratio VV/VH.
    l1 : float, optional
        Polarization mixing factor l1 (default 0.0).
    l2 : float, optional
        Polarization mixing factor l2 (default 0.0).

    Returns
    -------
    float
        Steady-state anisotropy r_SS, or NaN on degenerate input.
    """
    sp = float(sp)
    ss = float(ss)
    g = float(g_factor)
    l1 = float(l1)
    l2 = float(l2)
    if not np.isfinite(sp) or not np.isfinite(ss) or not np.isfinite(g) or g <= 0.0:
        return float("nan")
    num = sp - g * ss
    den = (1.0 - 3.0 * l2) * sp + (2.0 - 3.0 * l1) * g * ss
    if not np.isfinite(den) or abs(den) < 1e-15:
        return float("nan")
    return float(num / den)
