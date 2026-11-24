"""Maximum-likelihood fluorescence-lifetime estimation harness.

This package is the single ChiSurf seam around tttrlib's MLE decay-model Poisson
maximum-likelihood estimators (``Fit23``/``Fit24``/``Fit25``).  See
:mod:`chisurf.core.fluorescence.mle.decay_mle` for details.
"""

from __future__ import annotations

from .decay_mle import (
    HAVE_TTTRLIB,
    DecayMLE,
    DecayMLEBatch,
    DecayMLEModel,
    DecayMLEResult,
    DecayMLESettings,
    assemble_vv_vh,
    parameter_names_of,
)
from .irf import interpolate_shift
from .setup import DetectorSetup, parse_detector_setup

__all__ = [
    "HAVE_TTTRLIB",
    "DecayMLE",
    "DecayMLEBatch",
    "DecayMLEModel",
    "DecayMLEResult",
    "DecayMLESettings",
    "parameter_names_of",
    "assemble_vv_vh",
    "DetectorSetup",
    "parse_detector_setup",
    "interpolate_shift",
]
