"""Open one produced science project; record what every fit-window page draws, without Qt.

Child process of ``test_fit_window_pages_all_models.py``::

    python -m test.gui.fit_window_page_probe <case dir> <out dir> <case>

Restores ``<case dir>/science-0.cs.pto`` (written by ``test.project.scientific_catalogue_probe``),
builds each fit's emtk :class:`~chisurf.emtk.fit_window.FitWindow` and, per page: reads the fit
(``update``), draws the window on emtk's CPU rasteriser, and draws the page's *Plot settings*.
Writes ``<out dir>/<case>.json`` with, per page, the plot class, whether the page object is a Qt
widget (``is_widget``; it must not be), whether it declares nothing the surface can draw
(``missing``), whether a plot it lists for the right-click menu was drawn (``menu_plots`` and
``menu_plots_drawn``), the errors of reading, drawing and settings, and a PNG of every page.
"""

from __future__ import annotations

import json
import os
import sys
import traceback
from pathlib import Path

#: The size every page is drawn at.
SIZE = (900, 650)


def _restore(directory: Path) -> list:
    """The fits of the produced project."""
    from chisurf.core.project.session import restore_session
    from chisurf.core.project.storage import load_file

    return list(restore_session(load_file(directory / "science-0.cs.pto")).fits)


def _is_qt_widget(page) -> bool:
    """Whether *page* is a Qt widget, judged by its classes' modules (Qt stays unimported)."""
    return any(
        str(getattr(base, "__module__", "")).split(".")[0] in ("PyQt5", "PyQt6", "PySide6", "qtpy")
        for base in type(page).__mro__
    )


def _draw_settings(page) -> str | None:
    """Draw the page's *Plot settings* in an emtk window; the error, or ``None``."""
    from emtk import im, testing
    from emtk.app import ImApp

    def gui():
        im.begin("settings", (0.0, 0.0, 440.0, 640.0))
        page.draw_settings()
        im.end()

    try:
        app = ImApp(gui)
        for _ in range(2):
            app.draw(testing.PixelPainter(440, 640), 0.0, 0.0, 440.0, 640.0)
    except Exception:  # noqa: BLE001 - recorded, the sweep fails on it
        return traceback.format_exc()[-1500:]
    return None


def _probe_page(window, index: int, out: Path, tag: str) -> dict:
    from emtk.export import png_bytes

    from chisurf.emtk.fit_pages.pages.emtk_page import page_body

    record = {"index": index, "title": window.names[index]}
    window.surface.set_current(index, notify=False)
    page = window.page(index)
    if page is None:
        record["error"] = "the page could not be built (see the log)"
        return record
    record["plot_class"] = type(page).__name__
    record["is_widget"] = _is_qt_widget(page)
    try:
        update = getattr(page, "update_all", None) or getattr(page, "update", None)
        if callable(update):
            update()
    except Exception:  # noqa: BLE001
        record["update_error"] = traceback.format_exc()[-1500:]
    body = page_body(page)
    record["missing"] = sorted(set(body.missing))
    try:
        png = png_bytes(window.surface, SIZE, painter="pil")
        name = record["title"].replace(" ", "_").replace("/", "_")
        path = out / f"{tag}_p{index}_{name}.png"
        path.write_bytes(png)
        record["png"] = str(path)
    except Exception:  # noqa: BLE001
        record["draw_error"] = traceback.format_exc()[-1500:]
    plots = list(getattr(page, "panel_items", None) or [])
    record["menu_plots"] = len(plots)
    record["menu_plots_drawn"] = sum(1 for plot in plots if getattr(plot, "box", None))
    record["settings_error"] = _draw_settings(page)
    return record


def main() -> None:
    """Record every page of every fit window of one case."""
    directory, out, case = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
    report = {"case": case, "pages": [], "errors": []}
    try:
        from chisurf.emtk.fit_window import FitWindow

        for number, fit in enumerate(_restore(directory)):
            uid = str(getattr(fit, "unique_identifier", "") or f"fit{number}")
            window = FitWindow(uid, fit, str(getattr(fit, "name", "") or uid))
            try:
                for index in range(len(window.specs)):
                    try:
                        record = _probe_page(window, index, out, f"{case}_w{number}")
                    except Exception:  # noqa: BLE001
                        record = {"index": index, "error": traceback.format_exc()[-1500:]}
                    record["window"] = number
                    report["pages"].append(record)
            finally:
                window.close()
        report["qt_loaded"] = sorted(m for m in ("qtpy", "PyQt5") if m in sys.modules)
    except Exception:  # noqa: BLE001
        report["errors"].append(traceback.format_exc()[-3000:])
    (out / f"{case}.json").write_text(json.dumps(report, indent=1))
    os._exit(0)


if __name__ == "__main__":
    main()
