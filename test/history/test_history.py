"""One history records events, tells its subscribers and checks what it is given."""

from chisurf.history import OperationHistory


def test_record_and_subscribe():
    history = OperationHistory()
    seen = []
    history.subscribe(seen.append)
    event = history.record(
        action_type="parameter_value",
        summary="set value",
        payload={"name": "tau", "value": 1.23},
        source_uid="fit-1",
        target_uid="param-1",
    )
    assert len(history.list_events()) == 1
    assert len(seen) == 1
    assert event["action_type"] == "parameter.value"
    assert event["payload"]["name"] == "tau"
    assert event["source_uid"] == "fit-1"
    assert event["target_uid"] == "param-1"


def test_an_event_needs_every_field_with_its_type():
    history = OperationHistory()
    event = {
        "event_id": "test-123",
        "timestamp": "2023-01-01T00:00:00Z",
        "action_type": "test",
        "summary": "Test event",
        "payload": {},
    }
    assert history.validate_event(event)
    for field in event:
        assert not history.validate_event({k: v for k, v in event.items() if k != field}), field
    assert not history.validate_event({**event, "payload": "not a dict"})


def test_clear_removes_the_events():
    history = OperationHistory()
    history.record("test", "first", {})
    history.clear()
    assert history.list_events() == []
    assert history.cursor_index() == -1
