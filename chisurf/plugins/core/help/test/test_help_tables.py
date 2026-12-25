"""Tables of the help reader: cells with an escaped pipe, widths of narrow columns."""

from __future__ import annotations

import pytest

from chisurf.plugins.core.help.gui.help_app import (
    parse_markdown_blocks,
    table_cells,
    table_column_widths,
)


@pytest.mark.parametrize(
    "line, cells",
    [
        (r"| G\|G | Rh110 | 4.0 |", ["G|G", "Rh110", "4.0"]),
        (r"| `fit \| mask` | x |", ["`fit | mask`", "x"]),
        (r"| ends with a pipe \| |", ["ends with a pipe |"]),
        ("| a | |", ["a", ""]),
        ("| | b |", ["", "b"]),
        ("|---|:-:|", ["---", ":-:"]),
    ],
)
def test_cells(line, cells):
    assert table_cells(line) == cells


def test_an_escaped_pipe_does_not_shift_the_columns():
    blocks = parse_markdown_blocks("| Detector | Dye |\n|---|---|\n| G\\|G | Rh110 |\n")
    (table,) = [b for b in blocks if b.kind == "table"]
    assert [row.split("\t") for row in table.items] == [["Detector", "Dye"], ["G|G", "Rh110"]]


def test_columns_keep_their_longest_word():
    # One column of short words beside one of sentences, in a pane too narrow for both.
    widths = table_column_widths([90.0, 60.0, 3000.0], [80.0, 60.0, 120.0], 700.0)
    assert sum(widths) == pytest.approx(700.0)
    assert widths[0] >= 80.0 and widths[1] >= 60.0
    # Room for all: natural widths.
    assert table_column_widths([90.0, 60.0], [80.0, 60.0], 700.0) == [90.0, 60.0]
    # Too narrow even for the words: still inside the pane.
    assert sum(table_column_widths([90.0, 600.0], [80.0, 120.0], 100.0)) == pytest.approx(100.0)
