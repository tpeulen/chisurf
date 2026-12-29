"""Dedicated ZMQ server adapter for the Burst Selection API."""

from __future__ import annotations

from typing import Any

from ..api.contract import (
    METHOD_ANALYZE_FILES,
    METHOD_DESCRIBE_CONTRACT,
    METHOD_FIT_GMM,
    METHOD_INSPECT_BUR,
    METHOD_LOAD_DIAGNOSTICS,
    METHOD_STORE_RESULTS,
)
from ..backend.services import (
    analyze_files_handler,
    contract_handler,
    diagnostics_handler,
    fit_gmm_handler,
    inspect_bur_handler,
    store_results_handler,
)


def _dispatch(method: str, params: dict[str, Any]) -> dict[str, Any]:
    """Dispatch a dedicated ZMQ method call to the shared backend handler."""
    handlers = {
        METHOD_ANALYZE_FILES: lambda payload: analyze_files_handler(**payload),
        METHOD_STORE_RESULTS: lambda payload: store_results_handler(**payload),
        METHOD_INSPECT_BUR: lambda payload: inspect_bur_handler(**payload),
        METHOD_FIT_GMM: lambda payload: fit_gmm_handler(**payload),
        METHOD_LOAD_DIAGNOSTICS: lambda payload: diagnostics_handler(**payload),
        METHOD_DESCRIBE_CONTRACT: lambda _payload: contract_handler(),
    }
    try:
        return handlers[method](params or {})
    except KeyError as exc:
        raise KeyError(f"unknown burst-selection method: {method}") from exc


def serve(host: str = "127.0.0.1", cmd_port: int = 8765, pub_port: int = 8766) -> None:
    """Run a dedicated Burst Selection ZMQ server."""
    from chisurf.server.transport.zmq import ZmqServer

    server = ZmqServer(
        handler=lambda method, params: _dispatch(method, params or {}),
        cmd_port=cmd_port,
        pub_port=pub_port,
        host=host,
    )
    server.serve_forever()
