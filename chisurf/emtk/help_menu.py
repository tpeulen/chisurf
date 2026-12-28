"""The ``?`` of the main window: a menu of the pages that explain the model, file type or plot in view.

A tool brings its own help page. The parts of the main window -- a reader, a model, a page of a fit
window, a parameter -- are explained in the documentation instead, on several pages: the theory, a
guide, the manual, the introduction. ``chisurf/core/support/help_topics.yaml`` lists them;
:class:`HelpMenu` shows them by name and opens the one picked in the documentation browser.
"""

from __future__ import annotations

import re
from typing import Any

from emtk.i18n import tr

from chisurf.core.support import help_topics
from chisurf.core.support.help_topics import Page

__all__ = ["HelpMenu", "fit_page_key", "help_items", "model_key", "page_title"]

_TITLE = re.compile(r"^(?:title:\s*[\"']?(.+?)[\"']?|#\s+(.+?))\s*$", re.M)


def page_title(page: Page) -> str:
    """The title of *page* as its file gives it (its file name when the page is not installed)."""
    from chisurf.emtk.doc_links import resolve_document

    path = resolve_document(f"docs/{page.path}.md")
    if path is not None:
        found = _TITLE.search(path.read_text(encoding="utf-8"))
        if found:
            return str(found.group(1) or found.group(2))
    return page.path.rpartition("/")[2].replace("_", " ")


def model_key(model_class: Any) -> str:
    """The key of *model_class* in the register (``"tcspc_polarized"``), ``""`` for a user's own."""
    from chisurf.core.experiments.bootstrap import resolve_class
    from chisurf.core.support.program_links import model_table

    return next(
        (k for k, (_, path) in model_table().items() if resolve_class(path) is model_class), ""
    )


def fit_page_key(page: Any) -> str:
    """The key of a page of a fit window (``"parameter_scan"``), ``""`` for a plugin's own page."""
    from chisurf.emtk.fit_pages.plots import PLOT_CLASSES

    name = f"{type(page).__module__}:{type(page).__name__}"
    return next((key for key, path in PLOT_CLASSES.items() if path == name), "")


def help_items(pages: list[Page]) -> tuple[list, dict]:
    """The menu items of *pages*, and ``{id(item): link}`` of what each opens."""
    from emtk.widgets.menus import MenuItem

    items, links = [], {}
    for page in pages:
        role = tr(help_topics.ROLES[page.role])
        item = MenuItem(tr("{kind}: {title}").format(kind=role, title=page_title(page)))
        links[id(item)] = page.link
        items.append(item)
    return items, links


class HelpMenu:
    """The menu a ``?`` of the main window opens.

    Parameters
    ----------
    title : str
        What the pages are about, as the program calls it.
    pages : list of Page
        The pages to offer, the most specific first.
    at : tuple of float
        Where the menu opens, in the coordinates of the window.
    """

    def __init__(self, title: str, pages: list[Page], at: Any) -> None:
        from emtk.widgets.menus import Popup

        items, self.links = help_items(pages)
        self.items = items
        self.panel = Popup(items, title=title)
        self.panel.open_at(float(at[0]), float(at[1]))

    @property
    def open(self) -> bool:
        """Whether the menu is up."""
        return bool(self.panel.open)

    def draw(self, box: Any) -> None:
        """Draw the menu over the window."""
        from emtk import overlays

        overlays.popup(
            ("help-menu", id(self)), self.panel, on_close=self._close, on_pick=self._picked
        )

    def _close(self) -> None:
        self.panel.open = False

    def _picked(self, item: Any) -> None:
        from chisurf.emtk.doc_links import open_link

        self._close()
        open_link(self.links[id(item)])
