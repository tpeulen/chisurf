from __future__ import annotations

from typing import overload

import numpy as np

import chisurf.core.math.datatools
from chisurf import typing


def rate_constant_to_lifetime(rate_constant: float, lifetime: float):
    """

    Parameters
    ----------
    rate_constant : float
    lifetime : float

    Returns
    -------

    """
    return 1.0 / (1.0 / lifetime + rate_constant)


def fretrate_to_distance(fretrate, forster_radius, tau0, kappa2=2.0 / 3.0):
    """Calculates the distance given a FRET-rate

    :param fretrate: FRET-rate
    :param forster_radius: Forster radius
    :param tau0: lifetime of the donor
    :param kappa2: orientation factor
    :return:
    """
    return forster_radius * (fretrate * tau0 / kappa2 * 2.0 / 3.0) ** (-1.0 / 6)


def species_averaged_lifetime(
    fluorescence, normalize: bool = True, is_lifetime_spectrum: bool = True
) -> float:
    """
    Calculates the species averaged lifetime given a lifetime spectrum

    :param fluorescence: either a inter-leaved lifetime-spectrum (if is_lifetime_spectrum is True) or a
        fluorescence decay (times, fluorescence intensity)
    :param normalize:
    :param is_lifetime_spectrum:
    :return:
    """
    if is_lifetime_spectrum:
        x, t = chisurf.core.math.datatools.interleaved_to_two_columns(fluorescence)
        if normalize:
            xs = x.sum()
            if xs > 0:
                x /= xs
            else:
                return float("NAN")
        tau_x = np.dot(x, t)
        return float(tau_x)
    else:
        time_axis = fluorescence[0]
        intensity = fluorescence[1]

        dt = time_axis[1] - time_axis[0]
        imax = np.max(intensity)
        if imax == 0:
            return float("NAN")
        i2 = intensity / imax
        return np.sum(i2) * dt


def fret_efficiency_from_spectra(fret_lifetime_spectrum, donor_lifetime_spectrum) -> float:
    """The FRET efficiency ``1 - <tau>x(DA) / <tau>x(D0)`` of two lifetime spectra.

    The contrast of the species-averaged lifetimes, which is what ChiSurf's FRET
    models report as ``fret_efficiency``. IMP.bff's model descriptions name this
    function as a ``statistic``.
    """
    donor = species_averaged_lifetime(donor_lifetime_spectrum)
    if not donor > 0.0:
        return float("nan")
    return 1.0 - species_averaged_lifetime(fret_lifetime_spectrum) / donor


def fluorescence_averaged_lifetime(
    fluorescence,
    taux: float | None = None,
    normalize: bool = True,
    is_lifetime_spectrum: bool = True,
) -> float:
    """

    :param fluorescence: interleaved lifetime spectrum
    :param taux: float
        The species averaged lifetime. If this value is not provided it is calculated based
        on th lifetime spectrum
    :return:
    """
    if is_lifetime_spectrum:
        taux = species_averaged_lifetime(fluorescence) if taux is None else taux
        if taux == 0:
            return float("NAN")
        x, t = chisurf.core.math.datatools.interleaved_to_two_columns(fluorescence)
        if normalize:
            xs = x.sum()
            if xs > 0:
                x /= xs
            else:
                return float("NAN")
        tau_f = np.dot(x, t**2) / taux
        return tau_f
    else:
        time_axis = fluorescence[0]
        intensity = fluorescence[1]
        isum = np.sum(intensity)
        if isum == 0:
            return 0.0
        return np.sum(intensity * time_axis) / isum


@overload
def distance_to_fret_rate_constant(
    r: float, forster_radius: float, tau0: float, kappa2: float = ...
) -> float: ...


@overload
def distance_to_fret_rate_constant(
    r: np.ndarray,
    forster_radius: float | np.ndarray,
    tau0: float | np.ndarray,
    kappa2: float | np.ndarray = ...,
) -> np.ndarray: ...


@overload
def distance_to_fret_rate_constant(
    r: float,
    forster_radius: float | np.ndarray,
    tau0: float | np.ndarray,
    kappa2: np.ndarray,
) -> np.ndarray: ...


def distance_to_fret_rate_constant(
    r: float | np.ndarray,
    forster_radius: float | np.ndarray,
    tau0: float | np.ndarray,
    kappa2: float | np.ndarray = 2.0 / 3.0,
) -> float | np.ndarray:
    """Compute FRET rate constant for distances

    Parameters
    ----------
    r : array-like
        donor-acceptor distance
    forster_radius : float
        Forster-radius
    tau0 : float
        Fluorescence lifetime of the donor that corresponds to the fluorescence
        quantum yield of the donor used in the calculation of the Forster radius
        provided by the parameter `forster_radius`.
    kappa2 : float
        Orientation factor (default is 2/3)

    Returns
    -------
    FRET rate constants

    """
    return 3.0 / 2.0 * kappa2 * 1.0 / tau0 * (forster_radius / r) ** 6.0


def kappa2_to_distance_ratio(k2_amp: np.ndarray, k2_val: np.ndarray, n_bins: int = 32) -> tuple:
    """Transform a κ² distribution to an R_app/R_DA distance-ratio distribution.

    The relationship is R_app/R_DA = (⟨κ²⟩/κ²)^(1/6): lower κ² gives a
    larger apparent distance, higher κ² a smaller one. ``IMP.bff``'s
    ``kappa2_distance_ratio_transform`` applies the change of variable with
    its Jacobian, resamples onto a uniform axis by linear interpolation, and
    returns one flat buffer -- the axis (``n_bins``), the interpolated
    weights (``n_bins``), then ⟨κ²⟩ as a trailing value.

    Parameters
    ----------
    k2_amp : array-like
        Amplitudes/weights of the κ² distribution (must be non-negative).
    k2_val : array-like
        κ² values (must be strictly positive).
    n_bins : int
        Number of bins for the output linear axis (default 32).

    Returns
    -------
    tuple of (r_ratio, weights, k2_mean)
        r_ratio : array
            R_app/R_DA linearly spaced ratio bin centers.
        weights : array
            Interpolated weights on the linear axis.
        k2_mean : float
            Mean κ² value ⟨κ²⟩.

    Raises
    ------
    ValueError
        If inputs are invalid (e.g. κ² ≤ 0 or mismatched shapes).
    """
    from IMP.bff import kappa2_distance_ratio_transform as _f

    k2_amp = np.asarray(k2_amp, dtype=np.float64)
    k2_val = np.asarray(k2_val, dtype=np.float64)
    buf = np.asarray(_f(k2_amp, k2_val, n_bins), dtype=np.float64)
    r_ratio = buf[:n_bins]
    weights = buf[n_bins : 2 * n_bins]
    k2_mean = float(buf[2 * n_bins])
    return r_ratio, weights, k2_mean


def _fast_convolve_loop(r_da, amp_r_da, r_ratio, weights_ratio, r_edges):
    """Accumulate shifted distance histograms weighted by a ratio distribution.

    Every ``(r_da, r_ratio)`` pair contributes its product to a bin of
    ``r_edges``, weighted by the product of the two amplitudes.

    Parameters
    ----------
    r_da : numpy.ndarray
        Donor-acceptor distances.
    amp_r_da : numpy.ndarray
        Amplitude of each distance.
    r_ratio : numpy.ndarray
        ``R_app / R_DA`` ratio values.
    weights_ratio : numpy.ndarray
        Weight of each ratio; non-positive weights contribute nothing.
    r_edges : numpy.ndarray
        Bin edges of the output histogram.

    Returns
    -------
    numpy.ndarray
        Weighted histogram over ``r_edges``, of length ``len(r_edges) - 1``.

    Notes
    -----
    The bins are **right-closed** -- a value equal to an interior edge falls in
    the bin below it, and a value equal to ``r_edges[0]`` falls outside the
    histogram entirely. That is ``searchsorted(...) - 1``, not
    :func:`numpy.histogram`, whose bins are left-closed; the two disagree
    exactly at the edges, and the smallest product here *is* ``r_edges[0]`` by
    construction, so the difference is reachable rather than theoretical.
    """
    n_bins = len(r_edges) - 1
    contributing = weights_ratio > 0
    if not contributing.any():
        return np.zeros(n_bins)

    shifted = r_da[:, None] * r_ratio[None, contributing]
    amplitude = amp_r_da[:, None] * weights_ratio[None, contributing]

    index = np.searchsorted(r_edges, shifted) - 1
    inside = (shifted >= r_edges[0]) & (shifted <= r_edges[-1]) & (index >= 0) & (index < n_bins)
    return np.bincount(index[inside], weights=amplitude[inside], minlength=n_bins).astype(float)


def convolve_distance_with_k2_ratio(
    r_da: np.ndarray,
    amp_r_da: np.ndarray,
    r_ratio: np.ndarray,
    weights_ratio: np.ndarray,
    n_bins: int = 256,
    use_fast: bool = True,
) -> tuple:
    """Convolve a distance distribution with a κ² ratio distribution.

    Computes R_app = R_DA x (R_app/R_DA) via multiplicative convolution.

    This is data reduction over ChiSurf-owned distance/amplitude arrays, not
    a structure- or spectroscopy-model computation, so unlike
    :func:`kappa2_to_distance_ratio` it stays here rather than in
    ``IMP.bff``: :func:`_fast_convolve_loop`, right above, is the kernel.
    ``kappa2_to_distance_ratio`` supplies ``r_ratio``/``weights_ratio``.

    Parameters
    ----------
    r_da : array
        R_DA distance values.
    amp_r_da : array
        Amplitudes/weights for the R_DA distribution.
    r_ratio : array
        R_app/R_DA ratio values.
    weights_ratio : array
        Weights for the ratio distribution.
    n_bins : int
        Number of bins for the output histogram.
    use_fast : bool
        Use the binned loop (:func:`_fast_convolve_loop`) rather than the
        exact outer product; only relevant once there are enough points for
        the outer product to be the slower path.

    Returns
    -------
    tuple of (r_app, amp_app)
        r_app : array
            Apparent distance values (non-empty bin centers only).
        amp_app : array
            Amplitudes for the apparent distance distribution.
    """
    r_da = np.asarray(r_da, dtype=np.float64)
    amp_r_da = np.asarray(amp_r_da, dtype=np.float64)
    r_ratio = np.asarray(r_ratio, dtype=np.float64)
    weights_ratio = np.asarray(weights_ratio, dtype=np.float64)

    if use_fast and len(r_da) * len(r_ratio) > 1000:
        r_min = np.min(r_da) * np.min(r_ratio)
        r_max = np.max(r_da) * np.max(r_ratio)
        r_edges = np.linspace(r_min, r_max, n_bins + 1)

        r_app_hist = _fast_convolve_loop(r_da, amp_r_da, r_ratio, weights_ratio, r_edges)
        r_app_centers = 0.5 * (r_edges[:-1] + r_edges[1:])
    else:
        # Outer product approach -- exact but slower.
        r_app_2d = r_da[:, None] * r_ratio[None, :]
        amp_2d = amp_r_da[:, None] * weights_ratio[None, :]

        r_app_hist, r_app_edges = np.histogram(
            r_app_2d.ravel(), bins=n_bins, weights=amp_2d.ravel()
        )
        r_app_centers = 0.5 * (r_app_edges[:-1] + r_app_edges[1:])

    mask = r_app_hist > 1e-10 * np.max(r_app_hist) if np.max(r_app_hist) > 0 else r_app_hist > 0
    return r_app_centers[mask], r_app_hist[mask]


@overload
def distance_to_fret_efficiency(distance: float, forster_radius: float) -> float: ...


@overload
def distance_to_fret_efficiency(
    distance: np.ndarray, forster_radius: float | np.ndarray
) -> np.ndarray: ...


def distance_to_fret_efficiency(
    distance: float | np.ndarray, forster_radius: float | np.ndarray
) -> float | np.ndarray:
    """

    .. math::

        E = 1.0 / (1.0 + (R_{DA} / R_0)^6)

    :param distance: DA-distance
    :param forster_radius: Forster-radius
    :return:
    """
    return 1.0 / (1.0 + (distance / forster_radius) ** 6)


def lifetime_to_fret_efficiency(tau: float, tau0: float) -> float:
    """

    .. math::

        E = 1 - tau / tau_0

    :param tau: fluorescence lifetime in the presence of FRET
    :param tau0: fluorescence lifetime in the absence of FRET
    :return:
    """
    return 1 - tau / tau0


def fret_efficiency_to_distance(
    fret_efficiency: float | np.ndarray, forster_radius: float
) -> float | np.ndarray:
    """
    Converts the transfer-efficiency to a distance

    .. math::

        R_{DA} = R_0 (1 / E - 1)^{1/6}

    :param fret_efficiency: Transfer-efficency
    :param forster_radius: Forster-radius
    :return:
    """
    return (1 / fret_efficiency - 1) ** (1.0 / 6.0) * forster_radius


def fret_efficiency_to_lifetime(fret_efficiency: float, tau0: float) -> float:
    """

    .. math::

        tau_{DA} = (1 - E) * tau_0

    :param fret_efficiency:
    :param tau0:
    :return:
    """
    return (1 - fret_efficiency) * tau0


def calc_decay_matrix(
    times: np.ndarray,
    tau_min: float = 0.01,
    tau_max: float = 200.0,
    n_steps: int = 200,
    space: str = "lin",
):
    """
    Calculates a fluorescence model_decay matrix converting probabilities of lifetimes to a time-resolved
    fluorescence intensity

    :param t:
    :param tau_min:
    :param tau_max:
    :param n_steps:
    :param space:

    Examples
    --------

    >>> times = np.arange(0, 20, 0.0141)
    >>> m, r_da = calc_decay_matrix(times)

    Now plot the model_decay matrix

    >>> import pylab as p  # doctest: +SKIP
    >>> p.imshow(m)  # doctest: +SKIP
    >>> p.show()  # doctest: +SKIP
    """
    if space == "lin":
        taus = np.linspace(tau_min, tau_max, n_steps)
    else:  # elif space == 'log':
        lmin = np.log10(tau_min)
        lmax = np.log10(tau_max)
        taus = np.logspace(lmin, lmax, n_steps)
    rates = 1.0 / taus
    m = np.outer(rates, times)
    M = np.nan_to_num(np.exp(-m))
    return M, taus


def distribution2rates(
    distribution,
    tau0: float,
    kappa2: float = 0.66667,
    forster_radius: float = 50.0,
    remove_negative: bool = False,
    use_fast: bool = True,
    k2_transform_cache: tuple | None = None,
):
    """
    Gets distribution in form: (1,2,3)
    0: number of distribution
    1: amplitude
    2: distance

    Returns:
    0: number of dist
    1: amplitude
    2: rate

    :param distribution:
    :param tau0:
    :param kappa2: an interleaved list of orientation factors (orientation factor spectrum)
    :param forster_radius:
    :param use_fast: Use fast loop-based convolution for static kappa2 distributions (faster for large distributions)
    """
    n_dist, n_ampl, n_points = distribution.shape
    rate_dist = np.copy(distribution)
    if remove_negative:
        rate_dist = np.maximum(rate_dist, 0)

    k2_array = np.atleast_1d(kappa2)

    # Static orientation spectrum provided as interleaved (amp, k2, ...)
    if k2_array.ndim == 1 and k2_array.size > 2:
        k2 = k2_array.reshape((-1, 2))
        k2_amp = k2[:, 0]
        k2_val = k2[:, 1]

        amp_r = rate_dist[:, 0, :].reshape(-1)
        dist = rate_dist[:, 1, :].reshape(-1)

        # Fast loop-based convolution: convolve distance distribution with kappa2 distribution
        # to get apparent distance distribution, then convert to rates
        if use_fast and len(k2_val) * len(dist) > 100:
            # Use cached transformation if provided, otherwise compute it
            n_k2_bins = 256
            if k2_transform_cache is not None:
                r_ratio, k2_weights, k2_mean = k2_transform_cache
            else:
                r_ratio, k2_weights, k2_mean = kappa2_to_distance_ratio(
                    k2_amp, k2_val, n_bins=n_k2_bins
                )

            # Use shared convolution function
            r_app, amplitudes = convolve_distance_with_k2_ratio(
                dist, amp_r, r_ratio, k2_weights, n_bins=512, use_fast=True
            )

            # Normalize amplitudes
            if np.sum(amplitudes) > 0:
                amplitudes = amplitudes / np.sum(amplitudes)

            # Convert apparent distances to FRET rates using mean kappa2
            rates = distance_to_fret_rate_constant(r_app, forster_radius, tau0, k2_mean)

        else:
            # Original outer product method for small distributions
            rates_2d = k2_val[:, None] * distance_to_fret_rate_constant(
                dist[None, :], forster_radius, tau0, 1.0
            )
            amps_2d = k2_amp[:, None] * amp_r[None, :]
            amplitudes = amps_2d.ravel()
            rates = rates_2d.ravel()

        c = np.empty((1, 2, amplitudes.size), dtype=np.float64)
        c[0, 0, :] = amplitudes
        c[0, 1, :] = rates
        return c

    # Scalar kappa2: compute all rates in one vectorized, compiled operation
    rate_dist[:, 1, :] = distance_to_fret_rate_constant(
        rate_dist[:, 1, :],
        forster_radius,
        tau0,
        float(kappa2),
    )
    return rate_dist
    #
    # k2 = kappa2.reshape((len(kappa2)/2, 2))
    # k2_amp = k2[:, 0]
    # k2_val = k2[:, 1]
    # rate_const = np.outer(k2_val, rate_dist[:, 0]).flatten()
    # amplitudes = np.outer(k2_amp, rate_dist[:, 1]).flatten()
    #
    # c = np.empty((1, 2, rate_const.size), dtype=rate_const.dtype)
    # c[:, 0] = amplitudes
    # c[:, 1] = rate_const
    # print("c-shape")
    # print(c.shape)
    # return c


def gaussian2rates(
    means: typing.List[float],
    sigmas: typing.List[float],
    amplitudes: typing.List[float],
    tau0: float = 4.0,
    kappa2: float = 0.667,
    R0: float = 52.0,
    n_points: int = 64,
    m_sigma: float = 1.5,
    interleaved: bool = True,
):
    """
    Calculate distribution of FRET-rates given a list of normal/Gaussian distributed
    distances.

    :param means:
    :param sigmas:
    :param amplitudes:
    :param tau0:
    :param kappa2:
    :param R0:
    :param n_points:
    :param m_sigma:
    :param interleaved:
    :return:

    :return: either an interleaved rate-spectrum, or a 2D-array stack

    Examples
    --------

    This generates an interleaved array here it follows the *rule*:
    amplitude, rate, amplitude, rate, ...

    >>> gaussian2rates([50], [8.0], [1.0], interleaved=True, n_points=8)
    array([0.06060222, 1.64238732, 0.10514622, 0.97808684, 0.1518205 ,
           0.60699836, 0.18243106, 0.39018018, 0.18243106, 0.25853181,
           0.1518205 , 0.17589017, 0.10514622, 0.12247918, 0.06060222,
           0.08706168])

    If *interleaved* is False a 2D-numpy array is returned. The first dimension corresponds
    to the amplitudes the second to the rates.

    >>> gaussian2rates([50], [8.0], [1.0], interleaved=False, n_points=8)
    array([[0.06060222, 1.64238732],
           [0.10514622, 0.97808684],
           [0.1518205 , 0.60699836],
           [0.18243106, 0.39018018],
           [0.18243106, 0.25853181],
           [0.1518205 , 0.17589017],
           [0.10514622, 0.12247918],
           [0.06060222, 0.08706168]])
    """
    mu = np.array(means, dtype=np.float64)
    sd = np.array(sigmas, dtype=np.float64)
    amp = np.array(amplitudes, dtype=np.float64)
    n_gauss = mu.shape[0]

    rates = np.empty((n_gauss, n_points), dtype=np.float64)
    p = np.empty_like(rates)

    for i in range(n_gauss):
        g_min = max(1e-9, mu[i] - m_sigma * sd[i])
        g_max = mu[i] + m_sigma * sd[i]
        bins = np.linspace(g_min, g_max, n_points)
        p[i] = np.exp(-((bins - mu[i]) ** 2) / (2 * sd[i] ** 2))
        p[i] /= np.sum(p[i])
        p[i] *= amp[i]
        # The caller's kappa2; a hard-coded 0.66667 used to override it.
        rates[i] = distance_to_fret_rate_constant(bins, R0, tau0, kappa2)
    ls = rates.ravel()
    ps = p.ravel()

    if interleaved:
        return np.dstack((ps, ls)).ravel()
    else:
        return np.dstack((ps, ls))[0]


def rates2lifetimes(
    fret_rate_spectrum: np.ndarray, donor_rate_spectrum: np.ndarray, x_donly: float = 0.0
):
    """Converts an interleaved rate spectrum to an interleaved lifetime spectrum
    given an interleaved donor spectrum and the fraction of donor-only

    :param fret_rate_spectrum: numpy-array
    :param donor_rate_spectrum: numpy-array
    :param x_donly: float

    """
    rate_spectrum = chisurf.core.math.datatools.ere2(fret_rate_spectrum, donor_rate_spectrum)
    scaled_fret = chisurf.core.math.datatools.e1tn(rate_spectrum, 1.0 - x_donly)
    scaled_donor = chisurf.core.math.datatools.e1tn(np.copy(donor_rate_spectrum), x_donly)
    rs = np.append(scaled_fret, scaled_donor)
    return chisurf.core.math.datatools.invert_interleaved(rs)


def calculate_fluorescence_decay(
    lifetime_spectrum: np.ndarray, time_axis: np.ndarray, normalize: bool = True
) -> typing.Tuple[np.ndarray, np.ndarray]:
    """Converts a interleaved lifetime spectrum into a intensity model_decay

    ``lifetime_spectrum`` is never modified. It used to be: ``normalize`` scaled
    the amplitudes through a strided *view* of the caller's array, so asking for
    a decay silently renormalised the spectrum that was passed in.

    :param lifetime_spectrum: interleaved lifetime spectrum
    :param time_axis: time-axis
    :param normalize:
    :return:

    Examples
    --------

    >>> import chisurf.core.structure.structure  # doctest: +SKIP
    >>> time_axis = np.linspace(0, 20, num=100)  # doctest: +SKIP
    >>> structure = chisurf.core.structure.structure.Structure('./test/data/modelling/pdb_files/hGBP1_closed.pdb')  # doctest: +SKIP
    >>> donor_description = {'residue_seq_number': 344, 'atom_name': 'CB'}  # doctest: +SKIP
    >>> acceptor_description = {'residue_seq_number': 496, 'atom_name': 'CB'}  # doctest: +SKIP
    >>> donor_lifetime_spectrum = np.array([1., 4.])  # doctest: +SKIP
    >>> lifetime_spectrum = structure.av_lifetime_spectrum(donor_lifetime_spectrum, donor_description, acceptor_description)  # doctest: +SKIP
    >>> time_axis, model_decay = calculate_fluorescence_decay(lifetime_spectrum, time_axis)  # doctest: +SKIP
    """
    amplitudes = np.asarray(lifetime_spectrum[0::2], dtype=float)
    lifetimes = np.asarray(lifetime_spectrum[1::2], dtype=float)
    if normalize:
        # A copy, not `am /= am.sum()`: the slice is a view into the caller's
        # array and dividing in place rewrote their spectrum.
        amplitudes = amplitudes / amplitudes.sum()

    contributing = lifetimes != 0
    if not contributing.any():
        return time_axis, np.zeros_like(time_axis)

    rates = 1.0 / lifetimes[contributing]
    decay = np.exp(-np.outer(time_axis, rates)) @ amplitudes[contributing]
    return time_axis, decay
