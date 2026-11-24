"""Chunking must retain all selected photons, including the final remainder."""

from chisurf.plugins.fcs.fcs_correlator.correlator_model import CorrelatorSettingsModel


def test_correlation_chunks_partition_all_photons():
    model = CorrelatorSettingsModel()
    photons = list(range(11))
    for splits in (1, 2, 3, 11, 15):
        chunks = model._split_array(photons, splits)
        assert len(chunks) == splits
        assert [photon for chunk in chunks for photon in chunk] == photons
        assert max(map(len, chunks)) - min(map(len, chunks)) <= 1


def test_selected_bursts_without_windows_refuse_uncorrected_fcs():
    model = CorrelatorSettingsModel()
    model._tttr = [1, 2, 3]
    model._correlations = [{"x": [1], "y": [42]}]
    model._provenance = {"old": True}
    model._photon_record = {"burst_selection": {"bounds": "inclusive"}}
    model._selected_tick_windows = None
    message = model.correlate_data()
    assert "Burstwise" in message
    assert model._correlations == []
    assert model._provenance is None
