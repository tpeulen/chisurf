"""Find a tool by the words a user would type: "anisotropy", "E-S plot", "convert ptu".

One matcher for the Tools list of the main window and the search of the help. A word counts where
it stands: in the name of the tool, in the ``keywords`` of its manifest, then in its description.
Every word of the query must be found somewhere. Toolkit-free.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Iterable, Mapping

__all__ = ["find_tools", "score"]

#: What a word found there is worth: the last part of the name, the menu path, a keyword, the text.
_NAME, _PATH, _KEYWORD, _TEXT = 8, 4, 6, 1


def _plain(text: object) -> str:
    """*text* in lower case, without accents and with one kind of dash and space.

    ``"κ²"`` and ``"kappa2"`` stay different words; the manifests list both.
    """
    folded = unicodedata.normalize("NFKD", str(text)).casefold()
    folded = "".join(c for c in folded if not unicodedata.combining(c))
    return re.sub(r"[\s\-–—_/:›→(),.;|]+", " ", folded).strip()


def _holds(text: str, word: str) -> bool:
    """Whether a word of *text* begins with *word* (a single letter must be the whole word)."""
    padded = f" {text} "
    return f" {word} " in padded if len(word) == 1 else f" {word}" in padded


def score(manifest: Mapping, query: str, translate: Callable[[str], str] = str) -> int:
    """How well the tool of *manifest* fits *query* (``0``: a word of it is found nowhere).

    Parameters
    ----------
    manifest : mapping
        The tool's manifest (``display_name``, ``keywords``, ``description``, ``id``).
    query : str
        The words typed.
    translate : callable, optional
        The interface's translation: a user finds the tool by its name in their language too.
    """
    words = _plain(query).split()
    if not words:
        return 0
    parts = [part.strip() for part in str(manifest.get("display_name") or "").split(":")]
    both = [*parts, *(translate(part) for part in parts)]
    fields = (
        (_NAME, _plain(" ".join([parts[-1], translate(parts[-1])]))),
        (_KEYWORD, _plain(" ".join(map(str, manifest.get("keywords") or ())))),
        (_PATH, _plain(" ".join([*both, str(manifest.get("id") or "")]))),
        (_TEXT, _plain(manifest.get("description") or "")),
    )
    total = 0
    for word in words:
        best = max((worth for worth, text in fields if _holds(text, word)), default=0)
        if not best:
            return 0
        total += best
    # The query as it stands, as a name or a keyword, beats its words scattered over both.
    whole = " ".join(words)
    total += sum(10 for _, text in fields[:2] if _holds(text, whole))
    names = {_plain(parts[-1]), _plain(translate(parts[-1]))}
    return total + (20 if whole in names else 0)


def find_tools(
    manifests: Iterable[Mapping], query: str, translate: Callable[[str], str] = str
) -> list[str]:
    """The ids of the tools that fit *query*, best first.

    A tool found only by its description is left out when another is found by name or keyword.
    """
    found = [(score(data, query, translate), data) for data in manifests]
    found = [(points, data) for points, data in found if points]
    text_only = _TEXT * len(_plain(query).split())
    if any(points > text_only for points, _ in found):
        found = [(points, data) for points, data in found if points > text_only]
    found.sort(key=lambda hit: (-hit[0], str(hit[1].get("display_name"))))
    return [str(data["id"]) for _, data in found]
