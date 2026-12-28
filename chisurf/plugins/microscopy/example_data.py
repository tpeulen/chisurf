"""Simulated confocal scans the imaging tools offer as *Load example* (manifest ``example``).

The scan is the one of the pixel-wise MLE demo: the left half of the image decays with 1.5 ns, the
right half with 3.5 ns, so a map of the arrival time, a phasor plot and a fit have a known answer.
"""

from __future__ import annotations


def lifetime_scan() -> dict:
    """Add the two-lifetime scan to the workspace."""
    from chisurf.core.plugin.workspace_input import register_result

    from .img_pixel_mle.demo import DEMO, make_demo

    scan = register_result(str(make_demo()), kind="photons", name="example scan")
    return {
        "datasets": [scan.unique_identifier],
        "note": (
            f"Example: a simulated scan of {DEMO['n_pixel']} x {DEMO['n_pixel']} pixels and "
            f"{DEMO['n_frames']} frames; the left half decays with {DEMO['tau_left_ns']} ns, the "
            f"right half with {DEMO['tau_right_ns']} ns."
        ),
    }


def instrument_response() -> dict:
    """Add the instrument response recorded with the same simulated detectors."""
    from chisurf.core.plugin.workspace_input import register_result

    from .img_pixel_mle.demo import irf_path, make_demo

    scan = make_demo()
    irf = register_result(str(irf_path(scan.parent)), kind="photons", name="example IRF")
    return {
        "datasets": [irf.unique_identifier],
        "note": "Example: the instrument response of the simulated scan, centred at 1.5 ns.",
    }
