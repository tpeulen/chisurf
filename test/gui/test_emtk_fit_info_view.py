"""The fit Info page: its report, its metadata tables and its mmCIF preview.

The fit window's surface draws the report, the *Plot settings* dock the preview.
"""

from __future__ import annotations

import importlib.util

import numpy as np
import pytest

from chisurf.emtk.fit_pages.pages.emtk_text_view import EmtkTextView

HAVE_EMTK = importlib.util.find_spec("emtk") is not None


@pytest.fixture()
def plain_fit():
    """A minimal single fit, the same recipe test_mfd_surface uses."""
    import chisurf.core.data
    import chisurf.core.models.parse
    from chisurf.core.fitting.fit import Fit

    x = np.linspace(0.0, 5.0, 32)
    return Fit(
        model_class=chisurf.core.models.parse.ParseModel,
        data=chisurf.core.data.DataCurve(x=x, y=x**2, ey=np.ones_like(x)),
    )


def test_text_view_round_trips_text():
    view = EmtkTextView()
    view.set_text("chi2r=1.02\nrange=5..90")
    assert view.text == "chi2r=1.02\nrange=5..90"
    view.set_text("replaced")
    assert view.text == "replaced"


@pytest.mark.skipif(not HAVE_EMTK, reason="emtk not importable")
def test_text_view_draws_with_emtk():
    """The view is emtk's read-only TextEditor."""
    from emtk.widgets.text_editor import TextEditor

    view = EmtkTextView()
    view.set_text("drawn by emtk")
    assert isinstance(view.editor, TextEditor)
    assert view.editor.config.read_only is True
    asked = []
    view.set_refresh_target(lambda: asked.append(1))
    view.set_text("again")
    assert asked, "a new text must ask for a frame"


@pytest.mark.skipif(not HAVE_EMTK, reason="emtk not importable")
def test_the_info_page_is_no_widget_and_draws_its_report(plain_fit):
    """The page body is the report editor."""
    from chisurf.emtk.fit_pages.pages.emtk_page import page_body
    from chisurf.emtk.fit_pages.pages.fitinfo import FitInfo

    info = FitInfo(plain_fit)
    body = page_body(info)
    assert body.control is info.textedit.editor and body.missing == []
    assert info.textedit in body.refreshables


@pytest.mark.skipif(not HAVE_EMTK, reason="emtk not importable")
def test_fit_info_report_is_drawn_by_emtk(plain_fit):
    """The Info page's report is an emtk text view."""
    from chisurf.emtk.fit_pages.pages.fitinfo import FitInfo

    info = FitInfo(plain_fit)
    assert isinstance(info.textedit, EmtkTextView)
    info.update()
    text = info.textedit.text
    assert str(plain_fit) in text


@pytest.mark.skipif(not HAVE_EMTK, reason="emtk not importable")
def test_cif_preview_is_drawn_by_emtk(plain_fit):
    """The Export tab's mmCIF preview is an emtk view too."""
    from chisurf.emtk.fit_pages.pages.fitinfo import FitInfo

    info = FitInfo(plain_fit)
    assert isinstance(info.cif_preview, EmtkTextView)
    info._update_cif_preview(full=False)
    assert isinstance(info.cif_preview.text, str)


def test_the_report_names_the_analysis(plain_fit):
    """The report has its *Analysis* part."""
    from chisurf.emtk.fit_pages.pages.fitinfo import FitInfo

    info = FitInfo(plain_fit)
    info.update()
    text = info.textedit.text
    assert isinstance(text, str)
    assert "--- Analysis:" in text


@pytest.mark.skipif(not HAVE_EMTK, reason="emtk not importable")
def test_metadata_rows_write_through_and_keep_the_picked_row(plain_fit):
    """A typed value and a catalogue key reach the fit; the reload keeps the pick."""
    from chisurf.emtk.fit_pages.pages.fitinfo import FitInfo

    plain_fit.flr_metadata = {"pH": "7.4"}
    info = FitInfo(plain_fit)
    rows = info.metadata_editor
    rows.add_row()
    picked = rows.selected_row
    rows.detail_key = "_flr_sample.details"
    assert rows.selected_row == picked, "the page's reload must not drop the picked row"
    rows.edited(rows._selected(), "value", "20 mM Tris")
    assert plain_fit.flr_metadata == {"pH": "7.4", "_flr_sample.details": "20 mM Tris"}
    rows.delete_row()
    assert plain_fit.flr_metadata == {"pH": "7.4"}


@pytest.mark.skipif(not HAVE_EMTK, reason="emtk not importable")
def test_dropped_files_become_external_references(plain_fit):
    from chisurf.emtk.fit_pages.pages.fitinfo import FitInfo

    info = FitInfo(plain_fit)
    info.on_paths_dropped(["/data/run1.ptu", "/data/irf.csv"])
    assert info.TABS[info.tabs.current] == "External data"
    streams = [(s["file_path"], s["file_format"]) for s in plain_fit.flr_photon_streams]
    assert streams == [("/data/run1.ptu", "ptu"), ("/data/irf.csv", "csv")]
