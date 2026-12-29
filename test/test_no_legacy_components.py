"""Guard: ChiSurf has no components for old callers.

**The rule:** a name, a parameter, a module or a settings key that is replaced is removed,
and every caller is changed in the same step. There is no deprecated function with a warning,
no alias of an old name and no branch for an old caller. Three signs of such a component are
looked for in the shipped Python, JSON and YAML files below ``chisurf/``:

* ``DeprecationWarning`` (also ``PendingDeprecationWarning`` and ``warnings.deprecated``);
* the word *legacy*, in a text or inside a name;
* *backward(s) compatible*, *backwards compatibility* and *compatibility shim*.

A reader of a file that another program writes is not legacy: say which program, or what the
file holds. The ``deprecated`` flag of a plugin's manifest is a feature for authors of plugins.

``test/legacy_allowlist.txt`` holds what is left, ``path count``. It may only shrink: a new hit
fails, and so does a file with fewer hits than its line says. After a clean-up run ::

    python test/test_no_legacy_components.py

which lowers the counts and strikes finished files. It never adds a line and never raises a
count.
"""

from __future__ import annotations

import pathlib
import re

_ROOT = pathlib.Path(__file__).resolve().parent.parent
_ALLOWLIST = _ROOT / "test" / "legacy_allowlist.txt"

_SIGN = re.compile(
    r"\b(?:Pending)?DeprecationWarning\b"
    r"|\bwarnings\.deprecated\b"
    r"|legacy"
    r"|\bbackwards?[- ]compatib\w*"
    r"|\bcompat(?:ibility)?[- ]shims?\b",
    re.IGNORECASE,
)

#: Folders whose files are tests, a template for new plugins or another project's code.
_SKIPPED = {"test", "tests", "__pycache__", "chimol", "cookiecutter-chisurf-plugin"}


def _current() -> dict[str, int]:
    """``{path: number of hits}`` of the shipped files."""
    found = {}
    for path in sorted((_ROOT / "chisurf").rglob("*")):
        if path.suffix not in (".py", ".json", ".yaml") or _SKIPPED & set(
            path.relative_to(_ROOT).parts
        ):
            continue
        hits = len(_SIGN.findall(path.read_text(encoding="utf-8", errors="replace")))
        if hits:
            found[path.relative_to(_ROOT).as_posix()] = hits
    return found


def _allowed() -> dict[str, int]:
    """``{path: count}`` of the allow-list."""
    out = {}
    for line in _ALLOWLIST.read_text(encoding="utf-8").splitlines():
        body = line.split("#", 1)[0].split()
        if body:
            out[body[0]] = int(body[1])
    return out


def test_nothing_is_kept_for_old_callers():
    """No file has a sign of a legacy component the allow-list does not hold, nor more of them."""
    allowed = _allowed()
    new = [
        f"{path}  {count} (allowed {allowed.get(path, 0)})"
        for path, count in _current().items()
        if count > allowed.get(path, 0)
    ]
    assert not new, (
        "remove the old name and change its callers; a reader of a foreign file is described by "
        "what it reads:\n  " + "\n  ".join(new)
    )


def test_the_allow_list_only_shrinks():
    """A file that was cleaned up gives its lines back."""
    current = _current()
    stale = [
        f"{path}  {count} (now {current.get(path, 0)})"
        for path, count in _allowed().items()
        if current.get(path, 0) < count
    ]
    assert not stale, "run python test/test_no_legacy_components.py:\n  " + "\n  ".join(stale)


def _lower() -> None:
    """Lower the counts of the allow-list to the present ones and strike files without a hit."""
    current, kept = _current(), []
    for line in _ALLOWLIST.read_text(encoding="utf-8").splitlines():
        body = line.split("#", 1)[0].split()
        if not body:
            kept.append(line)
            continue
        count = min(int(body[1]), current.get(body[0], 0))
        if count:
            kept.append(f"{body[0]} {count}")
    _ALLOWLIST.write_text("\n".join(kept) + "\n", encoding="utf-8")


if __name__ == "__main__":
    _lower()
