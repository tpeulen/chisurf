"""Can every text of a window be read, in the dark theme and in the light one?

The scan of the sources (``test/test_plot_colours.py``) judges the colours that are written down.
This one judges what is on the screen: each text is compared with the pixels it is drawn on, so a
label over an image, a table row in a chosen colour and a colour computed from data count too. The
click sweep calls it once per tool, after the clicks, when data, pages and results are open.
"""

from __future__ import annotations

import numpy as np

#: The contrast a text needs (WCAG 2 asks 3 of a large text and 4.5 of a small one), and a greyed one.
LEAST, LEAST_GREYED = 2.8, 1.7
THEMES = ("dark", "light")


def _luminance(rgb) -> np.ndarray:
    c = np.asarray(rgb, dtype=float)[..., :3] / 255.0
    c = np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return c @ np.array([0.2126, 0.7152, 0.0722])


def contrast_painter(width: int, height: int):
    """A pixel painter that notes ``(contrast, text, ink, ground, box)`` of every text it draws."""
    from emtk import style
    from emtk.painter import ALIGN_HCENTER, ALIGN_RIGHT
    from emtk.testing import PixelPainter

    class ContrastPainter(PixelPainter):
        def __init__(self) -> None:
            super().__init__(width, height, background=style.WINDOW_BG)  # as a host clears it
            self.found: list[tuple] = []

        def text(self, x, y, w, h, align, string, colour, *args, **kwargs) -> None:
            if string.strip() and "\n" not in string:
                self._judge(x, y, w, h, align, string, colour)
            super().text(x, y, w, h, align, string, colour, *args, **kwargs)

        def _judge(self, x, y, w, h, align, string, colour) -> None:
            wide, high = self.text_width(string), self.line_height()
            left = x
            if align & ALIGN_RIGHT:
                left = x + w - wide
            elif align & ALIGN_HCENTER:
                left = x + (w - wide) / 2
            top = y + (h - high) / 2
            cx, cy, cw, ch = self._clip()
            # Two pixels inside, so the frame of a field is not taken for its ground.
            x0, y0 = int(max(left + 1, cx, 0)), int(max(top + 2, cy, 0))
            x1 = int(min(left + wide - 1, cx + cw, self.width))
            y1 = int(min(top + high - 2, cy + ch, self.height))
            if x1 - x0 < 4 or y1 - y0 < 5:
                return  # cut off to nothing
            pixels = np.asarray(self.px).reshape(self.height, self.width, 4)[y0:y1, x0:x1]
            ground = pixels[..., :3].astype(float)
            alpha = (colour[3] if len(colour) > 3 else 255) / 255.0
            ink = np.asarray(colour[:3], dtype=float) * alpha + ground * (1.0 - alpha)
            a, b = _luminance(ink), _luminance(ground)
            ratio = (np.maximum(a, b) + 0.05) / (np.minimum(a, b) + 0.05)
            # The quarter that is read worst: a label may lie half on a curve, not on the image.
            self.found.append(
                (
                    float(np.percentile(ratio, 25)),
                    string,
                    tuple(int(v) for v in colour),
                    tuple(int(v) for v in np.median(ground, axis=(0, 1))),
                    (x0, y0, x1 - x0, y1 - y0),
                )
            )

    return ContrastPainter()


def unreadable(driver, themes=THEMES) -> list[str]:
    """The texts of the next frame of *driver*'s window that cannot be read, in each of *themes*."""
    from emtk import style, theme
    from emtk.im_core import Style

    before, lost = theme.current_theme(), []
    try:
        for name in themes:
            theme.apply_theme(name)
            driver.frame(3)
            painter = contrast_painter(*driver.size)
            driver.app.draw(painter, 0, 0, *driver.size)
            greyed = {tuple(c[:3]) for c in (style.TEXT_DISABLED, style.DIM)}
            faded = int(255 * Style.disabled_alpha)  # inside begin_disabled
            assert painter.found, f"the frame in the theme {name} contains no text"
            for ratio, text, ink, ground, box in painter.found:
                if ratio < (LEAST_GREYED if ink[:3] in greyed or ink[3:] == (faded,) else LEAST):
                    lost.append(f"{name}: {text[:50]!r} {ink} on {ground} at {box}: {ratio:.2f}")
    finally:
        theme.apply_theme(before or "dark")
        driver.frame(2)
    return lost
