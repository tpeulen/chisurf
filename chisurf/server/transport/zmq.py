from __future__ import annotations

import json
import logging
import threading
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import zmq

_log = logging.getLogger(__name__)
_SERVER_DISPATCH_CONTEXT = threading.local()


def _json_default(o: Any) -> Any:
    """Coerce non-JSON-native scalars (e.g. numpy ``int64``) to plain Python.

    ``json.dumps`` only invokes this for objects it cannot serialise itself, so
    native ``int``/``float``/``str`` are untouched.  numpy scalars expose
    ``.item()`` (returning a Python scalar) and numpy arrays expose
    ``.tolist()``; we try those before giving up so that any numpy value leaking
    into RPC params/results is transported instead of raising ``TypeError`` and
    silently dropping the call.
    """
    item = getattr(o, "item", None)
    if callable(item):
        try:
            return item()
        except Exception:
            pass
    tolist = getattr(o, "tolist", None)
    if callable(tolist):
        try:
            return tolist()
        except Exception:
            pass
    raise TypeError(f"Object of type {o.__class__.__name__} is not JSON serializable")


def in_server_dispatch() -> bool:
    """Return whether the current thread is handling a ZMQ RPC request."""
    return bool(getattr(_SERVER_DISPATCH_CONTEXT, "active", False))


def answer(
    handler: Callable[[str, dict[str, Any]], Any], method: str, params: dict[str, Any], req_id: Any
) -> dict[str, Any]:
    """Let *handler* serve one request and return the JSON-RPC reply to it.

    Shared by the socket server and the connection without a socket
    (:class:`~chisurf.server.transport.in_process.InProcessTransport`).
    """
    try:
        previous = in_server_dispatch()
        _SERVER_DISPATCH_CONTEXT.active = True
        try:
            result = handler(method, params)
        finally:
            _SERVER_DISPATCH_CONTEXT.active = previous
    except Exception as e:  # noqa: BLE001 - every failure becomes an error reply
        return {"jsonrpc": "2.0", "error": {"code": -32603, "message": str(e)}, "id": req_id}
    # Promote application-level errors (ok: False) to the JSON-RPC error member so callers can
    # distinguish success from failure by the contract, not by sniffing fields.
    if isinstance(result, dict) and result.get("ok") is False:
        return {
            "jsonrpc": "2.0",
            "error": {
                "code": result.get("jsonrpc_code", -32603),
                "message": result.get("error", "Service error"),
                "data": {
                    "error_code": result.get("error_code"),
                    "exception_type": result.get("exception_type"),
                },
            },
            "id": req_id,
        }
    return {"jsonrpc": "2.0", "result": result, "id": req_id}


class ZmqServer:
    """ZeroMQ REQ/REP + PUB server.

    Listens for JSON-RPC requests on a REQ/REP socket and broadcasts
    events on a PUB socket.

    Parameters
    ----------
    handler : Callable[[Dict[str, Any]], Dict[str, Any]]
        Called with ``(method, params)`` for each incoming request.
        Must return a result dict.
    cmd_port : int
        TCP port for the REQ/REP command socket; ``0`` binds a free port, read back from
        :attr:`cmd_port` once :meth:`wait_ready` returned.
    pub_port : int
        TCP port for the PUB event broadcast socket; ``0`` as for *cmd_port*.
    host : str
        Bind address (default ``"127.0.0.1"``).
    """

    def __init__(
        self,
        handler: Callable[[str, dict[str, Any]], dict[str, Any]],
        cmd_port: int = 8765,
        pub_port: int = 8766,
        host: str = "127.0.0.1",
    ):
        """Initialise the ZMQ server.

        Parameters
        ----------
        handler : callable
            Request handler ``(method, params) -> dict``.
        cmd_port : int
            TCP port for the REQ/REP socket.
        pub_port : int
            TCP port for the PUB socket.
        host : str
            Bind address.

        """
        self._handler = handler
        self._cmd_port = cmd_port
        self._pub_port = pub_port
        self._host = host
        if host not in ("127.0.0.1", "localhost", "::1", ""):
            raise ValueError(
                f"Non-loopback host '{host}' requires CURVE/ZAP transport security "
                "which is not yet implemented. Use 127.0.0.1 (loopback) instead."
            )
        # ``_stopping`` is the stop request and outlives the loop's start: the old
        # ``_running`` flag was set True *inside* ``serve_forever`` after binding, so a
        # ``stop()`` arriving before the thread got that far was overwritten and the
        # server then ran forever, holding both ports for the rest of the process.
        self._stopping = threading.Event()
        #: Set once both sockets are bound and the loop is about to poll.
        self._ready = threading.Event()
        #: Set when the loop has left and its sockets are closed.
        self._finished = threading.Event()
        self._thread: threading.Thread | None = None
        self._loop_thread: threading.Thread | None = None
        self._ctx: zmq.Context | None = None
        self._rep_socket: zmq.Socket | None = None
        self._pub_socket: zmq.Socket | None = None

    def serve_forever(self) -> None:
        """Run the ZMQ event loop (blocking)."""
        import zmq

        self._loop_thread = threading.current_thread()
        if self._stopping.is_set():
            # Stopped before the loop got going: bind nothing, hold nothing.
            self._finished.set()
            return
        try:
            self._ctx = zmq.Context()

            # Port 0 asks the OS for a free port at bind time: a port picked beforehand and
            # bound later can be taken by another process in between (parallel test runs).
            self._rep_socket = self._ctx.socket(zmq.REP)
            self._cmd_port = self._bind(self._rep_socket, self._cmd_port)

            self._pub_socket = self._ctx.socket(zmq.PUB)
            self._pub_port = self._bind(self._pub_socket, self._pub_port)

            self._ready.set()
            _log.info(
                "ZMQ server listening on tcp://%s:%s (cmd) and tcp://%s:%s (pub)",
                self._host,
                self._cmd_port,
                self._host,
                self._pub_port,
            )

            poller = zmq.Poller()
            poller.register(self._rep_socket, zmq.POLLIN)

            while not self._stopping.is_set():
                try:
                    socks = dict(poller.poll(timeout=50))
                except zmq.ZMQError:
                    if self._stopping.is_set():
                        break
                    continue

                if self._rep_socket in socks:
                    self._handle_one()
        finally:
            # Also when a bind failed: a stop() waiting on this loop must not wait out
            # its timeout for a server that never came up.
            self._cleanup()
            self._finished.set()

    def _bind(self, socket, port: int) -> int:
        """Bind *socket* to *port* (``0``: a free one chosen now); the port it is bound to."""
        if port:
            socket.bind(f"tcp://{self._host}:{port}")
            return port
        return socket.bind_to_random_port(f"tcp://{self._host}")

    @property
    def cmd_port(self) -> int:
        """The command socket's port (the bound one when ``0`` was asked for)."""
        return self._cmd_port

    @property
    def pub_port(self) -> int:
        """The event socket's port (the bound one when ``0`` was asked for)."""
        return self._pub_port

    @property
    def _running(self) -> bool:
        """Whether the loop is polling (ready and not asked to stop)."""
        return self._ready.is_set() and not self._stopping.is_set()

    def wait_ready(self, timeout: float = 10.0) -> bool:
        """Block until the sockets are bound; ``False`` when that did not happen in *timeout*."""
        return self._ready.wait(timeout)

    def stop(self, timeout: float = 5.0) -> None:
        """Stop the server loop and wait until its sockets are closed.

        Waiting is what frees the two ports before the caller moves on; without it the
        next server of a test run raced the previous one for them. A call from the loop's
        own thread (a handler asking for shutdown) cannot wait for itself and returns.
        """
        self._stopping.set()
        loop = self._loop_thread
        if loop is not None and threading.current_thread() is not loop:
            self._finished.wait(timeout)

    def broadcast_event(self, topic: str, payload: dict[str, Any]) -> None:
        """Publish an event on the PUB socket."""
        if self._pub_socket is None:
            return
        try:
            data = json.dumps(payload, default=_json_default)
            self._pub_socket.send_multipart([topic.encode("utf-8"), data.encode("utf-8")])
        except Exception:
            _log.exception("Failed to broadcast event")

    def _handle_one(self) -> None:
        """Receive and respond to a single JSON-RPC request."""
        sock = self._rep_socket
        if sock is None:
            return
        try:
            raw = sock.recv_json()
        except Exception:
            sock.send_json(
                {"jsonrpc": "2.0", "error": {"code": -32700, "message": "Parse error"}, "id": None}
            )
            return

        if (
            not isinstance(raw, dict)
            or not isinstance(raw.get("method"), str)
            or not raw.get("method")
        ):
            req_id = raw.get("id") if isinstance(raw, dict) else None
            sock.send_json(
                {
                    "jsonrpc": "2.0",
                    "error": {"code": -32600, "message": "Invalid Request"},
                    "id": req_id,
                }
            )
            return

        if raw.get("jsonrpc") != "2.0":
            _log.warning("Request missing 'jsonrpc': '2.0' — treating leniently")

        method = str(raw["method"])
        params = raw.get("params") or {}
        req_id = raw.get("id")
        if not isinstance(params, dict):
            # The services take named parameters only.
            sock.send_json(
                {
                    "jsonrpc": "2.0",
                    "error": {"code": -32602, "message": "Invalid params: expected an object"},
                    "id": req_id,
                }
            )
            return

        reply = answer(self._handler, method, params, req_id)
        try:
            sock.send_json(reply, default=_json_default)
        except Exception as e:  # noqa: BLE001 - a result json cannot carry
            sock.send_json(
                {"jsonrpc": "2.0", "error": {"code": -32603, "message": str(e)}, "id": req_id}
            )

    def _cleanup(self) -> None:
        """Close ZMQ sockets and terminate the context."""
        for sock in (self._rep_socket, self._pub_socket):
            if sock is not None:
                try:
                    sock.close(linger=0)
                except Exception:
                    pass
        # A closed socket is not "no socket": ``broadcast_event`` only skips ``None``, so an
        # event published by a late subscriber of the bus logged a traceback ("Socket
        # operation on non-socket") for every one it tried to send after the server stopped.
        self._rep_socket = None
        self._pub_socket = None
        if self._ctx is not None:
            try:
                self._ctx.term()
            except Exception:
                pass


class ZmqClient:
    """ZMQ REQ client for talking to a ZmqServer.

    Parameters
    ----------
    cmd_port : int
        TCP port of the server's REQ/REP socket.
    pub_port : int
        TCP port of the server's PUB socket (optional, for event subscription).
    host : str
        Server address (default ``"127.0.0.1"``).
    timeout_ms : int
        Send/receive timeout in milliseconds.
    """

    def __init__(
        self,
        cmd_port: int = 8765,
        pub_port: int = 8766,
        host: str = "127.0.0.1",
        timeout_ms: int = 5000,
    ):
        """Initialise the ZMQ client.

        Parameters
        ----------
        cmd_port : int
            TCP port of the server's REQ/REP socket.
        pub_port : int
            TCP port of the server's PUB socket.
        host : str
            Server address.
        timeout_ms : int
            Send/receive timeout in milliseconds.

        """
        self._cmd_port = cmd_port
        self._pub_port = pub_port
        self._host = host
        self._timeout_ms = timeout_ms
        self._ctx: zmq.Context | None = None
        self._req_socket: zmq.Socket | None = None
        self._sub_socket: zmq.Socket | None = None
        self._request_id: int = 0
        # Subscriber dispatch is driven by drain() from the owning event loop.
        self._subscribers: dict[str, list[Callable]] = {}
        self._call_lock = threading.RLock()
        self._closed = False

    def connect(self) -> None:
        """Create ZMQ sockets and connect to the server.

        Reopens a closed client, which is the one way back: an ordinary
        :meth:`call` will not do it silently.
        """
        import zmq

        self._closed = False
        if self._ctx is None:
            self._ctx = zmq.Context()
        self._req_socket = self._ctx.socket(zmq.REQ)
        self._req_socket.setsockopt(zmq.LINGER, 0)
        self._req_socket.connect(f"tcp://{self._host}:{self._cmd_port}")

    def __del__(self) -> None:
        """Close a client that was dropped without :meth:`close`.

        ``Context.term`` blocks while a socket of the context is open, and the context's own destructor runs
        it -- so a client that leaked (a window closed before its connect finished, say) froze whichever thread
        the garbage collector, or interpreter exit, ran on.
        """
        try:
            self.close()
        except Exception:  # noqa: BLE001 - a destructor must not raise
            pass

    def close(self) -> None:
        """Close all ZMQ sockets and release resources."""
        with self._call_lock:
            if self._req_socket is not None:
                try:
                    self._req_socket.close(linger=0)
                except Exception:
                    pass
                self._req_socket = None
            if self._sub_socket is not None:
                try:
                    self._sub_socket.close(linger=0)
                except Exception:
                    pass
                self._sub_socket = None
            if self._ctx is not None:
                try:
                    self._ctx.term()
                except Exception:
                    pass
                self._ctx = None
            self._subscribers.clear()
            self._closed = True

    def _reset_socket(self) -> None:
        """Tear down the REQ socket so the next call() creates a fresh one.

        After a timeout or any error that leaves the REQ socket in
        "reply pending" state, ZMQ's strict state machine rejects
        further send_json() calls.  Closing the socket and clearing
        the reference forces connect() to start from a clean state.
        The shared context is intentionally kept alive because the
        subscriber socket may still be using it.
        """
        if self._req_socket is not None:
            try:
                self._req_socket.close(linger=0)
            except Exception:
                pass
            self._req_socket = None

    def call(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        """Send a JSON-RPC request and wait for the response.

        A closed client stays closed. Reconnecting here instead built a fresh
        context per call and left the old one to its destructor, which
        terminates it -- and ``term`` blocks while a socket of that context is
        open, on whatever thread the garbage collector happens to run on. That
        is how a leaked context froze the server's own worker thread.
        """
        with self._call_lock:
            if self._closed:
                raise RuntimeError("this client is closed; call connect() to reopen it")
            if self._req_socket is None:
                self.connect()
            sock = self._req_socket
            if sock is None:
                return {"ok": False, "error": "send failed: no request socket"}

            import zmq

            self._request_id += 1
            msg = {
                "jsonrpc": "2.0",
                "method": method,
                "params": params or {},
                "id": self._request_id,
            }

            try:
                sock.send_json(msg, default=_json_default)
            except zmq.ZMQError as e:
                self._reset_socket()
                return {"ok": False, "error": f"send failed: {e}"}
            except TypeError as e:
                # Non-serialisable param slipped past _json_default. Nothing was
                # sent (serialisation happens before the socket write), so the
                # REQ socket is still in a clean send-ready state — no reset
                # needed; just surface the error to the caller.
                return {"ok": False, "error": f"send failed: {e}"}

            poller = zmq.Poller()
            poller.register(sock, zmq.POLLIN)
            try:
                socks = dict(poller.poll(timeout=self._timeout_ms))
            except zmq.ZMQError as e:
                self._reset_socket()
                return {"ok": False, "error": f"poll failed: {e}"}

            if sock not in socks:
                self._reset_socket()
                return {"ok": False, "error": f"timeout: no response within {self._timeout_ms}ms"}

            try:
                reply = sock.recv_json()
            except zmq.ZMQError as e:
                self._reset_socket()
                return {"ok": False, "error": f"recv failed: {e}"}
            if not isinstance(reply, dict):
                return {"ok": False, "error": f"recv failed: not a JSON-RPC object: {reply!r}"}
            return reply

    def subscribe(self, topic: str = "", callback: Callable | None = None) -> Any:
        """Register a subscriber for *topic*.

        ZMQ uses prefix matching, so ``"dataset."`` matches
        ``"dataset.added"``, ``"dataset.removed"`` etc.  The *callback*
        is invoked only by :meth:`drain`, which should be called from the
        event-loop thread that owns the callback targets.

        If *callback* is ``None``, the raw SUB socket is returned for
        custom use.
        """
        import zmq

        if self._ctx is None:
            self._ctx = zmq.Context()
        if self._sub_socket is None:
            self._sub_socket = self._ctx.socket(zmq.SUB)
            self._sub_socket.setsockopt(zmq.LINGER, 0)
            self._sub_socket.connect(f"tcp://{self._host}:{self._pub_port}")

        # Strip trailing glob characters — ZMQ uses literal prefix matching
        zmq_topic = topic.rstrip("*?")
        self._sub_socket.setsockopt_string(zmq.SUBSCRIBE, zmq_topic)

        if callback is not None:
            if topic not in self._subscribers:
                self._subscribers[topic] = []
            self._subscribers[topic].append(callback)

        return self._sub_socket

    def unsubscribe(self, topic: str, callback: Callable) -> None:
        """Remove a previously registered subscriber callback.

        Parameters
        ----------
        topic : str
            The topic the callback was registered for.
        callback : Callable
            The callback to remove.
        """
        if topic in self._subscribers:
            self._subscribers[topic] = [cb for cb in self._subscribers[topic] if cb is not callback]
            if not self._subscribers[topic]:
                del self._subscribers[topic]
                zmq_topic = topic.rstrip("*?")
                if self._sub_socket is not None:
                    try:
                        self._sub_socket.setsockopt_string(zmq.UNSUBSCRIBE, zmq_topic)
                    except Exception:
                        pass

    def drain(self) -> None:
        """Process all buffered subscriber events.

        Must be called from the thread that owns the registered
        callbacks (typically the main thread).  Topic dispatch uses
        the same prefix-matching semantics as ZMQ: *pattern* matches
        *topic* when ``topic.startswith(pattern)`` after stripping
        trailing glob characters (``*?``) from *pattern*.

        Callers who want glob/fnmatch-style matching should already
        have received the event from ZMQ's own prefix filter; this
        method replicates that same prefix logic for the final
        dispatch.
        """
        if self._sub_socket is None:
            return
        import zmq

        while True:
            try:
                topic_bytes, data = self._sub_socket.recv_multipart(flags=zmq.NOBLOCK)
                topic = (
                    topic_bytes.decode("utf-8")
                    if isinstance(topic_bytes, bytes)
                    else str(topic_bytes)
                )
                payload = json.loads(data.decode("utf-8"))
                for pattern, cbs in list(self._subscribers.items()):
                    # Use same prefix-matching semantics as ZMQ SUBSCRIBE
                    prefix = pattern.rstrip("*?")
                    if topic.startswith(prefix):
                        for cb in cbs:
                            try:
                                cb(payload)
                            except Exception:
                                _log.exception(
                                    "Subscriber callback error for topic '%s' (pattern '%s')",
                                    topic,
                                    pattern,
                                )
            except zmq.Again:
                break
            except zmq.ZMQError:
                break
            except Exception:
                _log.exception("Error draining subscriber event")
                break
