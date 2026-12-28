"""What the documentation says about a part of the program, and which tools a page is about.

Two directions, one source each:

* **program → documentation.** The models, file types, fit pages, panels and messages of the main
  window are listed in ``help_topics.yaml`` with the pages that explain them (:func:`pages_for`,
  :func:`pages_for_message`). A tool states its pages itself: they are the documentation links of
  its ``help.md`` (:func:`tool_pages`).
* **documentation → program.** The same two sources read backwards say which tools and models a
  page is about (:func:`tools_of_page`), so every page can lead back without listing them.

A page is written ``"concepts/bva#concept-bva"``: a file below ``docs/`` without its ending and,
after ``#``, a label of that file. Toolkit-free: the web pages and the tests read the same tables.
"""

from __future__ import annotations

import functools
import posixpath
import re
from dataclasses import dataclass
from pathlib import Path

from chisurf.core.support.program_links import ProgramLink

__all__ = [
    "ROLES",
    "Page",
    "links_of",
    "page_of_link",
    "pages_for",
    "pages_for_message",
    "table",
    "tool_pages",
    "tools_of_page",
    "ways_in",
]

#: What a page is, by its folder below ``docs/``; the caption a menu gives it.
ROLES = {
    "introduction": "Introduction",
    "theory": "Theory",
    "guide": "Guide",
    "manual": "Manual",
}
_ROLE_OF_FOLDER = {
    "getting_started": "introduction",
    "fundamentals": "theory",
    "concepts": "theory",
    "guides": "guide",
}
_TABLE = Path(__file__).with_name("help_topics.yaml")
_DOC_LINK = re.compile(r"(?<!!)\[[^\]]*\]\(\s*<?([^)\s>]+)")
_ROLE_LINK = re.compile(r"\{doc\}`(?:[^`<]*<)?\s*/?([^`>]+?)\s*>?`")


@dataclass(frozen=True)
class Page:
    """One place of the documentation: ``path`` below ``docs/`` without ending, and a ``label``."""

    path: str
    label: str = ""

    @classmethod
    def of(cls, text: str) -> Page:
        """The page ``"concepts/bva#concept-bva"`` spells."""
        path, _, label = str(text).partition("#")
        return cls(path.removesuffix(".md").strip("/"), label)

    @property
    def role(self) -> str:
        """What the page is: ``introduction``, ``theory``, ``guide`` or ``manual``."""
        return _ROLE_OF_FOLDER.get(self.path.partition("/")[0], "manual")

    @property
    def link(self) -> str:
        """The link :func:`chisurf.emtk.doc_links.open_link` opens."""
        return f"docs/{self.path}.md" + (f"#{self.label}" if self.label else "")


@functools.lru_cache(maxsize=1)
def table() -> dict:
    """``help_topics.yaml`` as it is written."""
    import yaml

    return yaml.safe_load(_TABLE.read_text(encoding="utf-8"))


def pages_for(kind: str, *names: str) -> list[Page]:
    """The pages about one part of the main window, the most specific first.

    Parameters
    ----------
    kind : str
        ``"models"``, ``"readers"``, ``"fit_pages"`` or ``"panels"``.
    *names : str
        The model's key, the experiment and file type, the fit page's or the panel's key.
    """
    found = table().get(kind) or {}
    for name in names:
        found = found.get(str(name)) if isinstance(found, dict) else None
        if found is None:
            return []
    return [Page.of(text) for text in found] if isinstance(found, list) else []


def pages_for_message(text: str) -> list[Page]:
    """The pages that say what to do about the message *text* (``[]`` when it needs none)."""
    said = str(text or "")
    for entry in table().get("messages") or ():
        if entry["says"] in said:
            return [Page.of(page) for page in entry["pages"]]
    return []


def links_of(text: str) -> list[str]:
    """The link targets of a Markdown text, in order (images left out)."""
    found = [(m.start(), m.group(1)) for m in _DOC_LINK.finditer(text)]
    found += [(m.start(), f"docs/{m.group(1)}.md") for m in _ROLE_LINK.finditer(text)]
    return [target for _, target in sorted(found)]


def page_of_link(target: str) -> Page | None:
    """The page a link target leads to, ``None`` when it does not lead into ``docs/``."""
    path, _, label = str(target).partition("#")
    if ":" in path or not path.endswith(".md"):
        return None
    parts = posixpath.normpath(path).split("/")
    if "docs" not in parts:
        return None
    below = parts[parts.index("docs") + 1 :]
    return Page("/".join(below).removesuffix(".md"), label) if below else None


@functools.cache
def tool_pages(tool: str) -> tuple[Page, ...]:
    """The pages of the documentation the help of *tool* links to, each once."""
    from chisurf.core.support.program_links import help_file

    path = help_file(tool)
    if path is None:
        return ()
    found: dict[str, Page] = {}
    for target in links_of(path.read_text(encoding="utf-8")):
        page = page_of_link(target)
        if page is not None:
            found.setdefault(page.path, page)
    return tuple(found.values())


@functools.lru_cache(maxsize=1)
def _tools_by_page() -> dict[str, tuple[str, ...]]:
    from chisurf.core.support.program_links import tools

    found: dict[str, list[str]] = {}
    for tool in tools():
        for page in tool_pages(tool):
            found.setdefault(page.path, []).append(tool)
    # A tool that names the page among its first links is about it; one that names it last is not.
    place = {
        (tool, page.path): rank for tool in tools() for rank, page in enumerate(tool_pages(tool))
    }
    return {
        path: tuple(sorted(names, key=lambda tool: (place[tool, path], tool)))
        for path, names in found.items()
    }


def tools_of_page(path: str) -> tuple[str, ...]:
    """The tools whose help names the page *path* (``"concepts/bva"``), those that name it first first."""
    return _tools_by_page().get(str(path).removesuffix(".md").strip("/"), ())


@functools.cache
def ways_in(path: str) -> tuple[ProgramLink, ...]:
    """Where the page *path* leads into the program, the most direct first.

    The page of a tool in the reference offers the tool, its example and its guided tour. Any other
    page offers the panels and the model ``help_topics.yaml`` lists it for, then the tools whose help
    names it.
    """
    from chisurf.core.support import program_links as links

    page = str(path).removesuffix(".md").strip("/")
    folder, _, name = page.rpartition("/")
    if folder == "reference/plugins" and name in links.tools():
        verbs = ("tool", "example", "guide")
        found = [ProgramLink(verb, name) for verb in verbs]
        return tuple(link for link in found if not links.problem(link))
    found = []
    for kind, verb in (("panels", "panel"), ("models", "model")):
        named = {
            key: [Page.of(place).path for place in pages or ()]
            for key, pages in (table().get(kind) or {}).items()
        }
        about = [key for key, pages in named.items() if pages[:1] == [page]]
        if not about and folder != "getting_started":  # an introduction is about a whole field
            about = [key for key, pages in named.items() if page in pages]
        found += [ProgramLink(verb, key) for key in (about if verb == "panel" else about[:1])]
    return (*found, *(ProgramLink("tool", tool) for tool in tools_of_page(page)))
