from __future__ import annotations

from collections.abc import Callable
from typing import Any, Protocol


class PluginClient(Protocol):
    """Protocol that every plugin client must implement.

    This is the **only** way GUI code should communicate with the backend.
    """

    def call(
        self,
        method: str,
        params: dict[str, Any] | None = None,
        timeout: float | None = None,
    ) -> dict[str, Any]:
        """Execute an RPC method and return the parsed response.

        Parameters
        ----------
        method : str
            Dotted method name (e.g. ``"burst_selection.jobs.analyze_files"``).
        params : dict, optional
            Method parameters.
        timeout : float, optional
            Request timeout in seconds.

        Returns
        -------
        dict
            The response dict (``{"ok": True, ..., ...}``).

        Raises
        ------
        RemoteError
            On transport/protocol failures or application-level errors.

        """
        ...

    def subscribe(
        self,
        topic: str,
        callback: Callable[[dict[str, Any]], None],
    ) -> str:
        """Subscribe to event topic glob.

        Parameters
        ----------
        topic : str
            Topic string. May contain ``*`` and ``?`` wildcards.
        callback : callable
            Callback receiving the event dict.

        Returns
        -------
        str
            Subscription token for :meth:`unsubscribe`.

        """
        ...

    def unsubscribe(self, token: str) -> None:
        """Remove a subscription by token.

        Parameters
        ----------
        token : str
            Token returned by :meth:`subscribe`.

        """
        ...

    @property
    def is_connected(self) -> bool:
        """Whether the client is connected to a server."""
        ...


class InProcessClient:
    """In-process client wrapping a ServiceDispatcher directly.

    For development and contract tests only. **Never used in production.**
    Same API as ``ZmqClient``, but no network involved.
    """

    def __init__(self, dispatcher: Any):
        """Wrap a ``ServiceDispatcher``.

        Parameters
        ----------
        dispatcher : ServiceDispatcher
            The server's service dispatcher instance.

        """
        self._dispatcher = dispatcher
        from chisurf.server.eventbus import InProcessEventBus

        # The bus the services publish on; a dispatcher without one has no events to deliver.
        self._events = getattr(dispatcher, "event_bus", None) or InProcessEventBus()

    def call(
        self,
        method: str,
        params: dict[str, Any] | None = None,
        timeout: float | None = None,
    ) -> dict[str, Any]:
        """Dispatch *method* directly to the ServiceDispatcher.

        Parameters
        ----------
        method : str
            Dotted method name.
        params : dict, optional
            Method parameters.
        timeout : float, optional
            Ignored (no network).

        Returns
        -------
        dict
            Service result dict.

        """
        return self._dispatcher.dispatch(method, params)

    def subscribe(
        self,
        topic: str,
        callback: Callable[[dict[str, Any]], None],
    ) -> str:
        """Call *callback* with every event the services publish on *topic* (``*`` and ``?``
        match any part of it). Returns the token for :meth:`unsubscribe`."""
        return self._events.subscribe(topic, callback)

    def unsubscribe(self, token: str) -> None:
        """Remove a subscription by token."""
        self._events.unsubscribe(token)

    @property
    def is_connected(self) -> bool:
        return True
