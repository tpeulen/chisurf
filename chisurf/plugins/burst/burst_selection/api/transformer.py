"""Burst Selection as a conformant transformer.

Adapts the plugin's pure ``analyze_request`` to the general transformer contract:
declared typed ports, an ``operation_type`` ("burst_selection") whose parameter
schema lives in the `.dic` (``mmfdb_operation_parameter_def``), and a pure
``transform``. No GUI, no DB. The flat declared parameters are mapped back onto the
nested ``AnalysisSettings`` (the inverse of ``extract_burst_parameters``).
"""

from __future__ import annotations

import json
from typing import Any

from chisurf.core.transform import PortSpec, TransformInputs, TransformResult, register_transformer
from chisurf.plugins.burst.burst_selection.api.models import (
    AnalysisRequest,
    AnalysisSettings,
    BurstFilterMode,
)
from chisurf.plugins.burst.burst_selection.api.record import select_search, settings_from_record
from chisurf.plugins.burst.burst_selection.api.selection import analyze_request

#: Vocabulary value shared with mmfdb_operation_parameter_def / register_operation.
OPERATION_TYPE = "burst_selection"


def _channels_from_parameters(parameters: dict) -> list[int]:
    """Build the ``channels`` stream mask from the role-indexed ``channels`` param.

    Accepts the register_operation/compute-spec shape (a list of ``{"value", "role"}``
    entries, ordered by role) or a plain ``list``/iterable of channel numbers. Empty
    when unset (the photon stream is then unmasked, the prior behaviour).
    """
    channels = parameters.get("channels")
    if not isinstance(channels, (list, tuple)):
        return []
    entries: list[tuple[int, int]] = []
    plain: list[int] = []
    for i, entry in enumerate(channels):
        if isinstance(entry, dict) and "value" in entry:
            role = entry.get("role")
            order = int(role) if role is not None and role != "" else i
            entries.append((order, int(entry["value"])))
        else:
            plain.append(int(entry))
    if entries:
        return [v for _, v in sorted(entries)]
    return plain


#: Declared scalar parameter -> where it is in the settings.
_SCALARS: dict[str, tuple[str, type]] = {
    "min_photons": ("burst_detection.min_photons", int),
    "photon_window": ("burst_detection.photon_window", int),
    "time_window": ("burst_detection.time_window", float),
    "filter_active": ("photon_filter.filter_active", bool),
    "count_rate_n_ph_max": ("photon_filter.count_rate_filter.n_ph_max", int),
    "count_rate_time_window": ("photon_filter.count_rate_filter.time_window", float),
    "delta_macro_time_min": ("photon_filter.delta_macro_time_filter.dT_min", float),
    "delta_macro_time_max": ("photon_filter.delta_macro_time_filter.dT_max", float),
    "gmm_max_components": ("gmm.max_components", int),
    "gmm_covariance_type": ("gmm.covariance_type", str),
    "gmm_random_state": ("gmm.random_state", int),
    "gmm_max_iter": ("gmm.max_iter", int),
    "gmm_n_init": ("gmm.n_init", int),
}

#: Scalar parameter -> the names tttrlib's searches have for the same quantity.
_SEARCH_PARAMETERS = {
    "min_photons": ("L", "min_photons"),
    "photon_window": ("m",),
    "time_window": ("T",),
}


def _carry_into_search(settings: AnalysisSettings, name: str, old: Any, new: Any) -> None:
    """Give a changed scalar to the tttrlib search that has a parameter for it as well.

    The photon and time windows are the search's own. The minimum number of photons applies after
    the search; the search's own is changed where it was the same number or would now hide bursts.
    """
    photon_filter = settings.photon_filter
    if photon_filter.used_filter != BurstFilterMode.TTTRLIB:
        return
    parameters = photon_filter.tttrlib_search.parameters
    for key in _SEARCH_PARAMETERS.get(name, ()):
        if key not in parameters:
            continue
        if name != "min_photons" or parameters[key] == old or parameters[key] > new:
            parameters[key] = new


def settings_from_parameters(parameters: dict, source: str = "") -> AnalysisSettings:
    """Build nested ``AnalysisSettings`` from the flat declared parameters.

    The inverse of ``api.mmfdb.extract_burst_parameters``. ``search_settings`` is the complete
    record; the scalar parameters are laid over it, so a replay may override one of them.
    Parameters that name no search are a record from before the search was recorded and are read
    as the count-rate search of that time (:func:`.record.settings_from_record` logs it).

    Parameters
    ----------
    parameters : dict
        The parameters of a recorded operation, possibly with overrides.
    source : str
        Where they come from, for the log.
    """
    p = parameters or {}
    search = str(p.get("search") or "")
    record = json.loads(p.get("search_settings") or "{}")
    if search and not record:
        settings = AnalysisSettings()
    else:
        settings = settings_from_record(record, source or "the burst selection")
    if search:
        select_search(settings.photon_filter, search)
    for name, (path, convert) in _SCALARS.items():
        value = p.get(name)
        if value is None or value == "":
            continue
        *groups, attribute = path.split(".")
        target: Any = settings
        for group in groups:
            target = getattr(target, group)
        old, new = getattr(target, attribute), convert(value)
        if new != old:
            setattr(target, attribute, new)
            _carry_into_search(settings, name, old, new)
    if p.get("channels") is not None:
        settings.photon_filter.channels = _channels_from_parameters(p)
    return settings


def recorded_context(parameters: dict) -> dict[str, Any]:
    """The file type, windows and detectors in ``search_settings``; those recorded there."""
    record = json.loads((parameters or {}).get("search_settings") or "{}")
    return {k: record[k] for k in ("filetype", "windows", "detectors") if record.get(k)}


class BurstSelectionTransformer:
    """Conformant transformer over the ``burst_selection`` operation type."""

    transformer_id = "burst_selection"
    operation_type = OPERATION_TYPE
    version = "1.0"
    input_spec = [
        PortSpec(
            # A TTTR file, whether freshly imported (``raw_measurement``) or already
            # micro-time shifted (``processed_data``) — both are valid burst inputs,
            # which lets the canonical raw -> microtime_shift -> burst_selection
            # pipeline type-check.
            name="raw",
            kinds=("raw_measurement", "processed_data"),
            formats=("ptu", "spc", "ht3", "hdf", "h5"),
        )
    ]
    output_spec = [PortSpec(name="burst_table", kinds=("burst_table", "processed_data"))]

    def transform(self, inputs: TransformInputs, parameters: dict) -> TransformResult:
        """Pure transform: run burst selection over the input files. No GUI, no DB."""
        request = AnalysisRequest(
            files=list(inputs.files),
            settings=settings_from_parameters(parameters),
            output_dir=parameters.get("output_dir"),
            **recorded_context(parameters),
        )
        if parameters.get("filetype"):
            request.filetype = parameters["filetype"]
        result = analyze_request(request)
        outputs: dict[str, Any] = dict(getattr(result, "output_paths", {}) or {})
        warnings = list(getattr(result, "warnings", []) or [])
        return TransformResult(outputs={"burst_table": outputs}, warnings=warnings)


#: Registered instance for discovery / conformance enumeration.
BURST_SELECTION_TRANSFORMER = register_transformer(BurstSelectionTransformer())
