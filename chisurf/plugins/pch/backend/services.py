from __future__ import annotations

import logging
from typing import Any

import numpy as np
from tttrlib import micro_time_mask

logger = logging.getLogger(__name__)

_METHOD_LOAD_TTTR = "pch.load_tttr"
_METHOD_COMPUTE = "pch.compute"
_METHOD_FIT = "pch.fit"


def register_services(dispatcher: Any) -> None:
    dispatcher.register(
        _METHOD_LOAD_TTTR,
        lambda params: _load_tttr_handler(**params),
    )
    dispatcher.register(
        _METHOD_COMPUTE,
        lambda params: _compute_handler(**params),
    )
    dispatcher.register(
        _METHOD_FIT,
        lambda params: _fit_handler(**params),
    )


def _load_tttr_handler(
    filename: str,
    channels: list[int] | None = None,
    **kwargs: Any,
) -> dict[str, Any]:
    try:
        # Through the staging seam, not tttrlib directly: this plugin's drop
        # zone runs the `tttr_to_pto` guard, so what it is handed is usually a
        # container -- and `open_tttr` is what resolves one to its stream, stages
        # a slow source with progress, and applies the TAC-linearization LUTs.
        from chisurf.plugins.core.formats.photon_views import photons_only
        from chisurf.plugins.core.formats.staging import open_tttr

        tttr = photons_only(open_tttr(filename))
        routing = sorted(int(c) for c in tttr.get_used_routing_channels())
        return {
            "ok": True,
            "result": {
                "filename": filename,
                "n_photons": int(len(tttr)),
                "routing_channels": routing,
                "macro_time_resolution": float(tttr.header.macro_time_resolution),
                "micro_time_range": [0, 65535],
                "has_micro_times": True,
            },
        }
    except Exception as exc:
        logger.exception("Failed to load TTTR file")
        return {"ok": False, "error": str(exc)}


def _compute_handler(
    filename: str,
    channels: list[int] | None = None,
    bin_time_us: float = 100.0,
    micro_time_min: int = 0,
    micro_time_max: int = 65535,
    reading_routine: str = "PTU",
    ranges: list[list[int]] | None = None,
    **kwargs: Any,
) -> dict[str, Any]:
    try:
        from chisurf.plugins.core.formats.photon_views import photon_column, photons_only
        from chisurf.plugins.core.formats.staging import open_tttr

        tttr = photons_only(open_tttr(filename))
        # Views of the shared stream, not a copy of a column for every use of it.
        routing = photon_column(tttr, "routing_channels")
        macro_times = photon_column(tttr, "macro_times")
        channels = channels or (
            list(map(int, np.unique(routing))) if ranges is not None else [0, 2]
        )
        mask = np.isin(routing, channels)
        bin_t = bin_time_us * 1e-6
        if bin_t <= 0:
            raise ValueError("Bin time must be positive")
        masks_mt = micro_time_mask(
            photon_column(tttr, "micro_times"), [(micro_time_min, micro_time_max)], inclusive=True
        )
        combined_mask = mask & masks_mt
        if ranges is None:
            times = macro_times[combined_mask] * tttr.header.macro_time_resolution
            t_max = times.max()
            n_bins = int(np.ceil(t_max / bin_t))
            range_end = bin_t * n_bins
            counts, edges = np.histogram(times, bins=n_bins, range=(0, range_end))
            tcent = ((edges[:-1] + edges[1:]) / 2).tolist()
        else:
            macro = macro_times
            resolution = float(tttr.header.macro_time_resolution)
            parts, centers = [], []
            for first, last in ranges:
                first, last = int(first), int(last)
                if first < 0 or last < first or last >= len(tttr):
                    raise ValueError("Selected burst contains invalid photon indices")
                duration = float(macro[last] - macro[first]) * resolution
                n_bins = int(np.floor(duration / bin_t))
                if not n_bins:
                    continue
                # Each burst has its own origin: discarded partial bins and gaps
                # must not become empty observations in the selected histogram.
                offsets = (
                    macro[first : last + 1][combined_mask[first : last + 1]] - macro[first]
                ) * resolution
                valid = offsets < n_bins * bin_t
                part = np.bincount((offsets[valid] / bin_t).astype(np.int64), minlength=n_bins)
                parts.append(part)
                centers.append(float(macro[first]) * resolution + (np.arange(n_bins) + 0.5) * bin_t)
            if not parts:
                raise ValueError(
                    "No complete counting bins in selected bursts; reduce the bin time."
                )
            counts = np.concatenate(parts)
            tcent = np.concatenate(centers).tolist()
        hist_counts = np.bincount(counts, minlength=int(counts.max()) + 1)
        total_bins = int(counts.size)
        k_vals = np.arange(hist_counts.size, dtype=float)
        p_exp = (hist_counts / total_bins).tolist()
        return {
            "ok": True,
            "result": {
                "k_vals": k_vals.tolist(),
                "p_exp": p_exp,
                "hist_counts": hist_counts.tolist(),
                "total_bins": total_bins,
                "trace_t": tcent,
                "trace_counts": counts.tolist(),
                "settings": {
                    "channels": channels,
                    "bin_time_us": bin_time_us,
                    "micro_time_min": micro_time_min,
                    "micro_time_max": micro_time_max,
                    "selected_bursts": ranges is not None,
                },
            },
        }
    except Exception as exc:
        logger.exception("Failed to compute PCH")
        return {"ok": False, "error": str(exc)}


def _fit_handler(
    k_vals: list[float],
    p_exp: list[float],
    hist_counts: list[int] | None = None,
    total_bins: int | None = None,
    n_components: int = 1,
    initial_epsilons: list[float] | None = None,
    initial_Ns: list[float] | None = None,
    fit_low: int = 0,
    fit_high: int | None = None,
    **kwargs: Any,
) -> dict[str, Any]:
    if n_components < 1:
        return {"ok": False, "error": f"n_components must be >= 1, got {n_components}"}
    for name, values in (
        ("initial_epsilons", initial_epsilons),
        ("initial_Ns", initial_Ns),
    ):
        if values and len(values) != n_components:
            return {
                "ok": False,
                "error": (
                    f"{name} has length {len(values)}, expected n_components = "
                    f"{n_components} (one starting value per species)"
                ),
            }
    try:
        from chisurf.core.math.numerics import least_squares

        from ..api.algorithms import pch_chi2, pch_mixture, pch_weighted_residuals

        k = np.array(k_vals, dtype=float)
        pe = np.array(p_exp, dtype=float)
        if not total_bins and hist_counts is not None:
            total_bins = int(np.sum(hist_counts))
        hc = (
            np.array(hist_counts, dtype=float)
            if hist_counts is not None
            else pe * (total_bins or 1)
        )
        tb = total_bins or 1
        fit_high = fit_high if fit_high is not None else int(k[-1])
        init_eps = initial_epsilons if initial_epsilons else [2.0] * n_components
        init_Ns = initial_Ns if initial_Ns else [3.0] * n_components
        mask_reg = (k >= fit_low) & (k <= fit_high)
        params_init = init_eps + init_Ns
        # Poisson-weighted over the populated bins of the range (pch_weighted_residuals):
        # unweighted residuals of P(k) let P(0) and P(1) decide the fit, and a Pearson
        # chi^2 over expected counts of ~1e-14 in the empty tail made chi^2_r ~1e20.
        n_used = int((mask_reg & (hc > 0)).sum())

        def weighted(p):
            pmod = pch_mixture(k, p[:n_components], p[n_components:])
            total = pmod.sum()
            if not np.isfinite(total) or total <= 0:
                return np.full(n_used, 1e10)
            return pch_weighted_residuals(hc, pmod / total, tb, mask_reg)

        res = least_squares(weighted, np.array(params_init), bounds=(0, np.inf))
        epsilons = res.x[:n_components].tolist()
        avg_Ns = res.x[n_components:].tolist()
        Ns_arr = np.array(avg_Ns)
        fractions = (Ns_arr / Ns_arr.sum() * 100.0).tolist()
        p_fit = pch_mixture(k, res.x[:n_components], res.x[n_components:])
        p_fit /= p_fit.sum()
        chi2, dof = pch_chi2(hc, p_fit, tb, mask_reg, 2 * n_components)
        red_chi2 = chi2 / dof if dof > 0 else float("nan")
        if not total_bins:  # probabilities alone carry no counting error
            chi2 = red_chi2 = None
        return {
            "ok": True,
            "result": {
                "epsilons": epsilons,
                "avg_Ns": avg_Ns,
                "fractions": fractions,
                "chi2": chi2,
                "reduced_chi2": red_chi2,
                "dof": dof,
                "fit_low": fit_low,
                "fit_high": fit_high,
                "p_fit": p_fit.tolist(),
                "n_components": n_components,
            },
        }
    except Exception as exc:
        logger.exception("Failed to fit PCH")
        return {"ok": False, "error": str(exc)}
