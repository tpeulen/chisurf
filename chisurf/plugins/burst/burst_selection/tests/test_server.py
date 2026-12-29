"""Tests for Burst Selection server methods."""

from __future__ import annotations

import socket
import threading
import time
from pathlib import Path
from typing import Any

from chisurf.plugins.burst.burst_selection.api.contract import (
    METHOD_ANALYZE_FILES,
    METHOD_FIT_GMM,
    METHOD_INSPECT_BUR,
)
from chisurf.plugins.burst.burst_selection.api.models import (
    AnalysisSettings,
    BurstDetectionSettings,
    DeltaMacroTimeFilterSettings,
    PhotonFilterSettings,
)
from chisurf.plugins.burst.burst_selection.backend.services import register_services
from chisurf.plugins.burst.burst_selection.server import methods as server_module
from chisurf.plugins.burst.burst_selection.tests.bur_file import write_bur_of

DATA_FILE = Path(__file__).resolve().parent / "data" / "bh_spc132_sm_dna" / "m000.spc"


def real_data_settings() -> AnalysisSettings:
    """Return deterministic settings for the bundled BH SPC example."""
    settings = AnalysisSettings()
    settings.photon_filter = PhotonFilterSettings(
        channels=[0, 1, 8, 9],
        filter_active=False,
        delta_macro_time_filter=DeltaMacroTimeFilterSettings(dT_min=0.0),
        max_gap=4,
    )
    settings.burst_detection = BurstDetectionSettings(
        min_photons=20, photon_window=10, time_window=1e-3
    )
    return settings


def real_data_settings_json() -> dict[str, Any]:
    """Return JSON-compatible settings for ZMQ analysis requests."""
    from chisurf.plugins.burst.burst_selection.api.serialization import to_jsonable

    return to_jsonable(real_data_settings())


def _free_port() -> int:
    """Return a currently free TCP port."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def test_analyze_files_server_method_returns_service_shape(tmp_path: Path) -> None:
    """Server analysis method should return the standard service result shape."""
    response = server_module._dispatch(
        METHOD_ANALYZE_FILES, {"files": [str(DATA_FILE)], "output_dir": str(tmp_path)}
    )
    assert response["ok"] is True
    assert response["result"]["files"] == [str(DATA_FILE)]
    assert response["result"]["metadata"]["n_photons"] == 174438


def test_inspect_bur_server_method_returns_service_shape(tmp_path: Path) -> None:
    """Server inspect method should summarize a real generated .bur file."""
    bur = write_bur_of(DATA_FILE, real_data_settings(), tmp_path)
    response = server_module._dispatch(METHOD_INSPECT_BUR, {"path": str(bur)})
    assert response["ok"] is True
    assert response["result"]["n_rows"] == 3857


def test_register_with_service_dispatcher() -> None:
    """Registered Burst Selection handlers should be callable through ServiceDispatcher."""
    from chisurf.server.dispatcher import ServiceDispatcher
    from chisurf.server.session import SessionState

    dispatcher = ServiceDispatcher(SessionState())
    register_services(dispatcher)
    assert dispatcher.has_method(METHOD_INSPECT_BUR)
    assert set(dispatcher.list_methods()) >= {
        METHOD_ANALYZE_FILES,
        METHOD_FIT_GMM,
        METHOD_INSPECT_BUR,
    }


def test_zmq_client_can_call_analyze_and_fit_gmm(tmp_path: Path) -> None:
    """Burst Selection ZMQ client should analyze real data and fit GMM from .bur."""
    from chisurf.plugins.burst.burst_selection.server.client import BurstSelectionClient
    from chisurf.server.transport.zmq import ZmqServer

    cmd_port = _free_port()
    pub_port = _free_port()
    server = ZmqServer(handler=server_module._dispatch, cmd_port=cmd_port, pub_port=pub_port)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        time.sleep(0.1)
        client = BurstSelectionClient(cmd_port=cmd_port, pub_port=pub_port, timeout_ms=5000)
        try:
            analysis = client.analyze_files(
                [str(DATA_FILE)],
                output_dir=str(tmp_path),
                settings=real_data_settings_json(),
            )
            fit = client.fit_gmm(
                str(write_bur_of(DATA_FILE, real_data_settings(), tmp_path)),
                settings={"covariance_type": "spherical", "n_init": 1},
            )
        finally:
            client.close()
    finally:
        server.stop()
        thread.join(timeout=2)

    assert analysis["metadata"]["n_photons"] == 174438
    assert fit["gmm"]["n_components"] == 1
    # one label per burst; the .bur has 3857 rows because it is zero-interleaved
    assert len(fit["gmm"]["labels"]) == 1928


def test_zmq_client_can_call_inspect_bur(tmp_path: Path) -> None:
    """Burst Selection ZMQ client should call the inspect service."""
    from chisurf.plugins.burst.burst_selection.server.client import BurstSelectionClient
    from chisurf.server.transport.zmq import ZmqServer

    bur_path = write_bur_of(DATA_FILE, real_data_settings(), tmp_path)
    cmd_port = _free_port()
    pub_port = _free_port()
    server = ZmqServer(
        handler=server_module._dispatch,
        cmd_port=cmd_port,
        pub_port=pub_port,
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        time.sleep(0.1)
        client = BurstSelectionClient(cmd_port=cmd_port, pub_port=pub_port, timeout_ms=2000)
        try:
            response = client.inspect_bur(str(bur_path))
        finally:
            client.close()
    finally:
        server.stop()
        thread.join(timeout=2)

    assert response["n_rows"] == 3857
