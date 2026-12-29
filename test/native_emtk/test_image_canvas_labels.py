"""Shared image canvases must identify the map and its displayed unit."""

import numpy as np
from emtk import im
from emtk.testing import RecordingPainter

from chisurf.emtk.image_canvas import ImageCanvas


def test_scalar_map_legend_uses_the_analysis_label_and_unit():
    painter = RecordingPainter()
    canvas = ImageCanvas("mean_micro_time", image_label="Mean micro-time", image_unit="ns")
    with im.frame(painter, (0, 0, 800, 600)):
        canvas.draw(np.arange(9, dtype=float).reshape(3, 3))
    assert "Mean micro-time (ns)" in painter.strings
    assert "Colormap" in painter.strings


def test_existing_canvas_label_remains_intensity_by_default():
    from chisurf.core.roi import EllipseROI

    alone = RecordingPainter()
    with im.frame(alone, (0, 0, 800, 600)):
        ImageCanvas("intensity").draw(np.ones((3, 3)))
    assert "Intensity" not in alone.strings  # an image alone has no legend over its corner

    marked = RecordingPainter()
    with im.frame(marked, (0, 0, 800, 600)):
        ImageCanvas("intensity").draw(
            np.ones((64, 64)), found=[EllipseROI(cy=20.0, cx=30.0, ry=3.0, rx=3.0)]
        )
    assert "Intensity" in marked.strings


def test_the_outlines_of_all_regions_are_one_row_of_the_legend():
    """One row for each of the hundreds of spots covered the image."""
    from chisurf.core.roi import EllipseROI

    found = [EllipseROI(cy=10.0 + 8 * i, cx=30.0, ry=3.0, rx=3.0) for i in range(5)]
    painter = RecordingPainter()
    with im.frame(painter, (0, 0, 800, 600)):
        ImageCanvas("spots").draw(np.ones((64, 64)), found=found)
    rows = [text for text in painter.strings if text.startswith("Found")]
    assert rows == ["Found (5)"]


def test_the_image_of_a_narrow_panel_ends_with_the_panel():
    """The two halves of the Resolution step, 134 px wide each: the image ran out of its panel."""
    canvas = ImageCanvas("half")
    for _ in range(3):
        with im.frame(RecordingPainter(), (0, 0, 134, 500)):
            canvas.draw(np.ones((32, 32)))
    assert canvas.rect[0] + canvas.rect[2] <= 134


def test_shared_canvas_translates_axis_and_map_labels_in_all_six_locales():
    from emtk import i18n as toolkit_i18n

    from chisurf.emtk.i18n import install, set_locale

    expected = {
        "en": "Mean micro-time (ns)",
        "de": "Mittlere Mikrozeit (ns)",
        "fr": "Microtemps moyen (ns)",
        "es": "Microtiempo medio (ns)",
        "pt": "Microtempo médio (ns)",
        "ru": "Среднее микровремя (ns)",
    }
    previous = toolkit_i18n.get_locale()
    try:
        install("en")
        for locale, label in expected.items():
            set_locale(locale)
            painter = RecordingPainter()
            with im.frame(painter, (0, 0, 800, 600)):
                ImageCanvas("mean_micro_time", image_label="Mean micro-time", image_unit="ns").draw(
                    np.ones((3, 3))
                )
            assert label in painter.strings
    finally:
        set_locale(previous)
