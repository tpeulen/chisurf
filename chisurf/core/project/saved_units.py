"""Fits saved before an equation of the catalogue changed its units.

Until 28 December 2026 the FCS entries ported from PAM read the lag time in seconds, while every FCS
curve in ChiSurf is in milliseconds. A fit made with them fits its curve, but its numbers are not in the
units their descriptions state: a diffusion time of 517 us was given as 517028. Such a fit has no
equation in its saved state (newer ones do). It is loaded with the same curve and its numbers in the
stated units.
"""

from __future__ import annotations

import copy
import typing

#: What a number of the old fit is multiplied with, by parameter name.
_PER_SECOND = 1.0e3  # um^2/s, um/s, 1/s, kHz: the lag was 1000 times too long
_TIME = 1.0e-3  # us and ns
_TIME_OF_THE_AXIS = 1.0e6  # ns-FCS: times were in the unit of the axis, ms, and are in ns
_FACTORS = {
    **dict.fromkeys(("D", "D_1", "D_2", "v_flow", "freq", "k_12", "k_21"), _PER_SECOND),
    **dict.fromkeys(
        ("tau_D", "tau_T", "tau_T2", "tau_ap", "tau_B", "tau_AB", "tau_1", "tau_2", "tau_3"), _TIME
    ),
    **dict.fromkeys(("t_0", "t_ab", "t_cd", "t_T"), _TIME_OF_THE_AXIS),
}
#: The entries that read seconds.
_ENTRIES = frozenset(
    {
        "3D diffusion (D, triplet)",
        "3D diffusion, 2 components (D, triplet)",
        "3D diffusion, 2 triplet (D)",
        "3D diffusion (tauD, triplet)",
        "3D anomalous diffusion (tauD, triplet)",
        "3D diffusion + flow (D, triplet)",
        "3D diffusion + background (D, triplet)",
        "3D diffusion + afterpulsing (D, triplet)",
        "3D diffusion + bleaching (tauD)",
        "Two-focus 3D diffusion (D, triplet)",
        "FRET-FCCS, 2-state (D)",
        "ns-FCS antibunching + bunching + triplet",
        "Scanning FCS (D, triplet)",
        "3D diffusion + background (tauD, triplet)",
        "SCCF anomalous diffusion, 1 relaxation",
        "SCCF anomalous diffusion, 2 relaxation",
        "SCCF anomalous diffusion, 3 relaxation",
        "Full FCS (antibunching + 2 summed bunching + triplet)",
        "Full FCS (antibunching + 3 product bunching)",
    }
)


def in_stated_units(model_state: dict) -> dict[str, typing.Any]:
    """*model_state* itself, or a copy with its numbers in the units the entry states now."""
    adapter = model_state.get("adapter_state") or {}
    if (
        model_state.get("model_module") != "chisurf.core.models.fcs.parse"
        or adapter.get("structure") not in _ENTRIES
        or "equation" in adapter
    ):
        return model_state
    state = copy.deepcopy(model_state)
    values = state["adapter_state"].get("values") or {}
    for name, factor in _FACTORS.items():
        if values.get(name) is not None:
            values[name] = values[name] * factor
    for parameter in state.get("parameters") or []:
        scale = _FACTORS.get(parameter.get("canonical_id") or parameter.get("name"))
        if scale is None:
            continue
        for field in ("value", "error_estimate", "stored_error_estimate"):
            if parameter.get(field) is not None:
                parameter[field] = parameter[field] * scale
        parameter["bounds"] = [
            None if bound is None else bound * scale
            for bound in parameter.get("bounds") or (None, None)
        ]
    return state
