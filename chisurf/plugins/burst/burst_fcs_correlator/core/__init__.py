"""GUI-free core for the burst-wise FCS correlator."""

from .algorithms import (
    BurstFcsSettings,
    PairConfig,
    correlate_burst_file,
    correlate_single_burst,
    fit_curve,
    fit_diffusion_time,
    fit_simple_diffusion,
    open_tttr,
)

__all__ = [
    "BurstFcsSettings",
    "PairConfig",
    "correlate_burst_file",
    "correlate_single_burst",
    "fit_curve",
    "fit_diffusion_time",
    "fit_simple_diffusion",
    "open_tttr",
]
