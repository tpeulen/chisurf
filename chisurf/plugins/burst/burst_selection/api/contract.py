"""Workflow contract for the Burst Selection plugin.

This module is the stable boundary for non-GUI integrations.  GUI, CLI and
RPC layers may collect parameters differently, but they should all normalize
to :class:`AnalysisRequest` and return :class:`AnalysisResult` payloads through
the helpers defined here.
"""

from __future__ import annotations

from typing import Any

from tttrlib import as_micro_time_windows

from .models import AnalysisRequest, AnalysisResult, AnalysisSettings, MMFDBContext
from .serialization import settings_from_dict, to_jsonable

PLUGIN_ID = "burst_selection"
CONTRACT_VERSION = "2.0.0"

METHOD_ANALYZE_FILES = "burst_selection.jobs.analyze_files"
METHOD_STORE_RESULTS = "burst_selection.jobs.store_results"
METHOD_INSPECT_BUR = "burst_selection.results.inspect_bur"
METHOD_FIT_GMM = "burst_selection.gmm.fit"
METHOD_LOAD_DIAGNOSTICS = "burst_selection.diagnostics.load"
METHOD_DESCRIBE_CONTRACT = "burst_selection.contract.describe"

#: The key of a service result that holds the burst tables themselves, ``{file: table}`` --
#: handed over only in process (an :class:`~chisurf.core.plugin.client.InProcessClient`), where
#: a table needs no serialisation. Its files' rows are then not in ``dataframes``. A remote
#: (ZMQ) caller never gets it: its result carries the rows, as the contract describes.
RESULT_TABLES = "tables"


class _InProcess:
    """The marker of an in-process call (see :data:`IN_PROCESS`)."""

    __slots__ = ()

    def __repr__(self) -> str:
        return "IN_PROCESS"


#: Passed as the ``in_process`` parameter by a client that calls the services in its own
#: process: the result may then hold live objects (:data:`RESULT_TABLES`). An object, not a
#: flag, so that no JSON-RPC request can ask for a result that cannot be sent back.
IN_PROCESS = _InProcess()

CANONICAL_METHODS = (
    METHOD_ANALYZE_FILES,
    METHOD_STORE_RESULTS,
    METHOD_INSPECT_BUR,
    METHOD_FIT_GMM,
    METHOD_LOAD_DIAGNOSTICS,
    METHOD_DESCRIBE_CONTRACT,
)


def analysis_request_from_payload(payload: dict[str, Any]) -> AnalysisRequest:
    """Build an :class:`AnalysisRequest` from a JSON-compatible payload.

    Parameters
    ----------
    payload : dict
        Workflow/RPC request payload.

    Returns
    -------
    AnalysisRequest
        Normalized request object used by the API layer.

    """
    settings_payload = payload.get("settings")
    if isinstance(settings_payload, AnalysisSettings):
        settings = settings_payload
    elif isinstance(settings_payload, dict):
        settings = settings_from_dict(settings_payload)
    else:
        settings = AnalysisSettings()
    return AnalysisRequest(
        files=[str(path) for path in payload.get("files", [])],
        filetype=payload.get("filetype"),
        # windows travel with their channel width; bare {name: [start, stop]} is refused
        windows=as_micro_time_windows(payload.get("windows") or None),
        detectors=payload.get("detectors") or {},
        channel_settings=payload.get("channel_settings") or {},
        settings=settings,
        output_dir=payload.get("output_dir"),
        container_dirs={str(k): str(v) for k, v in (payload.get("container_dirs") or {}).items()},
        legacy_output=bool(payload.get("legacy_output", False)),
        legacy_output_folder_name=payload.get("legacy_output_folder_name"),
        selected_setup=payload.get("selected_setup"),
        legacy_parameters=payload.get("legacy_parameters") or {},
        mmfdb=_mmfdb_context_from_payload(payload),
    )


def analysis_request_to_payload(request: AnalysisRequest) -> dict[str, Any]:
    """Return a JSON-compatible analysis request payload."""
    return to_jsonable(request)


def analysis_result_to_payload(result: AnalysisResult) -> dict[str, Any]:
    """Return a JSON-compatible analysis result payload."""
    return to_jsonable(result)


def _mmfdb_context_from_payload(payload: dict[str, Any]) -> MMFDBContext:
    """Normalize nested and convenience MMFDB request fields.

    Parameters
    ----------
    payload : dict
        JSON-compatible workflow/RPC request payload.

    Returns
    -------
    MMFDBContext
        Normalized archival context.

    """
    raw_context = payload.get("mmfdb") or {}
    if isinstance(raw_context, MMFDBContext):
        context = raw_context
    elif isinstance(raw_context, dict):
        context = MMFDBContext(
            enabled=bool(raw_context.get("enabled", False)),
            sample_id=str(raw_context.get("sample_id") or ""),
            source_artifact_ids={
                str(path): str(artifact_id)
                for path, artifact_id in (raw_context.get("source_artifact_ids") or {}).items()
                if artifact_id
            },
            register_missing_inputs=bool(raw_context.get("register_missing_inputs", True)),
            setup_id=str(raw_context.get("setup_id") or ""),
            setup_version=raw_context.get("setup_version"),
        )
    else:
        context = MMFDBContext()

    return context


def service_success(
    result: AnalysisResult | dict[str, Any], *, tables: bool = False
) -> dict[str, Any]:
    """Wrap an API result in the standard JSON-RPC service envelope.

    Parameters
    ----------
    result : AnalysisResult or dict
        The API result.
    tables : bool
        In-process callers only: the result's burst tables (``result._tables`` of
        :func:`.selection.analyze_request` with ``keep_tables``) go into the envelope as they are,
        under :data:`RESULT_TABLES`; nothing else of the payload changes.
    """
    payload = (
        analysis_result_to_payload(result)
        if isinstance(result, AnalysisResult)
        else to_jsonable(result)
    )
    if tables:
        payload[RESULT_TABLES] = dict(getattr(result, "_tables", None) or {})
    return {"ok": True, "result": payload}


def contract_descriptor() -> dict[str, Any]:
    """Return the JSON-compatible Burst Selection workflow contract.

    The descriptor intentionally stays dependency-free and JSON-schema-like so
    desktop GUI, ZMQ JSON-RPC, CLI callers and future node/workflow runtimes can
    validate their own payloads without importing Qt or tttrlib.
    """
    return {
        "plugin_id": PLUGIN_ID,
        "contract_version": CONTRACT_VERSION,
        "transport": {
            "rpc": "JSON-RPC over ChiSurf ServiceDispatcher/ZMQ",
            "cli": "chisurf burst-selection",
            "api": "chisurf.plugins.burst.burst_selection.api",
        },
        "inputs": {
            "AnalyzeFiles": {
                "type": "object",
                "required": ["files"],
                "properties": {
                    "files": {"type": "array", "items": {"type": "string"}},
                    "filetype": {"type": ["string", "null"]},
                    "windows": {
                        "type": "object",
                        "description": "tttrlib.micro_time_windows record",
                        "required": ["windows", "micro_time_resolution_ps"],
                        "properties": {
                            "windows": {
                                "type": "object",
                                "additionalProperties": {
                                    "type": "array",
                                    "items": {"type": "integer"},
                                    "minItems": 2,
                                    "maxItems": 2,
                                },
                            },
                            "gates": {"type": "object"},
                            "micro_time_resolution_ps": {"type": ["number", "null"]},
                        },
                    },
                    "detectors": {"type": "object"},
                    "settings": {"$ref": "#/definitions/AnalysisSettings"},
                    "output_dir": {"type": ["string", "null"]},
                    "container_dirs": {"type": "object"},
                    "legacy_output": {"type": "boolean"},
                    "legacy_output_folder_name": {"type": ["string", "null"]},
                    "selected_setup": {"type": ["string", "null"]},
                    "legacy_parameters": {"type": "object"},
                    "mmfdb": {"$ref": "#/definitions/MMFDBContext"},
                },
            },
            "InspectBur": {
                "type": "object",
                "required": ["path"],
                "properties": {"path": {"type": "string"}},
            },
            "FitGmm": {
                "type": "object",
                "required": ["path"],
                "properties": {
                    "path": {"type": "string"},
                    "settings": {"$ref": "#/definitions/GMMSettings"},
                },
            },
            "DiagnosticsLoad": {
                "type": "object",
                "required": ["path"],
                "properties": {
                    "path": {"type": "string"},
                    "settings": {"$ref": "#/definitions/AnalysisSettings"},
                },
            },
        },
        "outputs": {
            "ServiceResult": {
                "type": "object",
                "required": ["ok"],
                "properties": {
                    "ok": {"type": "boolean"},
                    "result": {"type": "object"},
                    "error": {"type": "string"},
                    "error_code": {"type": "string"},
                },
            },
            "AnalysisResult": {
                "type": "object",
                "required": ["files", "dataframes", "output_paths", "metadata"],
                "properties": {
                    "files": {"type": "array", "items": {"type": "string"}},
                    "dataframes": {"type": "object"},
                    "feature_dataframe": {"type": ["object", "null"]},
                    "gmm_fit": {"type": ["object", "null"]},
                    "output_paths": {"type": "object"},
                    "output_paths_by_file": {"type": "object"},
                    "metadata": {"type": "object"},
                    "mmfdb_artifacts": {"type": "object"},
                    "warnings": {"type": "array", "items": {"type": "string"}},
                },
            },
        },
        "definitions": {
            "MMFDBContext": {
                "type": "object",
                "properties": {
                    "enabled": {"type": "boolean", "default": False},
                    "sample_id": {"type": "string"},
                    "source_artifact_ids": {
                        "type": "object",
                        "additionalProperties": {"type": "string"},
                    },
                    "register_missing_inputs": {"type": "boolean"},
                    "setup_id": {"type": "string"},
                    "setup_version": {"type": ["integer", "null"]},
                },
            },
            "AnalysisSettings": {
                "type": "object",
                "properties": {
                    "photon_filter": {"type": "object"},
                    "burst_detection": {"type": "object"},
                    "gmm": {"$ref": "#/definitions/GMMSettings"},
                    "output_formats": {"type": "array", "items": {"type": "string"}},
                    "zip_output": {"type": "boolean"},
                    "remove_folder": {"type": "boolean"},
                },
            },
            "GMMSettings": {
                "type": "object",
                "properties": {
                    "covariance_type": {"type": "string"},
                    "random_state": {"type": "integer"},
                    "max_iter": {"type": "integer"},
                    "n_init": {"type": "integer"},
                    "tol": {"type": "number"},
                    "max_components": {"type": "integer"},
                    "reg_covar": {"type": "number"},
                    "auto_components": {"type": "boolean"},
                },
            },
        },
        "rpc_methods": {
            METHOD_ANALYZE_FILES: {
                "input": "AnalyzeFiles",
                "output": "ServiceResult<AnalysisResult>",
                "long_running": True,
            },
            METHOD_INSPECT_BUR: {"input": "InspectBur", "output": "ServiceResult"},
            METHOD_FIT_GMM: {"input": "FitGmm", "output": "ServiceResult"},
            METHOD_LOAD_DIAGNOSTICS: {"input": "DiagnosticsLoad", "output": "ServiceResult"},
            METHOD_DESCRIBE_CONTRACT: {"input": "{}", "output": "ServiceResult<Contract>"},
        },
    }
