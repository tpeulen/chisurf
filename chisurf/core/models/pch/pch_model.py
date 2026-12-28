"""Multi-component photon-counting-histogram (PCH) fit model."""

from __future__ import annotations

import numpy as np

import chisurf.core.fitting
import chisurf.logging
from chisurf.core.models.pch import pch
from chisurf.core.models.pch.species import SpeciesModel


class PchMultiComponentModel(SpeciesModel):
    """PCH of a mixture: per species a molecular brightness and a mean occupancy.

    Where `FidaModel` computes the histogram through the FIDA generating function
    with an explicit brightness profile, this one convolves the single-species
    distributions of an open system (see :mod:`chisurf.core.models.pch.pch`).
    """

    name = "PCH multi-component"
    view_spec_file = "pch.view.json"

    def __init__(self, fit: chisurf.core.fitting.fit.Fit, *args, **kwargs) -> None:
        """Create the model with one active component.

        Parameters
        ----------
        fit : chisurf.core.fitting.fit.Fit
            Fit this model belongs to.
        """
        super().__init__(fit, *args, **kwargs)

        self._species_parameters("eps", "&epsilon;", "pch")
        self.find_parameters()

    # -- compute -------------------------------------------------------------
    def _update_model(self, **kwargs) -> None:
        """Compute the normalised histogram on the data's photon-count grid."""
        fit = getattr(self.fit, "selected_fit", self.fit)
        data = getattr(fit, "data", None)
        meta = getattr(data, "meta_data", {}) or {}
        k_vals = (meta.get("pch", {}) or {}).get("k_vals", getattr(data, "x", None))
        try:
            k = np.asarray(k_vals, dtype=float)
        except (TypeError, ValueError):
            k = np.array([], dtype=float)

        if k.size == 0:
            y = np.zeros_like(getattr(data, "y", np.zeros(0, dtype=float)), dtype=float)
            self.x = np.arange(y.size, dtype=float)
            self.y = y
            return

        species = self.species
        if not species:
            y = np.zeros_like(k, dtype=float)
        else:
            try:
                y = np.asarray(pch.pch_mixture(k, *zip(*species)), dtype=float)
            except ValueError as e:
                # The count axis comes from the dataset, so it is the user's,
                # and a PCH is only defined on 0, 1, ... k_max. Refusing here
                # costs a flat curve; answering anyway would silently return
                # the histogram of a *different* axis, which looks like a bad
                # fit rather than bad data.
                chisurf.logging.warning("PCH: %s", e)
                self.x = k
                self.y = np.zeros_like(k, dtype=float)
                return
            if y.size != k.size:
                m = min(y.size, k.size)
                y, k = y[:m], k[:m]
            total = float(np.sum(y))
            if total > 0.0 and np.isfinite(total):
                y = y / total

        x_data = getattr(data, "x", None)
        try:
            x_data = np.asarray(x_data, dtype=float)
        except (TypeError, ValueError):
            x_data = None
        self.x = x_data if (x_data is not None and x_data.size == y.size) else k
        self.y = y
