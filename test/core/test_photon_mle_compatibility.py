"""An older tttrlib must not silently run the non-equivalent photon scorer."""

import sys
from types import SimpleNamespace

import pytest

from chisurf.core.fluorescence.burst import fused_pipeline


def test_photon_mle_requires_fit23_compatibility(monkeypatch):
    monkeypatch.setenv(fused_pipeline.PHOTON_MLE_ENV, "1")

    class OldPipeline:
        photon_mle = object()

    monkeypatch.setitem(
        sys.modules, "tttrlib", SimpleNamespace(PhotonMLE=object(), BurstPipeline=OldPipeline)
    )
    assert not fused_pipeline.photon_mle_enabled()

    class CompatiblePipeline(OldPipeline):
        photon_mle_fit23_compatible = object()

    monkeypatch.setitem(
        sys.modules,
        "tttrlib",
        SimpleNamespace(PhotonMLE=object(), BurstPipeline=CompatiblePipeline),
    )
    assert fused_pipeline.photon_mle_enabled()


def test_photon_model_uses_global_fit_and_rejects_other_objectives():
    entry = {"setup": [0.08, 10.24, 1.0, 0.0, 0.0, -1.0, 0.0, 0.0], "link": [0, 0, -1, 0]}
    cfg = fused_pipeline._photon_mle_config(entry, [0, 1], 10.24, 1, None)
    assert cfg["fit_mode"] == "photon" and cfg["convolution_mode"] == "fit23"
    assert "background_count_prior" not in cfg
    for slot in (6, 7):
        unsupported = dict(entry, setup=list(entry["setup"]))
        unsupported["setup"][slot] = 1
        with pytest.raises(ValueError):
            fused_pipeline._photon_mle_config(unsupported, [0, 1], 10.24, 1, None)
    # soft BIFL with a background rate is PhotonMLE's background count prior
    bifl = dict(entry, setup=list(entry["setup"]))
    bifl["setup"][6] = 1
    cfg = fused_pipeline._photon_mle_config(bifl, [0, 1], 10.24, 1, 2.5)
    assert cfg["setup"][6] == 0 and cfg["background_count_prior"] is True
    assert cfg["background_rate_khz"] == 2.5


def test_one_detection_channel_fixes_anisotropy():
    entry = {
        "setup": [0.08, 10.24, 1.0, 0.0, 0.0, -1.0, 0.0, 0.0],
        "link": [0, 0, 0, 0],
        "polarization_resolved": False,
        "sb": 4,
        "eb": 40,
        "vh_sb": 0,
        "vh_eb": 0,
        "shift": 3,
    }
    cfg = fused_pipeline._photon_mle_config(entry, [0], 10.24, 1, None)
    assert cfg["polarization_resolved"] is False
    assert cfg["rho_mode"] == "fixed"
    assert cfg["mirror"] is True and cfg["shift"] == 0
    assert cfg["vh_sb"] == 4 and cfg["vh_eb"] == 40
