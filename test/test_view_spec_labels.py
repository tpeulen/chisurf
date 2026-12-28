"""Every number a tool asks for says its unit where the number is, not only in the tooltip."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_UNIT = r"(?:ns|ps|ms|µs|us|s|kHz|MHz|Hz|nm|µm|um|Å|°|deg|°C|K|px|%|µM|nM|bins?|channels?)"
_NAMES = (
    r"(?:nanoseconds|picoseconds|milliseconds|microseconds|seconds|degrees|pixels|micrometres|"
    r"nanometres|bins)"
)
#: How a tooltip names the unit of its number: "[ns]", "(ns)", "in ns", "in nanoseconds".
_TOLD = re.compile(rf"\[{_UNIT}\]|\({_UNIT}\)|\bin (?:{_UNIT}|{_NAMES})(?![\w/])")
_SHOWN = re.compile(rf"[\[(][^\])]*{_UNIT}[^\])]*[\])]")


def _numbers(node):
    """The number fields of a spec: a value that is not a text."""
    if isinstance(node, dict):
        if node.get("type") == "value" and node.get("kind") in ("float", "int"):
            yield node
        for value in node.values():
            yield from _numbers(value)
    elif isinstance(node, list):
        for value in node:
            yield from _numbers(value)


def test_a_number_whose_tooltip_knows_the_unit_shows_it():
    missing = []
    for path in sorted((ROOT / "chisurf").rglob("*.view.json")):
        for field in _numbers(json.loads(path.read_text(encoding="utf-8"))):
            label = str(field.get("label") or "")
            told = _TOLD.search(str(field.get("description") or ""))
            if label and told and not field.get("suffix") and not _SHOWN.search(label):
                missing.append(f"{path.relative_to(ROOT)}: {label!r} ({told.group(0)})")
    assert not missing, "\n".join(missing)


def _labels(node):
    """The captions of a spec: fields, buttons, table columns, sections."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key in ("label", "title", "caption") and isinstance(value, str):
                yield value
            else:
                yield from _labels(value)
    elif isinstance(node, list):
        for value in node:
            yield from _labels(value)


def test_units_stand_in_round_brackets():
    """One way to write a unit: "Bin width (ms)", never "Bin width [ms]" in the next tool."""
    square = re.compile(r"\S\s*[±]?\[(?:1/)?[^\]\d][^\]]{0,12}\]$")
    found = [
        f"{path.relative_to(ROOT)}: {label!r}"
        for path in sorted((ROOT / "chisurf").rglob("*.view.json"))
        for label in _labels(json.loads(path.read_text(encoding="utf-8")))
        if square.search(label)
    ]
    assert not found, "\n".join(found)
