"""A result never hides that photons are missing from it, and raw photons never pass for filtered ones."""

from __future__ import annotations

from pathlib import Path

import pytest

from ..correlator_model import CorrelatorSettingsModel
from ..filter_model import FilterSettingsModel
from ..workflow import FcsWorkflow
from .streams import poisson_spc


@pytest.fixture
def files(tmp_path):
    good = poisson_spc(tmp_path, "good.spc", duration_s=0.2)
    bad = tmp_path / "bad.spc"
    bad.write_bytes(b"no photons in here" * 7)
    return [str(good), str(bad)]


def _correlate(flow, filter_model=None):
    model = CorrelatorSettingsModel()
    model.n_splits, model.n_casc = 1, 8
    flow.apply_to_correlator(model, filter_model)
    return model, model.correlate_data()


def test_a_file_without_photons_is_named_and_not_recorded(files):
    flow = FcsWorkflow()
    flow.set_files(files, use_filter=False, use_merger=True)
    model, message = _correlate(flow)
    assert len(model._correlations) == 1
    assert "Left out 1 file(s)" in message and "bad.spc" in message and "container type" in message
    assert [Path(e["path"]).name for e in model._provenance["inputs"]] == ["good.spc"]


def test_a_filter_that_keeps_nothing_leaves_nothing_to_correlate(files):
    flow = FcsWorkflow()
    flow.set_files(files[:1], use_filter=True, use_merger=True)
    filt = FilterSettingsModel()
    filt.channel_numbers = "7"
    model, message = _correlate(flow, filt)
    assert model._correlations == [] and model._tttr is None
    assert "the photon filter keeps no photon of it" in message


def test_the_filter_works_on_the_files_chosen_now(files, tmp_path):
    """Its step need not be opened again after the files changed."""
    other = str(poisson_spc(tmp_path, "other.spc", duration_s=0.1, seed=8))
    flow, filt = FcsWorkflow(), FilterSettingsModel()
    flow.set_files(files[:1], use_filter=True, use_merger=True)
    first, _ = _correlate(flow, filt)
    flow.set_files([other], use_filter=True, use_merger=True)
    second, message = _correlate(flow, filt)
    assert [e["path"] for e in second._provenance["inputs"]] == [other]
    assert 0 < len(second._tttr) < len(first._tttr)
    assert "Left out" not in message
