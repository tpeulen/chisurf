"""Nuisance and background parameter groups for PDA FRET analysis.

This module defines small :class:`FittingParameterGroup` subclasses used by
PDA models to keep track of background count rates and experiment-specific
"nuisance" parameters (crosstalk, detection efficiencies, quantum yields).

The classes are lightweight wrappers around
``chisurf.core.fitting.parameter.FittingParameterGroup`` and are safe to
instantiate without any external data files. They are intended to be
combined with higher-level PDA models such as
``chisurf.core.models.pda2c.simple.Pda2cGaussianDistanceModel``.
"""

from __future__ import annotations

from chisurf.core.fitting.parameter import FittingParameter, FittingParameterGroup


def _matrix_cell(matrix, row, col, default=0.0):
    """Look up ``matrix[row][col]`` in a lightpath ``rows/columns/values`` payload.

    The lightpath simulator returns each matrix as
    ``{"rows": [...], "columns": [...], "values": [[...]], ...}`` (see
    ``LightPathSimulator._matrix_from_records``). Returns ``default`` when the
    row/column labels are absent.
    """
    try:
        rows = list(matrix.get("rows", []))
        cols = list(matrix.get("columns", []))
        values = matrix.get("values", [])
        ri = rows.index(str(row))
        ci = cols.index(str(col))
        return float(values[ri][ci])
    except Exception:
        return default


class Background(FittingParameterGroup):
    """Background count-rate parameters for two detection channels.

    The group exposes two scalar parameters, ``bg0`` and ``bg1``, which
    represent background contributions in the green and red detection
    channels, respectively. They are stored internally as
    :class:`chisurf.core.fitting.parameter.FittingParameter` instances but
    exposed as simple floats via properties.

    Examples
    --------
    >>> from chisurf.core.models.pda2c.nusiance import Background
    >>> bg = Background()
    >>> (bg.bg0, bg.bg1)
    (0.0, 0.0)
    >>> bg.bg0 = 5.0
    >>> bg.bg1 = 10.0
    >>> (bg.bg0, bg.bg1)
    (5.0, 10.0)
    """

    @property
    def bg0(self) -> float:
        """Background count rate in channel 0."""
        return self._bg0.value

    @bg0.setter
    def bg0(self, v: float):
        """Set background count rate in channel 0."""
        self._bg0.value = v

    @property
    def bg1(self) -> float:
        """Background count rate in channel 1."""
        return self._bg1.value

    @bg1.setter
    def bg1(self, v: float):
        """Set background count rate in channel 1."""
        self._bg1.value = v

    def __init__(self, name: str = "Background", **kwargs):
        """Initialize the Background parameter group.

        Parameters
        ----------
        name : str
            Name of the parameter group.
        **kwargs
            Forwarded to the parent constructor.
        """
        super().__init__(name=name, **kwargs)
        self._bg0 = FittingParameter(
            value=0.0,
            name="bg0",
            lb=0.0,
            ub=100.0,
            bounds_on=True,
            description="Background rate Bg_G|G of channel 0 (G|G).",
        )
        self._bg1 = FittingParameter(
            value=0.0,
            name="bg1",
            lb=0.0,
            ub=100.0,
            bounds_on=True,
            description="Background rate Bg_R|G of channel 1 (R|G).",
        )


class Pda2cFretNuisance(FittingParameterGroup):
    """Nuisance parameters for discrete PDA/FRET models.

    This parameter group collects experimental factors that influence the
    shape of the 2D PDA histogram but are not part of the distance
    distribution itself. The main parameters are background count rates,
    quantum yields and the excitation/emission description. The photon-number
    range of the fit lives in the model's fit settings
    (:class:`~chisurf.core.models.pda2c.common.Pda2cFitSettings`), not here.
    """

    @property
    def BG(self) -> float:
        """Green-channel background count rate."""
        return self._bgG.value

    @BG.setter
    def BG(self, v: float):
        """Set green-channel background count rate."""
        self._bgG.value = v

    @property
    def BR(self) -> float:
        """Red-channel background count rate."""
        return self._bgR.value

    @BR.setter
    def BR(self, v: float):
        """Set red-channel background count rate."""
        self._bgR.value = v

    @property
    def QYD(self) -> float:
        """Donor quantum yield."""
        return self._QYD.value

    @QYD.setter
    def QYD(self, v: float):
        """Set donor quantum yield."""
        self._QYD.value = v

    @property
    def QYA(self) -> float:
        """Acceptor quantum yield."""
        return self._QYA.value

    @QYA.setter
    def QYA(self, v: float):
        """Set acceptor quantum yield."""
        self._QYA.value = v

    # --- Detector efficiencies per channel (green/red) -------------------

    @property
    def gG(self) -> float:
        """Green-channel detection efficiency."""
        return self._gG.value

    @gG.setter
    def gG(self, v: float):
        """Set green-channel detection efficiency."""
        self._gG.value = v

    @property
    def gR(self) -> float:
        """Red-channel detection efficiency."""
        return self._gR.value

    @gR.setter
    def gR(self, v: float):
        """Set red-channel detection efficiency."""
        self._gR.value = v

    # --- Excitation probabilities (absolute, user-supplied) --------------

    @property
    def ExDG(self) -> float:
        """Donor excitation probability (absolute)."""
        return self._ExDG.value

    @ExDG.setter
    def ExDG(self, v: float):
        """Set donor excitation probability."""
        self._ExDG.value = v

    @property
    def ExAG(self) -> float:
        """Acceptor excitation probability (absolute, direct excitation)."""
        return self._ExAG.value

    @ExAG.setter
    def ExAG(self, v: float):
        """Set acceptor excitation probability."""
        self._ExAG.value = v

    # --- Emission / detection crosstalk matrix (c_{channel|species}) ----

    @property
    def cGD(self) -> float:
        """Green detection of donor emission."""
        return self._cGD.value

    @cGD.setter
    def cGD(self, v: float):
        """Set green detection of donor emission."""
        self._cGD.value = v

    @property
    def cGA(self) -> float:
        """Green detection of acceptor emission."""
        return self._cGA.value

    @cGA.setter
    def cGA(self, v: float):
        """Set green detection of acceptor emission."""
        self._cGA.value = v

    @property
    def cRD(self) -> float:
        """Red detection of donor emission."""
        return self._cRD.value

    @cRD.setter
    def cRD(self, v: float):
        """Set red detection of donor emission."""
        self._cRD.value = v

    @property
    def cRA(self) -> float:
        """Red detection of acceptor emission."""
        return self._cRA.value

    @cRA.setter
    def cRA(self, v: float):
        """Set red detection of acceptor emission."""
        self._cRA.value = v

    # --- What the editor tables list -------------------------------------

    def background_parameters(self) -> list:
        """Inputs: the green and red background rates."""
        return [self._bgG, self._bgR]

    def physical_parameters(self) -> list:
        """Inputs: the physical description of dyes and setup.

        Quantum yields (QYD, QYA), detection efficiencies (gG, gR), excitation
        probabilities (ExDG, ExAG) and the emission/detection matrix (cGD, cGA,
        cRD, cRA). :meth:`correction_factors` derives gamma from them.
        """
        return [
            self._QYD,
            self._QYA,
            self._gG,
            self._gR,
            self._ExDG,
            self._ExAG,
            self._cGD,
            self._cGA,
            self._cRD,
            self._cRA,
        ]

    def correction_outputs(self) -> list:
        """Outputs: the correction factors computed from :meth:`physical_parameters`.

        alpha (donor crosstalk into red), alpha_A (acceptor crosstalk into green),
        gamma (detection ratio, used by the E and R axes) and delta (direct
        acceptor excitation). beta is not listed: with a single excitation
        colour it only rescales ExAG (``ExAG = delta * beta``) and is 1 here.
        """
        return [self._alpha, self._alpha_A, self._gamma, self._delta]

    # --- Derived legacy-style crosstalk parameters (read-only) -----------

    @property
    def alpha(self) -> float:
        """Donor bleed-through fraction into the red channel.

        Defined for a donor-only sample as the fraction of donor photons
        detected in the red channel,

            alpha = R_D0 / (G_D0 + R_D0)

        with G_D0 and R_D0 computed from gG/gR and cGD/cRD. The value is
        an output, NaN where undefined, and is not varied during fitting.
        """
        return float(self._alpha.value)

    @property
    def alpha_A(self) -> float:
        """Acceptor bleed-through fraction into the green channel.

        Defined for an acceptor-only sample as the fraction of acceptor
        photons detected in the green channel,

            alpha_A = G_A0 / (G_A0 + R_A0)

        with G_A0 and R_A0 computed from gG/gR and cGA/cRA. The value is
        an output, NaN where undefined, and is not varied during fitting.
        """
        return float(self._alpha_A.value)

    @property
    def gamma(self) -> float:
        """Detection-correction factor gamma (read-only, computed).

        The standard MFD gamma factor is the ratio of acceptor to donor
        detection efficiency (including quantum yields),

            gamma = (gR * cRA * QYA) / (gG * cGD * QYD)

        It follows from the more general detector-efficiency / crosstalk
        description, NaN where undefined, and is not varied during fitting.
        """
        return float(self._gamma.value)

    @property
    def delta(self) -> float:
        """Direct-excitation factor delta (read-only, computed).

        Probability of directly exciting the acceptor relative to the donor
        at the donor excitation wavelength,

            delta = ExAG / ExDG

        An output, NaN where undefined; not varied during fitting.
        """
        return float(self._delta.value)

    def correction_factors(self) -> dict[str, float]:
        """alpha, alpha_A, gamma and delta of the present physical parameters.

        They follow from the detector efficiencies (gG/gR), the emission crosstalk
        matrix (cGD/cGA/cRD/cRA), the quantum yields (QYD/QYA) and the excitation
        probabilities (ExDG/ExAG), and are NaN where these leave them undefined. The
        parameters :meth:`correction_outputs` read them here, so they always belong to
        the present values.
        """
        eps = 1e-12

        def ratio(numerator: float, denominator: float) -> float:
            return numerator / denominator if denominator > eps else float("nan")

        gG, gR = float(self.gG), float(self.gR)
        cGD, cGA = float(self.cGD), float(self.cGA)
        cRD, cRA = float(self.cRD), float(self.cRA)
        return {
            # donor bleed-through into red, of a donor-only sample
            "alpha": ratio(gR * cRD, gG * cGD + gR * cRD),
            # acceptor bleed-through into green, of an acceptor-only sample
            "alpha_A": ratio(gG * cGA, gR * cRA + gG * cGA),
            # acceptor/donor detection ratio, with the quantum yields
            "gamma": ratio(gR * cRA * float(self.QYA), gG * cGD * float(self.QYD)),
            # direct acceptor excitation relative to donor excitation
            "delta": ratio(float(self.ExAG), float(self.ExDG)),
        }

    def update_correction_factors(self) -> None:
        """Nothing to do: the factors are computed when read. Kept for scripts that call it."""

    def apply_lightpath_matrices(
        self,
        matrices: dict,
        donor: str,
        acceptor: str,
        green_detector: str,
        red_detector: str,
        green_laser: str | None = None,
    ) -> None:
        """Populate excitation/crosstalk parameters from a lightpath result.

        Consumes the ``crosstalk_matrices`` dict produced by the light-path
        simulator (``LightPathSimulator.get_crosstalk_matrices()`` /
        ``simulate_lightpath(...)['crosstalk_matrices']``). It maps the
        excitation matrix (laser x dye) onto ExDG/ExAG and the emission matrix
        (dye x detector) onto the cGD/cGA/cRD/cRA emission-detection matrix and the
        quantum yields of the simulated dyes onto QYD/QYA; the derived
        alpha/gamma/delta factors follow. The emission matrix has the quantum yields
        in it, so they are divided out here. A light path saved before it recorded
        them keeps them in the matrix, with QYD and QYA at 1.

        Parameters
        ----------
        matrices : dict
            ``{"excitation": {...}, "emission": {...}, ...}`` where each matrix
            is a ``{"rows", "columns", "values"}`` payload.
        donor, acceptor : str
            Dye labels for the donor and acceptor.
        green_detector, red_detector : str
            Detector labels for the green (donor) and red (acceptor) channels.
        green_laser : str, optional
            Laser label for donor excitation. Defaults to the laser that excites
            the donor most.
        """
        from chisurf.core.fluorescence.fret.calibration import included_quantum_yields

        exc = matrices.get("excitation", {}) if isinstance(matrices, dict) else {}
        emi = matrices.get("emission", {}) if isinstance(matrices, dict) else {}

        laser = green_laser
        if laser is None:
            from chisurf.core.fluorescence.fret.calibration import lightpath_roles

            laser = lightpath_roles(
                matrices,
                donor=donor,
                acceptor=acceptor,
                green_detector=green_detector,
                red_detector=red_detector,
            )["green_laser"]
        if laser is not None:
            self.ExDG = _matrix_cell(exc, laser, donor, self.ExDG)
            self.ExAG = _matrix_cell(exc, laser, acceptor, self.ExAG)

        # Emission/detection crosstalk (dye x detector), without the quantum yields.
        included = included_quantum_yields(matrices)
        qy_d = qy_a = 1.0
        if included != {}:
            qy_d = (included or {}).get(donor) or 1.0
            qy_a = (included or {}).get(acceptor) or 1.0
            self.QYD, self.QYA = qy_d, qy_a
        for name, dye, detector, quantum_yield in (
            ("cGD", donor, green_detector, qy_d),
            ("cRD", donor, red_detector, qy_d),
            ("cGA", acceptor, green_detector, qy_a),
            ("cRA", acceptor, red_detector, qy_a),
        ):
            present = getattr(self, name) * quantum_yield
            setattr(self, name, _matrix_cell(emi, dye, detector, present) / quantum_yield)

    def __init__(self, name: str = "PDA-FRET-nuisance", **kwargs):
        """Initialize the PDA FRET nuisance parameter group.

        Parameters
        ----------
        name : str
            Name of the parameter group.
        **kwargs
            Forwarded to the parent constructor.
        """
        super().__init__(name=name, **kwargs)
        self._bgG = FittingParameter(
            value=0.0,
            name="BG",
            lb=0.0,
            ub=100.0,
            bounds_on=True,
            description="Background rate Bg_G|G.",
        )
        self._bgR = FittingParameter(
            value=0.0,
            name="BR",
            lb=0.0,
            ub=100.0,
            bounds_on=True,
            description="Background rate Bg_R|G.",
        )
        self._QYD = FittingParameter(
            value=0.8,
            name="QYD",
            fixed=True,
            description="Donor fluorescence quantum yield.",
        )
        self._QYA = FittingParameter(
            value=0.3,
            name="QYA",
            fixed=True,
            description="Acceptor fluorescence quantum yield.",
        )
        # Per-channel detector efficiencies (green/red).
        self._gG = FittingParameter(
            value=1.0,
            name="gG",
            fixed=True,
            description="Detection efficiency of G|G.",
        )
        self._gR = FittingParameter(
            value=1.0,
            name="gR",
            fixed=True,
            description="Detection efficiency of R|G.",
        )
        # Absolute excitation probabilities (e.g. extinction coefficients at
        # the donor excitation wavelength). By default they are zero so that
        # legacy alpha/gamma-based behaviour is preserved until explicitly
        # configured by the user.
        self._ExDG = FittingParameter(
            value=1.0,
            name="ExDG",
            fixed=True,
            description="Excitation probability of the donor at the donor excitation wavelength.",
        )
        self._ExAG = FittingParameter(
            value=0.0,
            name="ExAG",
            fixed=True,
            description="Direct excitation probability of the acceptor at the donor excitation wavelength.",
        )
        # Full emission / detection crosstalk matrix elements. These default
        # to zero so that existing projects using alpha/gamma are unaffected
        # unless the user explicitly supplies matrix entries.
        self._cGD = FittingParameter(
            value=1.0,
            name="cGD",
            fixed=True,
            description="Emission crosstalk: fraction of donor emission detected on G|G.",
        )
        self._cGA = FittingParameter(
            value=0.0,
            name="cGA",
            fixed=True,
            description="Emission crosstalk: fraction of donor emission leaking into R|G.",
        )
        self._cRD = FittingParameter(
            value=0.02,
            name="cRD",
            fixed=True,
            description="Emission crosstalk: fraction of acceptor emission leaking into G|G.",
        )
        self._cRA = FittingParameter(
            value=1.0,
            name="cRA",
            fixed=True,
            description="Emission crosstalk: fraction of acceptor emission detected on R|G.",
        )
        # Derived correction factors: fixed, read-only outputs computed when read.
        self._alpha = FittingParameter(
            value=lambda: self.correction_factors()["alpha"],
            name="alpha",
            label_text="&alpha;<sub>D</sub>",
            fixed=True,
            is_output=True,
            description="Output: fraction of the donor photons detected in R|G (donor-only sample).",
        )
        self._alpha_A = FittingParameter(
            value=lambda: self.correction_factors()["alpha_A"],
            name="alpha_A",
            label_text="&alpha;<sub>A</sub>",
            fixed=True,
            is_output=True,
            description="Output: fraction of the acceptor photons detected in G|G (acceptor-only sample).",
        )
        # Derived MFD correction factors (read-only outputs, like alpha):
        # gamma (acceptor/donor detection ratio) and delta (direct excitation).
        self._gamma = FittingParameter(
            value=lambda: self.correction_factors()["gamma"],
            name="gamma",
            label_text="&gamma;",
            fixed=True,
            is_output=True,
            description="Output: gamma correction factor (acceptor/donor detection efficiency ratio).",
        )
        self._delta = FittingParameter(
            value=lambda: self.correction_factors()["delta"],
            name="delta",
            label_text="&delta;",
            fixed=True,
            is_output=True,
            description="Output: direct excitation of the acceptor relative to that of the donor, ExAG/ExDG.",
        )
