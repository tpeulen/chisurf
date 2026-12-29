"""Pure API layer for the MFD preparation plugin.

See the burst plugin group (/plugins/burst.md) for its place in the
smFRET pipeline, and :mod:`chisurf.core.fluorescence.mfd` for the core.

Thin wrappers over :mod:`chisurf.core.fluorescence.mfd.prepare` so the
preparation core is reachable from a CLI, an RPC client, and a GUI without
any of them importing the core directly. No GUI, no DB.
"""

from .contract import (
    CONTRACT_VERSION,
    METHOD_DESCRIBE,
    METHOD_PREPARE,
    PLUGIN_ID,
    contract_descriptor,
    request_from_payload,
    result_to_payload,
    service_error,
    service_success,
)
from .models import PrepareRequest, PrepareResult
from .prepare import describe_preparation, prepare_folder

__all__ = [
    "PrepareRequest",
    "PrepareResult",
    "PLUGIN_ID",
    "CONTRACT_VERSION",
    "METHOD_PREPARE",
    "METHOD_DESCRIBE",
    "contract_descriptor",
    "request_from_payload",
    "result_to_payload",
    "service_success",
    "service_error",
    "prepare_folder",
    "describe_preparation",
]
