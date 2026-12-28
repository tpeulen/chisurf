"""A batch over the program's own session: real readers, a real fit, files on disk."""

from __future__ import annotations

import numpy as np
import pytest

import chisurf
from chisurf.core.api import ChiSurfAPI
from chisurf.core.data import DataCurve, ExperimentDataCurveGroup
from chisurf.core.experiments.bootstrap import ensure_experiments_registered
from chisurf.plugins.core.batch_analysis.gui.model import BatchModel
from chisurf.server.services.fits import fit_create
from chisurf.server.startup import session_state_from_live_chisurf


def _line(slope, points):
    x = np.linspace(1.0, 3.0, points)
    return x, 1.0 + slope * x


class _Session:
    """The process-global session, with the parameters set through its own facade."""

    def __init__(self):
        ensure_experiments_registered()
        self.state = session_state_from_live_chisurf()
        self.api = ChiSurfAPI(mode="local", state=self.state)

    def add(self, name, slope, points, experiment="TCSPC"):
        x, y = _line(slope, points)
        curve = DataCurve(x=x, y=y, ey=np.full(points, 0.05), name=name)
        group = ExperimentDataCurveGroup([curve], name=name)
        for item in (group, curve):
            item.experiment = chisurf.experiment[experiment]
        self.state.add_dataset(group)
        return group

    def get_fit_objects(self):
        return list(self.state.fits)

    def set_parameter_value(self, **kwargs):
        return self.api.set_parameter_value(**kwargs)

    def set_parameter_fixed(self, **kwargs):
        return self.api.set_parameter_fixed(**kwargs)


@pytest.fixture
def session():
    """The global session, empty for the test and handed back after it."""
    held = [list(chisurf.imported_datasets), list(chisurf.fits)]
    chisurf.imported_datasets[:], chisurf.fits[:] = [], []
    yield _Session()
    chisurf.imported_datasets[:], chisurf.fits[:] = held


def _slopes(results):
    return {r["Filename"]: r["Value"] for r in results.rows if r["Parameter"] == "a"}


def test_files_and_datasets_are_fitted_as_what_they_are(session, tmp_path, monkeypatch):
    from chisurf.plugins.core.batch_analysis.core import runner

    template, other = session.add("template", 2.0, 40), session.add("other", 5.0, 60)
    assert fit_create(session.state, dataset_index=0, model_name="Parse-Model")["ok"]
    fit = session.state.fits[0]
    fit.model.func = "c+a*x"
    fit.model.find_parameters()
    fit.fit_range = 0, 39
    session.api.run_fit(fit_index=0)
    before = (fit.data, fit.fit_range, runner.snapshot_parameters(fit), fit.chi2r)

    files = []
    for name, slope, points in (("one.txt", 3.0, 40), ("two.txt", 4.0, 80), ("short.txt", 6.0, 30)):
        files.append(str(tmp_path / name))
        np.savetxt(files[-1], np.column_stack(_line(slope, points)))
    (tmp_path / "empty.txt").write_text("nothing here\n", encoding="utf-8")
    files.insert(1, str(tmp_path / "empty.txt"))

    monkeypatch.setattr(BatchModel, "_fit_client", lambda self: session)
    model = BatchModel()
    assert [d.name for d in model.imported_datasets()] == ["template", "other"]
    items = runner.build_queue([template, other], files)
    results = runner.run_batch(0, items, fit_client=session)
    slopes = _slopes(results)
    assert list(results.failed) == [files[1]]
    truth = [2.0, 5.0, 3.0, 4.0, 6.0]
    for name, slope in zip(["template", "other", files[0], *files[2:]], truth):
        assert slopes[name] == pytest.approx(slope, rel=1e-2), name

    after = (fit.data, fit.fit_range, runner.snapshot_parameters(fit), fit.chi2r)
    assert after[0] is before[0] and after[1:3] == before[1:3]
    assert after[3] == pytest.approx(before[3], rel=1e-9)
    # The same batch gives the same numbers.
    again = _slopes(
        runner.run_batch(0, runner.build_queue([template, other], []), fit_client=session)
    )
    assert again == {name: slopes[name] for name in again}


def test_data_of_another_experiment_is_named_and_not_fitted(session):
    from chisurf.plugins.core.batch_analysis.core import runner

    template, curve = session.add("decay", 2.0, 40), session.add("curve", 5.0, 40, "FCS")
    assert fit_create(session.state, dataset_index=0, model_name="Parse-Model")["ok"]
    fit = session.state.fits[0]
    fit.model.func = "c+a*x"
    fit.model.find_parameters()
    fit.fit_range = 0, 39
    results = runner.run_batch(0, runner.build_queue([curve, template], []), fit_client=session)
    assert results.failed == {"curve": "it is FCS data, the template fits TCSPC data"}
    assert _slopes(results) == {"decay": pytest.approx(2.0, rel=1e-2)}


def test_the_global_dataset_is_not_offered(session):
    from chisurf.macros.core_data import restore_global_fit_dataset

    session.add("decay", 2.0, 40)
    restore_global_fit_dataset()
    assert len(chisurf.imported_datasets) == 2
    assert [d.name for d in BatchModel().imported_datasets()] == ["decay"]
