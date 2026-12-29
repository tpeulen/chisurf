"""Backend RPC services for the burst-wise FCS correlator.

Exposes the GUI-free core (:mod:`..core.algorithms`) as transport-agnostic RPC
handlers under the ``burst_fcs.*`` namespace.
"""

from __future__ import annotations

import pathlib
from typing import Any

import numpy as np

from ..core.algorithms import (
    BurstFcsSettings,
    PairConfig,
    correlate_burst_file,
    fit_curve,
    fit_diffusion_time,
    fit_simple_diffusion,
    parse_bst_file,
    parse_bur_file,
)


def _ok(result: Any) -> dict[str, Any]:
    return {"ok": True, "result": result}


def _read_error(exc: OSError) -> dict[str, Any]:
    """Return the service error for a TTTR input that could not be read."""
    from chisurf.server.services import NOT_FOUND, OPERATION_FAILED, service_error

    code = NOT_FOUND if isinstance(exc, FileNotFoundError) else OPERATION_FAILED
    return service_error(str(exc), error_code=code, exception=exc)


def parse_bst_handler(path: str) -> dict[str, Any]:
    tttr_path, ranges = parse_bst_file(pathlib.Path(path))
    return _ok(
        {
            "tttr_path": str(tttr_path) if tttr_path is not None else None,
            "ranges": [[int(a), int(b)] for a, b in ranges],
        }
    )


def parse_bur_handler(path: str, analysis_root: str | None = None) -> dict[str, Any]:
    root = pathlib.Path(analysis_root) if analysis_root else pathlib.Path(path).parent
    tttr_path, ranges = parse_bur_file(pathlib.Path(path), root)
    return _ok(
        {
            "tttr_path": str(tttr_path) if tttr_path is not None else None,
            "ranges": [[int(a), int(b)] for a, b in ranges],
        }
    )


def fit_curve_handler(tau, g, settings: dict[str, Any] | None = None) -> dict[str, Any]:
    s = BurstFcsSettings.from_dict(settings or {})
    return _ok(fit_curve(np.asarray(tau, dtype=float), np.asarray(g, dtype=float), s))


def fit_diffusion_handler(tau, g) -> dict[str, Any]:
    td_mean, td_peak = fit_diffusion_time(np.asarray(tau, dtype=float), np.asarray(g, dtype=float))
    return _ok({"td_mean": td_mean, "td_peak": td_peak})


def fit_simple_handler(tau, g) -> dict[str, Any]:
    td, tau_used, g_used, g_fit = fit_simple_diffusion(
        np.asarray(tau, dtype=float), np.asarray(g, dtype=float)
    )
    return _ok(
        {
            "td": float(td),
            "tau": np.asarray(tau_used, dtype=float).tolist(),
            "g": np.asarray(g_used, dtype=float).tolist(),
            "g_fit": np.asarray(g_fit, dtype=float).tolist(),
        }
    )


def correlate_file_handler(
    tttr_path: str,
    ranges: list,
    pairs: list[dict[str, Any]],
    settings: dict[str, Any] | None = None,
    filetype=None,
) -> dict[str, Any]:
    """Correlate one TTTR file, reporting an unreadable input as a service error.

    An empty ``curves`` list therefore means the file was read and produced no
    curve — never that it could not be opened.
    """
    from chisurf.server.services import INVALID_INPUT, service_error

    s = BurstFcsSettings.from_dict(settings or {})
    try:
        pair_cfgs = [PairConfig.from_dict(p) for p in (pairs or [])]
    except ValueError as exc:
        return service_error(str(exc), error_code=INVALID_INPUT)
    rng = [(int(a), int(b)) for a, b in ranges]
    try:
        curves = correlate_burst_file(pathlib.Path(tttr_path), rng, pair_cfgs, s, filetype=filetype)
    except OSError as exc:
        return _read_error(exc)
    return _ok({"curves": curves})


def register_services(dispatcher: Any) -> None:
    """Register the burst-FCS RPC handlers with a ServiceDispatcher."""
    dispatcher.register("burst_fcs.parse_bst", lambda p: parse_bst_handler(**p))
    dispatcher.register("burst_fcs.parse_bur", lambda p: parse_bur_handler(**p))
    dispatcher.register("burst_fcs.fit_curve", lambda p: fit_curve_handler(**p))
    dispatcher.register("burst_fcs.fit_diffusion", lambda p: fit_diffusion_handler(**p))
    dispatcher.register("burst_fcs.fit_simple", lambda p: fit_simple_handler(**p))
    dispatcher.register("burst_fcs.correlate_file", lambda p: correlate_file_handler(**p))
