"""Which texts of a window can a person not read to their end?

A text is lost in one of three ways: the widget shortened it ("Donor lifeti…"), the edge of a cell, a
field or the window cuts it in the middle of a letter, or it was drawn wholly beside the part of the window
that is seen. The sibling of :mod:`test.e2e.contrast` for the click sweep: one recorded frame at each size,
after the clicks, when data, pages and results are open.

What is long by nature is left out, because the program offers its whole text elsewhere: the cells of a
table and the rows of a list (tooltip), what the user typed into a field, everything in a part that
scrolls sideways, and the title of a dock (its tabs scroll).
"""

from __future__ import annotations

import sys

#: The windows a tool is judged in: the smallest it must work in, and a usual laptop screen.
SIZES = ((1100, 720), (1500, 900))

#: Functions of emtk that draw content, and what the text is then: the innermost one counts.
_DRAWN_BY = {
    "_draw_row": "cell",
    "table_header": "table header",
    "selectable": "cell",
    "tree_node": "cell",
    "_input_text": "field",
    "input_text": "field",
    "input_text_with_hint": "field",
    "input_text_multiline": "field",
}
_DRAWN_IN = {
    "text_field.py": "field",
    "text_editor.py": "field",
    "command_line.py": "field",
    "implot.py": "plot",
    "implot3d.py": "plot",
    "nodes.py": "plot",
}
#: The layer between a widget and the painter: it draws for whoever called it.
_PAINTING = frozenset(
    {"drawlist.py", "drawing.py", "boxes.py", "font.py", "fonts.py", "htmltext.py", "mathtext.py"}
)


def _origin() -> tuple[str, object]:
    """What part of emtk draws the text of the running ``Painter.text`` call, and its ``self``."""
    from emtk import im_widgets

    frame, innermost = sys._getframe(2), True
    while frame is not None:
        code = frame.f_code
        file = code.co_filename.replace("\\", "/")
        name = file.rsplit("/", 1)[-1]
        if "/emtk/" in file and "painter" not in name and name not in _PAINTING:
            if innermost and name == "docking.py":
                return "title", None  # drawn by the dock itself, not in it
            innermost = False
            if code.co_name in _DRAWN_BY:
                return _DRAWN_BY[code.co_name], frame.f_locals.get("self")
            if name == "data_table.py":
                return "table header", frame.f_locals.get("self")
            if name in _DRAWN_IN:
                return _DRAWN_IN[name], None
        frame = frame.f_back
    try:
        in_table = im_widgets._table() is not None
    except RuntimeError:  # a control drawn by hand, outside an immediate-mode frame
        in_table = False
    return ("cell" if in_table else "text"), None


def _painter():
    """A recording painter that notes what drew each text."""
    from emtk.testing import MetricPainter

    class Painter(MetricPainter):
        """The recorder of the driver, with the origin of each text beside its measures."""

        def __init__(self) -> None:
            super().__init__()
            self.origins: list[tuple[str, object]] = []
            self.rotated: list[tuple[str, tuple]] = []

        def text(self, *args, **kwargs) -> None:
            super().text(*args, **kwargs)
            self.origins.append(_origin())

        def text_rotated(self, x, y, w, h, align, string, colour, degrees=0.0) -> None:
            """A label along an axis: only whether it was shortened matters."""
            self.rotated.append((string, tuple(round(v) for v in (x, y, w, h))))

    return Painter()


class _Shortened:
    """While entered, every text emtk shortens is remembered: ``whole[shown] = text``."""

    def __enter__(self) -> dict[str, str]:
        from emtk import style

        self.original, self.whole = style.elide, {}

        def elide(measure, text, *args, **kwargs):
            shown = self.original(measure, text, *args, **kwargs)
            if shown and shown != text:
                self.whole[shown] = text
            return shown

        self.places = [
            (module, name)
            for key, module in list(sys.modules.items())
            if key.split(".")[0] == "emtk" and module is not None
            for name, value in list(vars(module).items())
            if value is self.original
        ]
        for module, name in self.places:
            setattr(module, name, elide)
        return self.whole

    def __exit__(self, *_exc) -> None:
        for module, name in self.places:
            setattr(module, name, self.original)


def lost_texts(app, size, frames: int = 3) -> list[tuple[str, str, tuple]]:
    """``(what, text, box)`` of each text of *app* in a window of *size* that cannot be read whole."""
    with _Shortened() as whole:
        for _ in range(frames):
            whole.clear()
            painter = _painter()
            app.draw(painter, 0, 0, *size)
    lost = [
        ("plot", f"{text!r} of {whole[text]!r}", box)
        for text, box in painter.rotated
        if text in whole
    ]
    seen: dict[tuple, list[tuple[float, float]]] = {}  # the parts of a text that are in sight
    for entry, meta, (kind, table) in zip(
        painter.visible_texts, painter.text_metadata, painter.origins, strict=True
    ):
        text = str(entry[5])
        if not text.strip() or kind in ("cell", "field", "title"):
            continue
        if kind == "table header" and getattr(table, "_hbar_box", None) is not None:
            continue  # the table scrolls sideways: its last column may be half in sight
        x, y, w, h = meta["measured_bounds"]
        box = tuple(round(v) for v in (x, y, w, h))
        if text in whole:
            lost.append((kind, f"{text!r} of {whole[text]!r}", box))
            continue
        left, top, right, bottom = 0.0, 0.0, float(size[0]), float(size[1])
        for cx, cy, cw, ch in meta["clips"]:
            left, top = max(left, cx), max(top, cy)
            right, bottom = min(right, cx + max(cw, 0.0)), min(bottom, cy + max(ch, 0.0))
        if min(y + h, bottom) - max(y, top) < 0.5 * h or right - left < 2.0:
            continue  # scrolled out of sight, or in a closed fold
        # a slider draws its value in two parts, one on the filled side: together they are whole
        seen.setdefault((kind, text, box), []).append((max(x, left), min(x + w, right)))
    for (kind, text, box), parts in seen.items():
        shown, end = 0.0, float("-inf")
        for start, stop in sorted(parts):
            shown += max(stop - max(start, end), 0.0)
            end = max(end, stop)
        hidden = box[2] - shown
        if hidden > 0.75 * box[2] / len(text.strip()):  # a letter, not the edge of one
            lost.append((kind, f"{text!r} cut by {hidden:.0f} px", box))
    return list(dict.fromkeys(lost))


def clipped(driver, sizes=SIZES) -> list[str]:
    """The texts of *driver*'s window that cannot be read whole, in each of *sizes*."""
    found: list[str] = []
    before = driver.size
    driver.hover((-1, -1))
    try:
        for size in sizes:
            driver.draw(size=size)
            found += [
                f"{size[0]}x{size[1]}: {kind}: {text} at {box}"
                for kind, text, box in lost_texts(driver.app, size)
            ]
    finally:
        driver.draw(size=before)
    return found
