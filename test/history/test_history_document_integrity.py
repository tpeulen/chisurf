"""History ownership and fail-closed persistence regressions."""

import pytest

from chisurf.history.core import OperationHistory


def test_event_boundaries_detach_authoritative_payload():
    """Callers and independent subscribers cannot mutate the owned log."""
    history = OperationHistory()
    observed = []
    history.subscribe(lambda event: event["payload"].update(new_value=999))
    history.subscribe(lambda event: observed.append(event["payload"]["new_value"]))
    supplied = {"new_value": 3.0, "nested": [1]}
    returned = history.record("parameter.value", "before", supplied, persist=False)
    supplied["nested"].append(2)
    returned["payload"]["new_value"] = 777
    listed = history.list_events()
    listed[0]["payload"]["new_value"] = 666
    assert history.list_events()[0]["payload"] == {"new_value": 3.0, "nested": [1]}
    assert observed == [3.0]


@pytest.mark.parametrize(
    "bad",
    [
        7,
        [],
        None,
        {"event_id": 1, "timestamp": "today", "action_type": {}, "summary": "x", "payload": {}},
    ],
)
def test_validation_rejects_non_events_without_raising(bad):
    """Validation is total and enforces types rather than coercing values."""
    assert OperationHistory().validate_event(bad) is False


def test_load_events_validates_duplicates_and_detaches():
    """Direct transport installation follows the same atomic validation rules."""
    history = OperationHistory()
    event = history.record("live", "keep me", persist=False)
    with pytest.raises(ValueError):
        history.load_events([event, event])
    assert history.list_events() == [event]
    other = OperationHistory()
    other.load_events([event])
    event["payload"]["evil"] = 1
    assert other.list_events()[0]["payload"] == {}


def test_suppression_is_nested_and_thread_local():
    """Suppressed recording does not lose another thread's edit."""
    from concurrent.futures import ThreadPoolExecutor

    history = OperationHistory()
    history.record("value", "original", {"n": 1}, persist=False)
    with history.suppress_recording():
        with history.suppress_recording():
            assert history.record("value", "suppressed", persist=False) == {}
        with ThreadPoolExecutor(1) as pool:
            event = pool.submit(
                history.record, "value", "other thread", {}, None, None, False
            ).result(timeout=5)
        assert event["summary"] == "other thread"
        assert history.record("value", "still suppressed", persist=False) == {}


def test_compaction_needs_the_scientific_states():
    """Without the science of every step the oldest events are kept: nothing could restore them."""
    history = OperationHistory()
    for n in range(20):
        history.record("parameter.value", "audit only", {"new_value": n}, persist=False)
    original = history.list_events()
    report = history.compact_history(keep_recent=10)
    assert report["compaction_successful"] is False
    assert report["events_removed"] == 0
    assert history.list_events() == original


@pytest.mark.parametrize(
    "fields",
    [
        dict(action_type="", summary="x"),
        dict(action_type="value", summary="x", payload=["bad"]),
        dict(action_type="value", summary="x", payload={"value": float("nan")}),
    ],
)
def test_record_rejects_invalid_event_without_mutation(fields):
    """Record is subject to the same event contract as import."""
    history = OperationHistory()
    before = history.export_state()
    with pytest.raises(ValueError):
        history.record(**fields, persist=False)
    assert history.export_state() == before


def test_event_limit_fails_atomically_instead_of_unbounded_snapshot_growth():
    """Limits require explicit safe compaction rather than silently erasing rows."""
    history = OperationHistory(max_events=100)
    for n in range(100):
        history.record("audit", str(n), persist=False)
    before = history.export_state()
    with pytest.raises(ValueError, match="limit"):
        history.record("audit", "too many", persist=False)
    assert history.export_state() == before


def test_science_resources_exclude_audit_history_to_prevent_snapshot_recursion():
    """Archived audit data is never nested inside a scientific restoration state."""
    from chisurf.core.project import capture_session
    from chisurf.core.project.project import ResourceContext
    from chisurf.history.science import decode_science, encode_science

    project = capture_session(
        [],
        [],
        resources=ResourceContext(
            entries={"history.jsonl": b"previous history envelope", "attachment.bin": b"required"},
            sources={"measurement.csv": b"0,1\n"},
        ),
    )
    encoded = encode_science(project)
    assert "history.jsonl" not in encoded["resources"]["entries"]
    restored = decode_science(encoded)
    assert restored.resources.entries == {"attachment.bin": b"required"}
    assert restored.resources.sources == {"measurement.csv": b"0,1\n"}


def test_import_enforces_declared_event_bound_atomically():
    """Loaded scientific envelopes cannot bypass the in-memory event limit."""
    source = OperationHistory()
    for n in range(101):
        source.record("audit", str(n), persist=False)
    target = OperationHistory(max_events=100)
    before = target.export_state()
    with pytest.raises(ValueError, match="limit"):
        target.import_state(source.export_state())
    assert target.export_state() == before
