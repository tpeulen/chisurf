"""Typed harness around tttrlib's MLE decay models (fit23/24/25, PhotonMLE).

tttrlib ships the canonical single-molecule / burst lifetime estimators
``fit23``/``fit24``/``fit25``/``fit26``.  They minimise the Poisson maximum-
likelihood statistic ``2I*`` (Maus et al., *Anal. Chem.* 2001) rather than a
least-squares chi-square and are the correct estimators in the low-photon
regime of burst-wise and pixel-wise fluorescence analysis.

Historically every ChiSurf consumer (the burst-MLE wizard, its multiprocessing
worker, and the pixel/molecule image-MLE plugins) constructed and called the
raw tttrlib fitter itself, duplicating the same construction and result-parsing
boilerplate.  This module is the single, tested seam around them:

* :class:`DecayMLESettings` -- the acquisition/instrument description shared by a
  batch of fits (channel width, IRF, background, polarisation corrections).
* :class:`DecayMLE` -- a reusable fitter that builds the underlying tttrlib object
  once and fits many decays through :meth:`DecayMLE.fit`.
* :class:`DecayMLEResult` -- a typed result with named parameter accessors.
* :func:`assemble_vv_vh` -- stack parallel/perpendicular histograms into the
  "VV/VH" layout every MLE decay model expects.

The module imports tttrlib lazily so that importing ChiSurf without a working
tttrlib build does not fail; :data:`HAVE_TTTRLIB` reports availability.
"""

from __future__ import annotations

import dataclasses
import enum
import functools
from collections.abc import Sequence

import numpy as np

try:  # tttrlib is an optional-at-import compiled dependency
    import tttrlib

    HAVE_TTTRLIB = True
except Exception:  # pragma: no cover - exercised only without tttrlib
    tttrlib = None
    HAVE_TTTRLIB = False


#: The models whose score has a soft-BIFL term; the others refuse or ignore the switch.
SOFT_BIFL_MODELS = ("fit23", "fit25")


class DecayMLEModel(str, enum.Enum):
    """The MLE decay models ChiSurf fits with.

    Attributes
    ----------
    FIT23
        Single fluorescence lifetime with anisotropy; free parameters
        ``[tau, gamma, r0, rho]``.
    PHOTONMLE
        Photon-wise single-lifetime and anisotropy model with the same parameter
        and instrument setup contract as Fit23.
    FIT24
        Bi-exponential decay; free parameters
        ``[tau1, gamma, tau2, A2, offset]``.
    FIT25
        Lifetime selection out of four fixed candidates; parameters
        ``[tau1, tau2, tau3, tau4, gamma]`` (the best-describing lifetime is
        returned in ``x[0]``).
    """

    FIT23 = "fit23"
    PHOTONMLE = "photonmle"
    FIT24 = "fit24"
    FIT25 = "fit25"


#: Parameters this facade supplies itself, so callers neither pass nor receive
#: them.  ``fit25``'s ``r0`` is an instrument constant rather than something to
#: fit; the *value* is not restated here, it is read from the registry.
_SUPPLIED_BY_FACADE: dict[str, tuple[str, ...]] = {
    DecayMLEModel.FIT25.value: ("r0",),
}


@functools.cache
def registry_defaults_of(model: DecayMLEModel | str) -> tuple[float, ...]:
    """Default value of every parameter, in slot order, from the registry.

    tttrlib's registry already states each parameter's default, range, unit and
    whether it is fixed by default. Restating any of that here would be a second
    copy that drifts — which is exactly what the packed-vector layouts this
    module used to carry did.

    Parameters
    ----------
    model : DecayMLEModel or str
        Registry name of the estimator.

    Returns
    -------
    tuple of float
        One default per parameter slot, in declaration order.
    """
    name = DecayMLEModel(model).value
    properties = tttrlib.registry("fit")[name]["params_schema"]["properties"]
    return tuple(
        float(properties[p].get("default", 0.0)) for p in tttrlib.decay_fit_parameter_names(name)
    )


@functools.cache
def parameter_names_of(model: DecayMLEModel | str) -> tuple[str, ...]:
    """Ordered names of the *free* input parameters a caller supplies.

    Read from tttrlib's registry rather than restated here, minus whatever
    :data:`_SUPPLIED_BY_FACADE` says this layer fills in on the caller's behalf.
    A disagreement about slot order would be silent, because every slot is a
    ``float``.

    Parameters
    ----------
    model : DecayMLEModel or str
        Registry name of the estimator.

    Returns
    -------
    tuple of str
        Parameter names, in the order the flat vectors use.
    """
    name = DecayMLEModel(model).value
    names = tuple(tttrlib.decay_fit_parameter_names(name))
    supplied = _SUPPLIED_BY_FACADE.get(name, ())
    return tuple(n for n in names if n not in supplied)


# There is deliberately no model-to-class table and no packed-vector layout here
# any more. Both used to be necessary because each estimator was its own class
# with its own arrangement of parameters, setup flags and outputs inside one
# array; tttrlib now describes all of that in its registry, so this module asks
# for a fit by name and lets ``setup_vector``/``result_names`` say what the slots
# mean. Re-introducing a table here would re-introduce the drift it caused.


def assemble_vv_vh(parallel: np.ndarray, perpendicular: np.ndarray) -> np.ndarray:
    """Stack two detection channels into the "VV/VH" layout of the MLE decay models.

    Every MLE decay model expects a single 1-D counting histogram in which
    the parallel (VV) channel is directly followed by the perpendicular (VH)
    channel.  Both channels must have the same number of micro-time bins.

    Parameters
    ----------
    parallel, perpendicular : numpy.ndarray
        Micro-time counting histograms of equal length ``n`` for the parallel
        and perpendicular detection channels.

    Returns
    -------
    numpy.ndarray
        A ``float64`` array of length ``2 * n`` (``[parallel, perpendicular]``).

    Raises
    ------
    ValueError
        If the two channels differ in length.
    """
    p = np.ascontiguousarray(parallel, dtype=np.float64)
    s = np.ascontiguousarray(perpendicular, dtype=np.float64)
    if p.shape != s.shape:
        raise ValueError(f"parallel/perpendicular length mismatch: {p.shape} vs {s.shape}")
    return np.concatenate((p, s))


@dataclasses.dataclass
class DecayMLESettings:
    """Instrument/acquisition description shared by a batch of decay MLE fits.

    Parameters
    ----------
    dt : float
        Width of a single micro-time channel (nanoseconds).
    period : float
        Excitation period of the light source (nanoseconds).
    irf : numpy.ndarray
        Instrument-response counting histogram in VV/VH layout (length ``2*n``).
    background : numpy.ndarray, optional
        Background counting histogram in VV/VH layout (length ``2*n``).  If
        omitted a zero background of the correct length is used.
    g_factor : float, optional
        Polarisation ``G`` factor (detection-efficiency ratio VV/VH).
    l1, l2 : float, optional
        Polarisation mixing corrections of the objective.
    convolution_stop : int, optional
        Last micro-time channel included in the IRF convolution.  When omitted
        the tttrlib default (half the array length) is used.
    p2s_twoIstar : bool, optional
        Optimise ``P + 2S`` instead of ``P`` and ``S`` individually.
    soft_bifl_scatter : bool, optional
        Reduce ``Istar`` by the background contribution ("soft" BIFL scatter). Only for the
        models in :data:`SOFT_BIFL_MODELS`; fit24 raises an error.
    fit_window : tuple of int, optional
        ``(start, stop)`` bins of each polarisation that are fitted. The MLE decay
        models normalise their model over every bin they are given and score
        every bin, so a decay whose bins outside the window are merely zeroed reads
        as *observed zeros* there: the model's tail past the window (1.5 % of a
        4 ns decay cut at 18 ns) is pushed into the window and the fit bends (a
        reference dye fitted at chi2_r 4.0 instead of 1.35). With a window the
        histograms are cut at *stop* (the periodic convolution still adds the
        previous pulses), the bins before *start* are not scored and the
        background pattern is the window's. The model is normalised over the
        window, so an amplitude such as ``gamma`` is a share of the window's
        photons. ``None``: every bin.
    """

    dt: float
    period: float
    irf: np.ndarray
    background: np.ndarray | None = None
    g_factor: float = 1.0
    l1: float = 0.0
    l2: float = 0.0
    convolution_stop: int | None = None
    p2s_twoIstar: bool = False
    soft_bifl_scatter: bool = False
    fit_window: tuple[int, int] | None = None
    polarization_resolved: bool = True

    def __post_init__(self) -> None:
        """Coerce arrays to contiguous ``float64`` and validate their shapes."""
        self.irf = np.ascontiguousarray(self.irf, dtype=np.float64)
        if self.irf.ndim != 1 or self.irf.size % 2 != 0:
            raise ValueError(
                "irf must be a 1-D VV/VH histogram of even length (2*n); "
                f"got shape {self.irf.shape}"
            )
        if self.background is None:
            self.background = np.zeros_like(self.irf)
        else:
            self.background = np.ascontiguousarray(self.background, dtype=np.float64)
            if self.background.shape != self.irf.shape:
                raise ValueError(
                    f"background length must match irf: {self.background.shape} vs {self.irf.shape}"
                )
            # Area-normalise the background so gamma is a true 0..1 fraction.
            #
            # The MLE decay models add the background as ``bg[i] * gamma`` — gamma is
            # the *fraction* of the model that is background, which only holds if
            # the background pattern has unit area. Callers hand us extracted
            # photon histograms summing to thousands of counts; a raw pattern
            # makes gamma an enormous multiplier, so any gamma > 0 blows the model
            # amplitude up by ~sum(bg) and a free-gamma fit diverges to gamma≈1.
            # Normalising here fixes every consumer of this facade at once (the
            # burst batch run and the pixel-/molecule-wise imaging fits); the
            # tttrlib model is left untouched because it is the cross-language
            # reference contract. See okf/subsystems/fluorescence-domain.md.
            bg_sum = float(self.background.sum())
            if bg_sum > 0.0:
                self.background = self.background / bg_sum
        if self.fit_window is not None:
            n = self.irf.size // 2
            start, stop = max(0, int(self.fit_window[0])), min(n, int(self.fit_window[1]))
            self.fit_window = (start, stop) if stop > start else None

    @property
    def n_channels(self) -> int:
        """Number of micro-time channels per detection channel (``n``)."""
        return self.irf.size // 2

    @property
    def fitted_channels(self) -> int:
        """Channels per polarisation the estimator sees: the window's stop, or all."""
        return self.fit_window[1] if self.fit_window is not None else self.n_channels

    def to_fitted(self, values: np.ndarray, *, score_only: bool = False) -> np.ndarray:
        """A full ``VV | VH`` array as the estimator sees it: each half cut at the window's
        stop; with *score_only* also zero before its start (the data and the background,
        which only the window's bins are compared with)."""
        values = np.asarray(values, dtype=np.float64)
        if self.fit_window is None:
            return values
        n, (start, stop) = self.n_channels, self.fit_window
        lead = values.shape[:-1]
        halves = values.reshape(*lead, 2, n)[..., :stop].copy()
        if score_only:
            halves[..., :start] = 0.0
        return halves.reshape(*lead, 2 * stop)

    def to_full(self, values: np.ndarray) -> np.ndarray:
        """The inverse of :meth:`to_fitted` for one ``VV | VH`` array: zeros past the stop."""
        values = np.asarray(values, dtype=np.float64)
        if not self.polarization_resolved and values.size == self.fitted_channels:
            values = np.r_[values, np.zeros_like(values)]
        if self.fit_window is None:
            return values
        n, stop = self.n_channels, self.fit_window[1]
        out = np.zeros((2, n))
        out[:, :stop] = values.reshape(2, stop)
        return out.ravel()


@dataclasses.dataclass
class DecayMLEResult:
    """Typed result of a single decay maximum-likelihood fit.

    Attributes
    ----------
    model_kind : DecayMLEModel
        Which estimator produced this result.
    x : numpy.ndarray
        The optimised parameters, and only those, ordered as
        :func:`parameter_names_of`.  Derived quantities used to share this array —
        ``x[6]`` and ``x[7]`` held anisotropies for ``fit23`` — which meant every
        caller had to know a per-estimator layout.  They now live in
        :attr:`results` under the names tttrlib publishes.
    results : numpy.ndarray
        The fit's result columns, named by :attr:`result_names`.  Every
        estimator reports at least ``twoIstar``, ``converged`` and
        ``iterations``.
    result_names : tuple of str
        Column names of :attr:`results`, taken from the tttrlib registry.
    twoIstar : float
        The ``2I*`` maximum-likelihood goodness-of-fit statistic (lower is
        better; ``~1`` per degree of freedom indicates a good fit).
    fixed : numpy.ndarray
        The fixed-parameter mask that was applied.
    model_curve : numpy.ndarray or None
        The realised model histogram when ``include_model=True`` was requested.
    """

    model_kind: DecayMLEModel
    x: np.ndarray
    twoIstar: float
    fixed: np.ndarray
    results: np.ndarray = dataclasses.field(default_factory=lambda: np.empty(0))
    result_names: tuple[str, ...] = ()
    model_curve: np.ndarray | None = None

    def result(self, name: str, default: float = float("nan")) -> float:
        """Return a named result column, or ``default`` when absent.

        Estimators publish different columns — only ``fit25`` reports
        ``selected_index``, only the polarisation-resolved ones report
        anisotropies — so asking by name keeps a caller working across models.
        """
        try:
            return float(self.results[self.result_names.index(name)])
        except (ValueError, IndexError):
            return default

    def as_dict(self) -> dict[str, float]:
        """Return the named free parameters as a ``{name: value}`` mapping."""
        names = parameter_names_of(self.model_kind)
        return {name: float(self.x[i]) for i, name in enumerate(names)}

    # -- convenience accessors shared across the family -----------------------
    @property
    def tau(self) -> float:
        """Best-describing fluorescence lifetime (ns).

        For ``fit23``/``fit25`` this is ``x[0]``; for ``fit24`` it is the first
        lifetime ``tau1`` (``x[0]``).
        """
        return float(self.x[0])

    @property
    def gamma(self) -> float:
        """Scattered/background fraction of the fit.

        Looked up by name. It used to be ``x[4]`` for ``fit25`` and ``x[1``]
        otherwise — a hard-coded index per model, which is the one thing the
        registry exists to stop anyone writing.
        """
        return self.as_dict()["gamma"]

    @property
    def r_scatter(self) -> float:
        """Scatter-corrected steady-state anisotropy (NaN when not reported)."""
        return self.result("r_scatter")

    @property
    def r_experimental(self) -> float:
        """Experimental (steady-state) anisotropy (NaN when not reported)."""
        return self.result("r_experimental")

    @property
    def converged(self) -> bool:
        """Whether the optimiser met its tolerance rather than hitting a limit.

        Note this does *not* mean the answer is meaningful: a lifetime pushed
        against the excitation period converges onto that bound and still reports
        ``True``, so compare :attr:`tau` against the period when it looks large.
        """
        return bool(self.result("converged", 0.0))


@dataclasses.dataclass
class DecayMLEBatch:
    """What one GIL-released batch of decay MLE fits produced, row by row.

    The batch kernel harvests the *same* outputs per row as the scalar fit — the
    fitted parameters, the objective, and the estimator's derived result columns
    (``r_scatter``, ``r_experimental``, ``converged``, ...). Returning only the
    parameters, as this facade used to, silently turned two populated columns of
    a per-region/per-burst table into ``NaN`` the moment a caller switched to the
    batch path, which is exactly the kind of divergence a batch entry point must
    not have.

    Attributes
    ----------
    model_kind : DecayMLEModel
        Which estimator produced the batch.
    x : numpy.ndarray
        ``(n_rows, n_free)`` fitted parameters, columns ordered as
        :func:`parameter_names_of`.
    twoIstar : numpy.ndarray
        ``(n_rows,)`` ``2I*`` goodness of fit.
    results : numpy.ndarray
        ``(n_rows, n_results)`` result columns, named by :attr:`result_names`.
    result_names : tuple of str
        Column names of :attr:`results`, from the tttrlib registry.
    fixed : numpy.ndarray
        The fix mask that was applied to every row.
    """

    model_kind: DecayMLEModel
    x: np.ndarray
    twoIstar: np.ndarray
    results: np.ndarray
    result_names: tuple[str, ...]
    fixed: np.ndarray

    def result(self, name: str, default: float = float("nan")) -> np.ndarray:
        """Return a named result column for every row, or ``default`` when absent.

        Parameters
        ----------
        name : str
            Result-column name, e.g. ``"r_scatter"``.
        default : float, optional
            Value returned for every row when this estimator has no such column.

        Returns
        -------
        numpy.ndarray
            ``(n_rows,)`` values.
        """
        try:
            return np.asarray(self.results[:, self.result_names.index(name)], dtype=float)
        except (ValueError, IndexError):
            return np.full(self.x.shape[0], default, dtype=float)

    def row(self, i: int) -> DecayMLEResult:
        """Return row *i* as the very :class:`DecayMLEResult` a scalar fit returns.

        This is what makes a batch drop-in: a caller keeps the result-handling it
        already had rather than re-deriving each column from a bare matrix, so
        there is only one place that knows what a fit's output *is*.

        Parameters
        ----------
        i : int
            Row index within the batch.

        Returns
        -------
        DecayMLEResult
            The row's result. :attr:`DecayMLEResult.model_curve` is ``None`` — the
            batch kernel does not keep per-row model histograms.
        """
        return DecayMLEResult(
            model_kind=self.model_kind,
            x=np.asarray(self.x[i], dtype=np.float64),
            results=np.asarray(self.results[i], dtype=np.float64),
            result_names=self.result_names,
            twoIstar=float(self.twoIstar[i]),
            fixed=self.fixed,
            model_curve=None,
        )

    @property
    def stacked(self) -> np.ndarray:
        """``(n_rows, n_free + 1)`` parameters followed by ``2I*``."""
        return np.concatenate(
            (self.x, np.asarray(self.twoIstar, dtype=np.float64)[:, None]), axis=1
        )

    def __len__(self) -> int:
        """Number of rows in the batch."""
        return int(self.x.shape[0])


class DecayMLE:
    """A reusable maximum-likelihood lifetime estimator (an MLE decay model).

    The underlying tttrlib fitter is built once from :class:`DecayMLESettings`
    and reused for every :meth:`fit` call, which is the performance-critical
    path when fitting thousands of bursts or image pixels.

    Parameters
    ----------
    settings : DecayMLESettings
        Instrument/acquisition description.
    model : DecayMLEModel, optional
        Estimator to use (default :attr:`DecayMLEModel.FIT23`).

    Raises
    ------
    RuntimeError
        If tttrlib is not importable in this environment.
    """

    def __init__(
        self,
        settings: DecayMLESettings,
        model: DecayMLEModel = DecayMLEModel.FIT23,
    ) -> None:
        if not HAVE_TTTRLIB:
            raise RuntimeError(
                "tttrlib is required for maximum-likelihood decay fitting but "
                "could not be imported."
            )
        self.settings = settings
        self.model = DecayMLEModel(model)

        name = self.model.value
        setup_kwargs = dict(
            dt=settings.dt,
            period=settings.period,
            g_factor=settings.g_factor,
            l1=settings.l1,
            l2=settings.l2,
            soft_bifl_scatter_flag=settings.soft_bifl_scatter,
            objective="p2s_mle" if settings.p2s_twoIstar else "poisson_mle",
        )
        if not settings.polarization_resolved:
            setup_kwargs.update(
                g_factor=1.0, l1=0.0, l2=0.0, objective="poisson_mle", soft_bifl_scatter_flag=False
            )
        if settings.convolution_stop is not None:
            setup_kwargs["convolution_stop"] = int(settings.convolution_stop)
        if settings.fit_window is not None:
            # The window's stop is where the arrays end. Its start has to be told: channels
            # that are only empty would be read as "no photon came here".
            setup_kwargs["fit_start"] = int(settings.fit_window[0])

        irf = np.ascontiguousarray(settings.to_fitted(settings.irf), dtype=np.float64)
        assert settings.background is not None  # zeros when none was given (__post_init__)
        background = settings.to_fitted(settings.background, score_only=True)
        if not settings.polarization_resolved:
            irf = irf.reshape(2, -1).sum(axis=0)
            background = background.reshape(2, -1).sum(axis=0)
        if settings.fit_window is not None and background.sum() > 0.0:
            background = background / background.sum()  # the window's share is the pattern
        background = np.ascontiguousarray(background, dtype=np.float64)

        # The model is immutable and caches what it derives from the IRF, so it
        # is built once here and shared by every fit; only the problem carries
        # per-fit state.
        setup = list(tttrlib.setup_vector(name, **setup_kwargs))
        #: The model's setup vector as the burst pipeline takes it (``pipeline_entry``).
        self.setup = list(setup)
        if self.model == DecayMLEModel.PHOTONMLE:
            # two values of PhotonMLE's own: a second place for the start, and VV/VH or one curve
            setup.append(0.0)
            setup.append(float(settings.polarization_resolved))
        self._fit = tttrlib.DecayFit2(name, setup, irf.tolist())
        self._problem = tttrlib.DecayFitProblem(
            2 if settings.polarization_resolved else 1, settings.fitted_channels, settings.dt
        )
        self._problem.irf = tttrlib.VectorDouble(irf.tolist())
        self._problem.background = tttrlib.VectorDouble(background.tolist())
        self._n_parameters = self._fit.n_parameters(self._problem)
        self._result_names = tuple(tttrlib.result_names(name))

    @classmethod
    def from_batch_config(cls, cfg: dict) -> DecayMLE:
        """The estimator of one detector's batch configuration (``BurstMleSession.batch_config``).

        The batch worker, the state split, the native burst pipeline and the interactive
        preview all build through here, so their fits agree by construction.
        """
        return cls(
            DecayMLESettings(
                dt=float(cfg["dt"]),
                irf=np.asarray(cfg["irf"], dtype=np.float64),
                background=np.asarray(cfg["bg"], dtype=np.float64),
                period=float(cfg["period"]),
                g_factor=float(cfg["g_factor"]),
                l1=float(cfg["l1"]),
                l2=float(cfg["l2"]),
                p2s_twoIstar=bool(cfg["p2s_twoIstar"]),
                soft_bifl_scatter=bool(cfg["BIFL_scatter"]),
                fit_window=cfg.get("fit_window"),
                polarization_resolved=bool(cfg.get("polarization_resolved", True)),
            ),
            model=DecayMLEModel(cfg.get("model", "fit23")),
        )

    def pipeline_entry(
        self, initial_values: Sequence[float], fixed: Sequence[int] | None = None
    ) -> dict:
        """What tttrlib's ``BurstPipeline`` needs to fit with this estimator: the setup vector,
        the fitted IRF and background halves, the full start vector, the link codes, the fitted
        bins and where ``converged`` sits among the results."""
        x0 = np.ascontiguousarray(initial_values, dtype=np.float64)
        fixed_arr = (
            np.zeros(x0.size, dtype=np.int16)
            if fixed is None
            else np.ascontiguousarray(np.ravel(fixed), dtype=np.int16)
        )
        window = self.settings.fit_window
        return {
            "setup": list(self.setup),
            "irf": list(self._problem.irf),
            "background": list(self._problem.background),
            "x0": self._parameters(x0),
            "link": self._links(fixed_arr),
            "fit_start": int(window[0]) if window else 0,
            "fit_stop": int(window[1]) if window else int(self.settings.n_channels),
            "converged_index": (
                self._result_names.index("converged") if "converged" in self._result_names else -1
            ),
        }

    @property
    def n_channels(self) -> int:
        """Number of micro-time channels per detection channel."""
        return self.settings.n_channels

    @property
    def parameter_names(self) -> tuple[str, ...]:
        """Ordered names of the free input parameters for this estimator."""
        return parameter_names_of(self.model)

    def fit(
        self,
        data: np.ndarray,
        initial_values: Sequence[float],
        fixed: Sequence[int] | None = None,
        include_model: bool = False,
    ) -> DecayMLEResult:
        """Fit one VV/VH-format decay histogram by maximum likelihood.

        Parameters
        ----------
        data : numpy.ndarray
            Experimental counting histogram in VV/VH layout (length ``2*n``).
            Use :func:`assemble_vv_vh` to build it from two channels.
        initial_values : sequence of float
            Initial values of the free parameters, ordered as
            :attr:`parameter_names`.
        fixed : sequence of int, optional
            Per-parameter fix mask (``1`` = fixed, ``0`` = optimised), same
            length as ``initial_values``.  Defaults to all-free.
        include_model : bool, optional
            When *True*, the realised model histogram is returned in
            :attr:`DecayMLEResult.model_curve`.

        Returns
        -------
        DecayMLEResult
            The optimised parameters and ``2I*`` goodness of fit.
        """
        x0 = np.ascontiguousarray(initial_values, dtype=np.float64)
        fixed_arr = (
            np.zeros(x0.size, dtype=np.int16)
            if fixed is None
            else np.ascontiguousarray(fixed, dtype=np.int16)
        )
        data_arr = np.ascontiguousarray(
            self.settings.to_fitted(np.ravel(data), score_only=True), dtype=np.float64
        )
        if not self.settings.polarization_resolved:
            data_arr = data_arr.reshape(2, -1).sum(axis=0)
        self._problem.data = tttrlib.VectorDouble(data_arr.ravel().tolist())

        out = self._fit.fit(self._parameters(x0), self._constraints(fixed_arr), self._problem)

        return DecayMLEResult(
            model_kind=self.model,
            x=np.asarray(out.parameters, dtype=np.float64),
            results=np.asarray(out.results, dtype=np.float64),
            result_names=self._result_names,
            twoIstar=float(out.objective),
            fixed=fixed_arr,
            model_curve=(
                self.settings.to_full(np.asarray(self._problem.model, dtype=np.float64))
                if include_model
                else None
            ),
        )

    def _parameters(self, x0: np.ndarray) -> list[float]:
        """Pad the caller's free parameters out to the model's full vector.

        ``fit25`` is the only asymmetry: it takes ``r0`` as a fixed instrument
        constant rather than something a caller tunes, so it is supplied here
        rather than being demanded of every caller. Its value comes from the
        registry — this module does not carry a copy of it.
        """
        values = [float(v) for v in x0[: self._n_parameters]]
        defaults = registry_defaults_of(self.model)
        while len(values) < self._n_parameters:
            values.append(defaults[len(values)])
        if not self.settings.polarization_resolved:
            for key in ("r0", "rho"):
                if key in self.parameter_names:
                    values[self.parameter_names.index(key)] = 0.0 if key == "r0" else 1.0
        return values

    def _constraints(self, fixed_arr: np.ndarray):
        """The fix mask as tttrlib's constraints (:meth:`_links`)."""
        return tttrlib.DecayFitConstraints(tttrlib.VectorInt32(self._links(fixed_arr)))

    def _links(self, fixed_arr: np.ndarray) -> list[int]:
        """Translate the fix mask into tttrlib's link codes (-1 held, 0 free).

        A parameter the caller did not mention is held: the vector may be longer
        than the mask (see :meth:`_parameters`), and inventing freedom for a slot
        nobody asked about is how ``r0`` would silently start being fitted.
        """
        codes = [
            -1 if (i >= fixed_arr.size or int(fixed_arr[i])) else 0
            for i in range(self._n_parameters)
        ]
        if not self.settings.polarization_resolved:
            for key in ("r0", "rho"):
                if key in self.parameter_names:
                    codes[self.parameter_names.index(key)] = -1
        return codes

    __call__ = fit

    def fit_many(
        self,
        data: np.ndarray,
        initial_values: Sequence[float] | np.ndarray,
        fixed: Sequence[int] | None = None,
    ) -> DecayMLEBatch:
        """Fit a whole matrix of decays in one GIL-released C++ call.

        Every row of ``data`` is fitted, looping in C++ with the Python GIL
        released for the *whole* batch — so several threads each calling
        ``fit_many`` on a chunk run in true parallel (unlike per-row :meth:`fit`,
        whose per-call GIL handoff does not scale).

        Every estimator supports this: the batch loop is part of the fit
        interface rather than something each model had to provide, so there is no
        longer a set of "estimators with a native batch kernel" and a set without.

        Parameters
        ----------
        data : numpy.ndarray
            ``(n_rows, 2*n_channels)`` matrix of VV/VH-format histograms.
        initial_values : sequence of float or numpy.ndarray
            The free parameters named in :func:`parameter_names_of` for this
            estimator (``[tau, gamma, r0, rho]`` for fit23; ``[tau1, gamma, tau2,
            A2, offset]`` for fit24; ``[tau1, tau2, tau3, tau4, gamma]`` for
            fit25). Either one start vector shared by every row, or an
            ``(n_rows, n_free)`` matrix giving each row its own — a per-row start
            is what lets a caller batch rows that would otherwise need separate
            calls only because they begin from different guesses.
        fixed : sequence of int, optional
            Per-parameter fix mask applied to every row (default all-free).

        Returns
        -------
        DecayMLEBatch
            Fitted parameters, ``2I*`` and the estimator's derived result columns
            per row. :meth:`DecayMLEBatch.row` hands back the same
            :class:`DecayMLEResult` a scalar :meth:`fit` would have produced.
        """
        data_arr = np.ascontiguousarray(data, dtype=np.float64)
        if data_arr.ndim != 2:
            raise ValueError("data must be a 2-D (n_rows, 2*n_channels) matrix")
        data_arr = np.ascontiguousarray(self.settings.to_fitted(data_arr, score_only=True))
        if not self.settings.polarization_resolved:
            data_arr = np.ascontiguousarray(data_arr.reshape(data_arr.shape[0], 2, -1).sum(axis=1))
        n_rows = int(data_arr.shape[0])
        x0_free = np.ascontiguousarray(initial_values, dtype=np.float64)
        n_free = x0_free.shape[-1] if x0_free.ndim else x0_free.size
        fixed_arr = (
            np.zeros(n_free, dtype=np.int16)
            if fixed is None
            else np.ascontiguousarray(fixed, dtype=np.int16)
        )
        if x0_free.ndim == 2:
            if x0_free.shape[0] != n_rows:
                raise ValueError(
                    f"per-row initial_values has {x0_free.shape[0]} rows but data has {n_rows}"
                )
            packed = [v for row in x0_free for v in self._parameters(row)]
        else:
            packed = self._parameters(x0_free)

        batch = self._fit.fit_many(
            self._problem,
            data_arr.ravel().tolist(),
            n_rows,
            int(data_arr.shape[1]),
            packed,
            self._constraints(fixed_arr),
        )

        parameters = np.asarray(batch.parameters, dtype=np.float64).reshape(
            n_rows, self._n_parameters
        )
        # Report the parameters this facade *names*, which is not always all of
        # them: fit25's r0 is an instrument constant supplied by
        # :meth:`_parameters`, not something a caller passed in or can read back
        # by position. Returning it would shift every column a caller indexes by
        # :func:`parameter_names_of`.
        n_named = len(parameter_names_of(self.model))
        results = np.asarray(batch.results, dtype=np.float64)
        n_results = len(self._result_names)
        results = (
            results.reshape(n_rows, n_results)
            if n_results and results.size
            else np.empty((n_rows, 0), dtype=np.float64)
        )
        return DecayMLEBatch(
            model_kind=self.model,
            x=np.ascontiguousarray(parameters[:, :n_named]),
            twoIstar=np.asarray(batch.objective, dtype=np.float64),
            results=results,
            result_names=self._result_names,
            fixed=fixed_arr,
        )
