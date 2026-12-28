"""What a person reads when something went wrong: a sentence, not the name of an exception class."""

from __future__ import annotations

import re
from typing import Any
from urllib.error import URLError

#: Exceptions whose own text is written for the user (a refused input, a missing file, a failed step).
_SPOKEN = (ValueError, RuntimeError, OSError, LookupError)
#: Their subclasses that a mistake in the program raises: the text alone ("list index out of range") explains nothing.
_INTERNAL = (KeyError, IndexError, NotImplementedError, RecursionError, UnicodeError)
_SPOKEN_NAME = re.compile(
    r"^(?:[\w.]*\.)?(?:ValueError|RuntimeError|OSError|FileNotFoundError|PermissionError|"
    r"FileExistsError|IsADirectoryError|NotADirectoryError|TimeoutError|ConnectionError|IOError):\s*"
)


def _reader_text(text: str) -> str:
    """*text* without the advice a file reader gives to programmers (``TTTR(path, type)``)."""
    if "unsupported container type" not in text:
        return text
    return (
        "This is no photon file ChiSurf can read, or it is damaged: its format was not recognised."
    )


def plain_message(error: BaseException | str) -> str:
    """The sentence to show for *error*.

    Parameters
    ----------
    error : BaseException or str
        The exception, or the last line of its traceback (all a worker process hands back).

    Returns
    -------
    str
        The exception's own text where it was raised to be read; for a mistake in the program
        ``Unexpected error (<class>: <text>)``, which is what a report needs.
    """
    if isinstance(error, str):
        return _reader_text(_SPOKEN_NAME.sub("", error.strip(), count=1))
    text = _reader_text(str(error).strip())
    if isinstance(error, URLError):
        return f"The download failed ({error.reason}). Check the network connection and try again."
    if isinstance(error, OSError) and error.strerror:
        name = f": {error.filename}" if error.filename else ""
        return f"{error.strerror}{name}"
    if text and isinstance(error, _SPOKEN) and not isinstance(error, _INTERNAL):
        return text
    detail = f"{type(error).__name__}: {text}" if text else type(error).__name__
    return f"Unexpected error ({detail})"


def error_line(error: BaseException | str) -> str:
    """:func:`plain_message` as a status line: ``Error: <sentence>``, a program's mistake as it is."""
    text = plain_message(error)
    return text if text.startswith("Unexpected error") else f"Error: {text}"


_WHOLE_PATH = re.compile(r"(?<![\w.~/\\:])(?:~|[A-Za-z]:)?[\\/](?:[^\s\\/'\"]+[\\/])+[^\s\\/'\"]+")


def short_paths(text: str) -> str:
    """*text* with every whole path shortened to its name (:func:`short_address`), for a log or a
    status line; a folder name with a space ends the match, so such a path stays longer."""
    return _WHOLE_PATH.sub(lambda found: short_address(found.group(0)), str(text))


def short_address(path: Any) -> str:
    """The name of a file, or of a container member with its container (``m000.pto/runBursts#1``)."""
    parts = [part for part in re.split(r"[\\/]+", str(path)) if part]
    for i, part in enumerate(parts[:-1]):
        if part.endswith(".pto"):
            return "/".join(parts[i:])
    return parts[-1] if parts else ""
