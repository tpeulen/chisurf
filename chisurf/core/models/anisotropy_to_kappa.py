import logging

import chisurf.core.models
from chisurf.core.fitting.parameter import FittingParameter
from chisurf.core.fluorescence.anisotropy.kappa2 import order_parameters, s2delta

logger = logging.getLogger(__name__)


class AnisotropyToKappaModel(chisurf.core.fitting.parameter.FittingParameterGroup):
    r"""Mean orientation factor kappa^2 from three residual anisotropies.

    The residual anisotropies of the donor, the directly excited acceptor and the
    FRET-sensitized acceptor give the order parameters :math:`S_D, S_A` of the dyes and
    :math:`S_\delta` of the angle between their symmetry axes, but not how the axes lie
    to the donor-acceptor vector (the angles beta1 and beta2). kappa^2 of dyes wobbling in
    cones (Sindbert et al., J. Am. Chem. Soc. 133 (2011) 2463, eq. 9) is therefore averaged
    over all directions of that vector, as the paper does for its distribution of kappa^2.
    With :math:`\langle P_2(\cos\beta_1) P_2(\cos\beta_2)\rangle = S_\delta/5` and
    :math:`\langle\cos\beta_1\cos\beta_2\rangle = \cos\delta/3` it becomes

    .. math:: \langle\kappa^2\rangle = \tfrac{2}{3}\,(1 + S_D S_A S_\delta / 5)

    which lies between 0.6 and 0.8. The value for the one molecule at hand can be anywhere in
    a wide distribution around it; *kappa2 Distribution* shows that. The result is NaN when
    no angle belongs to the three anisotropies (:math:`S_\delta` outside -1/2 to 1).
    """

    def __init__(self, fit=None, r0=0.38, **kwargs):
        """Initialize the model with input/output fitting parameters.

        Parameters
        ----------
        fit : optional
            Fit object this model is attached to.
        r0 : float
            Fundamental anisotropy.
        """
        super().__init__(name="AnisotropyToKappa", fit=fit, **kwargs)
        self.r0 = r0

        # Input parameters
        self.r_donor = FittingParameter(name="r_donor", value=0.1, bounds=(0.0, r0))
        self.r_acceptor = FittingParameter(name="r_acceptor", value=0.1, bounds=(0.0, r0))
        self.r_sensitized = FittingParameter(name="r_sensitized", value=0.1, bounds=(-r0 / 2.0, r0))

        # Output parameter (calculated). It reads the stored result: a NaN written to a
        # parameter is replaced by the smallest positive number, which reads as kappa^2 = 0.
        self._kappa_squared = 2.0 / 3.0
        self.kappa_squared = FittingParameter(
            name="kappa_squared", value=lambda: self._kappa_squared, fixed=True
        )

        # Add to group
        self.add_parameter(self.r_donor)
        self.add_parameter(self.r_acceptor)
        self.add_parameter(self.r_sensitized)
        self.add_parameter(self.kappa_squared)

    def _update_model(self):
        """Update the calculated kappa^2 value based on current anisotropy values."""
        try:
            s2_donor, s2_acceptor = order_parameters(
                self.r_donor.value, self.r_acceptor.value, self.r0
            )

            s2_delta, _ = s2delta(
                s2_donor=s2_donor,
                s2_acceptor=s2_acceptor,
                r_inf_AD=self.r_sensitized.value,
                r_0=self.r0,
            )

            if not -0.5 - 1e-9 <= s2_delta <= 1.0 + 1e-9:
                raise ValueError(f"no angle has the order parameter {s2_delta:.3f}")
            self._kappa_squared = 2.0 / 3.0 * (1.0 + s2_donor * s2_acceptor * s2_delta / 5.0)
        except Exception:
            # Falling back to 2/3 silently is the worst available answer: it is
            # exactly the value a user would report for freely rotating dyes,
            # so a failed calculation is indistinguishable from a real result
            # that says "no orientation bias". NaN cannot be mistaken for one.
            logger.warning(
                "kappa^2 could not be calculated from r_donor=%s, r_acceptor=%s, "
                "r_sensitized=%s (r0=%s)",
                self.r_donor.value,
                self.r_acceptor.value,
                self.r_sensitized.value,
                self.r0,
                exc_info=True,
            )
            self._kappa_squared = float("nan")

    def __str__(self):
        """Return a string summary of the model parameters and kappa^2 value."""
        s = f"AnisotropyToKappaModel (r0={self.r0:.3f})\n"
        s += f"  r_donor:      {self.r_donor.value:.4f}\n"
        s += f"  r_acceptor:   {self.r_acceptor.value:.4f}\n"
        s += f"  r_sensitized: {self.r_sensitized.value:.4f}\n"
        s += f"  kappa_squared: {self.kappa_squared.value:.4f}"
        return s
