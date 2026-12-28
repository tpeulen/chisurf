"""Messages for the person at the screen (chisurf.core.support.messages)."""

from __future__ import annotations

from urllib.error import URLError

import pytest

from chisurf.core.support.messages import plain_message, short_paths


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
        (
            URLError("name not known"),
            "The download failed (name not known). Check the network connection and try again.",
        ),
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


def test_a_status_line_says_error_once_and_names_a_program_mistake():
    from chisurf.core.support.messages import error_line

    assert error_line(ValueError("Pick two files.")) == "Error: Pick two files."
    assert error_line("ValueError: Pick two files.") == "Error: Pick two files."
    assert error_line(KeyError("dt")) == "Unexpected error (KeyError: 'dt')"


def test_a_path_is_shown_by_the_name_that_tells_it_from_its_neighbours():
    from chisurf.core.support.messages import short_address

    assert short_address("/data/2026/m000.ptu") == "m000.ptu"
    assert short_address("/data/2026/m000.pto/runBursts#1") == "m000.pto/runBursts#1"
    assert short_address(r"C:\data\m000.ptu") == "m000.ptu"
    assert short_address("") == ""


def test_the_readers_advice_to_programmers_is_not_shown():
    raw = (
        "a.ptu: TTTR: unsupported container type for 'a.ptu'. Pass the container type explicitly "
        "-- TTTR(path, type) -- if the format is known."
    )
    for error in (raw, RuntimeError(raw), f"RuntimeError: {raw}"):
        assert "no photon file ChiSurf can read" in plain_message(error)
        assert "TTTR" not in plain_message(error)


@pytest.mark.parametrize(
    "line, shown",
    [
        ("Aligning /home/a/b/run_1.dcd (stride=1)", "Aligning run_1.dcd (stride=1)"),
        ("Rotated/translated: /a/b/c.dcd", "Rotated/translated: c.dcd"),
        (r"Topology: C:\data\x\y.pdb", "Topology: y.pdb"),
        ("Using /a/b/m000.pto/runBursts#1", "Using m000.pto/runBursts#1"),
        ("See https://docs.example.org/a/b.html", "See https://docs.example.org/a/b.html"),
        ("k = 3 1/s, VV/VH/x", "k = 3 1/s, VV/VH/x"),
    ],
)
def test_a_log_line_names_files_without_their_folders(line, shown):
    assert short_paths(line) == shown
