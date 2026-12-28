from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from chisurf.core.math.functions.distributions import normal_distribution


def mask_zero_photon_bins(fit, xmin: int, wres: np.ndarray) -> np.ndarray:
    """Return residuals with 2D PDA bins with zero experimental photons masked.

    Parameters
    ----------
    fit : chisurf.core.fitting.fit.Fit
        Fit providing the experimental DataCurve.
    xmin : int
        Starting index of the residual window.
    wres : numpy.ndarray
        Weighted residuals over the selected window.
    """
    try:
        if wres is None:
            return wres
        data_obj = getattr(fit, "data", None)
        y_data = getattr(data_obj, "y", None)
        if data_obj is None or y_data is None:
            return wres
        y_arr = np.asarray(y_data, dtype=float)

        # Cache the zero-photon mask on the data object so the expensive
        # comparison y_arr > 0.0 is only performed once per dataset/size.
        try:
            nonzero_full = getattr(data_obj, "_pda_nonzero_mask", None)
        except Exception:
            nonzero_full = None
        if nonzero_full is None or getattr(nonzero_full, "size", 0) != y_arr.size:
            nonzero_full = y_arr > 0.0
            try:
                data_obj._pda_nonzero_mask = nonzero_full
            except Exception:
                pass

        n_points = wres.size
        start = int(max(0, xmin))
        stop = start + n_points
        nonzero = nonzero_full[start:stop]
        if not nonzero.size or not n_points:
            return wres
        mlen = min(nonzero.size, n_points)
        out = np.array(wres, copy=True)
        out[:mlen][~nonzero[:mlen]] = 0.0
        return out
    except Exception:
        return wres


def get_pda_distance_distribution(fit) -> list:
    """Return the P(R) distance-distribution curves for a PDA fit.

    Qt-free accessor for the data-driven (AutoForm) ``distribution`` plot. The
    first curve is always the summed distribution the model actually uses; one
    curve per Gaussian component follows when the distance group exposes
    components (restoring the per-component overlay of the legacy widget).
    A group holding a single continuous distribution — the SAW-ν polymer model,
    which has no ``means``/``sigmas``/``amplitudes`` — yields the summed curve
    alone instead of nothing.

    Parameters
    ----------
    fit : chisurf.core.fitting.fit.Fit
        Fit whose ``model.distances`` provides the distance distribution.

    Returns
    -------
    list
        ``[[p_sum, r], [p_1, r], ...]`` (each ``[y, x]``); empty if unavailable.
    """
    model = getattr(fit, "model", None)
    distances = getattr(model, "distances", None)
    if distances is None:
        return []
    try:
        dist = np.asarray(distances.distribution, dtype=float)
    except Exception:
        return []
    if dist.ndim != 2 or dist.shape[0] < 2 or dist.shape[1] == 0:
        return []
    r, p_sum = dist[0], dist[1]
    curves = [[p_sum, r]]

    # Per-component overlay only for groups that are a sum of Gaussians.
    means = getattr(distances, "means", None)
    sigmas = getattr(distances, "sigmas", None)
    amplitudes = getattr(distances, "amplitudes", None)
    if means is None or sigmas is None or amplitudes is None:
        return curves
    means = np.atleast_1d(np.asarray(means, dtype=float))
    sigmas = np.atleast_1d(np.asarray(sigmas, dtype=float))
    amplitudes = np.atleast_1d(np.asarray(amplitudes, dtype=float))
    if getattr(distances, "limited_width", False) and means.size:
        sigmas = (sigmas / 100.0) * means
    for mean, sigma, amp in zip(means, sigmas, amplitudes):
        if sigma <= 0.0 or amp <= 0.0:
            continue
        y = amp * normal_distribution(x=r, loc=float(mean), scale=float(sigma), norm=False)
        curves.append([y, r])
    return curves


def get_pda_residual_image(fit_group, weighted: bool = True):
    """Return a 2D S1S2 residual image ``(image, x_axis, y_axis)`` for a PDA fit.

    Qt-free accessor for the data-driven (AutoForm) ``residual2d`` plot. Compares
    the experimental S1S2 histogram (``fit.data.pda['s1s2']``) with the model
    S1S2 matrix (``fit.model.pda.s1s2``). With ``weighted=True`` the residual is
    counting-noise weighted, ``(data - model) / sqrt(max(data, 1))``.

    Parameters
    ----------
    fit_group : object
        A fit group (with ``selected_fit``) or a plain fit.
    weighted : bool
        Whether to weight the residual by counting shot noise.

    Returns
    -------
    tuple
        ``(image, x_axis, y_axis)`` or ``(None, None, None)`` if unavailable.
    """
    fit = getattr(fit_group, "selected_fit", fit_group)
    data_pda = getattr(getattr(fit, "data", None), "pda", None)
    model_obj = getattr(getattr(fit, "model", None), "pda", None)
    if data_pda is None or model_obj is None:
        return None, None, None
    try:
        data_2d = np.asarray(data_pda.get("s1s2"), dtype=float)
        model_2d = np.asarray(getattr(model_obj, "s1s2"), dtype=float)
    except Exception:
        return None, None, None
    if data_2d.ndim != 2 or model_2d.ndim != 2:
        return None, None, None

    n0 = min(data_2d.shape[0], model_2d.shape[0])
    n1 = min(data_2d.shape[1], model_2d.shape[1])
    d = data_2d[:n0, :n1]
    m = model_2d[:n0, :n1]
    if weighted:
        img = (d - m) / np.sqrt(np.maximum(d, 1.0))
    else:
        img = d - m
    return img, np.arange(n1, dtype=float), np.arange(n0, dtype=float)


def apply_lightpath_to_nuisance(
    nuisance,
    lightpath_result: dict,
    donor: str,
    acceptor: str,
    green_detector: str,
    red_detector: str,
    green_laser: str | None = None,
) -> None:
    """Feed a light-path simulation result into a PDA FRET nuisance group.

    Bridge between the light-path simulator plugin and PDA models. Accepts
    either the full result of
    ``chisurf.plugins.core.lightpath_simulator.core.workflow.simulate_lightpath``
    (which nests the matrices under ``"crosstalk_matrices"``) or a bare
    ``crosstalk_matrices`` dict, and delegates to
    :meth:`Pda2cFretNuisance.apply_lightpath_matrices`.

    Parameters
    ----------
    nuisance : Pda2cFretNuisance
        Target nuisance group (updated in place).
    lightpath_result : dict
        Light-path simulation output or its ``crosstalk_matrices`` sub-dict.
    donor, acceptor : str
        Dye labels.
    green_detector, red_detector : str
        Detector labels of the donor (G|G) and FRET-acceptor (R|G) detectors.
    green_laser : str, optional
        Donor-excitation laser label.
    """
    matrices = lightpath_result
    if isinstance(lightpath_result, dict) and "crosstalk_matrices" in lightpath_result:
        matrices = lightpath_result["crosstalk_matrices"]
    nuisance.apply_lightpath_matrices(
        matrices,
        donor=donor,
        acceptor=acceptor,
        green_detector=green_detector,
        red_detector=red_detector,
        green_laser=green_laser,
    )


def green_probability_from_efficiency(E, nuisance) -> np.ndarray:
    """Return the per-photon green (channel-1) probability for FRET efficiency ``E``.

    Uses the same excitation/emission/crosstalk description as
    :class:`~chisurf.core.models.pda2c.pdagauss.Pda2cGaussianDistanceModel`: absolute
    excitation probabilities (ExDG/ExAG), per-channel detector efficiencies
    (gG/gR), the 2x2 emission-detection crosstalk matrix (cGD/cGA/cRD/cRA) and
    the donor/acceptor quantum yields (QYD/QYA).

    Parameters
    ----------
    E : array_like
        FRET efficiency (or grid of efficiencies).
    nuisance : Pda2cFretNuisance
        Nuisance group supplying the correction parameters.

    Returns
    -------
    numpy.ndarray
        Probability that a photon is detected in the green channel.
    """
    eps = 1e-12
    E = np.clip(np.asarray(E, dtype=float), eps, 1.0 - eps)
    n = nuisance
    ExDG = float(getattr(n, "ExDG", 1.0))
    ExAG = float(getattr(n, "ExAG", 0.0))
    gG = float(getattr(n, "gG", 1.0))
    gR = float(getattr(n, "gR", 1.0))
    cGD = float(getattr(n, "cGD", 1.0))
    cGA = float(getattr(n, "cGA", 0.0))
    cRD = float(getattr(n, "cRD", 0.0))
    cRA = float(getattr(n, "cRA", 1.0))
    QYD = float(getattr(n, "QYD", 1.0))
    QYA = float(getattr(n, "QYA", 1.0))
    S_DQ = QYD * ExDG * (1.0 - E)
    S_AQ = QYA * (ExDG * E + ExAG)
    G = gG * (cGD * S_DQ + cGA * S_AQ)
    R = gR * (cRD * S_DQ + cRA * S_AQ)
    denom = G + R
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(denom > 0.0, G / denom, 0.5)


#: Named 1D PDA histogram axes. ``tttrlib.Pda`` calls ``f(ch1, ch2)`` with the
#: row and the column of a cell of the S1S2 matrix: the counts of its channel 1,
#: S0 = green (or parallel), then of its channel 2, S1 = red (or perpendicular).
#: The value is plotted on the x-axis. Keeping these as named strings (not
#: lambdas) lets the distribution plot be authored declaratively in ``*.view.json``.
_PDA_HISTOGRAM_AXES = {
    # Red fraction S1/(S0+S1).
    "S1/(S0+S1)": lambda s0, s1: s1 / max(1, s0 + s1),
    # Green/red ratio S0/S1.
    "S0/S1": lambda s0, s1: s0 / max(1, s1),
}

#: Axis names selectable for the fitted 1D histogram. The FRET models offer the
#: first four; the anisotropy model offers the two raw ratios plus ``P`` / ``r``.
#: ``S1/(S0+S1)`` and ``S0/S1`` are raw (uncorrected) count ratios from
#: ``_PDA_HISTOGRAM_AXES``; ``E``/``R`` (gamma-corrected) and ``P``/``r``
#: (G, l1, l2-corrected) need the model, so they are built by
#: :func:`build_pda_histogram_function`.
PDA_AXES = ("S1/(S0+S1)", "E", "S0/S1", "R", "P", "r")

#: Per-axis default binning ``(x_min, x_max, log_x)``. Selecting an axis on
#: :class:`Pda2cFitSettings` resets the range to these, because a range that is
#: sensible for a proximity ratio (0–1, linear) is meaningless for a distance
#: (Angstrom) or an intensity ratio (decades).
PDA_AXIS_RANGES = {
    "S1/(S0+S1)": (0.0, 1.0, False),
    "E": (0.0, 1.0, False),
    "S0/S1": (0.01, 500.0, True),
    "R": (20.0, 100.0, False),
    "P": (-1.0, 1.0, False),
    "r": (-0.4, 0.4, False),
}

#: Statistics available for the 1D residual, in menu order. See
#: :func:`pda_weighted_residuals` for what each one weights by.
PDA_STATISTICS = ("poisson", "neyman", "pearson")


def pda_observation_time(fit) -> float:
    """Return a PDA dataset's observation time in seconds.

    The duration a single entry of the S1S2 histogram was accumulated over.
    Dynamic models need it because exchange enters their distributions only
    through the number of transitions per observation, ``(k1 + k2) * T`` — so
    without it a rate is not a rate, only a shape parameter.

    It is exact when the reader used fixed-width binning (``segmentation ==
    "time-bins"``). Under a burst search the durations vary with the local
    photon flux and this returns their lower bound, which makes any rate read
    off a single burst-mode dataset an estimate rather than a measurement. Data
    read before the field existed falls back to the same lower bound.

    Parameters
    ----------
    fit : chisurf.core.fitting.fit.Fit
        Fit whose ``data.pda`` payload carries the segmentation metadata.

    Returns
    -------
    float
        Observation time in seconds, never zero.
    """
    payload = getattr(getattr(fit, "data", None), "pda", None) or {}
    value = payload.get("observation_time")
    if value is None:
        value = payload.get("minimum_time_window_length", 1.0)
    try:
        return max(float(value), 1e-12)
    except (TypeError, ValueError):
        return 1.0


def _corrected_axis_constants(model) -> tuple:
    """The two model values the corrected axes close over, sanitised."""
    gamma = float(getattr(getattr(model, "nuisance", None), "gamma", 1.0) or 1.0)
    if not np.isfinite(gamma) or gamma <= 0.0:
        gamma = 1.0
    R0 = float(getattr(getattr(model, "fret_parameters", None), "forster_radius", 52.0) or 52.0)
    return gamma, R0


def _polarization_constants(model) -> tuple:
    """``(G, l1, l2)`` of a polarisation model, sanitised (G > 0, defaults 1, 0, 0)."""
    nuisance = getattr(model, "nuisance", None)

    def value(name, default):
        v = getattr(getattr(nuisance, name, None), "value", default)
        try:
            v = float(v)
        except (TypeError, ValueError):
            return default
        return v if np.isfinite(v) else default

    G = value("G", 1.0)
    return (G if G > 0.0 else 1.0), value("l1", 0.0), value("l2", 0.0)


def assign_pda_histogram_function(pda_obj, model, axis: str) -> None:
    """Assign the axis-projection callback only when it would change.

    ``tttrlib.Pda`` caches the per-cell callback result precisely so the
    Python projection is not called once per S1S2 cell per evaluation -- and
    ``set_callback`` invalidates that cache whenever the callback *object*
    changes. Assigning a fresh closure on every residual (what this replaces)
    therefore rebuilt the cache each iteration: ~(n_max+1)(n_max+2)/2
    Python->C++ director crossings per residual, ~45,000 at n_max = 300, for
    a projection that had not changed. The once-per-iteration rule, violated
    in the one place the engine had built machinery to satisfy it.

    The closure's behaviour is fully determined by ``(axis, gamma, R0)`` --
    the corrected axes capture the two model values *at build time* -- so
    that triple is the cache key. When gamma or the Foerster radius is a
    *fitted* parameter the key changes between iterations and the callback is
    honestly rebuilt (the cache must not serve bins projected with the old
    gamma); when they are fixed, the assignment happens once per fit.
    """
    if axis in ("E", "R"):
        constants = _corrected_axis_constants(model)
    elif axis in ("P", "r"):
        constants = _polarization_constants(model)
    else:
        constants = ()
    key = (axis,) + constants
    if getattr(pda_obj, "_chisurf_histogram_key", None) == key:
        return
    pda_obj.histogram_function = build_pda_histogram_function(model, axis)
    pda_obj._chisurf_histogram_key = key


def build_pda_histogram_function(model, axis: str):
    """Return the ``tttrlib.Pda.histogram_function`` for a named PDA axis.

    One place decides how an (S1, S2) count pair maps onto the plotted /
    fitted x-axis, so the distribution plot and the residual cannot drift
    apart. ``E`` and ``R`` are **corrected** axes: the raw red fraction
    ``PR = S1/(S0+S1)`` is turned into an efficiency with the model's detection
    correction factor gamma, ``E = PR / (PR + gamma(1-PR))``, and ``R`` inverts
    Foerster's relation with the model's ``forster_radius``. The two ratio axes
    need no model at all.

    Parameters
    ----------
    model : object
        PDA model supplying ``nuisance.gamma`` and
        ``fret_parameters.forster_radius`` for the corrected axes. Only read
        for ``E`` / ``R``; may be ``None`` otherwise.
    axis : str
        One of :data:`PDA_AXES`, or ``"P"`` / ``"r"`` (polarisation and
        anisotropy of a parallel/perpendicular model). Unknown names fall back to ``S1/(S0+S1)``.

    Returns
    -------
    callable
        ``f(s0, s1) -> float`` as ``tttrlib.Pda`` calls it: the row of the S1S2
        matrix first (its channel 1: green, or parallel), then the column (its
        channel 2: red, or perpendicular).
    """
    if axis in ("E", "R"):
        gamma, R0 = _corrected_axis_constants(model)

        def histogram_function(s0, s1, _g=gamma, _r0=R0, _axis=axis):
            """The corrected FRET efficiency (or distance) of s0 green and s1 red photons."""
            total = s0 + s1
            pr = s1 / total if total > 0 else 0.0
            denom = pr + _g * (1.0 - pr)
            e = pr / denom if denom > 0 else 0.0
            if _axis == "E":
                return e
            e = min(max(e, 1e-6), 1.0 - 1e-6)
            return _r0 * (1.0 / e - 1.0) ** (1.0 / 6.0)

        return histogram_function

    if axis in ("P", "r"):
        G, l1, l2 = _polarization_constants(model)
        a, b = 2.0 - 3.0 * l1, 1.0 - 3.0 * l2

        def polarization_function(s0, s1, _g=G, _a=a, _b=b, _axis=axis):
            """Polarisation P or anisotropy r of (VV, VH) counts.

            VH is divided by G first; ``r`` then inverts
            Kalinin et al. 2007 eq. (4) with the mixing factors l1, l2.
            """
            par, perp = float(s0), float(s1) / _g
            total = par + perp
            if total <= 0.0:
                return 0.0
            if _axis == "P":
                return (par - perp) / total
            den = _b * par + _a * perp
            return (par - perp) / den if den > 0.0 else 0.0

        return polarization_function

    inner = _PDA_HISTOGRAM_AXES.get(axis, _PDA_HISTOGRAM_AXES["S1/(S0+S1)"])

    def ratio_function(s0, s1, _cb=inner):
        """The selected raw ratio of a cell of the S1S2 matrix."""
        return _cb(s0, s1)

    return ratio_function


def pda_weighted_residuals(
    data_y,
    model_y,
    statistic: str = "poisson",
) -> np.ndarray:
    """Weighted residuals of a modelled counting histogram.

    The model is first rescaled to the total counts of the data — the PDA
    engine returns a normalised probability distribution (sum ~ 1) while the
    data is in counts — and then compared under one of three statistics whose
    sum of squares is the quantity the fit minimises:

    ``poisson``
        Poisson **deviance** (the likelihood-ratio / Cash statistic),
        ``r = sign(d-m) sqrt(2[m - d + d ln(d/m)])``. This is the residual form
        of the Poisson maximum likelihood and is the correct choice for PDA:
        the histogram is sparse (many bins hold a handful of bursts), which is
        exactly where the Gaussian approximations below break down. Empty bins
        contribute ``2m``, so they still constrain the fit.
    ``neyman``
        ``(d - m)/sqrt(max(d,1))``, the "data-weighted" chi-square. Cheap and
        familiar, but it *systematically underestimates* amplitudes at low
        counts, because a bin that fluctuated low is given a small sigma and
        therefore a large weight.
    ``pearson``
        ``(d - m)/sqrt(max(m,1))``, weighting by the model instead. Unbiased
        where ``neyman`` is biased low, and biased the other way.

    All three converge in the high-count limit; they differ where PDA works.

    Parameters
    ----------
    data_y : array_like
        Measured bin counts.
    model_y : array_like
        Modelled bin contents, in arbitrary normalisation.
    statistic : str
        One of :data:`PDA_STATISTICS`.

    Returns
    -------
    numpy.ndarray
        Weighted residuals, or an empty array if the shapes disagree.
    """
    d = np.asarray(data_y, dtype=float)
    m = np.asarray(model_y, dtype=float)
    if d.shape != m.shape:
        return np.zeros(0, dtype=np.float64)

    total_model = float(m.sum())
    if total_model > 0.0:
        m = m * (float(d.sum()) / total_model)

    if statistic == "neyman":
        return (d - m) / np.sqrt(np.maximum(d, 1.0))
    if statistic == "pearson":
        return (d - m) / np.sqrt(np.maximum(m, 1.0))

    # Poisson deviance. The d*ln(d/m) term is defined as 0 at d = 0 (its
    # limit), and m is floored so an empty model bin with data in it gives a
    # large-but-finite residual instead of an inf that poisons the fit.
    m_safe = np.maximum(m, 1e-12)
    terms = m_safe - d
    nz = d > 0.0
    terms[nz] += d[nz] * np.log(d[nz] / m_safe[nz])
    deviance = 2.0 * np.maximum(terms, 0.0)
    return np.sign(d - m) * np.sqrt(deviance)


class Pda2cFitSettings:
    """Which 1D histogram a PDA model is fitted against, and with what statistic.

    PDA compares a modelled and a measured **S1S2 count matrix**, but the fit
    itself runs on a 1D projection of it. Which projection is a real modelling
    choice, not a display preference: the raw proximity ratio needs no
    correction factors but smears the low-FRET species, the corrected ``E``
    axis is linear in the quantity of interest, and ``S0/S1`` on a log axis
    spreads out exactly the region where donor-only and low-FRET states
    overlap. This group carries that choice (plus the binning and the
    statistic) so it is visible and editable in the model editor rather than
    hard-coded in the residual.

    Attributes are plain scalars, so an AutoForm ``scalar_table`` / ``choice``
    section binds to them directly.
    """

    def __init__(
        self,
        axis: str = "S1/(S0+S1)",
        n_bins: int = 81,
        n_min: int = 10,
        n_max: int = 0,
        statistic: str = "poisson",
        x_min: float | None = None,
        x_max: float | None = None,
        log_x: bool | None = None,
    ):
        """Initialize the fit-histogram settings.

        Parameters
        ----------
        axis : str
            Name of the fitted axis, one of :data:`PDA_AXES`.
        n_bins : int
            Number of histogram bins.
        n_min : int
            Minimum number of photons a burst must have to enter the fit; never
            below the dataset's own minimum.
        n_max : int
            Maximum number of photons, 0 for the dataset's own maximum.
        statistic : str
            One of :data:`PDA_STATISTICS`.
        x_min, x_max, log_x : optional
            Explicit binning range; defaults to the axis' entry in
            :data:`PDA_AXIS_RANGES`.
        """
        lo, hi, log = PDA_AXIS_RANGES.get(axis, PDA_AXIS_RANGES["S1/(S0+S1)"])
        self._axis = axis if axis in PDA_AXIS_RANGES else "S1/(S0+S1)"
        self.x_min = lo if x_min is None else float(x_min)
        self.x_max = hi if x_max is None else float(x_max)
        self.log_x = log if log_x is None else bool(log_x)
        self.n_bins = int(n_bins)
        self.n_min = int(n_min)
        self.n_max = int(n_max)
        self.statistic = statistic if statistic in PDA_STATISTICS else "poisson"

    @property
    def axis(self) -> str:
        """Name of the fitted 1D histogram axis."""
        return self._axis

    @axis.setter
    def axis(self, value: str) -> None:
        """Select an axis, resetting the range to that axis' defaults."""
        value = value if value in PDA_AXIS_RANGES else "S1/(S0+S1)"
        if value == self._axis:
            return
        self._axis = value
        self.x_min, self.x_max, self.log_x = PDA_AXIS_RANGES[value]

    @property
    def kw_hist(self) -> dict:
        """Return the ``tttrlib.Pda.get_1dhistogram`` keyword arguments."""
        return {
            "x_min": float(self.x_min),
            "x_max": float(self.x_max),
            "log_x": bool(self.log_x),
            "n_bins": int(self.n_bins),
            "n_min": int(self.n_min),
        }

    def photon_range(self, pda_meta: dict | None = None) -> tuple[int, int]:
        """The photon-number range of the fit, ``(n_min, n_max)``.

        The one place the range is decided: it narrows the dataset's own range
        (``minimum_number_of_photons`` .. ``maximum_number_of_photons``) and
        gates the data, the model histogram and the plotted histograms alike.
        ``n_max`` of 0 means the dataset's maximum (0 when the data states none).
        """
        meta = pda_meta or {}
        data_min = int(meta.get("minimum_number_of_photons", 0) or 0)
        data_max = int(meta.get("maximum_number_of_photons", 0) or 0)
        nmin = max(int(self.n_min), data_min)
        nmax = int(self.n_max) if int(self.n_max) > 0 else data_max
        if data_max > 0 and nmax > 0:
            nmax = min(nmax, data_max)
        return nmin, nmax

    def to_dict(self) -> dict:
        """Return the settings as a plain dict (for saving / round-tripping)."""
        d = self.kw_hist
        d["n_max"] = int(self.n_max)
        d["axis"] = self.axis
        d["statistic"] = self.statistic
        return d


def resolve_fit_settings(model, kw_hist: dict | None = None) -> Pda2cFitSettings:
    """Return the :class:`Pda2cFitSettings` a PDA model should be fitted with.

    Models constructed before this group existed took a bare ``kw_hist`` dict;
    that form is still accepted and folded into the settings object so old
    call sites and saved sessions keep working.

    Parameters
    ----------
    model : object
        PDA model, possibly carrying ``fit_settings``.
    kw_hist : dict, optional
        Legacy histogram-settings dict, may carry a ``histogram`` axis key.

    Returns
    -------
    Pda2cFitSettings
    """
    settings = getattr(model, "fit_settings", None)
    if isinstance(settings, Pda2cFitSettings):
        return settings
    kw = dict(kw_hist or {})
    axis = kw.pop("histogram", "S1/(S0+S1)")
    return Pda2cFitSettings(
        axis=axis,
        **{
            k: v
            for k, v in kw.items()
            if k in ("n_bins", "n_min", "n_max", "x_min", "x_max", "log_x")
        },
    )


def get_pda_distribution(fit, kw_hist: dict | None = None) -> list:
    """Return data/model/residual 1D-histogram curves for a PDA fit.

    Qt-free accessor used by the data-driven (AutoForm) ``distribution`` plot.
    ``kw_hist`` carries the usual ``tttrlib`` histogram settings plus a
    ``histogram`` key naming the x-axis (see :data:`_PDA_HISTOGRAM_AXES`), so
    the whole plot stays authorable in JSON (no GUI lambdas).

    Parameters
    ----------
    fit : chisurf.core.fitting.fit.Fit
        Fit whose ``model.pda`` and ``data.pda`` provide model/experimental
        S1S2 matrices.
    kw_hist : dict, optional
        Histogram settings; ``histogram`` selects the axis
        (default ``"S1/(S0+S1)"``).

    Returns
    -------
    list
        ``[[data_y, data_x], [model_y, model_x], [wres, data_x]]`` (residual
        curve omitted if shapes disagree).
    """
    model = getattr(fit, "model", None)
    pda = getattr(model, "pda", None)
    if pda is None:
        return []

    kw = dict(kw_hist or {})
    axis = kw.pop("histogram", "S1/(S0+S1)")
    assign_pda_histogram_function(pda, model, axis)

    pda_meta = getattr(getattr(fit, "data", None), "pda", None)
    if not isinstance(pda_meta, dict):
        return []
    s1s2_experimental = pda_meta.get("s1s2")
    if s1s2_experimental is None:
        return []

    # The plotted histogram is the fitted one: the bins, the photon range and, for the fitted
    # axis, the x range come from the model's fit settings, not from the plot's own copy.
    settings = resolve_fit_settings(model)
    kw["n_bins"] = int(settings.n_bins)
    if axis == settings.axis:
        kw.update(x_min=settings.x_min, x_max=settings.x_max, log_x=settings.log_x)

    try:
        s1s2_model = np.asarray(pda.get_S1S2_matrix(), dtype=float)
        s1s2_data = np.asarray(s1s2_experimental, dtype=float)
        shp = pda_meta.get("shape")
        if shp is not None and len(shp) == 2:
            ny, nx = int(shp[0]), int(shp[1])
            s1s2_model = s1s2_model[:ny, :nx]
            s1s2_data = s1s2_data[:ny, :nx]
        mask2d, nmin, _nmax = _photon_gate(fit, pda_meta, settings, s1s2_data.shape)
        kw["n_min"] = settings.photon_range(pda_meta)[0]
        if mask2d is not None:
            s1s2_model = np.where(mask2d, s1s2_model, 0.0)
            s1s2_data = np.where(mask2d, s1s2_data, 0.0)

        model_x, model_y = pda.get_1dhistogram(s1s2=s1s2_model.flatten(), **kw)
        data_x, data_y = pda.get_1dhistogram(s1s2=s1s2_data.flatten(), **kw)
    except Exception:
        return []

    # The PDA engine returns a normalised probability distribution (sum ~ 1) for the model,
    # whereas experimental data are in photon counts. Scale the model curve to match total
    # data counts so they plot on the same y-axis.
    total_data = float(np.sum(data_y))
    total_model = float(np.sum(model_y))
    if total_data > 0.0 and total_model > 0.0:
        model_y = model_y * (total_data / total_model)

    curves = [[data_y, data_x], [model_y, model_x]]
    try:
        # Same statistic the fit minimises, so the plotted residual panel and
        # the reported chi2r cannot disagree about what "poor" looks like.
        statistic = resolve_fit_settings(model).statistic
        wres = pda_weighted_residuals(data_y, model_y, statistic=statistic)
        if wres.size:
            curves.append([wres, data_x])
    except Exception:
        pass
    return curves


def _photon_gate(fit, pda_meta, settings, shape):
    """The photon-number gate of the 1D projection: ``settings.photon_range``.

    Returns
    -------
    tuple
        ``(mask2d, nmin, nmax)``: the boolean S1S2 mask of the gated bins (``None`` when the gate
        keeps every bin) and the effective bounds (``0, 0`` when it keeps every bin).
    """
    row_indices = np.asarray(pda_meta.get("row_indices"), dtype=np.int64)
    col_indices = np.asarray(pda_meta.get("col_indices"), dtype=np.int64)
    if not (row_indices.size and col_indices.size and row_indices.size == col_indices.size):
        return None, 0, 0
    nmin, nmax = settings.photon_range(pda_meta)
    n_all = row_indices + col_indices
    if nmax <= 0:
        nmax = int(n_all.max())
    if nmax < nmin or shape is None or len(shape) != 2:
        return None, 0, 0
    if nmin <= int(n_all.min()) and nmax >= int(n_all.max()):
        return None, 0, 0
    ny2, nx2 = int(shape[0]), int(shape[1])
    data_obj = getattr(fit, "data", None)
    key = (id(pda_meta), ny2, nx2, int(nmin), int(nmax))
    try:
        cache_key = getattr(data_obj, "_pda_1d_mask2d_key", None)
        cache_mask = getattr(data_obj, "_pda_1d_mask2d", None)
    except Exception:
        cache_key = cache_mask = None
    if cache_mask is not None and cache_key == key:
        return cache_mask, nmin, nmax
    mask2d = np.zeros((ny2, nx2), dtype=bool)
    sel = (n_all >= nmin) & (n_all <= nmax)
    if np.any(sel):
        mask2d[row_indices[sel], col_indices[sel]] = True
    try:
        data_obj._pda_1d_mask2d = mask2d
        data_obj._pda_1d_mask2d_key = key
    except Exception:
        pass
    return mask2d, nmin, nmax


def _experimental_s1s2(fit, pda_meta, settings):
    """The experimental S1S2 matrix, cut to its shape and photon-gated, with the gate's bounds."""
    s1s2_data = np.asarray(pda_meta.get("s1s2"), dtype=float)
    shp = pda_meta.get("shape")
    if shp is not None and len(shp) == 2:
        s1s2_data = s1s2_data[: int(shp[0]), : int(shp[1])]
    try:
        mask2d, nmin, nmax = _photon_gate(fit, pda_meta, settings, s1s2_data.shape)
    except Exception:  # a malformed gate leaves the histogram ungated, as it always did
        mask2d, nmin, nmax = None, 0, 0
    if mask2d is not None:
        s1s2_data = np.where(mask2d, s1s2_data, 0.0)
    return s1s2_data, mask2d, nmin, nmax


def _data_histogram(fit, pda_obj, pda_meta, s1s2_data, settings, nmin, nmax):
    """The experimental 1D histogram ``(x, y)``.

    It depends only on the experimental S1S2 matrix, the histogram settings and the photon-number gate,
    so it is cached on the data object and not recomputed on every model evaluation.
    """
    kw_hist = settings.kw_hist
    kw_hist["n_min"] = settings.photon_range(pda_meta)[0]
    data_obj = getattr(fit, "data", None)
    try:
        hist_cache_key = getattr(data_obj, "_pda_1d_hist_key", None)
        hist_cache_val = getattr(data_obj, "_pda_1d_hist", None)
    except Exception:
        hist_cache_key = hist_cache_val = None
    # The corrected axes bin through gamma and R0, so a change in either
    # re-bins the *data* histogram too and has to invalidate the cache.
    model_obj = getattr(fit, "model", None)
    axis_signature = (settings.axis,)
    if settings.axis in ("E", "R"):
        axis_signature = (
            settings.axis,
            float(getattr(getattr(model_obj, "nuisance", None), "gamma", 1.0) or 1.0),
            float(
                getattr(getattr(model_obj, "fret_parameters", None), "forster_radius", 52.0) or 52.0
            ),
        )
    flat = s1s2_data.flatten()
    hist_key = (
        id(pda_meta),
        int(flat.size),
        # Content signature so the cached data histogram invalidates when the
        # experimental S1S2 is replaced in place (id + size alone are stable
        # across an in-place edit / a new dataset loaded into the same object).
        hash(flat.tobytes()),
        int(nmin),
        int(nmax),
        axis_signature,
        int(kw_hist.get("n_bins", 81)),
        float(kw_hist.get("x_min", 0.0)),
        float(kw_hist.get("x_max", 1.0)),
        bool(kw_hist.get("log_x", False)),
        int(kw_hist.get("n_min", 10)),
    )
    if hist_cache_val is not None and hist_cache_key == hist_key:
        return hist_cache_val
    data_x, data_y = pda_obj.get_1dhistogram(s1s2=flat, **kw_hist)
    value = (np.asarray(data_x, dtype=float), np.asarray(data_y, dtype=float))
    try:
        data_obj._pda_1d_hist_key = hist_key
        data_obj._pda_1d_hist = value
    except Exception:
        pass
    return value


def pda_1d_residual_size(fit, pda_obj, settings: Pda2cFitSettings | None = None) -> int:
    """Number of bins of the 1D histogram the fit compares: the ``n_points`` of a 1D PDA fit.

    It is a function of the data and the settings alone (the binning and the photon gate), so it reads the
    same before the first fit as after it. It used to be remembered from the last residual vector, which
    left the fit dock showing the 2D size (251000) until a fit had run and the 1D size (81) afterwards.

    Returns
    -------
    int
        The bin count, or 0 when the data carry no S1S2 histogram.
    """
    pda_meta = getattr(fit.data, "pda", None)
    if not isinstance(pda_meta, dict) or pda_meta.get("s1s2") is None:
        return 0
    if settings is None:
        settings = resolve_fit_settings(getattr(fit, "model", None), None)
    try:
        assign_pda_histogram_function(pda_obj, getattr(fit, "model", None), settings.axis)
        s1s2_data, _mask, nmin, nmax = _experimental_s1s2(fit, pda_meta, settings)
        return int(_data_histogram(fit, pda_obj, pda_meta, s1s2_data, settings, nmin, nmax)[1].size)
    except Exception:
        return 0


def pda_1d_residuals_from_s1s2(
    fit,
    pda_obj,
    kw_hist: dict | None = None,
    settings: Pda2cFitSettings | None = None,
) -> np.ndarray:
    """Compute 1D PDA histogram residuals from S1S2 data.

    This is a shared implementation used by every PDA model to build 1D
    residuals from the experimental S1S2 histogram and the ``tttrlib.Pda``
    model S1S2 matrix. Which projection of the S1S2 matrix is fitted, its
    binning, and the counting statistic all come from ``settings``.

    Parameters
    ----------
    fit : chisurf.core.fitting.fit.Fit
        Fit carrying the experimental ``data.pda`` metadata.
    pda_obj : tttrlib.Pda
        Engine holding the current model S1S2 matrix.
    kw_hist : dict, optional
        Legacy histogram-settings dict, used when ``settings`` is ``None``
        and the model carries no ``fit_settings``.
    settings : Pda2cFitSettings, optional
        Axis / binning / statistic to fit with. Defaults to the model's
        ``fit_settings``.

    Returns
    -------
    numpy.ndarray
        Weighted residuals over the 1D histogram bins.
    """
    pda_meta = getattr(fit.data, "pda", None)
    if not isinstance(pda_meta, dict):
        return np.zeros(0, dtype=np.float64)
    if pda_meta.get("s1s2") is None:
        return np.zeros(0, dtype=np.float64)

    if settings is None:
        settings = resolve_fit_settings(getattr(fit, "model", None), kw_hist)
    kw_hist = settings.kw_hist
    kw_hist["n_min"] = settings.photon_range(pda_meta)[0]
    assign_pda_histogram_function(pda_obj, getattr(fit, "model", None), settings.axis)

    try:
        s1s2_model = np.asarray(pda_obj.get_S1S2_matrix(), dtype=float)
        shp = pda_meta.get("shape")
        if shp is not None and len(shp) == 2:
            s1s2_model = s1s2_model[: int(shp[0]), : int(shp[1])]
        s1s2_data, mask2d, nmin, nmax = _experimental_s1s2(fit, pda_meta, settings)
        if mask2d is not None:
            s1s2_model = np.where(mask2d, s1s2_model, 0.0)
        data_x, data_y = _data_histogram(fit, pda_obj, pda_meta, s1s2_data, settings, nmin, nmax)
        # Model histogram is recomputed for each evaluation since the PDA
        # probability spectrum changes during fitting.
        model_x, model_y = pda_obj.get_1dhistogram(s1s2=s1s2_model.flatten(), **kw_hist)
    except Exception:
        return np.zeros(0, dtype=np.float64)

    try:
        # The model S1S2 matrix is a normalised probability distribution (sum ~1)
        # while the experimental data is in counts, so the model 1D histogram must
        # be scaled to the data's total counts before forming the residual —
        # otherwise the model term is ~0 and chi2 collapses to a mean-independent
        # sum(data) offset (flat, mis-scaled surface). `pda_weighted_residuals`
        # does that rescaling; it mirrors the count-normalisation `update_model`
        # applies to the display curve.
        return pda_weighted_residuals(data_y, model_y, statistic=settings.statistic)
    except Exception:
        return np.zeros(0, dtype=np.float64)


if TYPE_CHECKING:
    from chisurf.core.fitting.parameter import FittingParameterGroup
    from chisurf.core.models.model import ModelCurve

    _Host = ModelCurve
else:
    _Host = object


class Pda2cModelMixin(_Host):
    """What every two-colour PDA model shares: its data contract and diagnostics.

    Mixed into :class:`~chisurf.core.models.model.ModelCurve` subclasses; type
    checkers see that host as the base (runtime base is ``object``).

    Two diagnostics had headless APIs and no way to reach them from the GUI: the
    kinetic consistency check, and the light-path connection that fills the
    correction factors from a simulated optical setup. Both are model methods
    here rather than a bespoke widget, so a ``button_row`` in the view spec is
    the whole user interface and the CLI/API path is the same code.

    Each action leaves a short HTML summary the editor's ``info`` section shows,
    and stores its full result on the model for the plot accessors.

    :meth:`supports_data` states the other shared thing — these models fit an
    S1S2 histogram, which is what keeps them out of the model list of a
    three-colour dataset read by the same PDA reader.
    """

    @property
    def n_points(self) -> int:
        """Number of data points for chi-squared: the 1D histogram's bins, or the 2D residuals' size.

        In 1D mode this is read from the data and the settings (:func:`pda_1d_residual_size`), so it is
        the same before the first fit as after it.
        """
        if getattr(self, "residual_mode", "1D") == "1D":
            fit = getattr(self, "fit", None)
            pda = getattr(self, "pda", None)
            if fit is not None and pda is not None:
                n = pda_1d_residual_size(fit, pda, getattr(self, "fit_settings", None))
                if n > 0:
                    return n
        return super().n_points

    def get_state(self) -> dict:
        """Include the scientific projection and residual statistic in state."""
        state = getattr(super(), "get_state")()
        state["fit_settings"] = self.fit_settings.to_dict()
        state["residual_mode"] = self.residual_mode
        return state

    def set_state(self, state: dict) -> None:
        """Restore the projection used by the fit, before evaluating its model.

        Parameters
        ----------
        state : dict
            Explicit model state, including histogram settings.
        """
        settings = state.get("fit_settings")
        if not isinstance(settings, dict) or settings.get("axis") not in PDA_AXES:
            raise ValueError("invalid PDA histogram axis")
        if settings.get("statistic") not in PDA_STATISTICS:
            raise ValueError("invalid PDA histogram statistic")
        if (
            type(settings.get("n_bins")) is not int
            or settings["n_bins"] < 1
            or type(settings.get("n_min")) is not int
            or settings["n_min"] < 0
            or type(settings.get("n_max", 0)) is not int
            or settings.get("n_max", 0) < 0
            or type(settings.get("log_x")) is not bool
            or not np.isfinite(settings["x_min"])
            or not np.isfinite(settings["x_max"])
            or settings["x_min"] >= settings["x_max"]
        ):
            raise ValueError("invalid PDA histogram settings")
        mode = state.get("residual_mode")
        if mode not in ("1D", "2D"):
            raise ValueError("invalid PDA residual mode")
        self.fit_settings = Pda2cFitSettings(**settings)
        self.residual_mode = mode
        getattr(super(), "set_state")(state)

    @classmethod
    def supports_data(cls, data) -> bool:
        """Whether *data* is a two-colour PDA dataset.

        PDA is one experiment for both colour counts, so the model list is
        filtered by what the reader actually produced: a two-colour read
        attaches the S1S2 payload as ``data.pda``, a three-colour one attaches a
        burst table as ``data.pda3c`` instead. Data carrying neither (a curve
        loaded through some other route) is accepted — the S1S2 payload is
        looked up lazily, and refusing here would hide these models from a
        dataset that a user assembled by hand.
        """
        if data is None:
            return True
        meta = getattr(data, "meta_data", None)
        three_colour = getattr(data, "pda3c", None)
        if three_colour is None and isinstance(meta, dict):
            three_colour = meta.get("pda3c")
        return three_colour is None

    #: Path to a light-path graph (or easy-mode config) JSON. Empty means the
    #: light-path plugin's last session, which is what makes this one click.
    lightpath_graph: str = ""

    #: Bootstrap size of the consistency check. 200 resolves a p-value to 0.005,
    #: which is finer than the 0.05 the verdict turns on.
    consistency_resamples: int = 200

    _consistency_result = None
    _consistency_status = ""
    _lightpath_status = ""

    # -- kinetic consistency check ------------------------------------------

    def run_consistency_check(self) -> dict:
        """Test whether the measured bursts are consistent with this fit.

        Resamples synthetic datasets from the fitted spectrum and reports where
        the measurement falls in that distribution. A converged fit is assumed:
        the spectrum is read as it currently stands, so running this on an
        unfitted model tests the starting guess.

        Returns
        -------
        dict
            The full result of
            :func:`chisurf.core.models.pda2c.consistency.kinetic_consistency_check`,
            also stored on the model for the plot accessor.
        """
        from chisurf.core.models.pda2c.consistency import kinetic_consistency_check

        try:
            result = kinetic_consistency_check(
                self.fit, n_resamples=int(self.consistency_resamples)
            )
        except (TypeError, ValueError) as error:
            self._consistency_result = None
            self._consistency_status = f"<b>Consistency check failed:</b> {error}"
            return {}

        verdict = "consistent" if result["consistent"] else "<b>inconsistent</b>"
        self._consistency_result = result
        self._consistency_status = (
            f"p = {result['p_value']:.3f} over {int(self.consistency_resamples)} "
            f"resamples of {result['n_bursts']} bursts &rarr; the data are "
            f"{verdict} with the fitted scheme.<br>"
            f"&chi;<sup>2</sup> measured {result['chi2_measured']:.1f}, "
            f"resampled median {float(np.median(result['chi2_resampled'])):.1f}."
        )
        return result

    def consistency_html(self) -> str:
        """Return the last consistency check's summary, for the editor's info box.

        A method rather than a property: an ``info`` section's ``source`` is
        called on every refresh, so a property would render as an empty box.
        """
        return self._consistency_status or (
            "Not run. Fit first, then check whether the measured bursts could "
            "plausibly have come from the fitted scheme &mdash; a good "
            "&chi;<sup>2</sup> alone does not say so."
        )

    # -- light-path connection ----------------------------------------------

    def apply_light_path(self) -> dict:
        """Fill the correction factors from a simulated optical light path.

        Reads a light-path graph (or the plugin's easy-mode config, converted),
        simulates it, and maps the resulting excitation and emission matrices
        onto the nuisance group's crosstalk terms. The dye and detector labels
        are taken from the matrices themselves, so a two-dye/two-detector setup
        needs no further input; anything else is reported rather than guessed at,
        because picking the wrong pair silently rescales every corrected
        quantity.

        Returns
        -------
        dict
            The light-path simulation result, or ``{}`` if it could not be run.
        """
        import json
        import pathlib

        source = str(self.lightpath_graph or "").strip()
        if not source:
            from chisurf.plugins.core.lightpath_simulator.core.easy_config import (
                last_config_path,
            )

            source = str(last_config_path())
        path = pathlib.Path(source)
        if not path.is_file():
            self._lightpath_status = (
                f"<b>No light path found.</b> Set a graph file, or configure one "
                f"in the light-path simulator (looked in {path})."
            )
            return {}

        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            if "nodes" not in payload:  # an easy-mode config, not a graph
                from chisurf.core.optical_configuration import build_easy_graph

                payload = build_easy_graph(payload)
            from chisurf.plugins.core.lightpath_simulator.core.workflow import (
                simulate_lightpath,
            )

            result = simulate_lightpath(payload)
            matrices = result["crosstalk_matrices"]
            # The simulator's matrix payload is {rows, columns, values, ...}:
            # excitation is laser x dye, emission is dye x detector.
            dyes = list(matrices["excitation"]["columns"])
            detectors = list(matrices["emission"]["columns"])
            lasers = list(matrices["excitation"]["rows"])
        except Exception as error:  # noqa: BLE001 - reported
            self._lightpath_status = f"<b>Light-path simulation failed:</b> {error}"
            return {}

        if len(dyes) != 2 or len(detectors) != 2:
            self._lightpath_status = (
                f"<b>Ambiguous setup.</b> The light path has {len(dyes)} dyes and "
                f"{len(detectors)} detectors; a two-colour PDA needs exactly two "
                f"of each, so the donor/acceptor and green/red assignment cannot "
                f"be inferred. Dyes: {', '.join(dyes)}. "
                f"Detectors: {', '.join(detectors)}."
            )
            return {}

        apply_lightpath_to_nuisance(
            self.nuisance,
            result,
            donor=dyes[0],
            acceptor=dyes[1],
            green_detector=detectors[0],
            red_detector=detectors[1],
            green_laser=lasers[0] if lasers else None,
        )
        self._lightpath_status = (
            f"Applied {path.name}: donor {dyes[0]} &rarr; {detectors[0]}, "
            f"acceptor {dyes[1]} &rarr; {detectors[1]}"
            + (f", excited at {lasers[0]}" if lasers else "")
            + f".<br>&gamma; = {float(self.nuisance.gamma):.3f}, "
            f"&alpha; = {float(self.nuisance.alpha):.4f}, "
            f"&delta; = {float(self.nuisance.delta):.4f}."
        )
        return result

    def lightpath_html(self) -> str:
        """Return the last light-path application's summary, for the info box.

        A method, for the same reason as :meth:`consistency_html`.
        """
        return self._lightpath_status or (
            "Not applied. Fills leakage, direct excitation and &gamma; from a "
            "simulated optical setup instead of leaving them as guesses."
        )


def get_pda_consistency(fit) -> list:
    """Return the consistency check's measured/expected histograms as curves.

    Plot accessor for the view spec. Empty until
    :meth:`Pda2cModelMixin.run_consistency_check` has run, so the panel is
    blank rather than misleading before the check exists.
    """
    result = getattr(fit.model, "_consistency_result", None)
    if not result:
        return []
    measured = np.asarray(result["hist_measured"], dtype=float)
    expected = np.asarray(result["hist_expected"], dtype=float)
    x = np.arange(measured.size, dtype=float)
    return [
        {"x": x, "y": measured, "label": "measured"},
        {"x": x, "y": expected, "label": "expected (fitted scheme)"},
    ]
