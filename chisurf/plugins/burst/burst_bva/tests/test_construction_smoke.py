"""Construction smoke test for the native BVA app: it builds and draws an empty frame."""

from __future__ import annotations


def test_app_constructs_and_draws_empty() -> None:
    """The emtk app builds with no data and paints one frame."""
    from emtk.testing import RecordingPainter

    from chisurf.plugins.burst.burst_bva.gui.app import create_app

    app = create_app()
    try:
        painter = RecordingPainter()
        app.draw(painter, 0, 0, 1000, 700)
        assert painter.strings
    finally:
        app.close()
