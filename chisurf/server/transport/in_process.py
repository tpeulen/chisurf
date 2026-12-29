"""The session services without a socket, for a program that cannot open one (the web page)."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from chisurf.server.transport.zmq import _json_default, answer

__all__ = ["InProcessTransport"]


class InProcessTransport:
    """Stands in for :class:`~chisurf.server.transport.zmq.ZmqClient`: same requests, same replies.

    Parameters and results still pass through JSON, as over the socket: a caller gets copies in
    the types the socket gives it, never the session's own objects.

    Parameters
    ----------
    handler : callable
        ``handler(method, params)``, a server's dispatch; it runs on the calling thread.
    events : object, optional
        The server's events, with ``subscribe``, ``unsubscribe``, ``drain`` and ``stop``. Without
        it a subscriber is never called.
    """

    def __init__(self, handler: Callable[[str, dict[str, Any]], Any], events: Any = None) -> None:
        self._handler = handler
        self._events = events
        self._request_id = 0

    def connect(self) -> None:
        """Nothing to connect."""

    def close(self) -> None:
        """Stop listening to the events."""
        if self._events is not None:
            self._events.stop()

    def subscribe(self, topic: str = "", callback: Callable | None = None) -> None:
        """Call *callback* from :meth:`drain` for every event whose topic begins with *topic*."""
        if self._events is not None and callback is not None:
            self._events.subscribe(topic, callback)

    def unsubscribe(self, topic: str, callback: Callable) -> None:
        """Take *callback* off *topic* again."""
        if self._events is not None:
            self._events.unsubscribe(topic, callback)

    def drain(self) -> None:
        """Hand the events that arrived to their subscribers, on the calling thread."""
        if self._events is not None:
            self._events.drain()

    def call(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        """Serve one request and return its JSON-RPC reply."""
        self._request_id += 1
        try:
            sent = json.loads(json.dumps(params or {}, default=_json_default))
        except TypeError as exc:
            return {"ok": False, "error": f"send failed: {exc}"}
        reply = answer(self._handler, method, sent, self._request_id)
        try:
            return json.loads(json.dumps(reply, default=_json_default))
        except TypeError as exc:
            error = {"code": -32603, "message": str(exc)}
            return {"jsonrpc": "2.0", "error": error, "id": self._request_id}
