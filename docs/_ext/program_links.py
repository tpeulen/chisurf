"""Links into the program (``chisurf:tool/burst_variance``) on the web pages, and the way back.

Inside ChiSurf such a link opens the tool, loads its example or shows the panel it names
(:mod:`chisurf.emtk.program_links`). A web page cannot do that, so here the same link leads to the page
of the reference that describes the tool, and its tooltip says where the tool is in the program.

Each page also gets the line *In ChiSurf* under its title: the tools, panels and models it is about.
Nothing has to be written for it; it is read from the help of the tools and from
``chisurf/core/support/help_topics.yaml`` (:func:`chisurf.core.support.help_topics.ways_in`), the
table behind the same line in the program's documentation browser.

A link that names a tool, page or control the program does not have is a warning of the build.
"""

from __future__ import annotations

import pathlib
import re
import sys
from typing import Any

try:
    from sphinx.util import logging
except ModuleNotFoundError:  # the tests check the links where no Sphinx is installed
    import logging  # type: ignore[no-redef]

logger = logging.getLogger(__name__)

_LINK = re.compile(r"\]\((chisurf:[^)\s]+)\)")
_TITLE = re.compile(r"^# .+$", re.M)
_FENCE = re.compile(r"^(```|~~~).*?^\1\s*$", re.M | re.S)
#: Most places named in the line *In ChiSurf*.
SHOWN = 6


def _support():
    root = str(pathlib.Path(__file__).resolve().parents[2])
    if root not in sys.path:
        sys.path.insert(0, root)
    from chisurf.core.support import help_topics, program_links

    return help_topics, program_links


def web_target(link) -> str:
    """The page of the documentation that stands for the program link *link*, ``""`` for none."""
    help_topics, _ = _support()
    if link.verb in ("tool", "example", "guide"):
        return f"/reference/plugins/{link.name}.md"
    if link.verb == "settings":
        return "/reference/settings.md"
    pages = help_topics.pages_for({"panel": "panels", "model": "models"}[link.verb], link.name)
    return f"/{pages[0].path}.md" if pages else ""


def rewrite(text: str, warn=lambda message: None, docname: str = "") -> str:
    """*text* with its program links as links to pages of the documentation.

    On the page of a tool, *docname*, the names of its own controls are plain bold text: a link there
    would only lead back to the page the reader is on.
    """
    _, program_links = _support()

    def replace(match: re.Match) -> str:
        link = program_links.parse(match.group(1))
        why = program_links.problem(link)
        if why or link is None:
            warn(f"program link {match.group(1)}: {why}")
            return "](#)"
        return f']({web_target(link)} "{program_links.describe(link)}")'

    own = docname.partition("reference/plugins/")[2]
    if own:
        name = rf"\[([^\]]+)\]\(chisurf:(?:tool|example|guide)/{re.escape(own)}(?:#[^)\s]*)?\)"
        text = re.sub(name, r"**\1**", text)
    parts, last = [], 0
    for fence in _FENCE.finditer(text):
        parts += [_LINK.sub(replace, text[last : fence.start()]), fence.group(0)]
        last = fence.end()
    return "".join([*parts, _LINK.sub(replace, text[last:])])


def ways_in_line(docname: str) -> str:
    """The line *In ChiSurf* of the page *docname* (``""`` for a page about no part of the program)."""
    help_topics, program_links = _support()
    if docname.startswith("reference/plugins/"):
        return ""  # the page of a tool says itself where the tool is
    ways = help_topics.ways_in(docname)
    shown = []
    for link in ways[:SHOWN]:
        target = web_target(link)
        if target and target != f"/{docname}.md":
            shown.append(
                f'[{program_links.caption(link)}]({target} "{program_links.describe(link)}")'
            )
    if not shown:
        return ""
    more = f" and {len(ways) - SHOWN} more" if len(ways) > SHOWN else ""
    return f"**In ChiSurf:** {' · '.join(shown)}{more}"


def _on_source_read(app, docname: str, source: list) -> None:
    if not str(app.env.doc2path(docname)).endswith(".md"):
        return
    text = rewrite(source[0], lambda message: logger.warning(message, location=docname), docname)
    line = ways_in_line(docname)
    title = _TITLE.search(text)
    if line and title:
        text = f"{text[: title.end()]}\n\n{line}\n{text[title.end() :]}"
    source[0] = text


def setup(app) -> dict[str, Any]:
    """Register the extension with Sphinx."""
    # After source_attribution, whose section may hold links as well.
    app.connect("source-read", _on_source_read, priority=600)
    return {"version": "1.0", "parallel_read_safe": True, "parallel_write_safe": True}
