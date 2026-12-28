"""Messages for the person at the screen (chisurf.core.support.messages)."""

from __future__ import annotations

import pytest

from chisurf.core.support.messages import plain_message


@pytest.mark.parametrize(
    ("error", "shown"),
    [
        (ValueError("no photons in the window"), "no photons in the window"),
        (RuntimeError("the engine is not installed"), "the engine is not installed"),
        ("RuntimeError: the engine is not installed", "the engine is not installed"),
        ("chisurf.core.ValueError: no photons", "no photons"),
        ("TypeError: bad operand", "TypeError: bad operand"),
        (KeyError("chs"), "Unexpected error (KeyError: 'chs')"),
        (
            IndexError("list index out of range"),
            "Unexpected error (IndexError: list index out of range)",
        ),
        (ValueError(), "Unexpected error (ValueError)"),
        (AttributeError("x"), "Unexpected error (AttributeError: x)"),
    ],
)
def test_a_message_is_the_sentence_and_an_internal_error_says_so(error, shown):
    assert plain_message(error) == shown


def test_a_missing_file_is_named_without_the_error_number(tmp_path):
    try:
        (tmp_path / "gone.ptu").read_bytes()
    except OSError as error:
        assert plain_message(error) == f"No such file or directory: {tmp_path / 'gone.ptu'}"
