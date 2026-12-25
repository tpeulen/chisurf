"""The FRET distance axis belongs in Settings and applies after saving."""

import numpy as np

from chisurf.plugins.core.setup.gui.model import PANELS, resolve_factory


def test_rda_axis_panel_is_available_from_settings(monkeypatch):
    from chisurf.core.settings import settings_utils

    panel = next(panel for panel in PANELS if panel.key == "fret_rda")
    app = resolve_factory(panel)()
    calls = []
    monkeypatch.setattr(
        settings_utils,
        "apply_fret_rda_axis",
        lambda *args: calls.append(args) or np.array([1.0, 5.0]),
    )
    app.model.on_saved = lambda: calls.append("fits refreshed")
    app.model.save_axis()
    assert app.model.saved is True
    assert calls[-1] == "fits refreshed"
    app.close()
