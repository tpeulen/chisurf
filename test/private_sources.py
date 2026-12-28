"""Keeps the source of private packages out of what the tests print.

The logs and reports of ChiSurf's CI are public, chimol's repository is not: a traceback that
passes through chimol would publish the functions it passes through. With

    CHISURF_PRIVATE_SOURCES=chimol

(names of packages, separated by commas) a frame in such a package is shown by its file, line and
function, without the code, and the message of the error stays whole. That holds for the
tracebacks of pytest, for those a test caught from a log, from a program it started or from a web
page, for warnings, and for the lines of a shader in a message of a graphics library.

Not set, as on a developer's computer, nothing is changed. The root ``conftest.py`` registers this
file as a plugin; ``test/shards.py`` sends the output of pytest through :func:`without_source`,
for the stacks that are printed when a test takes too long. A folder of logs that CI attaches to its
run is cleaned before, and is attached only if that worked:

    python test/private_sources.py renders/e2e
"""

from __future__ import annotations

import functools
import importlib.util
import json
import os
import re
import sys
from pathlib import Path

import pytest

ENV = "CHISURF_PRIVATE_SOURCES"

#: A frame in the form of Python (``File "x.py", line 3, in f``) or of pytest (``x.py:3: in f``).
_FRAME = re.compile(
    r'^(?P<lead>(?:E(?= ))?[>|\s]*)(?:File "(?P<python>[^"]+)", line \d+|(?P<pytest>\S[^:"]*(?::\\[^:"]*)?):\d+: in )'
)
#: A line of a shader in a message of the graphics library.
_SHADER = re.compile(r"^(?:E(?= ))?[>\s]*\d*\s*[│┌]")

#: Such a message of a browser: the place, and below it the line of the shader and a row of ``^``.
_BROWSER_SHADER = re.compile(r":\d+:\d+ (?:error|warning|note): ")
_MARKS = re.compile(r"^(?:E(?= ))?[>\s]*\^+\s*$")

#: Where a web page keeps the packages it is made of (``emtk/web/boot.js``).
_PAGE = "/emtk_app/"

#: Code in a traceback that is itself shown as the ``repr`` of a text, with ``\\n`` for its line ends,
#: and the end of a line that such a ``repr`` was shortened in.
_INLINE = re.compile(r'(", line \d+, in (?:[^\\]|\\(?!n))*)(?:\\n {4,}(?:[^\\]|\\(?!n))*)+')
_SHORTENED = re.compile(r"\.\.\.(?:[^\\]|\\(?!n))*(?=\\n)")

#: Where pytest was started: its reports name files relative to it.
_start = os.getcwd()


def _names() -> list[str]:
    return os.environ.get(ENV, "").replace(",", " ").split()


@functools.cache
def folders() -> tuple[str, ...]:
    """The folders of the packages named in ``CHISURF_PRIVATE_SOURCES``."""
    found = []
    for name in _names():
        spec = importlib.util.find_spec(name)
        for folder in (spec.submodule_search_locations or ()) if spec is not None else ():
            found.append(os.path.normcase(os.path.realpath(folder)) + os.sep)
    return tuple(found)


@functools.cache
def is_private(path: str) -> bool:
    """Whether the file *path* belongs to one of the private packages."""
    if path.startswith(_PAGE):
        return path[len(_PAGE) :].split("/")[0] in _names()
    full = os.path.normcase(os.path.realpath(os.path.join(_start, path)))
    return full.startswith(folders()) if folders() else False


class Filter:
    """Takes the lines of a text one after another and says which of them may be shown."""

    def __init__(self) -> None:
        self._below: tuple[bool, int] | None = None
        self._shader = 0

    @staticmethod
    def _place(line: str) -> tuple[bool, int]:
        """Whether pytest marked *line* as part of the message, and the column its text begins."""
        marked = line.startswith("E ")
        rest = line[1:] if marked else line
        return marked, len(line) - len(rest.lstrip(" >|\t"))

    def shows(self, line: str) -> bool:
        """False for the code below a frame of a private package, and for a line of a shader."""
        if self._below is not None:
            marked, column = self._place(line)
            if line.strip() and marked == self._below[0] and column > self._below[1]:
                return False
            self._below = None
        if self._shader:  # the line of the shader, then its marks
            self._shader = 0 if _MARKS.match(line) else self._shader - 1
            return False
        if _SHADER.match(line):
            return False
        if _BROWSER_SHADER.search(line):
            self._shader = 2
        frame = _FRAME.match(line)
        if frame is not None and is_private(frame["python"] or frame["pytest"]):
            self._below = self._place(line)
        return True


def without_source(text: str) -> str:
    """*text* without the code below frames of private packages."""
    keep = Filter()
    return "".join(
        _SHORTENED.sub("...", _INLINE.sub(r"\1", line)) if "\\n" in line else line
        for line in text.splitlines(keepends=True)
        if keep.shows(line)
    )


def _hide(report) -> None:
    """Take the private code out of *report*, which the terminal and the JUnit file are written from."""
    shown = report.longrepr
    if isinstance(shown, str):
        report.longrepr = without_source(shown)
    elif isinstance(getattr(shown, "longrepr", None), str):  # an error while a file was collected
        shown.longrepr = without_source(shown.longrepr)
    chain = [part[:2] for part in getattr(shown, "chain", ())]
    if not chain and hasattr(shown, "reprtraceback"):
        chain = [(shown.reprtraceback, shown.reprcrash)]
    for traceback, crash in chain:
        if crash is not None:  # the message in the summary and in the JUnit file
            crash.message = without_source(crash.message)
        for entry in traceback.reprentries:
            if not hasattr(entry, "reprfileloc"):  # --tb=native: one text for each frame
                entry.lines = [without_source(text) for text in entry.lines]
                continue
            if entry.reprfileloc is not None and is_private(entry.reprfileloc.path):
                entry.lines = [line for line in entry.lines if line.startswith("E")]
            entry.lines = without_source("\n".join(entry.lines)).split("\n")
    report.sections = [(name, without_source(text)) for name, text in report.sections]


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport():
    """The report of a test."""
    _hide((yield).get_result())


@pytest.hookimpl(hookwrapper=True)
def pytest_make_collect_report():
    """The report of a file that could not be imported."""
    _hide((yield).get_result())


@pytest.hookimpl(tryfirst=True)
def pytest_warning_recorded(warning_message):
    """A warning is shown with the line that caused it."""
    if is_private(warning_message.filename):
        warning_message.line = ""


def _cleaned(value):
    """*value* of a JSON file, every text in it without private code."""
    if isinstance(value, str):
        return without_source(value)
    if isinstance(value, list):
        return [_cleaned(item) for item in value]
    if isinstance(value, dict):
        return {key: _cleaned(item) for key, item in value.items()}
    return value


def clean_folder(folder: Path) -> list[Path]:
    """Take the private code out of every text file below *folder*; the files that had some.

    Raises
    ------
    RuntimeError
        When a private package is not found: then nothing would be recognised as private.
    """
    missing = [name for name in _names() if importlib.util.find_spec(name) is None]
    if missing:
        raise RuntimeError(f"private packages not found: {', '.join(missing)}")
    changed = []
    for path in sorted(p for p in Path(folder).rglob("*") if p.is_file()):
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:  # a picture; a log in another encoding must not pass for one
            if path.suffix in {".log", ".txt", ".json", ".csv", ".xml"}:
                text = path.read_text(encoding="utf-8", errors="replace")
            else:
                continue
        clean = None
        if path.suffix == ".json":
            try:
                value = json.loads(text)
            except ValueError:  # cut off when its program ended
                pass
            else:
                clean = json.dumps(_cleaned(value), indent=2) if _cleaned(value) != value else text
        if clean is None:
            clean = without_source(text)
        if clean != text:
            path.write_text(clean, encoding="utf-8")
            changed.append(path)
    return changed


if __name__ == "__main__":
    for name in sys.argv[1:]:
        for file in clean_folder(Path(name)):
            print(f"private code taken out of {file}")
