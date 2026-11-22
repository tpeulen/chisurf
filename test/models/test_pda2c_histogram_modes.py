"""Every 2-channel PDA view spec offers the same histogram axes."""

import glob
import json
import os

import pytest

_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "chisurf", "core", "models", "pda2c")
_FULL = {"S1/(S0+S1)", "E", "S0/S1", "R"}
_SPECS = [
    f
    for f in sorted(glob.glob(os.path.join(_DIR, "*.view.json")))
    if not f.endswith("anisotropy.view.json")
]


@pytest.mark.parametrize("path", _SPECS, ids=os.path.basename)
def test_view_spec_offers_every_histogram_axis(path):
    """The combo lists proximity ratio, E, S0/S1 and R for each model."""
    spec = json.load(open(path))
    plot = next(p for p in spec["plots"] if p["key"] == "distribution")
    modes = plot["options"]["distribution_options"]
    axes = {
        m["accessor_kwargs"]["kw_hist"]["histogram"]
        for m in modes.values()
        if "kw_hist" in m.get("accessor_kwargs", {})
    }
    assert _FULL <= axes
