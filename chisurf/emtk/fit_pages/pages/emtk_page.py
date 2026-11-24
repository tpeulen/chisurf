"""A fit-window page as what the fit window's emtk surface draws.

A page (:class:`~chisurf.emtk.fit_pages.pages.plotbase.Plot`) is not a widget. It says
what to draw in one of two ways, checked in this order:

* ``emtk_draw(box)`` -- it draws itself in immediate mode inside the surface's
  emtk frame (selectors from :mod:`emtk.im` above an ``emtk.implot`` plot, say);
* ``emtk_body()`` -- one retained emtk control.

The plots a page lists in ``panel_items`` (:class:`~chisurf.emtk.fit_pages.pages.native.Panel`)
are what the fit window's right-click menu offers to export and auto-range.

A page that does none of these has nothing the surface can draw; it is
*reported*, by class name, in :attr:`PageBody.missing` rather than drawn blank,
and ``test/gui/test_fit_window_pages_all_models.py`` fails on it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

__all__ = ["PageBody", "page_body", "install_refresh"]


@dataclass
class PageBody:
    """What :func:`page_body` found.

    Attributes
    ----------
    control : object or None
        The page as one emtk control (``emtk_body``).
    draw : callable or None
        ``draw(box)``: a page that draws itself in immediate mode.
    missing : list of str
        The page's class name when it declares nothing drawable.
    refreshables : list
        Objects that repaint through ``set_refresh_target`` (text editors, the
        page itself): the surface drawing the page installs
        its frame request on each, so a changed curve shows without waiting
        for input.
    panels : list of Panel
        The page's plots (:class:`~chisurf.emtk.fit_pages.pages.native.Panel`), for the
        right-click menu.
    """

    control: Any = None
    draw: Any = None
    missing: list[str] = field(default_factory=list)
    refreshables: list[Any] = field(default_factory=list)
    panels: list[Any] = field(default_factory=list)

    def panel_at(self, px: float, py: float) -> Any | None:
        """The plot drawn under a point last frame, if any."""
        for panel in self.panels:
            if panel.contains(px, py):
                return panel
        return None


def page_body(page: Any) -> PageBody:
    """Return what the surface draws for *page*.

    Parameters
    ----------
    page : Plot
        A fit-window page.

    Returns
    -------
    PageBody
    """
    body = PageBody()
    immediate = getattr(page, "emtk_draw", None)
    custom = getattr(page, "emtk_body", None)
    if callable(immediate):
        body.draw = immediate
    elif callable(custom):
        body.control = custom()
    else:
        body.missing.append(type(page).__name__)
        return body
    _collect_refreshables(page, body)
    for item in getattr(page, "panel_items", None) or []:
        if item not in body.panels:
            body.panels.append(item)
    return body


def _collect_refreshables(page: Any, body: PageBody) -> None:
    """Gather everything of *page* that repaints through ``set_refresh_target``."""
    candidates: list[Any] = [page]
    candidates += list(getattr(page, "refreshables", lambda: [])())
    for target in candidates:
        if (
            target is not None
            and callable(getattr(target, "set_refresh_target", None))
            and target not in body.refreshables
        ):
            body.refreshables.append(target)


def install_refresh(body: PageBody, request: Callable[[], None] | None) -> None:
    """Point every repaintable of *body* at *request* (``None`` to undo)."""
    for target in body.refreshables:
        setter = getattr(target, "set_refresh_target", None)
        if callable(setter):
            setter(request)
