"""The rules the sweep holds every tool window against (test/e2e/usability_rules.py)."""

from __future__ import annotations

from test.e2e.usability_rules import header_captions, usability_findings

SIZE = (1280, 800)


def _button(label, x=10, y=10, w=80, h=18, **more):
    return {"kind": "button", "label": label, "rect": (x, y, w, h), "enabled": True, **more}


def _text(text, x=10.0, y=300.0):
    return (x, y, 7.5 * len(text), 14.0, 0, text)


def _rules(texts=(), rows=(), **kwargs):
    return usability_findings(texts, list(rows), SIZE, **kwargs)


def test_a_stop_is_pressable_only_while_something_runs():
    stop = _button("⏹ Stop##s")
    assert _rules(rows=[stop]) == [("stop at rest", "Stop")]
    assert _rules(rows=[stop], at_rest=False) == []
    assert _rules(rows=[dict(stop, enabled=False)]) == []
    cancel = _button("Cancel", x=200)
    assert _rules(rows=[cancel]) == [("stop at rest", "Cancel")]
    assert _rules(rows=[cancel, _button("💾 Save", x=100)]) == []  # the way out of a form


def test_a_folder_path_belongs_in_a_field_or_a_tooltip():
    drawn = _text("Loaded: /home/me/data/m000.ptu")
    assert _rules([drawn]) == [("path", "/home/me/data/m000.ptu")]
    field = {"kind": "input_text", "label": "##path", "rect": (0, 295, 400, 20)}
    assert _rules([drawn], [field]) == []
    assert _rules([_text("counts / channel, 1/s, and/or")]) == []


def test_a_message_names_what_happened_not_the_exception():
    rule, what = _rules([_text("ValueError: no photons")])[0]
    assert rule == "exception" and what.startswith("ValueError")
    assert _rules([_text("Standard error: 0.1")]) == []


def test_the_example_leaves_no_window_that_asks_for_it():
    """Imaging Tools listed none of the scans its example had written, and no check noticed."""
    asks = _text("No image yet: pick one in the Browser, or load the example.")
    assert [rule for rule, _ in _rules([asks], state="example")] == ["empty example"]
    assert _rules([asks], state="opened", rows=[_button("Load example")]) == []
    fine = _text("The measurements: any format. No measurement at hand: Load example.")
    assert _rules([fine], state="example") == []
    empty = _text("The workspace has no photon streams yet: drop the files on the")
    assert [rule for rule, _ in _rules([empty], state="example")] == ["empty example"]
    told = _text("The example is in use, the workspace has no photon streams. For your own")
    assert _rules([told], state="example") == []


def test_a_tool_opens_with_something_to_do():
    head = [_button("❓ Help"), _button("📖 Guide", x=100)]
    assert ("no next step", "nothing to press but Help") in _rules(rows=head, state="opened")
    assert _rules(rows=[*head, _button("Load example", x=200)], state="opened") == []


def test_the_computing_button_is_in_sight_when_the_tool_opens():
    below = _button("▶ Run", y=900)
    rows = [_button("Load example"), below]
    assert _rules(rows=rows, state="opened") == [("hidden step", "Run")]
    scrolled = _button("▶ Run", y=300, clip_rect=(0, 0, 400, 200))
    assert _rules(rows=[_button("Load example"), scrolled], state="opened")
    assert _rules(rows=rows, state="example") == []


def test_help_and_guide_are_at_the_top_and_there_once():
    assert _rules(rows=[_button("Help", y=700)]) == [("header", "Help at y = 700")]
    twice = [_button("Help"), _button("Help", x=300)]
    assert _rules(rows=twice) == [("twice", "Help x 2")]


def test_one_button_recorded_twice_is_one_button():
    help_ = _button("❓ Help", x=4, y=2)
    assert _rules(rows=[help_, dict(help_)]) == []


def test_a_short_caption_does_not_get_a_button_across_the_window():
    assert _rules(rows=[_button("Run", w=900)]) == [("stretched", "Run: 900 px")]


def test_the_header_is_read_in_its_order():
    rows = [_button("Guide", x=200), _button("Load example", x=10), _button("Run", y=400)]
    assert header_captions(rows, SIZE) == ["Load example", "Guide"]
