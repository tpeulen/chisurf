"""A label drawn before a field on the same line stands level with the text in the field.

emtk draws a line from left to right: a text that begins the line has no way of knowing that a
field follows, and stands a few pixels too high unless ``im.align_text_to_frame_padding()`` is
called before it (a text *after* a field is level by itself).
"""

from __future__ import annotations

import re
from pathlib import Path

import chisurf

TEXT = re.compile(r"\s*im\.text(_unformatted)?\(")
FIELD = re.compile(
    r"im\.(input_\w+|combo|drag_\w+|slider_\w+|button|begin_combo|checkbox|color_edit\w*)\("
)


def unaligned_labels(source: str) -> list[int]:
    """The line numbers of the labels in *source* that begin a line, precede a field and are not aligned."""
    lines = source.splitlines()
    found = []
    for start, line in enumerate(lines):
        if not TEXT.match(line):
            continue
        end, depth = start, 0
        for end in range(start, min(start + 8, len(lines))):
            depth += lines[end].count("(") - lines[end].count(")")
            if depth <= 0:
                break
        after = [text.strip() for text in lines[end + 1 : end + 5]]
        if not after or not after[0].startswith("im.same_line"):
            continue
        if not any(FIELD.search(text) for text in after[1:]):
            continue
        before = [text.strip() for text in lines[max(0, start - 4) : start]]
        if before and before[-1].startswith("im.same_line"):
            continue  # not the first of its line
        if not any("align_text_to_frame_padding" in text for text in before):
            found.append(start + 1)
    return found


def test_the_rule_finds_a_label_that_is_not_aligned():
    label = "im.text('Name')\nim.same_line()\n_, value = im.input_text('##name', value)\n"
    assert unaligned_labels(label) == [1]
    assert unaligned_labels("im.align_text_to_frame_padding()\n" + label) == []
    assert unaligned_labels("im.same_line()\n" + label) == []


def test_every_label_before_a_field_is_aligned():
    root = Path(chisurf.__file__).parent
    found = [
        f"{path.relative_to(root)}:{number}"
        for path in sorted(root.rglob("*.py"))
        if "test" not in path.relative_to(root).parts
        for number in unaligned_labels(path.read_text(encoding="utf-8"))
    ]
    assert not found, "call im.align_text_to_frame_padding() before these labels: " + ", ".join(
        found
    )
