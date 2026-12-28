"""What a fit hands out as its result: the parameters its model uses, not all it could have."""

from __future__ import annotations

import numpy as np
import pytest

from chisurf.core.fitting.fit import parameters_in_use
from chisurf.core.fluorescence.decay_fit_model import build_lifetime_fit


@pytest.fixture(scope="module")
def two_lifetimes():
    t = np.arange(512) * 0.1128
    irf = np.exp(-0.5 * ((t - 7.0) / 0.2) ** 2) * 1e4
    decay = np.convolve(irf, 0.3 * np.exp(-t / 1.0) + 0.7 * np.exp(-t / 4.0))[:512] / 1e3 + 2
    return build_lifetime_fit(
        np.random.default_rng(1).poisson(decay).astype(float),
        bin_width=0.1128,
        irf=irf,
        n_components=2,
        initial_lifetimes=[2.0, 4.5],
        start_bin=55,
        stop_bin=480,
    )


def test_a_component_the_model_does_not_have_is_no_result(two_lifetimes):
    model = two_lifetimes.model
    every = [p.name for p in model.parameters_all]
    used = [name for name, _ in parameters_in_use(model)]
    assert {"a2", "t2"} <= set(every)
    assert set(every) - set(used) == {"a2", "t2"}
    assert {"a0", "t0", "a1", "t1", "<tau>x", "<tau>F"} <= set(used)
    assert used == [name for name in every if name in used]


def test_the_batch_table_has_the_components_of_the_model(two_lifetimes):
    from chisurf.plugins.core.batch_analysis.core.runner import collect_rows

    names = [row["Parameter"] for row in collect_rows(two_lifetimes, 1, "a.ptu", "a")]
    assert names == [name for name, _ in parameters_in_use(two_lifetimes.model)]


def test_the_word_report_has_the_components_of_the_model(two_lifetimes, tmp_path):
    docx = pytest.importorskip("docx")
    from chisurf.core.fitting.fit_export import write_report

    path = write_report(two_lifetimes, tmp_path / "fit.docx")
    rows = [[cell.text for cell in row.cells] for row in docx.Document(str(path)).tables[0].rows]
    names = [row[0] for row in rows]
    assert "t1" in names and "<tau>x" in names
    assert "a2" not in names and "t2" not in names
