"""The reduced chi2 a run reports counts the points that are fitted, not those left out."""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("IMP.bff")

from chisurf.server.services.fits import fit_mask_set
from test.pipelines.curves import decay, lifetime_fit
from test.pipelines.program import Program


def _run(excluded):
    program = Program()
    uid = lifetime_fit(program, decay(1e6, 0, (1.0, 4.0), background=5.0))
    assert program.api.set_fit_range(20, 300, fit_uid=uid)["ok"]
    if excluded is not None:
        member = program.group(uid).grouped_fits[0]
        mask = np.array(member.mask, dtype=float)
        mask[excluded] = 0.0
        assert fit_mask_set(program.state, mask.tolist(), fit_uid=uid)["ok"]
    info = program.run(uid)
    member = program.group(uid).grouped_fits[0]
    chi2 = float(np.sum(member.get_wres() ** 2))
    return info, chi2


@pytest.mark.parametrize("excluded, used", [(None, 280), (slice(100, 200), 180)])
def test_the_run_reports_the_chi2r_of_the_points_it_used(excluded, used):
    """With 100 of 280 points left out it read 0.52 instead of 0.82."""
    info, chi2 = _run(excluded)
    assert info["n_points"] == used
    assert info["chi2r"] == pytest.approx(info["chi2r_current"], rel=1e-9)
    assert info["chi2r"] == pytest.approx(chi2 / (used - info["n_free"] - 1), rel=1e-6)
