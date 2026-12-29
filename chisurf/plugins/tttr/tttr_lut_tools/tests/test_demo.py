"""The LUT tools demonstration stream drives the real plugin layer with known answers.

The photons of the example come at random times on two detectors, and the bins of its converter have
known widths, so every assertion below is a property the generator put there on purpose.
"""

from __future__ import annotations

import numpy as np
import pytest

from chisurf.plugins.tttr.tttr_lut_tools.api.compute import compute_lut_from_files
from chisurf.plugins.tttr.tttr_lut_tools.api.io import load_microtimes
from chisurf.plugins.tttr.tttr_lut_tools.demo import DEMO, bin_widths, make_demo


@pytest.fixture(scope="module", params=[0, 1])
def example(request, tmp_path_factory):
    """One detector of the example: its number, its micro times and its LUT."""
    path = make_demo(tmp_path_factory.mktemp("lut-demo"))
    channel = request.param
    return (
        channel,
        load_microtimes([str(path)], channel=channel),
        compute_lut_from_files([str(path)], channel=channel),
    )


def test_the_lut_spans_all_bins_and_is_monotonic(example):
    """The fractional LUT rises to the full scale without going backwards."""
    _, _, lut = example
    fract = np.asarray(lut["NTAC_fract"], dtype=float)
    assert fract.size == lut["n_bins"] == DEMO["n_micro"]
    assert np.all(np.diff(fract) >= -1e-9)
    assert fract[-1] == pytest.approx(DEMO["n_micro"])


def test_the_flat_region_is_the_whole_range_of_the_converter(example):
    """Constant light: the plateau goes from the first to the last bin that counts."""
    _, micro, lut = example
    assert len(micro) == pytest.approx(DEMO["photons"] / 2, rel=0.01)
    assert lut["linear_start"] == pytest.approx(DEMO["first_bin"], abs=40)
    assert lut["linear_stop"] == pytest.approx(DEMO["last_bin"], abs=40)


def test_the_lut_finds_the_true_bin_widths(example):
    """The widths of the LUT are the ones the example was made with."""
    channel, _, lut = example
    true = bin_widths()[channel]
    lit = true > DEMO["outer_width"]
    found = np.asarray(lut["w"], dtype=float)
    assert found[~lit].mean() == pytest.approx(DEMO["outer_width"], rel=0.15)
    difference = found[lit] / found[lit].mean() - true[lit] / true[lit].mean()
    noise = np.sqrt(lit.sum() * 2 / DEMO["photons"])
    assert difference.std() == pytest.approx(noise, rel=0.15)
    assert true[lit].std() > 1.5 * noise
