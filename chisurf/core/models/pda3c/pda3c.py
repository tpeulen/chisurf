r"""Three-colour PDA fitting model and its GUI surface.

Wraps the compute core in :mod:`chisurf.core.fluorescence.pda3c` as a ChiSurf
fitting model, so three-colour PDA is reachable from the add-fit flow like any
other model. The compute definition lives here; the editor layout is declared
separately in ``pda3c.view.json``.

What is fitted
--------------
Species are trivariate Gaussians over $(R_{GR}, R_{BG}, R_{BR})$ with a full
covariance — the off-diagonals are the point of three-colour FRET, since three
separate two-colour experiments give three marginals and can never say whether
the distances move *together*. Widths and correlations are the user-facing
parameterisation; the covariance is rebuilt (and repaired to positive definite)
on every evaluation.

The objective
-------------
This is a **burst likelihood**, not a histogram chi-square, so the residual is
built to make the two comparable. Each burst contributes its multinomial
**deviance** against the saturated model that puts the observed fraction in each
channel,

.. math::

    r_j = \sqrt{2\,\big(\ell^{\text{sat}}_j - \ell_j\big)},

so :math:`\sum_j r_j^2 = \text{const} - 2\log L`. Minimising the sum of squares
is therefore exactly maximising the likelihood — the saturated term is
parameter-independent and cannot move the optimum — and the reported number is
a deviance rather than an arbitrary log-likelihood. This is the same reasoning
behind the Poisson deviance the two-colour PDA models use.

**Read** :math:`\chi^2_r` **here as relative, not absolute.** The saturated
model has three free cells per burst, so the deviance is a
:math:`3n`-parameter model against a handful — and with tens of photons split
over three channels the per-cell counts are far too small for the usual
asymptotics. Measured on simulated data at the true parameters it settles
around 2.4, essentially independent of dataset size, rather than at one. It is
therefore a sound way to compare fits of the *same* data, and a poor way to
decide in absolute terms whether a model is adequate; for that, use a
parametric bootstrap of the kind `chisurf.core.models.pda2c.consistency`
performs for two colours.

**The support-plane interval is too narrow on this objective; use MCMC.**
Both routes bracket the true value, but their widths disagree and the gap grows
with dataset size. Narrowed down as follows.

*It is not an unconverged chain.* At 5000 bursts the MCMC width is 0.498, 0.486
and 0.497 for 600, 3000 and 12 000 steps, with the effective sample size rising
104 -> 1914, split-R-hat at 1.00 and acceptance ~0.35. The sampled width is
real.

*Two separate faults, which is why the ratio looked n-dependent.*

1. **Wrong threshold for a likelihood.** `chi2_threshold` applies the F-test
   form `chi2r_min (1 + k/nu F)`, which rescales by `chi2r_min` — correct for
   least squares with an *unknown* variance, wrong for a deviance, whose scale
   is already fixed by the likelihood. The right level is the plain
   likelihood-ratio one, `delta chi2 = 6.63` at 99% and one parameter. Using it,
   the interval widths become 0.883 and 0.489 at 1500 and 5000 bursts against
   MCMC's 0.897 and 0.497 — agreement to 2%, and the correct `1/sqrt(n)`
   scaling. The F-test form inflates by `sqrt(chi2r) ~ 1.5`.
2. **The scan reports its own grid edge.** `adaptive_chi2_scan` returned a
   **three-point, one-sided** grid whose maximum sat *at* the threshold without
   crossing it, and the reported interval was exactly that grid's span. So the
   number was not a crossing at all, which is why it also failed to scale.

The two errors push in opposite directions — the threshold too high, the scan
too narrow — and their ratio drifts with `n`, which is what made the
disagreement look mysterious. Both were in shared fitting code and affected
any model whose `chi2r` sits far from one, not just PDA3c.

**Both are fixed (2026-09-02, BUG-10):** `chi2_threshold` takes an
``objective`` switch and this model declares ``objective_type =
"likelihood"``, so its scans use the likelihood-ratio level; and the scan's
crossing detection refuses a terminal graze — a curve that touches the
threshold without exceeding it yields ``None`` rather than the scan's own
grid edge. The measurements above are the acceptance evidence: with the
corrected threshold the support plane agrees with MCMC to 2% and scales as
`1/sqrt(n)`.

Fitting a kinetic scheme
------------------------
The exchange scheme is the general
:class:`~chisurf.core.fitting.kinetics.RateMatrixParameters` — one state per
distance population, every ``k_ij`` an ordinary fitting parameter — so a
three-colour dynamic fit can *recover* a scheme rather than only be told one.
Nothing here is three-colour except the default: the rates start at zero, and
an all-zero scheme reads as "no scheme", which keeps the static mixture and the
two-state ``K_ex`` route the defaults.

Checked on bursts of 60 and 50 photons simulated by an independent route: distances of every state
drawn per burst, occupation times sampled, photons split multinomially.

*Two states* are averaged over the distances of both states and over the exact distribution of the
occupation time, and the model is the static mixture when nothing switches. 200 and 300 per second
in a window of 2 ms come out within the error bars.

*Three states and more* are collapsed to their mean probabilities before sampled occupation times
mix them. The width of the distances is then missing in the bursts, and the rates come out fast by
some tens of percent, whatever the number of trajectories: **read them as exchange timescales, not
as rates.** Their order of magnitude and the comparison between conditions are sound. Tracked in
``okf/references/known-issues.md``.

The displayed curve
-------------------
The three proximity-ratio histograms (``F_BG/N_blue``, ``F_BR/N_blue``,
``F_GR/N_green``) concatenated. They are computed **analytically**, not by
Monte-Carlo: a marginal of a multinomial is a binomial, so the predicted
histogram is a sum of binomial pmfs over the observed burst-size distribution
and the quadrature nodes. Deterministic and cheap, where resampling would be
neither.
"""

from __future__ import annotations

import functools

import numpy as np

import chisurf as cs
from chisurf.core.fitting.kinetics import RateMatrixParameters
from chisurf.core.fitting.parameter import FittingParameter, FittingParameterGroup
from chisurf.core.fluorescence.kinetics import transitions_per_window
from chisurf.core.fluorescence.pda3c import (
    BurstCounts,
    ThreeColorSetup,
    ThreeColorSpecies,
    covariance_from_statistics,
    distances_to_matrix,
    relative_brightness,
)
from chisurf.core.fluorescence.pda3c.likelihood import log_multinomial_pmf
from chisurf.core.models.model import ModelCurve

#: Bin edges of each displayed proximity-ratio histogram.
N_RATIO_BINS = 41


#: Points of the average over the occupancy and the distances of two exchanging states.
EXCHANGE_POINTS = 4096


@functools.lru_cache(maxsize=4)
def _exchange_points(n: int) -> tuple[np.ndarray, np.ndarray]:
    """Quantiles of the occupancy ``(n,)`` and standard normal numbers ``(n, 2 states, 3 distances)``.

    The same at every call: evenly spaced quantiles, each with its own distances from a
    low-discrepancy sequence (the additive recurrence of the generalised golden ratio, Box-Muller
    transformed), brought to mean zero and unit covariance.
    """
    ratio = 2.0
    for _ in range(60):  # ratio**7 = ratio + 1
        ratio = (1.0 + ratio) ** (1.0 / 7.0)
    u = np.mod(0.5 + np.arange(1, n + 1)[:, None] * ratio ** -np.arange(1.0, 7.0), 1.0)
    radius, angle = np.sqrt(-2.0 * np.log(1.0 - u[:, :3])), 2.0 * np.pi * u[:, 3:]
    z = np.hstack([radius * np.cos(angle), radius * np.sin(angle)])
    z -= z.mean(axis=0)
    z = np.linalg.solve(np.linalg.cholesky(z.T @ z / n), z.T).T
    return (np.arange(n) + 0.5) / n, z.reshape(n, 2, 3)


def burst_payload(data) -> dict | None:
    """Return the three-colour burst table attached to *data*, or ``None``.

    Both PDA readers write the payload the same way — into
    ``meta_data['pda3c']`` and, mirroring the two-colour reader, onto the curve
    as a plain attribute — so this is the one place that knows where to look.

    A group is looked through to its first member that has a table: a reader
    returns a group, and the group is what the model list is filtered by.

    Parameters
    ----------
    data : object
        A :class:`chisurf.core.data.DataCurve` or a
        :class:`chisurf.core.data.DataGroup`.

    Returns
    -------
    dict or None
        The payload mapping (``blue``/``green`` count tables), or ``None`` when
        *data* is not three-colour PDA data.
    """
    meta = getattr(data, "meta_data", None)
    payload = meta.get("pda3c") if isinstance(meta, dict) else None
    if payload is None:
        payload = getattr(data, "pda3c", None)
    if isinstance(payload, dict):
        return payload
    from chisurf.core.data import DataGroup

    if isinstance(data, DataGroup):
        return next((p for p in map(burst_payload, data) if p is not None), None)
    return None


class Pda3cSpecies(FittingParameterGroup):
    """Trivariate-Gaussian distance populations of a three-colour sample.

    One component carries an amplitude, three mean distances with their widths,
    and the three pairwise correlations. The correlations are bounded to
    ``(-1, 1)``; an inconsistent triple is repaired to the nearest valid
    covariance rather than rejected, because a fit can pass through one.
    """

    #: Distances (and correlations) carried per species, in order.
    PAIRS = ("GR", "BG", "BR")
    CORRELATIONS = ("GR-BG", "GR-BR", "BG-BR")

    def __init__(self, name: str = "pda3c_species", **kwargs):
        """Initialize an empty species list."""
        super().__init__(name=name, **kwargs)
        # Flat lists, three entries per species. Nesting the triples would read
        # more naturally but hides them from the group's parameter discovery,
        # which walks lists of parameters and does not descend into tuples --
        # the parameters would then never become free and the fit would sit
        # still while reporting success.
        self._amplitudes: list[FittingParameter] = []
        self._means: list[FittingParameter] = []
        self._sigmas: list[FittingParameter] = []
        self._correlations: list[FittingParameter] = []

    def __len__(self):
        """Return the number of species."""
        return len(self._amplitudes)

    def means_of(self, index: int) -> list:
        """Return the three mean-distance parameters of species ``index``."""
        return self._means[3 * index : 3 * index + 3]

    def sigmas_of(self, index: int) -> list:
        """Return the three width parameters of species ``index``."""
        return self._sigmas[3 * index : 3 * index + 3]

    def correlations_of(self, index: int) -> list:
        """Return the three correlation parameters of species ``index``."""
        return self._correlations[3 * index : 3 * index + 3]

    def append(
        self,
        r_gr: float = 55.0,
        r_bg: float = 50.0,
        r_br: float = 65.0,
        sigma: float = 6.0,
        amplitude: float = 1.0,
    ):
        """Append one trivariate-Gaussian species.

        Parameters
        ----------
        r_gr, r_bg, r_br : float
            Mean distances of the three dye pairs, in Angstrom.
        sigma : float
            Initial width for all three pairs.
        amplitude : float
            Relative species weight.
        """
        i = len(self) + 1
        self._amplitudes.append(
            FittingParameter(
                value=amplitude,
                name=f"A({i})",
                label_text=f"A<sub>{i}</sub>",
                description="Amplitude (population fraction) of this three-colour FRET species.",
            )
        )
        for tag, value in zip(self.PAIRS, (r_gr, r_bg, r_br)):
            self._means.append(
                FittingParameter(
                    value=value,
                    name=f"R{tag}({i})",
                    lb=1.0,
                    ub=200.0,
                    bounds_on=True,
                    label_text=f"R<sub>{tag},{i}</sub>",
                    description=f"Mean distance R{tag} of this species (Angstrom).",
                )
            )
            self._sigmas.append(
                FittingParameter(
                    value=sigma,
                    name=f"s{tag}({i})",
                    lb=0.5,
                    ub=60.0,
                    bounds_on=True,
                    label_text=f"s<sub>{tag},{i}</sub>",
                    description=f"Width (standard deviation) of the distance R{tag} distribution (Angstrom).",
                )
            )
        for tag in self.CORRELATIONS:
            self._correlations.append(
                FittingParameter(
                    value=0.0,
                    name=f"rho{tag}({i})",
                    lb=-0.99,
                    ub=0.99,
                    bounds_on=True,
                    fixed=True,
                    label_text=f"&rho;<sub>{tag},{i}</sub>",
                    description=f"Distance correlation rho_{tag} between two distance axes (-1..1).",
                )
            )

    def pop(self):
        """Remove the last species."""
        if not self._amplitudes:
            return
        self._amplitudes.pop()
        for store in (self._means, self._sigmas, self._correlations):
            del store[-3:]

    def _distance_parameter_rows(self) -> list:
        """Return ``(A, R_GR, s_GR, R_BG, s_BG, R_BR, s_BR)`` per species.

        Row source for the editor's paired table (``row_width = 7``), matching
        the layout the field is used to reading.
        """
        rows = []
        for index, amplitude in enumerate(self._amplitudes):
            rows.append(amplitude)
            for mean, sigma in zip(self.means_of(index), self.sigmas_of(index)):
                rows.append(mean)
                rows.append(sigma)
        return rows

    def _correlation_parameter_rows(self) -> list:
        """Return the three pairwise correlations per species (``row_width = 3``)."""
        return list(self._correlations)

    def _component_pair(self, index: int) -> tuple:
        """Return one population's ``(intended, label-swapped)`` components.

        Both carry the population's raw amplitude — the labelling fraction is
        applied by the caller, so a caller that needs the *states* rather than
        the flat mixture can keep the two apart.

        Parameters
        ----------
        index : int
            Zero-based population index.

        Returns
        -------
        tuple of ThreeColorSpecies
        """
        mu = np.array([float(p.value) for p in self.means_of(index)])
        sigma = np.array([max(float(p.value), 1e-6) for p in self.sigmas_of(index)])
        rho = np.clip([float(p.value) for p in self.correlations_of(index)], -0.999, 0.999)
        weight = max(float(self._amplitudes[index].value), 0.0)
        # Swapping the green and red labels swaps which site each is on, so
        # R_BG <-> R_BR (with their widths). R_GR is the distance *between* the
        # two swapped dyes and is unchanged, as is their mutual correlation; the
        # two correlations with GR trade places.
        return (
            ThreeColorSpecies(
                amplitude=weight,
                means=mu,
                covariance=covariance_from_statistics(sigma, rho),
            ),
            ThreeColorSpecies(
                amplitude=weight,
                means=np.array([mu[0], mu[2], mu[1]]),
                covariance=covariance_from_statistics(
                    np.array([sigma[0], sigma[2], sigma[1]]),
                    np.array([rho[1], rho[0], rho[2]]),
                ),
            ),
        )

    def as_species(self, labeling_fraction: float = 1.0) -> list:
        """Return the compute-core species for the current parameter values.

        Parameters
        ----------
        labeling_fraction : float
            Fraction of molecules carrying the *intended* dye assignment. Below
            one, every population is accompanied by a mirror population in which
            the green and red labels have swapped sites — see
            :meth:`Pda3cModel.stochastic_labeling` for why that is the right
            correction and not a missing-dye one.

        Returns
        -------
        list of ThreeColorSpecies
            The flat mixture, interleaved ``[s1, s1_mirror, s2, s2_mirror, …]``.
            List position is therefore **not** state identity; a caller that
            needs the states must use :meth:`as_labeling_variants`.
        """
        labeling_fraction = float(np.clip(labeling_fraction, 0.0, 1.0))
        out = []
        for index in range(len(self)):
            intended, swapped = self._component_pair(index)
            intended.amplitude *= labeling_fraction
            out.append(intended)
            if labeling_fraction < 1.0:
                swapped.amplitude *= 1.0 - labeling_fraction
                out.append(swapped)
        return out

    def as_labeling_variants(self, labeling_fraction: float = 1.0) -> list:
        """Return ``(weight, states)`` for each labelling configuration.

        A molecule's labels are fixed for its lifetime, so a transition is a
        change of *conformation* and never of labelling: the mirror populations
        are a complete set of states in their own right, exchanging among
        themselves, rather than extra states beside the intended ones. Splitting
        the flat :meth:`as_species` mixture back into configurations is what
        lets the dynamic routes keep list position meaning state identity.

        Parameters
        ----------
        labeling_fraction : float
            Fraction of molecules carrying the intended dye assignment.

        Returns
        -------
        list of (float, list of ThreeColorSpecies)
            One entry per labelling configuration, its weight and its states in
            population order. Zero-weight configurations are dropped.
        """
        labeling_fraction = float(np.clip(labeling_fraction, 0.0, 1.0))
        pairs = [self._component_pair(index) for index in range(len(self))]
        variants = [(labeling_fraction, [pair[0] for pair in pairs])]
        if labeling_fraction < 1.0:
            variants.append((1.0 - labeling_fraction, [pair[1] for pair in pairs]))
        return [(weight, states) for weight, states in variants if weight > 0.0]


class Pda3cSetup(FittingParameterGroup):
    """Förster radii, spectral corrections and per-channel background.

    The scalar vocabulary the field quotes; the model turns it into the
    excitation / emission probability matrices the compute core composes (see
    :class:`~chisurf.core.fluorescence.pda3c.ThreeColorSetup`). A simulated
    light path can supply the same matrices directly instead.
    """

    def __init__(self, name: str = "pda3c_setup", **kwargs):
        """Initialize the instrument description with neutral defaults."""
        super().__init__(name=name, **kwargs)

        def fixed(value, key, label, lb=0.0, ub=1e6):
            return FittingParameter(
                value=value, name=key, label_text=label, lb=lb, ub=ub, bounds_on=True, fixed=True
            )

        self._R0_bg = fixed(49.0, "R0(BG)", "R<sub>0</sub>(BG)", 1.0, 200.0)
        self._R0_br = fixed(52.0, "R0(BR)", "R<sub>0</sub>(BR)", 1.0, 200.0)
        self._R0_gr = fixed(51.0, "R0(GR)", "R<sub>0</sub>(GR)", 1.0, 200.0)

        self._ct_bg = fixed(0.0, "ct(BG)", "ct B\u2192green", 0.0, 1.0)
        self._ct_br = fixed(0.0, "ct(BR)", "ct B\u2192red", 0.0, 1.0)
        self._ct_gr = fixed(0.0, "ct(GR)", "ct G\u2192red", 0.0, 1.0)

        self._gamma_bg = fixed(1.0, "gamma(BG)", "&gamma;<sub>BG</sub>", 1e-3, 100.0)
        self._gamma_br = fixed(1.0, "gamma(BR)", "&gamma;<sub>BR</sub>", 1e-3, 100.0)

        self._de_bg = fixed(0.0, "de(BG)", "de B\u2192G", 0.0, 0.9)
        self._de_br = fixed(0.0, "de(BR)", "de B\u2192R", 0.0, 0.9)
        self._de_gr = fixed(0.0, "de(GR)", "de G\u2192R", 0.0, 0.9)

        self._bg_bb = fixed(0.0, "BG(bb)", "bg blue|blue", 0.0, 1e4)
        self._bg_bg = fixed(0.0, "BG(bg)", "bg blue|green", 0.0, 1e4)
        self._bg_br = fixed(0.0, "BG(br)", "bg blue|red", 0.0, 1e4)
        self._bg_gg = fixed(0.0, "BG(gg)", "bg green|green", 0.0, 1e4)
        self._bg_gr = fixed(0.0, "BG(gr)", "bg green|red", 0.0, 1e4)

        # Fraction of molecules carrying the intended dye assignment. Free this
        # when the two labelling sites are chemically equivalent.
        # Observation window, needed by the multistate (Szabo-Gopich) route
        # because its rates are absolute (Hz) rather than per-window.
        self._window = FittingParameter(
            value=2e-3,
            name="T(window)",
            label_text="T<sub>window</sub>",
            lb=1e-9,
            ub=1.0,
            bounds_on=True,
            fixed=True,
            description="Observation window duration (s), used by the multistate Szabo-Gopich route.",
        )
        # Observation window in units of the relaxation time. Zero is
        # the static limit, so the dynamic model nests the static one.
        self._k_ex = FittingParameter(
            value=1.0,
            name="K(ex)",
            label_text="K<sub>ex</sub>",
            lb=0.0,
            ub=1e4,
            bounds_on=True,
            fixed=True,
            description="Observation window in units of the relaxation time, (k12 + k21)*T (0 = static limit).",
        )
        self._labeling_fraction = FittingParameter(
            value=1.0,
            name="F(labeling)",
            label_text="F<sub>labeling</sub>",
            lb=0.0,
            ub=1.0,
            bounds_on=True,
            fixed=True,
            description="Fraction of molecules carrying the intended dye assignment (free when sites are equivalent).",
        )

    def as_setup(self) -> ThreeColorSetup:
        """Return the compute-core setup for the current parameter values."""
        return ThreeColorSetup.from_scalars(
            r0_bg=float(self._R0_bg.value),
            r0_br=float(self._R0_br.value),
            r0_gr=float(self._R0_gr.value),
            crosstalk_bg=float(self._ct_bg.value),
            crosstalk_br=float(self._ct_br.value),
            crosstalk_gr=float(self._ct_gr.value),
            gamma_bg=float(self._gamma_bg.value),
            gamma_br=float(self._gamma_br.value),
            direct_excitation_blue=(float(self._de_bg.value), float(self._de_br.value)),
            direct_excitation_green=float(self._de_gr.value),
        )

    @property
    def k_ex(self) -> float:
        """Observation window in units of the relaxation time, ``(k12 + k21) * T``."""
        return max(float(self._k_ex.value), 0.0)

    @property
    def window(self) -> float:
        """Observation-window duration in seconds."""
        return max(float(self._window.value), 1e-12)

    @property
    def labeling_fraction(self) -> float:
        """Fraction of molecules with the intended green/red site assignment."""
        return float(np.clip(self._labeling_fraction.value, 0.0, 1.0))

    @property
    def background_blue(self) -> np.ndarray:
        """Mean background counts of the three blue-excitation channels."""
        return np.array(
            [float(self._bg_bb.value), float(self._bg_bg.value), float(self._bg_br.value)]
        )

    @property
    def background_green(self) -> np.ndarray:
        """Mean background counts of the two green-excitation channels."""
        return np.array([float(self._bg_gg.value), float(self._bg_gr.value)])


class Pda3cModel(ModelCurve):
    """Three-colour photon-distribution-analysis model."""

    name = "PDA3c (three-colour)"

    #: The objective is a likelihood deviance, whatever the fit's noise-model
    #: plumbing says: the support-plane threshold must be the
    #: likelihood-ratio level, not the F-test form (BUG-10; see the module
    #: docstring's error-surface section for the measurement).
    objective_type = "likelihood"

    #: Declarative AutoForm layout.
    view_spec_file = "pda3c.view.json"

    _STATE_CONTROLS = (
        "n_nodes",
        "truncate",
        "stochastic_labeling",
        "brightness_correction",
        "dynamic",
        "dynamic_samples",
        "dynamic_max_transitions",
        "dynamic_resolution",
        "dynamic_max_nodes",
        "dynamic_seed",
    )

    def get_state(self) -> dict:
        """Return species topology and explicit quadrature/kinetic controls."""
        return {
            "n_species": len(self.species),
            **{name: getattr(self, name) for name in self._STATE_CONTROLS},
        }

    def set_state(self, state: dict) -> None:
        """Rebuild species and kinetic ports before scalar state restoration.

        Parameters
        ----------
        state : dict
            Data-only state produced by :meth:`get_state`.
        """
        count = state.get("n_species")
        if type(count) is not int or count < 1:
            raise ValueError("invalid PDA3c species count")
        for name in ("n_nodes", "dynamic_samples", "dynamic_resolution", "dynamic_max_nodes"):
            if type(state.get(name)) is not int or state[name] < 1:
                raise ValueError(f"invalid PDA3c {name}")
        if type(state.get("dynamic_seed")) is not int or state["dynamic_seed"] < 0:
            raise ValueError("invalid PDA3c seed")
        for name in ("stochastic_labeling", "brightness_correction", "dynamic"):
            if type(state.get(name)) is not bool:
                raise ValueError(f"invalid PDA3c {name}")
        for name in ("truncate", "dynamic_max_transitions"):
            if (
                not isinstance(state.get(name), (int, float))
                or not np.isfinite(state[name])
                or state[name] < 0
            ):
                raise ValueError(f"invalid PDA3c {name}")
        while len(self.species) < count:
            self.species.append()
        while len(self.species) > count:
            self.species.pop()
        self.kinetics.n_states = max(2, count)
        for name in self._STATE_CONTROLS:
            setattr(self, name, state[name])
        self.find_parameters()

    def __init__(
        self,
        fit,
        species: Pda3cSpecies | None = None,
        setup: Pda3cSetup | None = None,
        **kwargs,
    ):
        """Initialize the three-colour PDA model.

        Parameters
        ----------
        fit : chisurf.core.fitting.fit.Fit
            Fit whose ``data.meta_data['pda3c']`` carries the burst table.
        species : Pda3cSpecies, optional
            Distance-population group.
        setup : Pda3cSetup, optional
            Instrument description.
        **kwargs
            Forwarded to :class:`~chisurf.core.models.model.ModelCurve`.
        """
        super().__init__(fit, **kwargs)
        self.species = species or Pda3cSpecies(fit=fit, **kwargs)
        self.setup = setup or Pda3cSetup(fit=fit, **kwargs)
        if len(self.species) == 0:
            self.species.append()

        #: Gauss-Hermite nodes per distance. Five lie 1.4 widths apart, further than a burst
        #: resolves: bursts between two nodes are missed, and static ones look like switching.
        self.n_nodes = 11
        #: Drop quadrature nodes below this normalised weight.
        self.truncate = 1e-6
        #: Correct for green/red labels landing on either of two equivalent
        #: sites. Off by default: it doubles the species count, and it is only
        #: physical when the sites really are equivalent.
        self.stochastic_labeling = False
        #: Give each species its own photon-number distribution, scaled by
        #: how bright energy transfer makes it. Off by default: it changes
        #: the likelihood normalisation, so chi2r is not comparable across
        #: the switch.
        self.brightness_correction = False
        #: Treat the first two species as two exchanging conformational
        #: states rather than a static mixture. Species three onward stay
        #: static, which is the convention the incumbent uses.
        self.dynamic = False
        #: Exchange scheme over the species, as fitting parameters. All-zero
        #: until rates are entered, which is what keeps the static mixture and
        #: the two-state ``K_ex`` route the defaults; see
        #: :attr:`rate_matrix` for how the route is chosen.
        # Rates start at zero, and an all-zero scheme is what :attr:`rate_matrix`
        # reports as "no kinetics" -- that is what keeps the static mixture and
        # the two-state K_ex route the defaults for a model nobody has entered
        # rates into.
        self.kinetics = RateMatrixParameters(
            name="pda3c_kinetics",
            n_states=max(2, len(self.species)),
            default_rate=0.0,
            fit=fit,
        )
        #: Trajectories drawn per evaluation by the multistate route. The
        #: sampling cost grows with transitions per window, so fast exchange
        #: is the expensive case -- but it is also where the time average
        #: collapses onto its mean, so fewer trajectories suffice there.
        self.dynamic_samples = 600
        #: Above this many transitions per window the time average has
        #: collapsed onto equilibrium, so sampling is skipped.
        self.dynamic_max_transitions = 500.0
        #: Occupancy grid the trajectories are collapsed onto, so the node
        #: count stays bounded however many trajectories are drawn.
        self.dynamic_resolution = 24
        #: Hard ceiling on the number of likelihood nodes. The occupancy grid
        #: bounds the node count only combinatorially — with many trajectories
        #: and a fine grid, distinct nodes approach ``dynamic_samples``, and the
        #: likelihood is evaluated on a (nodes x bursts) grid. 20 000
        #: trajectories against 8 000 bursts is a multi-gigabyte allocation, so
        #: this coarsens the grid until the node count fits and says that it did.
        self.dynamic_max_nodes = 2000
        #: Seed for that sampling, so the objective stays deterministic.
        self.dynamic_seed = 1
        self._counts_cache: BurstCounts | None = None

    # -- kinetics --------------------------------------------------------

    def find_parameters(self, *args, **kwargs):
        """Match the exchange scheme to the species count, then discover.

        The states of a three-colour dynamic fit *are* its distance
        populations, so there is no second place to set how many there are —
        adding a species adds a row and a column to the scheme, keeping the
        rates already entered. Resizing here (rather than through a hook on the
        species group, which the editor appends to directly) is what guarantees
        the parameter vector the optimiser gets always covers the whole scheme.
        """
        target = max(2, len(self.species))
        if target != self.kinetics.n_states:
            self.kinetics.n_states = target
        return super().find_parameters(*args, **kwargs)

    def _sync_scheme_size(self) -> None:
        """Rediscover parameters if the species count has outgrown the scheme."""
        if max(2, len(self.species)) != self.kinetics.n_states:
            self.find_parameters()

    @property
    def n_states(self) -> int:
        """Number of exchanging states, i.e. the species count."""
        self._sync_scheme_size()
        return self.kinetics.n_states

    @property
    def state_names(self) -> list:
        """Row/column labels of the rate-matrix grid."""
        self._sync_scheme_size()
        return self.kinetics.state_names

    @property
    def notes(self) -> list[str]:
        """That the rates of three and more states are biased; empty for two (see the module)."""
        from chisurf.core.support.i18n import tr

        if not getattr(self, "dynamic", False) or len(self.species) < 3 or self.rate_matrix is None:
            return []
        return [
            tr(
                "The rates of three or more exchanging states come out too fast by some tens of "
                "percent. Read them as the time scale of the exchange."
            )
        ]

    @property
    def rate_values(self) -> list:
        """Flat row-major ``n*n`` rates the editable grid binds to."""
        self._sync_scheme_size()
        return self.kinetics.rate_values

    @rate_values.setter
    def rate_values(self, values) -> None:
        """Write the grid back onto the rate parameters."""
        self.kinetics.rate_values = values

    @property
    def rate_matrix(self):
        """The exchange scheme as an ``n x n`` ``K[target, source]`` matrix (Hz).

        ``None`` when every rate is zero — which is how the model says it has
        no kinetic scheme, and what keeps a model nobody has entered rates into
        on the static (or two-state ``K_ex``) route. Assigning a matrix writes
        it onto the rate *parameters*, resizing the scheme to match, so a
        scripted scheme and one typed into the editor are the same object and
        either can be fitted.
        """
        self._sync_scheme_size()
        if not self.kinetics.any_rate:
            return None
        return self.kinetics.rate_matrix()

    @rate_matrix.setter
    def rate_matrix(self, matrix) -> None:
        """Write a rate matrix (or ``None``, to clear it) onto the parameters."""
        if matrix is None:
            self.kinetics.set_rate_matrix(None)
            return
        size = np.shape(matrix)[0]
        expected = max(2, len(self.species))
        if size != expected:
            raise ValueError(
                f"a {size}-state scheme needs {size} species to exchange between, "
                f"but the model has {len(self.species)}"
            )
        resized = size != self.kinetics.n_states
        self.kinetics.set_rate_matrix(matrix)
        if resized:
            self.find_parameters()

    def rates_by_name(self) -> dict:
        """Return ``{"k<i>_<j>": parameter}`` for every off-diagonal rate.

        The scripting handle for a scheme::

            model.n_states = 3
            rates = model.rates_by_name()
            rates["k1_3"].value = 0.0        # no direct 1 <-> 3
            rates["k3_1"].value = 0.0
            rates["k1_2"].fixed = False      # fit the rest
        """
        return self.kinetics.rates_by_name()

    # -- data ------------------------------------------------------------

    @classmethod
    def supports_data(cls, data) -> bool:
        """Whether *data* carries a three-colour burst table.

        PDA is a single experiment whose reader produces either an S1S2
        histogram (two colours) or the five-column burst table this model fits,
        so the model list is filtered by which payload actually arrived rather
        than by which experiment the dataset came from.
        """
        return data is None or burst_payload(data) is not None

    def burst_counts(self) -> BurstCounts | None:
        """Return the (collapsed) burst table from the fit's dataset.

        ``None`` means *no three-colour payload is attached* — the state a
        freshly created model is in before a dataset arrives. A payload that is
        present but unusable is an error and raises: turning it into ``None``
        would be indistinguishable from "no data", which every caller reads as a
        reason to report zero rather than to complain.
        """
        if self._counts_cache is not None:
            return self._counts_cache
        data = getattr(self.fit, "data", None)
        payload = burst_payload(data)
        if payload is None:
            return None
        try:
            counts = BurstCounts(blue=payload["blue"], green=payload["green"]).collapsed()
        except Exception as e:
            raise ValueError(f"unusable pda3c burst payload on {data}: {e}") from e
        self._counts_cache = counts
        return counts

    # -- objective -------------------------------------------------------

    def _saturated_log_likelihood(self, counts: BurstCounts) -> np.ndarray:
        """Per-burst log likelihood of the model that fits each burst exactly.

        The multinomial with ``p = F / N``. Parameter-independent, so it shifts
        the objective by a constant and cannot move the optimum; it is here only
        so the reported chi2r is calibrated rather than an arbitrary
        log-likelihood.
        """

        def saturated(table: np.ndarray) -> np.ndarray:
            n = table.sum(axis=1, keepdims=True)
            with np.errstate(divide="ignore", invalid="ignore"):
                p = np.where(n > 0, table / np.where(n > 0, n, 1.0), 0.0)
            return log_multinomial_pmf(table, p)

        return saturated(counts.blue) + saturated(counts.green)

    def _labeling_weight(self) -> float:
        """Return the labelling fraction to expand species with.

        One when the correction is off, so the species list is untouched and
        the model costs exactly what it did before.
        """
        if not getattr(self, "stochastic_labeling", False):
            return 1.0
        return self.setup.labeling_fraction

    @property
    def n_points(self) -> int:
        """Number of independent observations behind the objective.

        Not the length of the displayed curve — that is a projection for
        looking at, while the objective is the burst likelihood. Each burst
        contributes the free cells of its two photon partitions: two from the
        blue trinomial and one from the green binomial. Getting this wrong does
        not change the fit, but it does make the reported chi2r meaningless
        (and, when the curve is shorter than the parameter count, negative).
        """
        counts = self.burst_counts()
        if counts is None:
            return 0
        n_bursts = float(np.sum(counts.multiplicity))
        free_cells = (counts.blue.shape[1] - 1) + (counts.green.shape[1] - 1)
        return int(round(n_bursts * free_cells))

    def get_wres(self, fit, xmin: int | None = None, xmax: int | None = None) -> np.ndarray:
        """Return per-burst multinomial deviance residuals.

        ``sum(wres**2)`` equals ``const - 2 log L``, so least-squares
        minimisation of this vector is maximum-likelihood estimation.

        A failure inside the likelihood propagates. Swallowing it and returning
        an empty residual would report ``chi2r = 0`` — the best fit the GUI can
        show — while ``n_points`` keeps counting the bursts, and the optimiser
        would then fail far from the cause.
        """
        counts = self.burst_counts()
        if counts is None:
            return np.zeros(0, dtype=np.float64)
        per_burst = self._per_burst_log_likelihood(counts)
        saturated = self._saturated_log_likelihood(counts)
        deviance = 2.0 * (saturated - per_burst) * counts.multiplicity
        return np.sqrt(np.maximum(deviance, 0.0))

    def _burst_size_pmfs(self, counts: BurstCounts):
        """Return the measured burst-size distributions of the two periods."""
        cached = getattr(self, "_pmf_cache", None)
        if cached is not None:
            return cached
        out = []
        for table in (counts.blue, counts.green):
            sizes = table.sum(axis=1).astype(int)
            pmf = np.bincount(sizes, weights=counts.multiplicity)
            total = pmf.sum()
            out.append(pmf / total if total > 0 else pmf)
        self._pmf_cache = tuple(out)
        return self._pmf_cache

    def _species_photon_number_pmfs(
        self, counts: BurstCounts, component
    ) -> tuple[np.ndarray | None, np.ndarray | None]:
        """Return this species' photon-number distributions, or ``(None, None)``.

        A species whose transfer makes it dim produces smaller bursts. Ignoring
        that over-weights it: it is credited the same amplitude while
        contributing fewer photons. The correction stretches the measured
        burst-size distribution by the species' relative brightness, which is a
        by-product of the channel weights rather than a new parameter.
        """
        if not getattr(self, "brightness_correction", False):
            return None, None
        setup = self.setup.as_setup()
        distances = distances_to_matrix(
            np.array([component.means[1], component.means[2], component.means[0]])
        )
        reference_blue, reference_green = self._burst_size_pmfs(counts)
        return (
            scale_photon_number_pmf(
                reference_blue, float(np.ravel(relative_brightness(distances, setup, 0))[0])
            ),
            scale_photon_number_pmf(
                reference_green, float(np.ravel(relative_brightness(distances, setup, 1))[0])
            ),
        )

    def _mean_channel_probabilities(self, component, setup):
        """Return a species' distance-averaged channel probabilities.

        Collapses the distance distribution to one probability vector per
        excitation period. Dynamic averaging then happens over those vectors,
        which is the same equal-brightness simplification the two-colour
        dynamic model makes: a molecule switching mid-burst is described by its
        time-averaged per-photon probability, not by an averaged distance.
        """
        from chisurf.core.fluorescence.pda3c import (
            blue_channel_probabilities,
            green_channel_probabilities,
        )

        points, weights = component.quadrature(n_nodes=self.n_nodes, truncate=self.truncate)
        blue = weights @ blue_channel_probabilities(points[:, 1], points[:, 2], points[:, 0], setup)
        green = weights @ green_channel_probabilities(points[:, 0], setup)
        return blue, green

    def _dynamic_log_likelihood(self, counts: BurstCounts, states, setup) -> np.ndarray:
        """Per-burst log likelihood of two states exchanging at ``K_ex``, populated as given."""
        first, second = states
        weight = first.amplitude + second.amplitude
        occupancy = first.amplitude / weight if weight > 0 else 0.5
        return self._two_state_log_likelihood(counts, states, setup, occupancy, self.setup.k_ex)

    def _two_state_log_likelihood(
        self, counts: BurstCounts, states, setup, occupancy: float, k_ex: float
    ) -> np.ndarray:
        """Per-burst log likelihood of two states that exchange within the burst.

        A molecule has one set of distances per state, which stays the same for the burst. One
        that never switches (weight ``pi_i exp(-k_i T)``) is a static molecule of its state. One
        that does spends the fraction f of the burst in state 1 (exact law:
        :func:`~chisurf.core.models.pda2c.dynamic.two_state_occupation_quadrature`), and its
        photons follow ``f p(R_1) + (1 - f) p(R_2)``, averaged over the distances of both states.

        Every point of the average keeps its distances and its quantile of the occupancy
        (:func:`_exchange_points`). A change of the rates moves the occupancies along, so chi2 is
        smooth in them. Without the average over the distances the rates came out 30 to 40 % too
        fast.
        """
        from chisurf.core.fluorescence.pda3c import (
            blue_channel_probabilities,
            burst_log_likelihood,
            green_channel_probabilities,
        )
        from chisurf.core.fluorescence.pda3c.model import _species_log_likelihood
        from chisurf.core.fluorescence.pda3c.species import covariance_to_cholesky
        from chisurf.core.math.special import logsumexp
        from chisurf.core.models.pda2c.dynamic import two_state_occupation_quadrature

        first, second = states
        if k_ex > self.dynamic_max_transitions:  # the fraction no longer varies
            f, w, pure = np.array([occupancy]), np.ones(1), (0.0, 0.0)
        else:
            f, w = two_state_occupation_quadrature(occupancy, k_ex)
            f, w, pure = f[1:-1], w[1:-1], (w[-1], w[0])

        pieces: list[np.ndarray] = []
        weights: list[float] = []
        for component, weight in zip((first, second), pure):
            if weight > 1e-12:
                pieces.append(
                    _species_log_likelihood(
                        counts,
                        component,
                        setup,
                        self.setup.background_blue,
                        self.setup.background_green,
                        *self._species_photon_number_pmfs(counts, component),
                        self.n_nodes,
                        self.truncate,
                    )
                )
                weights.append(weight)

        switching = float(w.sum())
        if switching > 1e-12:
            quantiles, normals = _exchange_points(EXCHANGE_POINTS)
            if f.size > 1:
                share = np.interp(quantiles, (np.cumsum(w) - 0.5 * w) / switching, f)
            else:
                share = np.full(quantiles.size, f[0])
            p_blue, p_green = np.zeros((quantiles.size, 3)), np.zeros((quantiles.size, 2))
            for k, (component, part) in enumerate(((first, share), (second, 1.0 - share))):
                r = np.asarray(component.means, dtype=float) + normals[:, k] @ np.transpose(
                    covariance_to_cholesky(component.covariance)
                )
                r = np.clip(r, 0.0, None)
                part = part[:, None]
                p_blue = p_blue + part * blue_channel_probabilities(
                    r[:, 1], r[:, 2], r[:, 0], setup
                )
                p_green = p_green + part * green_channel_probabilities(r[:, 0], setup)
            sums = []
            for start in range(0, quantiles.size, 512):  # points x bursts numbers at a time
                block = slice(start, start + 512)
                nodes = burst_log_likelihood(counts.blue, p_blue[block], self.setup.background_blue)
                nodes = nodes + burst_log_likelihood(
                    counts.green, p_green[block], self.setup.background_green
                )
                sums.append(logsumexp(nodes, axis=0))
            pieces.append(logsumexp(np.stack(sums), axis=0) - np.log(quantiles.size))
            weights.append(switching)
        return self._mixture_log_likelihood(pieces, weights)

    def _multistate_log_likelihood(self, counts: BurstCounts, species, setup) -> np.ndarray:
        """Per-burst log likelihood of N exchanging states.

        Two states have an exact occupation-time law and take
        :meth:`_two_state_log_likelihood`. Beyond them there is none, so the occupation
        times are **sampled** — exact in distribution for any rate matrix. The
        moment-matching alternative the two-colour model uses is deliberately not taken
        here; the reason is in the body, and it is about the joint rather than the marginals.

        ``species`` is one labelling configuration's states, in population
        order — not the flat mixture, whose mirrors are the *same* states under
        different labels rather than states of their own.

        Accuracy of a *fitted* rate of three or more states is limited by the approximation
        this route makes elsewhere, not by the sampling: see the module docstring.
        """
        from chisurf.core.fluorescence.kinetics import (
            equilibrium_populations,
            occupation_time_fractions,
        )
        from chisurf.core.fluorescence.pda3c import burst_log_likelihood
        from chisurf.core.math.special import logsumexp

        rates = np.asarray(self.rate_matrix, dtype=float)
        if rates.shape[0] != len(species):
            # Silently averaging over the wrong number of states would produce
            # a finite, plausible, wrong likelihood.
            raise ValueError(
                f"the exchange scheme has {rates.shape[0]} states but there are "
                f"{len(species)} species to exchange between"
            )
        if len(species) == 2:
            first = float(equilibrium_populations(rates)[0])
            exchange = float(rates[0, 1] + rates[1, 0]) * self.setup.window
            return self._two_state_log_likelihood(counts, species, setup, first, exchange)

        blue = np.stack([self._mean_channel_probabilities(s, setup)[0] for s in species])
        green = np.stack([self._mean_channel_probabilities(s, setup)[1] for s in species])

        window = self.setup.window

        # Sample the occupation times directly. Exact in distribution for any
        # rate matrix, and reusing the Gillespie the two-colour three-state
        # model already uses; the seed is fixed so the objective stays
        # deterministic and an optimiser does not chase sampling scatter.
        #
        # The moment-matching route is deliberately NOT used here. It is exact
        # for a *scalar* observable -- which is what the two-colour model
        # averages -- but a three-colour burst needs a whole probability
        # vector, and building that from independently matched per-channel
        # marginals imposes a dependence the moments say nothing about.
        # Pairing the channels by quantile makes them perfectly correlated,
        # whereas they are physically anti-correlated: time spent in a
        # high-FRET state raises one channel and lowers another. Both routes
        # then agree on the mean vector to 1e-4 and disagree on the likelihood
        # by 5%, which is the joint being wrong, not the marginals.
        # Sampling cost is unbounded in transitions per window, and at very
        # fast exchange there is nothing left to sample: the time average has
        # collapsed onto the equilibrium occupancy. Short-circuit there -- it is
        # the exact answer in that limit, not an optimisation.
        transitions = transitions_per_window(rates, window)
        if transitions > self.dynamic_max_transitions:
            fractions = equilibrium_populations(rates)[None, :]
            weights = np.array([1.0])
            p_blue = fractions @ blue
            p_green = fractions @ green
            node = burst_log_likelihood(
                counts.blue, p_blue, self.setup.background_blue
            ) + burst_log_likelihood(counts.green, p_green, self.setup.background_green)
            return logsumexp(np.log(weights)[:, None] + node, axis=0)

        fractions = occupation_time_fractions(
            rates, window, int(self.dynamic_samples), int(self.dynamic_seed)
        )
        # Every distinct trajectory would otherwise become a likelihood node,
        # and the cost is (nodes x bursts). Rounding the occupancy vector onto a
        # grid collapses the sample to a few hundred weighted nodes with no
        # meaningful loss: the map from occupancy to channel probability is
        # smooth, so trajectories that spent almost the same time in each state
        # are interchangeable.
        resolution = requested = max(1, int(self.dynamic_resolution))
        ceiling = max(1, int(getattr(self, "dynamic_max_nodes", 2000)))
        while True:
            quantised = np.round(fractions * resolution)
            _, index, multiplicity = np.unique(
                quantised, axis=0, return_index=True, return_counts=True
            )
            if index.size <= ceiling or resolution <= 1:
                break
            # Coarsening is the honest lever: it merges trajectories that spent
            # nearly the same time in each state, which the smooth
            # occupancy-to-probability map makes interchangeable. Dropping nodes
            # instead would silently reweight the occupation distribution.
            resolution = max(1, resolution // 2)
        if resolution != requested:
            # Said once, with both numbers: a bound that quietly changed the
            # quadrature is worse than one that refused.
            cs.logging.warning(
                f"PDA3c: occupancy nodes exceeded dynamic_max_nodes={ceiling} at "
                f"resolution {requested}; coarsened to {resolution} "
                f"({index.size} nodes)"
            )
        fractions = fractions[index]
        weights = multiplicity / multiplicity.sum()

        p_blue = fractions @ blue
        p_green = fractions @ green
        node = burst_log_likelihood(
            counts.blue, p_blue, self.setup.background_blue
        ) + burst_log_likelihood(counts.green, p_green, self.setup.background_green)
        return logsumexp(np.log(weights)[:, None] + node, axis=0)

    @staticmethod
    def _mixture_log_likelihood(pieces: list, weights: list) -> np.ndarray:
        """Combine per-burst log likelihoods under (unnormalised) weights.

        Parameters
        ----------
        pieces : list of numpy.ndarray
            One per-burst log-likelihood vector per mixture component.
        weights : list of float
            Their relative weights; normalised here. All-zero weights fall back
            to an equal split, so a model with every amplitude at zero still
            returns a finite objective rather than ``nan``.

        Returns
        -------
        numpy.ndarray
        """
        from chisurf.core.math.special import logsumexp

        w = np.asarray(weights, dtype=float)
        total = w.sum()
        w = w / total if total > 0 else np.full(w.shape, 1.0 / w.size)
        with np.errstate(divide="ignore"):
            return logsumexp(np.log(w)[:, None] + np.stack(pieces, axis=0), axis=0)

    def _two_state_mixture_log_likelihood(self, counts: BurstCounts, states, setup):
        """Return the likelihood of the first two states exchanging, rest static.

        The convention the incumbent uses, and what the *Exchange (dynamic)*
        panel promises: states one and two swap at ``K_ex``, state three onward
        stay static and enter as an ordinary mixture.
        """
        from chisurf.core.fluorescence.pda3c.model import _species_log_likelihood

        exchanging, static = states[:2], states[2:]
        pieces = [self._dynamic_log_likelihood(counts, exchanging, setup)]
        weights = [exchanging[0].amplitude + exchanging[1].amplitude]
        for component in static:
            pieces.append(
                _species_log_likelihood(
                    counts,
                    component,
                    setup,
                    self.setup.background_blue,
                    self.setup.background_green,
                    *self._species_photon_number_pmfs(counts, component),
                    self.n_nodes,
                    self.truncate,
                )
            )
            weights.append(component.amplitude)
        return self._mixture_log_likelihood(pieces, weights)

    def _per_burst_log_likelihood(self, counts: BurstCounts) -> np.ndarray:
        """Return the per-burst log likelihood under the current parameters.

        The dynamic routes are evaluated **per labelling configuration** rather
        than on the flat species mixture: a molecule keeps its labels, so the
        mirror populations exchange among themselves. Reading the flat list
        positionally would otherwise make "the first two states" a population
        and its own mirror image.
        """
        from chisurf.core.fluorescence.pda3c.model import _species_log_likelihood

        setup = self.setup.as_setup()
        labeling = self._labeling_weight()

        if getattr(self, "dynamic", False):
            variants = self.species.as_labeling_variants(labeling)
            multistate = self.rate_matrix is not None
            if multistate or len(variants[0][1]) >= 2:
                pieces, weights = [], []
                for weight, states in variants:
                    pieces.append(
                        self._multistate_log_likelihood(counts, states, setup)
                        if multistate
                        else self._two_state_mixture_log_likelihood(counts, states, setup)
                    )
                    weights.append(weight)
                return self._mixture_log_likelihood(pieces, weights)

        species = self.species.as_species(labeling)
        per_species = [
            _species_log_likelihood(
                counts,
                s,
                setup,
                self.setup.background_blue,
                self.setup.background_green,
                *self._species_photon_number_pmfs(counts, s),
                self.n_nodes,
                self.truncate,
            )
            for s in species
        ]
        return self._mixture_log_likelihood(per_species, [max(s.amplitude, 0.0) for s in species])

    def total_log_likelihood(self) -> float:
        """Return the total log likelihood of the dataset.

        Deliberately routed through the same per-burst evaluation the residual
        uses, rather than the standalone core function: a diagnostic that can
        disagree with the objective is worse than no diagnostic. (It did, once —
        the standalone path silently ignored the brightness correction.)
        """
        counts = self.burst_counts()
        if counts is None:
            return float("nan")
        per_burst = self._per_burst_log_likelihood(counts)
        return float(np.sum(counts.multiplicity * per_burst))

    # -- display ---------------------------------------------------------

    def _update_model(self, verbose: bool | None = None, **kwargs):
        """Recompute the predicted proximity-ratio histograms.

        Analytic, not resampled: each displayed ratio is a *marginal* of the
        photon partition, and a multinomial marginal is a binomial, so the
        predicted histogram is a weighted sum of binomial pmfs over the observed
        burst sizes and the quadrature nodes.
        """
        counts = self.burst_counts()
        if counts is None:
            self.d = np.vstack((np.arange(1), np.zeros(1)))
            return
        y = predicted_ratio_histograms(
            counts,
            self.species.as_species(self._labeling_weight()),
            self.setup.as_setup(),
            n_nodes=self.n_nodes,
            truncate=self.truncate,
        )
        total = float(np.sum(counts.multiplicity))
        self.d = np.vstack((np.arange(y.size), y * total))


def _binomial_marginal_histogram(sizes, weights, probabilities, node_weights) -> np.ndarray:
    """Return the predicted histogram of ``k / n`` for a binomial marginal.

    Parameters
    ----------
    sizes : array_like
        Distinct burst sizes ``n``.
    weights : array_like
        Weight of each burst size (its multiplicity).
    probabilities : array_like
        Per-node success probability.
    node_weights : array_like
        Quadrature weights.

    Returns
    -------
    numpy.ndarray
        Normalised histogram over ``N_RATIO_BINS`` bins of ``k / n`` in [0, 1].
    """
    from chisurf.core.math.special import binom

    edges = np.linspace(0.0, 1.0, N_RATIO_BINS + 1)
    out = np.zeros(N_RATIO_BINS, dtype=float)
    total_weight = float(np.sum(weights))
    if total_weight <= 0.0:
        return out
    for n, w in zip(sizes, weights):
        n = int(n)
        if n <= 0:
            continue
        k = np.arange(n + 1)
        pmf = binom.pmf(k[None, :], n, np.asarray(probabilities)[:, None])
        mixed = node_weights @ pmf
        index = np.clip(np.digitize(k / n, edges) - 1, 0, N_RATIO_BINS - 1)
        np.add.at(out, index, mixed * (w / total_weight))
    return out


def predicted_ratio_histograms(
    counts: BurstCounts, species, setup, n_nodes=5, truncate=1e-6
) -> np.ndarray:
    """Return the three predicted proximity-ratio histograms, concatenated.

    Order: ``F_BG/N_blue``, ``F_BR/N_blue``, ``F_GR/N_green`` — the projections
    the incumbent's three tabs show.

    Parameters
    ----------
    counts : BurstCounts
        Observed burst table (supplies the burst-size distribution).
    species : sequence of ThreeColorSpecies
        Mixture components.
    setup : ThreeColorSetup
        Instrument description.
    n_nodes : int
        Gauss-Hermite nodes per distance axis.
    truncate : float
        Drop quadrature nodes below this normalised weight.

    Returns
    -------
    numpy.ndarray
        ``3 * N_RATIO_BINS`` normalised bin contents.
    """
    from chisurf.core.fluorescence.pda3c import (
        blue_channel_probabilities,
        green_channel_probabilities,
    )

    amplitudes = np.array([max(float(s.amplitude), 0.0) for s in species], dtype=float)
    if amplitudes.sum() <= 0.0:
        amplitudes = np.ones_like(amplitudes)
    amplitudes = amplitudes / amplitudes.sum()

    n_blue = counts.blue.sum(axis=1)
    n_green = counts.green.sum(axis=1)
    blue_sizes, blue_weights = _weighted_unique(n_blue, counts.multiplicity)
    green_sizes, green_weights = _weighted_unique(n_green, counts.multiplicity)

    out = np.zeros(3 * N_RATIO_BINS, dtype=float)
    for amplitude, component in zip(amplitudes, species):
        points, node_weights = component.quadrature(n_nodes=n_nodes, truncate=truncate)
        p_blue = blue_channel_probabilities(points[:, 1], points[:, 2], points[:, 0], setup)
        p_green = green_channel_probabilities(points[:, 0], setup)
        out[:N_RATIO_BINS] += amplitude * _binomial_marginal_histogram(
            blue_sizes, blue_weights, p_blue[:, 1], node_weights
        )
        out[N_RATIO_BINS : 2 * N_RATIO_BINS] += amplitude * _binomial_marginal_histogram(
            blue_sizes, blue_weights, p_blue[:, 2], node_weights
        )
        out[2 * N_RATIO_BINS :] += amplitude * _binomial_marginal_histogram(
            green_sizes, green_weights, p_green[:, 1], node_weights
        )
    return out / 3.0


def observed_ratio_histograms(counts: BurstCounts) -> np.ndarray:
    """Return the three measured proximity-ratio histograms, concatenated."""
    edges = np.linspace(0.0, 1.0, N_RATIO_BINS + 1)
    n_blue = counts.blue.sum(axis=1)
    n_green = counts.green.sum(axis=1)
    out = []
    for values, sizes in (
        (counts.blue[:, 1], n_blue),
        (counts.blue[:, 2], n_blue),
        (counts.green[:, 1], n_green),
    ):
        with np.errstate(divide="ignore", invalid="ignore"):
            ratio = np.where(sizes > 0, values / np.where(sizes > 0, sizes, 1.0), 0.0)
        hist, _ = np.histogram(ratio[sizes > 0], bins=edges, weights=counts.multiplicity[sizes > 0])
        out.append(hist)
    stacked = np.concatenate(out)
    total = stacked.sum()
    return stacked / total if total > 0 else stacked


def _weighted_unique(values, weights):
    """Return distinct values and their summed weights."""
    values = np.asarray(values)
    weights = np.asarray(weights, dtype=float)
    unique, inverse = np.unique(values, return_inverse=True)
    summed = np.zeros(unique.size, dtype=float)
    np.add.at(summed, inverse, weights)
    return unique, summed


def get_pda3c_ratio_curves(fit) -> list:
    """Return data / model / residual curves for the AutoForm distribution plot.

    Qt-free accessor, so the plot stays authorable in ``view.json``.

    Parameters
    ----------
    fit : chisurf.core.fitting.fit.Fit
        Fit whose model is a :class:`Pda3cModel`.

    Returns
    -------
    list
        ``[[data_y, x], [model_y, x], [residual, x]]``.
    """
    model = getattr(fit, "model", None)
    if model is None:
        return []
    counts = getattr(model, "burst_counts", lambda: None)()
    if counts is None:
        return []
    observed = observed_ratio_histograms(counts)
    predicted = predicted_ratio_histograms(
        counts,
        model.species.as_species(model._labeling_weight()),
        model.setup.as_setup(),
        n_nodes=model.n_nodes,
        truncate=model.truncate,
    )
    total = float(np.sum(counts.multiplicity))
    x = np.arange(observed.size, dtype=float)
    data_y = observed * total
    model_y = predicted * total
    sigma = np.sqrt(np.maximum(data_y, 1.0))
    return [[data_y, x], [model_y, x], [(data_y - model_y) / sigma, x]]


def get_pda3c_distance_distributions(fit) -> list:
    """Return the three marginal distance distributions P(R) for plotting.

    Parameters
    ----------
    fit : chisurf.core.fitting.fit.Fit
        Fit whose model is a :class:`Pda3cModel`.

    Returns
    -------
    list
        One ``[p, r]`` curve per dye pair (GR, BG, BR): the probability density in 1/Å, on
        an even axis that covers every species.
    """
    model = getattr(fit, "model", None)
    if model is None or not hasattr(model, "species"):
        return []
    species = model.species.as_species(model._labeling_weight())
    if not species:
        return []
    amplitudes = np.array([component.amplitude for component in species], dtype=float)
    total = amplitudes.sum()
    fractions = amplitudes / total if total > 0 else np.zeros_like(amplitudes)
    curves = []
    for axis in range(3):
        means = np.array([component.means[axis] for component in species], dtype=float)
        variances = np.array([component.covariance[axis, axis] for component in species])
        sigmas = np.maximum(np.sqrt(np.maximum(variances, 0.0)), 0.1)
        lower = max(0.0, float(np.min(means - 5.0 * sigmas)))
        upper = float(np.max(means + 5.0 * sigmas))
        points = int(np.clip(np.ceil(6.0 * (upper - lower) / sigmas.min()), 200, 5000))
        r = np.linspace(lower, upper, points)
        z = (r[:, None] - means) / sigmas
        normals = np.exp(-0.5 * z**2) / (sigmas * np.sqrt(2.0 * np.pi))
        curves.append([normals @ fractions, r])
    return curves


def scale_photon_number_pmf(pmf, brightness: float) -> np.ndarray:
    """Stretch a photon-number distribution by a relative brightness.

    A molecule ``brightness`` times as bright produces bursts ``brightness``
    times as large, so its distribution is the reference with the count axis
    stretched: ``P_scaled(n) = P(n / brightness)``, resampled onto the integer
    grid. Linear in the counts, which is the usual approximation.

    Parameters
    ----------
    pmf : array_like
        Reference photon-number distribution, indexed by count.
    brightness : float
        Relative brightness; ``1`` returns the reference unchanged.

    Returns
    -------
    numpy.ndarray
        Normalised distribution on the same grid.
    """
    pmf = np.asarray(pmf, dtype=float)
    if not np.isfinite(brightness) or brightness <= 0.0 or pmf.size == 0:
        return pmf
    if abs(brightness - 1.0) < 1e-12:
        return pmf
    grid = np.arange(pmf.size, dtype=float)
    scaled = np.interp(grid / brightness, grid, pmf, left=0.0, right=0.0)
    total = scaled.sum()
    return scaled / total if total > 0 else scaled
