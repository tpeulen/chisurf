"""What differs between systems about files: separators, names, time stamps, command lines.

Relative paths that stand in files are written with ``/`` on every system and read in either spelling.

A project, a container or a metadata file goes from one computer to another. On Windows
``str(path)`` spells a relative path with ``\\``, which on macOS and Linux is part of a file name:
the file it names is then not found. Files written so exist, so readers take both.
"""

from __future__ import annotations

import os
import shlex
import subprocess
import time
from pathlib import Path, PureWindowsPath
from typing import Any, Mapping


def relative_text(path: str | os.PathLike, base: str | os.PathLike) -> str:
    """*path* relative to *base* as it is written into a file: ``data/m000.ptu``, ``../m000.ptu``.

    Raises
    ------
    ValueError
        There is no relative path (another drive on Windows).
    """
    return Path(os.path.relpath(path, base)).as_posix()


def from_relative(base: str | os.PathLike, text: str) -> Path:
    """The path under *base* that the relative path *text* of a file names.

    ``\\`` separates folders, too, unless a file of exactly that name exists (it may, on macOS
    and Linux).
    """
    path = Path(base) / text
    if "\\" in text and not path.exists():
        return Path(base) / PureWindowsPath(text).as_posix()
    return path


def with_relative_keys(records: Mapping[str, Any], folder: str | os.PathLike) -> dict[str, Any]:
    """*records* of files below *folder* with every key (a relative path) spelled with ``/``.

    Where a file has a record under both spellings, the one written with ``/`` counts.
    """
    out = {}
    for key, record in records.items():
        name = str(key)
        # On Windows both spellings name the same file, so that the file exists says nothing there.
        if "\\" in name and (os.name == "nt" or not (Path(folder) / name).exists()):
            name = PureWindowsPath(name).as_posix()
            if name in records:
                continue
        out[name] = record
    return out


def valid_file_name(name: str) -> str:
    """*name* (of a table, a detector pair ``G|G``) as a file name that every system accepts.

    ``_`` stands for what Windows does not take: ``< > : " / \\ | ? *`` and control characters.
    """
    text = "".join("_" if c in '<>:"/\\|?*' or ord(c) < 32 else c for c in name)
    return text.rstrip(" .") or "_"


#: The coarsest time stamp of a file system in use (FAT: 2 s; Windows: one clock tick, 16 ms).
STAMP_S = 2.0


def stamp_is_settled(stat: os.stat_result) -> bool:
    """Whether a later write to this file is sure to change its modification time.

    What was read from a file may be remembered by its size and modification time only then: two
    writes within one tick of the clock leave the same time, and the second would go unnoticed.
    """
    return time.time() - stat.st_mtime > STAMP_S


def split_command(line: str) -> list[str]:
    """The words of the command *line*; a quoted part belongs to one word.

    As :func:`shlex.split`, but on Windows ``\\`` separates folders and is kept.

    Raises
    ------
    ValueError
        A quotation is not closed.
    """
    lexer = shlex.shlex(line, posix=True)
    lexer.whitespace_split = True
    lexer.commenters = ""
    if os.name == "nt":
        lexer.escape = ""
    return list(lexer)


def quote_argument(text: str | os.PathLike) -> str:
    """*text* as one word of a command line that the shell of this system runs (``shell=True``).

    As :func:`shlex.quote`, but on Windows in double quotes: ``cmd`` takes ``'`` for a part of the
    name.
    """
    if os.name == "nt":
        return subprocess.list2cmdline([os.fspath(text)])
    return shlex.quote(os.fspath(text))
