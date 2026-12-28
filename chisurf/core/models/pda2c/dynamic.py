"""Dynamic two-state PDA model (dual-color).

This model describes single-molecule FRET Photon Distribution Analysis of a
system that interconverts between **two conformational states** during the
observation (burst / time window). It is the ChiSurf counterpart of PAM's
``PDAFit`` *dynamic model* (``DynamicSystem = 1``), restricted to two colours.

Physics
-------
Each state ``i`` has a Gaussian inter-dye distance distribution
(``R_i`` ± ``s_i``) and therefore a mean per-photon green (donor-channel)
probability ``pG_i`` obtained from the FRET efficiency and the usual
excitation/emission/crosstalk description (see
:func:`chisurf.core.models.pda2c.common.green_probability_from_efficiency`).

For a molecule observed over a window, the *fraction of time* ``f`` spent in
state 1 is a random variable whose distribution follows the exact occupation
time of a two-state Markov (telegraph) process with stationary initial
condition. It has two boundary masses (spent the whole window in one state) and
an interior density expressed through modified Bessel functions:

    w(f) = e^{-a f - b (1-f)} [ (p1 a + p2 b) I0(z)
             + sqrt(ab / (f(1-f))) (p1 f + p2 (1-f)) I1(z) ],
    z = 2 sqrt(a b f (1-f)),
    a = k1 T = K (1 - p1),   b = k2 T = K p1,

with steady-state occupancy ``p1`` of state 1 and a single dimensionless
exchange parameter ``K = (k1 + k2) T``, the window in units of the relaxation time
``1 / (k1 + k2)``. The mean number of transitions per window is ``2 p1 (1 - p1) K``.

Rate, not shape parameter
-------------------------
Only ``K`` enters the distribution, so a single dataset cannot separate the rate
from the observation time: fast exchange watched briefly and slow exchange
watched for longer give the same histogram. The fitted parameter is nevertheless
the **rate** ``k_ex = k1 + k2`` in Hz, and the model multiplies it by its own
dataset's observation time (:attr:`observation_time`). That costs nothing on one
dataset and buys the thing that was missing: read the same file at several
fixed-width time bins (``Pda2cReader(segmentation="time-bins")`` with several
``tw_configs``) and fit them together with ``k_ex`` linked, and one rate now has
to explain every bin width at once. That is the time-binned dynamic analysis, and
it is where the rate becomes a measurement rather than a shape parameter.

Under a burst search the window durations vary, so the observation time is only
their lower bound and the rate inherits that approximation — fixed-width binning
is what makes it exact.

The time-averaged per-photon green probability for a molecule with time
fraction ``f`` is ``pG(f) = f pG1 + (1 - f) pG2`` (equal-brightness
assumption). The resulting amplitude/probability spectrum is handed to
:class:`tttrlib.Pda`.

Limiting behaviour (used as the headless acceptance test):

* ``K -> 0`` (slow exchange): only the boundary masses survive, giving two
  static populations at ``pG1`` and ``pG2`` with weights ``p1``/``p2`` — i.e.
  the static two-state result.
* ``K -> inf`` (fast exchange): the distribution collapses onto ``f = p1``,
  giving a single averaged population at ``p1 pG1 + p2 pG2``.
"""

from __future__ import annotations

from functools import lru_cache

import numpy as np
import tttrlib

import chisurf as cs
import chisurf.core.fluorescence
import chisurf.core.models.fret_parameters
from chisurf.core.fitting.parameter import FittingParameter, FittingParameterGroup
from chisurf.core.fluorescence.general import distance_to_fret_efficiency
from chisurf.core.math.functions.distributions import normal_distribution
from chisurf.core.math.special import i0e, i1e
from chisurf.core.models.model import ModelCurve
from chisurf.core.models.pda2c.common import (
    Pda2cModelMixin,
    green_probability_from_efficiency,
    mask_zero_photon_bins,
    pda_1d_residuals_from_s1s2,
    pda_observation_time,
    resolve_fit_settings,
)
from chisurf.core.models.pda2c.nusiance import Pda2cFretNuisance


class Pda2cDynamicStates(FittingParameterGroup):
    """Two exchanging states (R, sigma) plus occupancy and exchange rate."""

    def __init__(self, name: str = "pda_dynamic_states", **kwargs):
        """Initialize the two-state parameter group."""
        super().__init__(name=name, **kwargs)
        self._R1 = FittingParameter(
            value=40.0,
            name="R1",
            lb=1.0,
            ub=200.0,
            bounds_on=True,
            label_text="R<sub>1</sub>",
            description="Mean donor-acceptor distance of state 1 (Angstrom).",
        )
        self._s1 = FittingParameter(
            value=6.0,
            name="s1",
            lb=0.5,
            ub=50.0,
            bounds_on=True,
            label_text="s<sub>1</sub>",
            description="Width of the distance distribution of state 1 (Angstrom).",
        )
        self._R2 = FittingParameter(
            value=60.0,
            name="R2",
            lb=1.0,
            ub=200.0,
            bounds_on=True,
            label_text="R<sub>2</sub>",
            description="Mean donor-acceptor distance of state 2 (Angstrom).",
        )
        self._s2 = FittingParameter(
            value=6.0,
            name="s2",
            lb=0.5,
            ub=50.0,
            bounds_on=True,
            label_text="s<sub>2</sub>",
            description="Width of the distance distribution of state 2 (Angstrom).",
        )
        self._x1 = FittingParameter(
            value=0.5,
            name="x1",
            lb=0.0,
            ub=1.0,
            bounds_on=True,
            label_text="x<sub>1</sub>",
            description="Equilibrium fraction of state 1 (0..1).",
        )
        # Total exchange rate k1 + k2, in Hz. The model converts it to the
        # dimensionless K = (k1+k2)*T with the dataset's observation time, so a
        # global fit over several time-bin widths shares one absolute rate --
        # which is the only way the rate is identifiable at all. A single
        # dataset determines only the product.
        self._kex = FittingParameter(
            value=500.0,
            name="k_ex",
            lb=0.0,
            ub=1e9,
            bounds_on=True,
            label_text="k<sub>ex</sub>[Hz]",
            description="Total exchange rate k1+k2 (Hz). Converted to dimensionless K=(k1+k2)*T.",
        )

    R1 = property(lambda s: s._R1.value)
    s1 = property(lambda s: s._s1.value)
    R2 = property(lambda s: s._R2.value)
    s2 = property(lambda s: s._s2.value)
    x1 = property(lambda s: float(np.clip(s._x1.value, 0.0, 1.0)))
    k_ex = property(lambda s: max(0.0, float(s._kex.value)))


def two_state_occupation_quadrature(p1: float, k_ex: float, n_nodes: int = 1024):
    r"""Return nodes and weights over the time fraction spent in state 1.

    A molecule starts in state 1 with probability :math:`p_1` and leaves the states at the rates
    :math:`a = K (1 - p_1)` and :math:`b = K p_1` per window. Summed over all numbers of
    switches (alternating exponential dwell times), the fraction :math:`f` of the window spent
    in state 1 has the density

    .. math::

        w(f) = e^{-a f - b (1-f)} \Big[ (p_1 a + p_2 b) I_0(z)
             + \sqrt{\tfrac{ab}{f(1-f)}}\, (p_1 f + p_2 (1-f)) I_1(z) \Big],
        \qquad z = 2 \sqrt{a b f (1-f)},

    and two atoms: a molecule that never switched has :math:`f = 1` (probability
    :math:`p_1 e^{-a}`) or :math:`f = 0` (:math:`p_2 e^{-b}`).

    The density is smooth, and with :math:`f = \sin^2\theta` its exponential factor becomes
    :math:`e^{-K \sin^2(\theta - \theta_0)}`. Gauss-Legendre nodes over the part of
    :math:`\theta` where that is not negligible give the sum, the mean and the variance to
    about 1e-6 with 41 nodes, at any exchange rate. An inversion of the characteristic function
    on a regular grid, used before, rings at the edges of the density: at ``p1 = 0.1`` and
    ``k_ex = 20`` its variance was 2.1 times the true one with 41 nodes, 1.2 times with 512.

    Parameters
    ----------
    p1 : float
        Steady-state occupancy of state 1.
    k_ex : float
        Dimensionless exchange rate ``(k1 + k2) * T``, the observation window in
        units of the relaxation time. Zero is the static limit.
    n_nodes : int
        Number of nodes, the atom at 0 included.

    Returns
    -------
    fractions : numpy.ndarray
        Time fractions in ``[0, 1]``, ascending, with the boundary atoms first and last.
    weights : numpy.ndarray
        Normalised weights summing to one.
    """
    p1 = float(np.clip(p1, 0.0, 1.0))
    p2 = 1.0 - p1
    k_ex = max(float(k_ex), 0.0)
    a, b = k_ex * p2, k_ex * p1  # 1->2 and 2->1 rates times the window

    x, dx = _legendre(max(1, int(n_nodes) - 1))
    centre = np.arcsin(np.sqrt(p1))
    reach = np.arcsin(min(1.0, 6.0 / np.sqrt(k_ex))) if k_ex > 0.0 else 0.5 * np.pi
    low, high = max(0.0, centre - reach), min(0.5 * np.pi, centre + reach)
    theta = low + 0.5 * (high - low) * (x + 1.0)
    sin, cos = np.sin(theta), np.cos(theta)
    f = sin**2
    z = 2.0 * np.sqrt(a * b) * sin * cos
    # w(f) df/dtheta; i0e and i1e hold exp(-z), so nothing overflows at fast exchange
    density = np.exp(-((np.sqrt(a) * sin - np.sqrt(b) * cos) ** 2)) * (
        (p1 * a + p2 * b) * i0e(z) * 2.0 * sin * cos
        + 2.0 * np.sqrt(a * b) * (p1 * f + p2 * cos**2) * i1e(z)
    )
    fractions = np.concatenate(([0.0], f, [1.0]))
    weights = np.concatenate(
        ([p2 * np.exp(-b)], density * dx * 0.5 * (high - low), [p1 * np.exp(-a)])
    )
    return fractions, weights / weights.sum()


@lru_cache(maxsize=16)
def _legendre(n: int) -> tuple[np.ndarray, np.ndarray]:
    """Return the Gauss-Legendre nodes and weights on ``[-1, 1]``."""
    return np.polynomial.legendre.leggauss(n)


class Pda2cDynamicTwoStateModel(Pda2cModelMixin, ModelCurve):
    """Dynamic two-state (dual-color) PDA model."""

    name = "PDA2c-dynamic-2-state"

    #: Declarative AutoForm layout.
    view_spec_file = "dynamic.view.json"

    def __init__(
        self,
        fit: cs.core.fitting.fit.Fit,
        nuisance: Pda2cFretNuisance | None = None,
        states: Pda2cDynamicStates | None = None,
        n_grid: int = 41,
        **kwargs,
    ):
        """Initialize the dynamic two-state PDA model.

        Parameters
        ----------
        fit : cs.core.fitting.fit.Fit
            Fit object holding the experimental PDA data.
        nuisance : Pda2cFretNuisance, optional
            Correction/nuisance parameter group.
        states : Pda2cDynamicStates, optional
            Two-state distance / occupancy / exchange group.
        n_grid : int
            Number of nodes over the time fraction
            (:func:`two_state_occupation_quadrature`), each a species of the
            histogram engine.
        **kwargs
            Forwarded to the parent constructor.
        """
        super().__init__(fit, **kwargs)
        self.nuisance = nuisance or Pda2cFretNuisance(name="pda_fret_nuisance", fit=fit, **kwargs)
        self.states = states or Pda2cDynamicStates(name="pda_dynamic_states", fit=fit, **kwargs)
        self.fret_parameters = chisurf.core.models.fret_parameters.FRETParameters()
        self.n_grid = int(n_grid)
        kw_pda = {
            "hist2d_nmax": fit.data.pda["maximum_number_of_photons"],
            "hist2d_nmin": fit.data.pda["minimum_number_of_photons"],
            "pF": fit.data.pda["ps"],
        }
        self.pda = tttrlib.Pda(**kw_pda)
        # Which 1D projection of the S1S2 matrix the fit runs on, how it is
        # binned, and under which counting statistic (see Pda2cFitSettings).
        self.fit_settings = resolve_fit_settings(None, None)
        self.residual_mode = "1D"

    def get_state(self) -> dict:
        """Return shared projection settings and occupation-time grid size."""
        state = super().get_state()
        state["n_grid"] = self.n_grid
        return state

    def set_state(self, state: dict) -> None:
        """Restore the scientific integration resolution.

        Parameters
        ----------
        state : dict
            State produced by :meth:`get_state`.
        """
        count = state.get("n_grid")
        if type(count) is not int or count < 2:
            raise ValueError("invalid PDA occupation-time grid")
        self.n_grid = count
        super().set_state(state)

    # -- helpers ------------------------------------------------------------
    @property
    def observation_time(self) -> float:
        """Return the dataset's observation time in seconds.

        See :func:`chisurf.core.models.pda2c.common.pda_observation_time`.
        """
        return pda_observation_time(self.fit)

    @property
    def transitions_per_window(self) -> float:
        """Return the dimensionless exchange ``K = (k1 + k2) * T``.

        The quantity the occupation-time distribution actually depends on, and
        the only one a *single* dataset can determine: the same shape results
        from a fast rate in a short window and a slow one in a long window.
        Fitting several bin widths together breaks that degeneracy, because one
        rate has to explain all of them.
        """
        return self.states.k_ex * self.observation_time

    def _mean_green_probability(self, R: float, sigma: float, r, E, pG) -> float:
        """Return the state's Gaussian-averaged per-photon green probability."""
        if sigma <= 0.0:
            e = distance_to_fret_efficiency(np.array([R]), self.fret_parameters.forster_radius)
            return float(green_probability_from_efficiency(e, self.nuisance)[0])
        g = normal_distribution(x=r, loc=float(R), scale=float(sigma), norm=False)
        s = float(np.sum(g))
        if s <= 0.0:
            return 0.5
        return float(np.sum((g / s) * pG))

    def _update_model(self, verbose: bool | None = None, **kwargs):
        """Build the two-state dynamic probability spectrum and update the curve."""
        st = self.states
        r = chisurf.core.fluorescence.rda_axis
        R0 = self.fret_parameters.forster_radius
        E = distance_to_fret_efficiency(r, R0)
        pG = green_probability_from_efficiency(E, self.nuisance)

        pG1 = self._mean_green_probability(st.R1, st.s1, r, E, pG)
        pG2 = self._mean_green_probability(st.R2, st.s2, r, E, pG)

        p1 = st.x1
        K = self.transitions_per_window

        # Time-fraction distribution, including the two boundary atoms (a
        # molecule that never switched).
        f, amps = two_state_occupation_quadrature(p1, K, n_nodes=self.n_grid)
        pch1 = f * pG1 + (1.0 - f) * pG2

        # Optional donor-only fraction (shares the Gaussian model's semantics).
        xD0 = float(np.clip(self.fret_parameters.xDOnly, 0.0, 1.0))
        if xD0 > 0.0:
            amps = amps * (1.0 - xD0)
            # Donor-only per-photon green probability at E = 0.
            pG_d0 = float(green_probability_from_efficiency(np.array([1e-9]), self.nuisance)[0])
            amps = np.concatenate(([xD0], amps))
            pch1 = np.concatenate(([pG_d0], pch1))

        prob_spectrum = np.empty(amps.size * 2, dtype=np.float64)
        prob_spectrum[0::2] = amps
        prob_spectrum[1::2] = pch1

        self.pda.background_ch1 = self.nuisance.BG
        self.pda.background_ch2 = self.nuisance.BR
        self.pda.set_probability_spectrum_ch1(prob_spectrum.tolist())

        s1s2_model = np.asarray(self.pda.s1s2, dtype=float)
        shp = (getattr(self.fit.data, "pda", None) or {}).get("shape")
        if shp is not None and len(shp) == 2:
            ny, nx = int(shp[0]), int(shp[1])
            s1s2_model = s1s2_model[:ny, :nx]

        y = s1s2_model.ravel(order="C")
        total_data = float(np.sum(self.fit.data.y))
        total_model = float(np.sum(y))
        if total_model > 0.0:
            y = y * (total_data / total_model)
        x = np.arange(y.size)
        self.d = np.vstack((x, y))

    def _get_1d_residuals(self, fit) -> np.ndarray:
        """Compute 1D weighted residuals from the S1S2 histogram."""
        wres = pda_1d_residuals_from_s1s2(
            fit=fit,
            pda_obj=self.pda,
            settings=self.fit_settings,
        )
        return wres

    def get_wres(self, fit, xmin: int | None = None, xmax: int | None = None) -> np.ndarray:
        """Return weighted residuals (1D projection by default)."""
        import chisurf.core.fitting as _fitting

        if getattr(self, "residual_mode", "1D") == "1D":
            return self._get_1d_residuals(fit)
        if xmin is None:
            xmin = fit.xmin
        if xmax is None:
            xmax = fit.xmax
        wres = _fitting.calculate_weighted_residuals(fit.data, self, xmin=xmin, xmax=xmax)
        return mask_zero_photon_bins(fit, xmin, wres)
