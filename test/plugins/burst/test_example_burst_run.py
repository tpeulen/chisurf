"""The burst tools' shared example: a run of 60 bursts, and no row that is not one of them."""

import numpy as np
import pytest

pytest.importorskip("tttrlib")


def test_the_example_run_holds_its_sixty_bursts_and_no_empty_rows(tmp_path, monkeypatch):
    from chisurf.core.plugin import workspace_input
    from chisurf.core.project import analysis
    from chisurf.plugins.burst.burst_bva.core.computation import read_burst_analysis
    from chisurf.plugins.burst.example_data import burst_run

    taken = []

    class Dataset:
        unique_identifier = "example"

    def register(address, **_):
        taken.append(str(address))
        return Dataset()

    monkeypatch.setattr(workspace_input, "register_result", register)
    monkeypatch.setattr(analysis, "container_dir", lambda uid: tmp_path / "containers")
    burst_run(tmp_path / "demo")

    table, _streams = read_burst_analysis(taken[-1], "SPC-130")
    names = np.asarray(table["First File"]).astype(str)
    photons = np.asarray(table["Number of Photons (green)"]) + np.asarray(  # nomenclature: ok
        table["Number of Photons (red)"]  # nomenclature: ok
    )
    assert list(photons) == [120] * 60
    assert set(names) == {"m000.spc"}
