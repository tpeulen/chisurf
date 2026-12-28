"""Fits made and run the way the program does it, for tests.

The Fit button and ``Add fit`` call the services :func:`fit_create` and :func:`run_fit` and
work on a ``FitGroup``, also for one dataset. A ``Fit(...)`` built in a test takes another run
method, so a repair can pass there and never reach the user.
"""

from __future__ import annotations

import chisurf
from chisurf.core.api import ChiSurfAPI
from chisurf.core.data import DataCurve, ExperimentDataCurveGroup
from chisurf.core.experiments.bootstrap import ensure_experiments_registered
from chisurf.server.services.fits import fit_create
from chisurf.server.session import SessionState


class Program:
    """A session of its own: datasets in, fits by the names of the model menu."""

    def __init__(self) -> None:
        ensure_experiments_registered()
        self.state = SessionState()
        self.api = ChiSurfAPI(mode="local", state=self.state)

    def add(self, experiment: str, *curves: DataCurve) -> str:
        """The curves as one dataset (several: a group) of *experiment*; returns its uid."""
        exp = chisurf.experiment[experiment]
        group = ExperimentDataCurveGroup(list(curves), name=curves[0].name)
        for item in (group, *curves):
            item.experiment = exp
            item.data_reader = exp.readers[0]
        return self.add_read(group)

    def add_read(self, group) -> str:
        """What a reader returned, as a dataset; returns its uid."""
        self.state.add_dataset(group)
        return str(group.unique_identifier)

    def fit(self, dataset_uid: str, model_name: str) -> str:
        """``Add fit`` with the model of that name; returns the fit's uid."""
        uids = [str(d.unique_identifier) for d in self.state.datasets]
        created = fit_create(
            self.state, dataset_index=uids.index(dataset_uid), model_name=model_name
        )
        assert created.get("ok"), created
        return created["uid"]

    def run(self, fit_uid: str) -> dict:
        """The Fit button; returns the fit's information as every client gets it."""
        answer = self.api.run_fit(fit_uid=fit_uid)
        assert answer.get("ok"), answer
        return self.info(fit_uid)

    def info(self, fit_uid: str) -> dict:
        """What the program shows of the fit."""
        return self.api.get_fit_info(fit_uid=fit_uid)["fit"]

    def group(self, fit_uid: str):
        """The fit object of the session (a ``FitGroup``)."""
        return self.state.find_fit_by_uid(fit_uid)

    def model(self, fit_uid: str, member: int = 0):
        """The model of one member."""
        return self.group(fit_uid).grouped_fits[member].model

    def parameters(self, fit_uid: str, member: int = 0) -> dict:
        """The parameters of one member's model by name."""
        return {p.name: p for p in self.model(fit_uid, member).parameters_all}
