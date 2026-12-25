"""A guide step that says "pick your data in the Input section" is done by picking it.

The step greys out *Next* until the tool tells its guide that the Input list was used. A tool that
took the row but said nothing left the user stuck there, with the data already loaded.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from chisurf.emtk.plugins import load_plugin, manifests

ROWS = "workspace_input_rows"
PLUGINS = Path(__file__).resolve().parents[2] / "chisurf" / "plugins"


def _step(steps):
    """The number of the step that awaits a pick in the Input list, or None."""
    for index, step in enumerate(steps):
        if step.get("await") and ROWS in json.dumps(step.get("target")):
            return index
    return None


def _awaiting():
    """Ids of the tools whose guide has such a step."""
    folders = {}
    for path in PLUGINS.rglob("manifest.json"):
        folders[json.loads(path.read_text(encoding="utf-8")).get("id")] = path.parent
    found = []
    for plugin_id in manifests():
        for guide in folders.get(plugin_id, PLUGINS / "none").rglob("*guide*.json"):
            data = json.loads(guide.read_text(encoding="utf-8"))
            steps = data if isinstance(data, list) else data.get("steps", [])
            if isinstance(steps, list) and _step(steps) is not None:
                found.append(plugin_id)
                break
    return sorted(set(found))


@pytest.mark.parametrize("plugin_id", _awaiting())
def test_picking_a_row_completes_the_step(plugin_id, tmp_path):
    from emtk.testing import Driver

    from chisurf.core.api import dataset_container
    from test.e2e import test_click_all_plugins as sweep

    held = dataset_container()
    before, folder = list(held), os.getcwd()
    held[:] = []
    app = None
    try:
        result: dict = {}
        sweep.seed_workspace(plugin_id, tmp_path, result)
        assert result.get("workspace") and "workspace_error" not in result, result
        app = load_plugin(plugin_id, persist=False)
        driver = Driver(app, (1100, 720))
        driver.frame(4)
        tour = sweep.tour_for(app)
        tour.start()
        tour.step_idx = _step(tour.steps)
        driver.frame(3)
        if not tour.awaiting:
            pytest.skip("the step is already done when the tool opens with data")
        assert sweep.pick_workspace_row(driver, tour, result), "Next stays grey after the pick"
    finally:
        close = getattr(app, "close", None)
        if callable(close):
            close()
        os.chdir(folder)
        held[:] = before
