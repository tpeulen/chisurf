from __future__ import annotations

import copy
import json
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from functools import lru_cache

import chisurf as cs
from chisurf import typing
from chisurf.core.actions._infra import canonical


def _json_fallback(value: typing.Any) -> str:
    """Return a text stand-in for a value JSON cannot represent.

    Action payloads legitimately carry live objects — ``dataset.add`` records
    the reader instance it was handed — and those cannot be encoded. Writing
    the repr keeps the surrounding event readable instead of failing the
    whole file.

    Parameters
    ----------
    value : object
        The value the encoder could not handle.

    Returns
    -------
    str
    """
    try:
        return f"<{type(value).__name__}: {value!r}>"[:500]
    except Exception:
        return f"<{type(value).__name__}>"


def json_safe_payload(payload: typing.Any, _depth: int = 0) -> typing.Any:
    """Return *payload* with anything JSON cannot encode replaced by text.

    History is a durable record: it is embedded whole into a ``.cs.pto``
    project. An action payload, however, holds whatever the
    caller passed — ``dataset.add`` is handed a live reader object — and one
    such value used to make **saving a project impossible**, because the
    events are serialised as part of it.

    Sanitising here rather than at each writer keeps every consumer safe and
    stops the live object being held alive by the event list.

    Parameters
    ----------
    payload : object
        The value to sanitise; usually the action payload dict.
    _depth : int
        Recursion guard for deeply nested structures.

    Returns
    -------
    object
        A structure containing only JSON-encodable values.

    Examples
    --------
    >>> json_safe_payload({"n": 1, "reader": object()})["n"]
    1
    >>> json_safe_payload({"reader": object()})["reader"].startswith("<object")
    True
    """
    if _depth > 12:
        return _json_fallback(payload)
    if payload is None or isinstance(payload, (str, int, float, bool)):
        return payload
    if isinstance(payload, dict):
        return {str(key): json_safe_payload(value, _depth + 1) for key, value in payload.items()}
    if isinstance(payload, (list, tuple, set)):
        return [json_safe_payload(item, _depth + 1) for item in payload]
    try:
        json.dumps(payload)
    except (TypeError, ValueError):
        return _json_fallback(payload)
    return payload


def dictionary_name(action_type: str) -> str:
    """*action_type* as the MMFDB dictionary spells it: ``dataset_add`` is ``dataset.add``.

    The database takes no other spelling, and one event it refuses keeps the whole project from
    being saved there. Projects of earlier ChiSurf releases hold names with underscores, also of
    actions that are not registered here: these are looked up in the dictionary itself.
    """
    name = cs.action_registry.resolve_name(str(action_type))
    if "." in name:
        return name
    return _dictionary_names().get(canonical(name), name)


@lru_cache(maxsize=1)
def _dictionary_names() -> dict[str, str]:
    """The dictionary's action types by their spelling with underscores; empty without MMFDB."""
    try:
        from mmfdb.schema.pdbx_metadata import MmcifDictionary

        names = MmcifDictionary.load_bundled().get_enumerations("_mmfdb_event_log.action_type")
    except Exception:
        return {}
    return {canonical(name): name for name in names}


class OperationHistory:
    """Document-owned audit events and acknowledged scientific restoration states."""

    # Version management
    HISTORY_VERSION = "2.0"
    SUPPORTED_VERSIONS = ["2.0"]

    def __init__(self, max_events: int = 10000):
        """Start empty; the history holds at most *max_events* events."""
        self._events: typing.List[typing.Dict[str, typing.Any]] = []
        self._lock = threading.RLock()
        self._subscribers: typing.List[typing.Callable[[typing.Dict[str, typing.Any]], None]] = []
        self._state_subscribers: list[typing.Callable[[dict[str, typing.Any]], None]] = []
        self._recording_context = threading.local()
        self._cursor = -1
        self._science_states: dict[int, dict[str, typing.Any]] = {}
        self._baseline: dict[str, typing.Any] | None = None
        self._science_capture = None
        self._science_publish = None
        self._max_events = max_events

    def record(
        self,
        action_type: str,
        summary: str,
        payload: typing.Optional[typing.Dict[str, typing.Any]] = None,
        source_uid: typing.Optional[str] = None,
        target_uid: typing.Optional[str] = None,
        persist: bool = True,
    ) -> typing.Dict[str, typing.Any]:
        with self._lock:
            if getattr(self._recording_context, "depth", 0):
                return {}
        event = {
            "event_id": str(uuid.uuid4()),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "action_type": dictionary_name(action_type),
            "source_uid": None if source_uid is None else str(source_uid),
            "target_uid": None if target_uid is None else str(target_uid),
            "payload": json_safe_payload(payload or {}),
            "summary": str(summary),
        }
        self._validated_events([event])
        with self._lock:
            length = self._cursor + 1 if self._science_capture is not None else len(self._events)
            if length >= self._max_events:
                raise ValueError(
                    "History event limit reached; explicit scientific compaction required"
                )
            state = None
            if self._science_capture is not None:
                from chisurf.history.science import encode_science, science_fingerprint

                state = encode_science(self._science_capture())
                current = (
                    self._baseline if self._cursor == -1 else self._science_states.get(self._cursor)
                )
                unchanged = current is not None and science_fingerprint(
                    current
                ) == science_fingerprint(state)
                if unchanged and self._cursor < len(self._events) - 1:
                    if len(self._events) >= self._max_events:
                        raise ValueError("History event limit reached")
                    # Audit inspection inserts a logical row at the acknowledged
                    # cursor; retain the exact scientific redo branch after it.
                    index = self._cursor + 1
                    self._science_states = {
                        (old + 1 if old >= index else old): value
                        for old, value in self._science_states.items()
                    }
                    self._events.insert(index, event)
                    self._science_states[index] = state
                    self._cursor = index
                    subscribers = list(self._subscribers)
                    event_index = index
                    state = None
                else:
                    event_index = -1
                # Acknowledged edits from a historical cursor replace the redo branch.
                if event_index == -1:
                    del self._events[self._cursor + 1 :]
                    for index in list(self._science_states):
                        if index > self._cursor:
                            del self._science_states[index]
            else:
                event_index = -1
            if event_index == -1:
                self._events.append(event)
                event_index = len(self._events) - 1
                self._cursor = event_index
                if state is not None:
                    self._science_states[event_index] = state
                subscribers = list(self._subscribers)
        for callback in subscribers:
            try:
                callback(copy.deepcopy(event))
            except Exception:
                pass
        self._emit_log(event)
        # Durable, best-effort projection into MMFDB. The in-memory list above is
        # authoritative for the live session; this is a no-op without a database
        # (local mode), so history works identically offline. ``persist=False``
        # is used when re-inserting events on restore/replay to stay idempotent.
        if persist:
            self._persist_event(event)
        self._notify_state()
        return copy.deepcopy(event)

    def configure_science(self, capture, publish) -> None:
        """Bind canonical owner capture and acknowledged transactional publication.

        Bind before the first scientific edit; audit-only events cannot infer a
        pre-edit baseline. Callbacks are runtime resources and never serialized.
        """
        from chisurf.history.science import encode_science

        if not callable(capture) or not callable(publish):
            raise TypeError("Scientific history requires capture and publication callbacks")
        with self._lock:
            if self._baseline is None:
                current = encode_science(capture())
                if self._events:
                    self._science_states[self._cursor] = current
                else:
                    self._baseline = current
            self._science_capture = capture
            self._science_publish = publish

    def cursor_index(self) -> int:
        """Return the last acknowledged event, or -1 for the initial state."""
        with self._lock:
            return self._cursor

    @staticmethod
    def _is_derived(event: typing.Dict[str, typing.Any]) -> bool:
        payload = event.get("payload") or {}
        return isinstance(payload, dict) and payload.get("side_effect_class") == "derived"

    def is_step_end(self, index: int) -> bool:
        """Whether *index* ends a user step, so undo and redo may stop there.

        A ``derived`` event (a recompute such as ``fit.update``) belongs to the
        step before it: the step ends after its last derived event, and undo goes
        back past all of them in one press while redo lands after them, with the
        recomputed outputs current.
        """
        with self._lock:
            if type(index) is not int or not -1 <= index < len(self._events):
                return False
            following = self._events[index + 1] if index + 1 < len(self._events) else None
            return following is None or not self._is_derived(following)

    def can_navigate(self, index: int) -> bool:
        """Whether the requested cursor has complete canonical science."""
        with self._lock:
            return (
                type(index) is int
                and -1 <= index < len(self._events)
                and (self._baseline is not None if index == -1 else index in self._science_states)
            )

    def step_target(self, direction: int) -> int | None:
        """The cursor one user step back (``direction < 0``) or forward, ``None`` at either end.

        A stop is a restorable state that ends a step (:meth:`is_step_end`), so
        undo passes over derived recomputes in one press, as the history browser
        does.
        """
        with self._lock:
            step = -1 if direction < 0 else 1
            index = self._cursor + step
            while -1 <= index < len(self._events):
                if self.can_navigate(index) and self.is_step_end(index):
                    return index
                index += step
            return None

    def navigate(self, index: int):
        """Publish exact science and move the cursor only after owner acknowledgement."""
        from chisurf.history.science import decode_science

        with self._lock, self.suppress_recording(), self._suppress_notifications():
            if not self.can_navigate(index) or self._science_publish is None:
                raise ValueError("History cursor has no complete scientific restoration source")
            state = self._baseline if index == -1 else self._science_states[index]
            project = decode_science(state)
            # The owner may install these audit rows during science publication.
            # Retain the complete in-memory scientific history across that install.
            saved = copy.deepcopy(
                (
                    self._events,
                    self._science_states,
                    self._baseline,
                    self._cursor,
                )
            )
            project.extra["history_events"] = copy.deepcopy(self._events)
            envelope = self.export_state()
            envelope["cursor"] = index
            self.validate_state(envelope)
            project.extra["history_state"] = envelope
            try:
                result = self._science_publish(project)
                if not isinstance(result, dict) or result.get("ok") is not True:
                    raise RuntimeError("Scientific history publication was not acknowledged")
            except Exception:
                self._restore_owned_state(saved)
                raise
            self._restore_owned_state(saved)
            self._cursor = index
        self._notify_state()
        return result

    def apply_edit(
        self,
        edit,
        action_type,
        summary,
        payload=None,
        *,
        source_uid=None,
        target_uid=None,
        persist=True,
    ):
        """Stage an edit of detached canonical science before owner publication.

        ``edit`` receives a RestoredSession, never the live owner. Failed edits,
        validation, rendering and acknowledgement preserve the current branch.
        The publisher must implement the canonical owner transaction contract.
        """
        from chisurf.core.project import capture_session, restore_session
        from chisurf.history.science import decode_science, encode_science

        with self._lock, self.suppress_recording(), self._suppress_notifications():
            if self._science_capture is None or self._science_publish is None:
                raise ValueError("Scientific history has no configured owner")
            if self._cursor + 1 >= self._max_events:
                raise ValueError(
                    "History event limit reached; explicit scientific compaction required"
                )
            current = encode_science(self._science_capture())
            project = decode_science(current)
            detached = restore_session(project)
            edit(detached)
            candidate = capture_session(
                detached.datasets,
                detached.fits,
                experiments=detached.experiments,
                ui_state=project.ui_state,
                name=project.name,
                resources=project.resources,
            )
            after = encode_science(candidate)
            decode_science(after)
            event = {
                "event_id": str(uuid.uuid4()),
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "action_type": action_type,
                "summary": summary,
                "payload": json_safe_payload(payload or {}),
                "source_uid": source_uid,
                "target_uid": target_uid,
            }
            self._validated_events([event])
            saved = self.export_state()
            staged = copy.deepcopy(saved)
            index = self._cursor + 1
            staged["events"] = staged["events"][:index] + [event]
            staged["states"] = [row for row in staged["states"] if row["event_index"] < index]
            staged["states"].append({"event_index": index, "state": after})
            staged["cursor"] = index
            saved_owned = self.validate_state(saved)
            staged_owned = self.validate_state(staged)
            candidate.extra["history_events"] = copy.deepcopy(staged["events"])
            candidate.extra["history_state"] = copy.deepcopy(staged)
            try:
                result = self._science_publish(candidate)
                if not isinstance(result, dict) or result.get("ok") is not True:
                    raise RuntimeError("Scientific edit publication was not acknowledged")
            except Exception:
                self._restore_owned_state(saved_owned)
                raise
            self._restore_owned_state(staged_owned)
            subscribers = list(self._subscribers)
        for callback in subscribers:
            try:
                callback(copy.deepcopy(event))
            except Exception:
                pass
        self._emit_log(event)
        if persist:
            self._persist_event(copy.deepcopy(event))
        self._notify_state()
        return copy.deepcopy(event)

    def _restore_owned_state(self, state):
        """Restore bounded data only, preserving locks, callbacks and subscribers."""
        events, science, baseline, cursor = state
        self._events[:] = events
        self._science_states.clear()
        self._science_states.update(science)
        self._baseline = baseline
        self._cursor = cursor

    def export_state(self):
        """Export owned history data without callbacks, locks or nested history."""
        with self._lock:
            state = {
                "history_version": self.HISTORY_VERSION,
                "events": self.list_events(),
                "cursor": self._cursor,
                "baseline": self._baseline,
                "states": [
                    {"event_index": index, "state": value}
                    for index, value in sorted(self._science_states.items())
                ],
                # A field of the file format. The states above restore every step.
                "checkpoints": [],
            }
            json.dumps(state, allow_nan=False)
            return copy.deepcopy(state)

    def validate_state(self, state):
        """Stage a complete envelope, rejecting any invalid row or scientific graph."""
        from chisurf.history.science import decode_science

        fields = {"history_version", "events", "cursor", "baseline", "states", "checkpoints"}
        if not isinstance(state, dict) or set(state) != fields:
            raise ValueError("Invalid history envelope fields")
        if state["history_version"] not in self.SUPPORTED_VERSIONS:
            raise ValueError("Unsupported history envelope version")
        json.dumps(state, allow_nan=False)
        candidate = copy.deepcopy(state)
        events = self._validated_events(candidate["events"])
        cursor = candidate["cursor"]
        if type(cursor) is not int or not -1 <= cursor < len(events):
            raise ValueError("Invalid history cursor")
        baseline = candidate["baseline"]
        if baseline is not None:
            decode_science(baseline)
        states = {}
        if not isinstance(candidate["states"], list):
            raise ValueError("History states must be a list")
        for row in candidate["states"]:
            if not isinstance(row, dict) or set(row) != {"event_index", "state"}:
                raise ValueError("Invalid history scientific state row")
            index = row["event_index"]
            if type(index) is not int or not 0 <= index < len(events) or index in states:
                raise ValueError("Invalid or duplicate scientific state index")
            decode_science(row["state"])
            states[index] = row["state"]
        if baseline is not None and set(states) != set(range(len(events))):
            raise ValueError("Scientific history has missing restoration states")
        if states and (cursor not in states if cursor >= 0 else baseline is None):
            raise ValueError("Scientific cursor has no restoration state")
        if not isinstance(candidate["checkpoints"], list):
            raise ValueError("History checkpoints must be a list")
        return events, states, baseline, cursor

    def import_state(self, state):
        """Atomically install validated data while retaining runtime identities."""
        staged = self.validate_state(state)
        with self._lock:
            self._restore_owned_state(staged)
        self._notify_state()

    def subscribe_state(self, callback):
        """Subscribe to acknowledged history changes, including load and clear."""
        with self._lock:
            if callback not in self._state_subscribers:
                self._state_subscribers.append(callback)

    def _notify_state(self):
        """Notify observers with independent cursor values on acknowledged changes."""
        if getattr(self._recording_context, "notification_depth", 0):
            return
        with self._lock:
            callbacks = list(self._state_subscribers)
            state = {"cursor": self._cursor, "event_count": len(self._events)}
        for callback in callbacks:
            try:
                callback(copy.deepcopy(state))
            except Exception:
                pass

    @contextmanager
    def _suppress_notifications(self):
        """Hide tentative owner history installation until publication commits."""
        depth = getattr(self._recording_context, "notification_depth", 0)
        self._recording_context.notification_depth = depth + 1
        try:
            yield
        finally:
            self._recording_context.notification_depth = depth

    def _persist_event(self, event: typing.Dict[str, typing.Any]) -> None:
        """Best-effort durable append of ``event`` to the MMFDB event log."""
        try:
            from mmfdb.lifecycle import event_log

            event_log.append_event(event, history_version=self.HISTORY_VERSION)
        except Exception:
            pass

    @contextmanager
    def suppress_recording(self):
        """Context manager to temporarily disable operation recording."""
        depth = getattr(self._recording_context, "depth", 0)
        self._recording_context.depth = depth + 1
        try:
            yield
        finally:
            self._recording_context.depth = depth

    def clear(self) -> None:
        """Clear events only after staging the current scientific baseline."""
        with self._lock:
            baseline = None
            if self._science_capture is not None:
                from chisurf.history.science import encode_science

                baseline = encode_science(self._science_capture())
            self._events.clear()
            self._science_states.clear()
            self._baseline = baseline
            self._cursor = -1
        self._notify_state()

    def load_events(
        self, events: typing.List[typing.Dict[str, typing.Any]], replace: bool = True
    ) -> None:
        """Load a list of history events directly."""
        rows = self._validated_events(events)
        with self._lock:
            if not replace and (self._baseline is not None or self._science_states):
                raise ValueError(
                    "Cannot append audit rows to scientific history; use a staged edit"
                )
            candidate = rows if replace else self._validated_events(self._events + rows)
            self._events[:] = candidate
            if replace:
                self._science_states.clear()
                self._baseline = None
            self._cursor = len(self._events) - 1
        self._notify_state()

    def _validated_events(self, events):
        """Return detached validated rows or reject the entire transport."""
        if not isinstance(events, list):
            raise ValueError("History events must be a list")
        if len(events) > self._max_events:
            raise ValueError("History event limit exceeded")
        rows = copy.deepcopy(events)
        seen = set()
        for index, event in enumerate(rows):
            if not self.validate_event(event):
                raise ValueError(f"Invalid history event at index {index}")
            if event["event_id"] in seen:
                raise ValueError(f"Duplicate history event ID at index {index}")
            seen.add(event["event_id"])
            event["action_type"] = dictionary_name(event["action_type"])
        return rows

    def subscribe(self, callback: typing.Callable[[typing.Dict[str, typing.Any]], None]) -> None:
        with self._lock:
            self._subscribers.append(callback)

    def unsubscribe(self, callback: typing.Callable[[typing.Dict[str, typing.Any]], None]) -> None:
        with self._lock:
            self._subscribers = [cb for cb in self._subscribers if cb is not callback]

    def list_events(self, source: str = "memory") -> typing.List[typing.Dict[str, typing.Any]]:
        """Return history events.

        ``source="memory"`` (default) returns the in-memory log — the authoritative
        live-session view. ``source="mmfdb"`` reads the durable event log from the
        database (the projection's backing store); it returns ``[]`` when no MMFDB
        is available, so callers degrade gracefully offline.
        """
        if source == "mmfdb":
            from mmfdb.lifecycle import event_log

            return event_log.read_events()
        with self._lock:
            return copy.deepcopy(self._events)

    def compact_history(self, keep_recent: int = 500) -> typing.Dict[str, typing.Any]:
        """Compact history by removing older events while keeping recent ones."""
        with self._lock:
            report: dict[str, typing.Any] = {
                "events_before": len(self._events),
                "events_after": len(self._events),
                "events_removed": 0,
                "compaction_successful": False,
            }
            if type(keep_recent) is not int or keep_recent < 1:
                raise ValueError("keep_recent must be a positive integer")
            cut = len(self._events) - keep_recent
            if cut <= 0:
                return report
            if (
                self._baseline is None
                or self._cursor < cut - 1
                or set(self._science_states) != set(range(len(self._events)))
            ):
                report["reason"] = "Complete scientific baseline and retained cursor required"
                return report
            # State after cut-1 is now the explicit initial state of the retained
            # history; the cursor shifts by the same offset.
            self._baseline = copy.deepcopy(self._science_states[cut - 1])
            self._science_states = {
                index - cut: state for index, state in self._science_states.items() if index >= cut
            }
            del self._events[:cut]
            self._cursor -= cut
            report.update(
                events_after=len(self._events), events_removed=cut, compaction_successful=True
            )
        self._notify_state()
        return report

    @staticmethod
    def _emit_log(event: typing.Dict[str, typing.Any]) -> None:
        line = f"# HIST {event.get('action_type', '?')}: {event.get('summary', '')}"
        try:
            log_fn = getattr(cs, "log", None)
            if callable(log_fn):
                log_fn(line)
            else:
                cs.logging.info(line)
        except Exception:
            pass

    def validate_event(self, event: typing.Dict[str, typing.Any]) -> bool:
        """Validate that an event has the required structure and fields."""
        required_fields = {"event_id", "timestamp", "action_type", "summary", "payload"}

        # Check all required fields are present
        if not isinstance(event, dict) or not required_fields.issubset(event):
            return False

        # Validate field types
        try:
            if any(not isinstance(event[key], str) for key in required_fields - {"payload"}):
                return False
            if not event["event_id"] or not event["action_type"]:
                return False
            timestamp = datetime.fromisoformat(event["timestamp"].replace("Z", "+00:00"))
            if timestamp.tzinfo is None:
                return False
            if any(
                event.get(key) is not None and not isinstance(event[key], str)
                for key in ("source_uid", "target_uid")
            ):
                return False
            if not isinstance(event["payload"], dict):
                return False
            json.dumps(event, allow_nan=False)
            return True
        except (KeyError, ValueError, TypeError):
            return False
