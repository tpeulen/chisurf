from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from importlib import import_module
from typing import Any

import chisurf.server.protocol
from chisurf.server.services import ServiceResult, service_error
from chisurf.server.session import SessionState

logger = logging.getLogger("chisurf.rpc")


class ServiceDispatcher:
    """Maps JSON-RPC method names to service handler functions.

    Each handler receives a ``params`` dict and must return a
    ``ServiceResult`` dict (``{"ok": bool, ...}``).

    Holds a ``SessionState`` reference and injects it into every
    registered service call.  If an ``event_bus`` is provided it is
    forwarded to services that accept an ``event_bus`` keyword argument.
    """

    # Class-level monitoring callbacks — every dispatch across all
    # dispatcher instances is reported to every registered monitor.
    _monitors: list[Callable[[str, dict, dict, float], None]] = []

    @classmethod
    def add_monitor(cls, callback: Callable[[str, dict, dict, float], None]) -> None:
        """Register a monitoring callback.

        The callback is invoked on every dispatch across **all**
        ``ServiceDispatcher`` instances with signature::

            callback(method: str, params: dict, result: dict, elapsed_s: float)

        Parameters
        ----------
        callback : callable
            ``(method, params, result, elapsed_s) -> None``
        """
        cls._monitors.append(callback)

    @classmethod
    def remove_monitor(cls, callback: Callable) -> None:
        """Remove a previously registered monitoring callback."""
        try:
            cls._monitors.remove(callback)
        except ValueError:
            pass

    def __init__(
        self,
        state: SessionState,
        event_bus: Any | None = None,
        log_rpc_calls: bool = False,
    ):
        """Initialise the dispatcher.

        Parameters
        ----------
        state : SessionState
            Shared server-side runtime state.
        event_bus : object, optional
            Event bus instance for broadcasting.
        log_rpc_calls : bool, default False
            Log every RPC dispatch to ``chisurf.rpc`` logger.

        """
        self._state = state
        self._lock = threading.RLock()
        self._registration = threading.local()
        self._handlers: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {}
        self._event_bus = event_bus
        self._log_rpc_calls = log_rpc_calls

    @property
    def event_bus(self) -> Any | None:
        """The bus the services publish their events on, ``None`` when there is none."""
        return self._event_bus

    def register(self, name: str, handler: Callable[[dict[str, Any]], dict[str, Any]]) -> None:
        """Register a handler for an RPC method.

        Parameters
        ----------
        name : str
            Method name.
        handler : callable
            Handler accepting ``(params: dict) -> dict``.

        """
        pending = getattr(self._registration, "pending", None)
        with self._lock:
            if pending is not None:
                if name in pending or name in self._handlers:
                    self._registration.rejected.add(name)
                    raise ValueError(f"RPC method {name!r} is already registered")
                pending[name] = handler
            else:
                self._handlers[name] = handler

    @contextmanager
    def registration_transaction(self, owner: str) -> Iterator[None]:
        """Stage a plugin's routing table and commit it atomically.

        Other threads continue dispatching the previously committed handlers.
        Failure or collision publishes none of the new methods; existing core or
        sibling handlers cannot be replaced through this API. Only routing is
        transactional, not arbitrary side effects inside a registrar.
        """
        if getattr(self._registration, "pending", None) is not None:
            raise RuntimeError("Nested service registration transactions are not supported")
        pending: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {}
        self._registration.pending = pending
        self._registration.rejected = set()
        try:
            yield
            with self._lock:
                collisions = sorted(
                    (pending.keys() & self._handlers.keys()) | self._registration.rejected
                )
                if collisions:
                    raise ValueError(
                        f"Plugin {owner!r} RPC methods already registered: {collisions}"
                    )
                self._handlers.update(pending)
        finally:
            del self._registration.pending
            del self._registration.rejected

    def has_method(self, name: str) -> bool:
        """Return ``True`` if *name* is a registered method.

        Parameters
        ----------
        name : str
            Method name to check.

        """
        with self._lock:
            pending = getattr(self._registration, "pending", {})
            return name in pending or name in self._handlers

    def list_methods(self) -> list[str]:
        """Return sorted list of all registered method names."""
        with self._lock:
            pending = getattr(self._registration, "pending", {})
            return sorted(self._handlers.keys() | pending.keys())

    def dispatch(self, method: str, params: dict[str, Any] | None = None) -> ServiceResult:
        """Look up and invoke a registered RPC handler.

        Parameters
        ----------
        method : str
            Method name.
        params : dict, optional
            Parameters forwarded to the handler.

        Returns
        -------
        ServiceResult
            The handler result or a structured error dict.

        """
        params = params or {}
        with self._lock:
            pending = getattr(self._registration, "pending", {})
            handler = pending.get(method, self._handlers.get(method))
        if handler is None:
            err_result = service_error(
                f"method '{method}' not found",
                error_code="METHOD_NOT_FOUND",
                jsonrpc_code=chisurf.server.protocol.METHOD_NOT_FOUND,
            )
            if self._log_rpc_calls:
                logger.warning("[RPC] %s -> METHOD_NOT_FOUND", method)
            self._notify_monitors(method, params, err_result, 0.0)
            return err_result
        t0 = time.perf_counter()
        try:
            result = handler(params)
            if not isinstance(result, dict):
                result = {"ok": True, "result": result}
            elapsed = time.perf_counter() - t0
            ok = result.get("ok", True)
            status = "OK" if ok else f"FAIL({result.get('error_code', '?')})"
            if self._log_rpc_calls:
                n_params = len(params)
                param_keys = list(params.keys())
                if n_params > 0:
                    logger.info(
                        "[RPC] %s -> %s (%.1fms, %d params: %s)",
                        method,
                        status,
                        elapsed * 1000,
                        n_params,
                        param_keys,
                    )
                else:
                    logger.info("[RPC] %s -> %s (%.1fms)", method, status, elapsed * 1000)
            self._notify_monitors(method, params, result, elapsed)
            return result
        except TypeError as e:
            elapsed = time.perf_counter() - t0
            err_result = service_error(
                str(e),
                error_code="INVALID_PARAMS",
                jsonrpc_code=chisurf.server.protocol.INVALID_PARAMS,
                exception=e,
            )
            if self._log_rpc_calls:
                logger.error("[RPC] %s -> INVALID_PARAMS (%.1fms): %s", method, elapsed * 1000, e)
            self._notify_monitors(method, params, err_result, elapsed)
            return err_result
        except Exception as e:
            elapsed = time.perf_counter() - t0
            err_result = service_error(
                str(e),
                error_code="INTERNAL_ERROR",
                jsonrpc_code=chisurf.server.protocol.INTERNAL_ERROR,
                exception=e,
            )
            if self._log_rpc_calls:
                logger.error("[RPC] %s -> INTERNAL_ERROR (%.1fms): %s", method, elapsed * 1000, e)
            self._notify_monitors(method, params, err_result, elapsed)
            return err_result

    def _build_default_registry(self) -> None:
        """Register core service handlers from the declarative method table."""
        for spec in chisurf.server.protocol.load_method_specs():
            self.register(spec["rpc"], self._handler_from_spec(spec))

    @classmethod
    def _redact_params(cls, params: dict[str, Any]) -> dict[str, Any]:
        """Return a copy of *params* with sensitive fields redacted."""
        SENSITIVE_KEYS = {"auth", "password", "token", "new_password", "old_password"}
        redacted: dict[str, Any] = {}
        for k, v in params.items():
            if k in SENSITIVE_KEYS:
                redacted[k] = "***REDACTED***"
            elif isinstance(v, dict):
                redacted[k] = cls._redact_params(v)
            else:
                redacted[k] = v
        return redacted

    @classmethod
    def _notify_monitors(
        cls,
        method: str,
        params: dict[str, Any],
        result: dict[str, Any],
        elapsed: float,
    ) -> None:
        """Call all registered monitor callbacks, swallowing exceptions.

        Sensitive fields (auth, password, token) are redacted from params
        before forwarding to monitors.
        """
        safe_params = cls._redact_params(params)
        for cb in cls._monitors:
            try:
                cb(method, safe_params, result, elapsed)
            except Exception:
                pass

    def _handler_from_spec(
        self, spec: dict[str, Any]
    ) -> Callable[[dict[str, Any]], dict[str, Any]]:
        """Build a handler callable from a declarative method spec.

        Parameters
        ----------
        spec : dict
            Method specification from ``server_methods.json``.

        """
        meta = spec.get("meta")
        if meta == "methods":
            return lambda params: {"ok": True, "result": self.list_methods()}
        if meta == "protocol":
            return lambda params: {
                "ok": True,
                "protocol_version": chisurf.server.protocol.PROTOCOL_VERSION,
                "catalogue": chisurf.server.protocol.METHOD_CATALOGUE,
                "schemas": chisurf.server.protocol.METHOD_SCHEMAS,
            }

        module_name, function_name = spec["service"].split(".", 1)
        module = import_module(f"chisurf.server.services.{module_name}")
        function = getattr(module, function_name)
        if spec.get("event_bus") and self._event_bus is not None:
            return lambda params: function(self._state, event_bus=self._event_bus, **params)
        return lambda params: function(self._state, **params)
