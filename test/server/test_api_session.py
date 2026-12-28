"""``ChiSurfAPI(state=...)`` works on the session it is given.

Running a fit, editing a parameter and asking for a posterior looked in the
process-global session instead: "fit not found", or another session's fit.
"""

from __future__ import annotations

import numpy as np

from chisurf.core.api import ChiSurfAPI
from chisurf.server.session import SessionState


def test_the_calls_of_a_facade_answer_from_its_own_session():
    from test.fitting.test_result_marks import _fit

    fit = _fit()
    uid = str(fit.unique_identifier)
    api = ChiSurfAPI(mode="local", state=SessionState(fits=[fit]))
    assert api.run_fit(fit_uid=uid)["ok"]
    assert api.get_fit_info(fit_uid=uid)["ok"]
    assert [row["uid"] for row in api.list_fits(statistics=True)] == [uid]
    assert api.set_parameter_value("a", 1.5, fit_uid=uid)["ok"]
    assert fit.model.parameters_all_dict["a"].value == 1.5
    assert api.fit_update(fit_uid=uid)["ok"]
    assert np.isfinite(api.list_fits(statistics=True)[0]["chi2r_current"])
    other = ChiSurfAPI(mode="local", state=SessionState())
    assert not other.run_fit(fit_uid=uid)["ok"] and not other.run_fit(fit_index=0)["ok"]
