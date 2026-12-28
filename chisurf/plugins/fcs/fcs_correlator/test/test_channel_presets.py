"""A channel pair of the FCS channel preset editor sets the whole correlator."""

from __future__ import annotations

from chisurf.plugins.fcs.fcs_channel_preset.gui.view_model import FCSChannelViewModel
from chisurf.plugins.fcs.fcs_correlator.correlator_model import CorrelatorSettingsModel

DETECTORS = {
    "green": {"chs": [0, 8], "micro_time_ranges": [[0, 2000]]},
    "all": {"chs": [0, 8], "micro_time_ranges": []},
}


def _model(*pairs) -> CorrelatorSettingsModel:
    model = CorrelatorSettingsModel()
    model._fcs_presets = [FCSChannelViewModel._normalize_pair(p) for p in pairs]
    model._fcs_preset_detectors = DETECTORS
    model._fcs_preset_corr = {"n_bins": 4, "n_casc": 20}
    return model


def test_the_settings_of_a_pair_are_used():
    model = _model(
        {"channel_a": "green", "channel_b": "green", "n_bins": 9, "n_casc": 13, "make_fine": True}
    )
    assert model.apply_preset(1)
    assert (model.n_bins, model.n_casc, model.make_fine) == (9, 13, True)


def test_a_blank_setting_is_the_one_of_the_setup():
    model = _model({"channel_a": "green", "channel_b": "green", "n_bins": "", "n_casc": None})
    assert model.apply_preset(1)
    assert (model.n_bins, model.n_casc) == (4, 20)


def test_a_channel_without_a_window_clears_the_window_of_the_last_preset():
    model = _model(
        {"channel_a": "green", "channel_b": "green"}, {"channel_a": "all", "channel_b": "all"}
    )
    model.apply_preset(1)
    assert model.microtime_range_a == "0:2000"
    model.apply_preset(2)
    assert model.microtime_range_a == model.microtime_range_b == ""
