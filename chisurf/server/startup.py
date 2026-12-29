from __future__ import annotations

import logging
from typing import Any

_LOG = logging.getLogger("chisurf.server.startup")


def rpc_is_available(
    host: str,
    cmd_port: int,
    pub_port: int | None = None,
    timeout_ms: int = 500,
) -> bool:
    """Check whether a ZMQ JSON-RPC server is reachable.

    Opens a plain TCP socket to the command port and sends a minimal
    JSON-RPC ping.  If the socket connects and receives a response
    within the timeout, the server is considered available.

    Parameters
    ----------
    host : str
        Server hostname.
    cmd_port : int
        Command (REQ/REP) port.
    pub_port : int, optional
        PUB port (not checked directly).
    timeout_ms : int, default 500
        Connection timeout in milliseconds.

    Returns
    -------
    bool
        ``True`` if the server responds.

    """
    del pub_port
    import json as _json

    try:
        import zmq
    except Exception:
        return False

    # Closed in the finally, including the timeout path this function exists to
    # answer. An abandoned context is terminated by its destructor instead,
    # whenever the garbage collector runs -- on whatever thread happens to
    # allocate at that moment -- and ``term`` blocks forever while a socket of
    # that context is still open. That froze a server worker thread mid-request.
    ctx = zmq.Context()
    sock = None
    try:
        sock = ctx.socket(zmq.REQ)
        sock.setsockopt(zmq.LINGER, 0)
        sock.setsockopt(zmq.RCVTIMEO, timeout_ms)
        sock.setsockopt(zmq.SNDTIMEO, timeout_ms)
        sock.connect(f"tcp://{host}:{cmd_port}")
        request = {
            "jsonrpc": "2.0",
            "method": "meta.ping",
            "params": {},
            "id": 1,
        }
        sock.send_string(_json.dumps(request))
        reply = sock.recv_string()
        parsed = _json.loads(reply)
        return parsed.get("result", {}).get("ok") is True
    except Exception:
        return False
    finally:
        if sock is not None:
            sock.close(linger=0)
        ctx.term()


def get_shared_event_bus() -> Any:
    """Return the event bus of the running embedded ChiSurf RPC server.

    Returns ``None`` when no embedded server is running (e.g. in tests
    that connect to an external server, or in headless mode).

    Returns
    -------
    InProcessEventBus or None
        The event bus, or ``None``.
    """
    try:
        import chisurf as _cs

        server = getattr(_cs, "__chisurf_rpc_server__", None)
        if server is not None:
            return getattr(server, "event_bus", None)
    except Exception:
        pass
    return None


def session_state_from_live_chisurf() -> Any:
    """Create a ``SessionState`` that references the live GUI session objects.

    Wraps ``chisurf.fits`` / ``chisurf.imported_datasets`` directly
    (shared list objects — mutations are visible to both).  The
    ``ChiSurfAPI`` also aliases these same lists via its own
    ``_state``, so there is a single logical owner.

    Returns
    -------
    SessionState or None
        A state sharing the session list objects, or ``None`` if
        ``chisurf`` is not importable (headless).

    """
    try:
        import chisurf as _cs

        if not hasattr(_cs, "fits") or not hasattr(_cs, "imported_datasets"):
            return None
        from chisurf.server.session import SessionState

        datasets, fits = _cs.local_session_lists()
        state = SessionState(datasets=datasets, fits=fits)
        sync_current_fit_uid_from_live_chisurf(state)
        return state
    except Exception:
        return None


def sync_current_fit_uid_from_live_chisurf(state: Any) -> None:
    """Refresh ``state.current_fit_uid`` from the live GUI selection.

    Lookup order:
    1. ``chisurf.current_fit``
    2. ``chisurf.cs.current_fit``
    3. ``chisurf.fits[chisurf.current_fit_idx]``
    4. ``getattr(chisurf.fits, "selected", None)``

    Parameters
    ----------
    state : SessionState
        State to update.

    """
    try:
        import chisurf as _cs

        uid = None
        candidates = [
            getattr(_cs, "current_fit", None),
            getattr(getattr(_cs, "cs", None), "current_fit", None),
        ]
        for candidate in candidates:
            if candidate is not None:
                try:
                    uid = str(getattr(candidate, "unique_identifier", ""))
                except Exception:
                    pass
                if uid:
                    break

        if not uid:
            idx = getattr(_cs, "current_fit_idx", -1)
            if isinstance(idx, int) and idx >= 0 and hasattr(_cs, "fits"):
                try:
                    fit_obj = _cs.fits[idx]
                    uid = str(getattr(fit_obj, "unique_identifier", ""))
                except Exception:
                    pass

        if not uid:
            try:
                selected = getattr(_cs.fits, "selected", None) if hasattr(_cs, "fits") else None
                if selected is not None:
                    uid = str(getattr(selected, "unique_identifier", ""))
            except Exception:
                pass

        if uid:
            state.current_fit_uid = uid
    except Exception:
        pass
