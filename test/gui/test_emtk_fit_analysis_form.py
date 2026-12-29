"""The Analysis tab of the fit Info page.

One form in the *Plot settings* dock: an editable list of samples, two fields of one line and
two editors of several lines. What is typed goes into the fit's metadata.
"""

from __future__ import annotations

import importlib.util

import numpy as np
import pytest

HAVE_EMTK = importlib.util.find_spec("emtk") is not None

pytestmark = pytest.mark.skipif(not HAVE_EMTK, reason="emtk not importable")


@pytest.fixture()
def info():
    """A FitInfo over a minimal fit, the same recipe the info-view test uses."""
    import chisurf.core.data
    import chisurf.core.models.parse
    from chisurf.core.fitting.fit import Fit
    from chisurf.emtk.fit_pages.pages.fitinfo import FitInfo

    x = np.linspace(0.0, 5.0, 32)
    fit = Fit(
        model_class=chisurf.core.models.parse.ParseModel,
        data=chisurf.core.data.DataCurve(x=x, y=x**2, ey=np.ones_like(x)),
    )
    yield FitInfo(fit)


def test_analysis_tab_is_an_emtk_form(info):
    from chisurf.emtk.fit_pages.pages.emtk_analysis_form import EmtkAnalysisForm

    assert isinstance(info.analysis_form, EmtkAnalysisForm)
    assert "analysis_form" in info.settings_form.custom
    assert info.tabs.titles[0] == "Analysis"


def test_sample_typing_updates_the_uuid_line(info):
    info.sample_type("S3")
    assert info.analysis_form.uuid_text, "a new sample id gets a UUID"
    assert info.method_value() == "ParseModel", "the model hint prefills"
    info.method_type("mfm")
    assert info.method_value() == "mfm"
    info.sample_details_type("20 mM Tris")
    info.condition_details_type("pH=7.4; T=293.15 K")
    assert info.sample_details_value() == "20 mM Tris"
    assert info.condition_details_value() == "pH=7.4; T=293.15 K"


def test_picking_a_known_sample_from_the_list(info):
    info._populate_sample_combo()
    info.sample_pick(0) if info.sample_count() else None
    # No database here, so the list is empty and nothing may blow up.
    assert info.sample_value() in ("", info.analysis_id)
