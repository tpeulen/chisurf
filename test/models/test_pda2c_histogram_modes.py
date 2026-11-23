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


def test_anisotropy_spec_offers_polarization_and_anisotropy():
    """The anisotropy model's combo lists P and r beside the raw fraction."""
    spec = json.load(open(os.path.join(_DIR, "anisotropy.view.json")))
    plot = next(p for p in spec["plots"] if p["key"] == "distribution")
    axes = {
        m["accessor_kwargs"]["kw_hist"]["histogram"]
        for m in plot["options"]["distribution_options"].values()
    }
    assert {"P", "r"} <= axes


def test_polarization_axes_invert_the_kalinin_mapping():
    """r from the counts equals the r that produced p_parallel (G, l1, l2 included)."""
    from types import SimpleNamespace as NS

    from chisurf.core.models.pda2c.anisotropy import anisotropy_to_p_parallel
    from chisurf.core.models.pda2c.common import build_pda_histogram_function

    G, l1, l2, r0 = 1.3, 0.02, 0.03, 0.25
    model = NS(nuisance=NS(G=NS(value=G), l1=NS(value=l1), l2=NS(value=l2)))
    p = anisotropy_to_p_parallel(r0, G, l1, l2)
    par, perp = 1e6 * p, 1e6 * (1.0 - p)
    assert build_pda_histogram_function(model, "r")(par, perp) == pytest.approx(r0, abs=1e-6)
    pol = build_pda_histogram_function(model, "P")(par, perp)
    assert -1.0 <= pol <= 1.0


def test_fit_axis_switch_of_the_anisotropy_model_offers_p_and_r():
    """The fit-axis choice switches between fraction/ratio and P/r, and the state accepts them."""
    from chisurf.core.models.pda2c.common import PDA_AXES, Pda2cFitSettings

    spec = json.load(open(os.path.join(_DIR, "anisotropy.view.json")))

    def find(x):
        if isinstance(x, dict):
            if x.get("attr") == "axis" and x.get("target") == "fit_settings":
                yield x
            for v in x.values():
                yield from find(v)
        elif isinstance(x, list):
            for v in x:
                yield from find(v)

    (axis,) = list(find(spec))
    assert {"P", "r"} <= set(axis["options"]) <= set(PDA_AXES)
    s = Pda2cFitSettings(axis="r")
    assert (s.x_min, s.x_max) == (-0.4, 0.4)


def test_nuisance_tables_separate_inputs_from_the_gamma_output():
    """Physical parameters are inputs; gamma is the derived outputs; nothing is listed twice."""
    from chisurf.core.models.pda2c.nusiance import Pda2cFretNuisance

    g = Pda2cFretNuisance()
    inputs = g.background_parameters() + g.physical_parameters()
    outputs = g.correction_outputs()
    assert [p.name for p in outputs] == ["alpha", "alpha_A", "gamma", "delta"]
    assert all(p.is_output for p in outputs)
    assert not any(p.is_output for p in inputs)
    names = [p.name for p in inputs + outputs]
    assert len(names) == len(set(names))
    assert {"QYD", "QYA", "gG", "gR", "ExDG", "ExAG", "cGD", "cGA", "cRD", "cRA"} <= set(names)


def test_the_photon_range_has_one_source_the_fit_settings():
    """The fit settings decide the photon range; no nuisance parameter competes with them."""
    from chisurf.core.models.pda2c.common import Pda2cFitSettings
    from chisurf.core.models.pda2c.nusiance import Pda2cFretNuisance

    meta = {"minimum_number_of_photons": 20, "maximum_number_of_photons": 200}
    s = Pda2cFitSettings(n_min=10, n_max=0)
    assert s.photon_range(meta) == (20, 200)  # never wider than the dataset
    s.n_min, s.n_max = 40, 120
    assert s.photon_range(meta) == (40, 120)
    s.n_max = 500
    assert s.photon_range(meta) == (40, 200)
    assert s.to_dict()["n_max"] == 500
    g = Pda2cFretNuisance()
    assert not hasattr(g, "nPh_min") and not hasattr(g, "nPh_max")
