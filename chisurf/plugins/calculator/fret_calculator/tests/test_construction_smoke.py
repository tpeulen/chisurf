"""Construction smoke test for the FRET Calculator (native emtk app).

Builds the real app headlessly to catch import / side-effect-on-init regressions. The dropped-path
message is tested on the native app
(``test_a_file_dropped_on_the_host_reaches_the_app_and_says_the_calculator_has_no_file_input``).
"""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def hermetic(tmp_path, monkeypatch):
    monkeypatch.setenv("CHISURF_SETTINGS_DIR", str(tmp_path / "settings"))
    monkeypatch.setenv("MMFDB_SETTINGS_DIR", str(tmp_path / "mmfdb"))
    monkeypatch.setenv("MMFDB_DATABASE_PATH", str(tmp_path / "mmfdb.sqlite"))


def test_the_app_constructs_with_two_tabs_and_computed_defaults() -> None:
    """Two calculator tabs; the hetero one carries the donor lifetime in ns and a real efficiency."""
    from chisurf.plugins.calculator.fret_calculator.gui.app import make_app

    app = make_app(restore=False)
    hetero, homo = app.model.hetero, app.model.homo
    assert hetero.tau0 == 4.0
    assert 0.0 < hetero.E < 1.0
    assert homo.k_homo > 0.0
