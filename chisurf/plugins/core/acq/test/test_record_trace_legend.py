"""A click on a trace's legend entry hides the whole curve: its fill and its outline.

The trace draws each stream as a shaded area plus a stairs outline. The outline was a separate,
unlabelled item ("##DD"), which a legend click could not reach: only the fill went away.
"""

from __future__ import annotations

import emtk
import numpy as np
from emtk import implot
from emtk.implot_internal import pools
from emtk.testing import RecordingPainter

from chisurf.plugins.core.acq.gui.record_app import _plot_mirrored_trace

GREEN, RED = (0.0, 1.0, 0.0, 1.0), (1.0, 0.0, 0.0, 1.0)
TRACE = {
    "t": np.arange(40.0),
    "bin_s": 1.0,
    "streams": [
        {
            "name": "DD",
            "counts": np.arange(40) % 7,
            "sign": 1,
            "colour": GREEN,
            "run_mean_per_bin": 3.0,
        },
        {
            "name": "AA",
            "counts": np.arange(40) % 5,
            "sign": -1,
            "colour": RED,
            "run_mean_per_bin": 2.0,
        },
    ],
}


def _frame(storage, then=None):
    painter = RecordingPainter()
    with emtk.frame(painter, (0, 0, 640, 320), io=emtk.IO(), storage=storage):
        emtk.begin("w")
        _plot_mirrored_trace(TRACE, (600, 260), fill=True)
        emtk.end()
        if then is not None:
            then()
    return painter


def _entries(label):
    return [
        it
        for plot in pools()["plots"].values()
        for it in plot.items.by_id.values()
        if it.label == label
    ]


def _drawn(painter, rgb, part):
    """The fill's triangles or the outline's rects (stairs draw as thin rectangles) of *rgb*."""
    shapes = painter.triangles if part == "fill" else painter.fills
    return [s for s in shapes if tuple(s[-1][:3]) == rgb]


def test_hiding_a_stream_in_the_legend_hides_its_fill_and_its_line():
    storage = {}
    try:
        legend = []
        shown = _frame(storage, lambda: legend.extend(_entries("DD")))
        for rgb in ((0, 255, 0), (255, 0, 0)):
            assert _drawn(shown, rgb, "fill") and _drawn(shown, rgb, "line")
        assert len(legend) == 1, "one legend entry for the fill and the outline"
        legend[0].show = False  # what the click on the entry does
        hidden = _frame(storage)
        assert not _drawn(hidden, (0, 255, 0), "fill")
        assert not _drawn(hidden, (0, 255, 0), "line"), "the outline must go with the fill"
        assert _drawn(hidden, (255, 0, 0), "fill") and _drawn(hidden, (255, 0, 0), "line")
    finally:
        implot._cur.plot = None
