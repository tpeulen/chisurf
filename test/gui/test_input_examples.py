"""*Load example* of the shared Input section: every declared example fills the workspace."""

from __future__ import annotations

import importlib
import json
from pathlib import Path

import pytest

PLUGINS = Path(__file__).resolve().parents[2] / "chisurf" / "plugins"


def _declared() -> list[tuple[str, str]]:
    found = set()
    for path in PLUGINS.rglob("manifest.json"):
        if "cookiecutter" in str(path):
            continue
        for spec in json.loads(path.read_text(encoding="utf-8")).get("accepts") or []:
            workspace = spec.get("from_workspace") if isinstance(spec, dict) else None
            for one in workspace if isinstance(workspace, list) else [workspace]:
                if isinstance(one, dict) and one.get("example"):
                    found.add((path.parent.name, one["example"]))
    return sorted(found)


def test_tools_that_need_data_declare_an_example():
    # CLSM generator and Pixel Intensity have *Load example* in the header instead: a whole scan
    # or a pair of maps, not datasets of the workspace; their own tests press it.
    assert {name for name, _ in _declared()} >= {
        "burst_2cde",
        "burst_bva",
        "burst_background",
        "burst_irf_bg",
        "mfd_prepare",
        "img_calibration",
    }


@pytest.mark.parametrize("target", sorted({target for _, target in _declared()}))
def test_an_example_adds_datasets_and_says_what_to_expect(target):
    from chisurf.core.api import dataset_container

    held = dataset_container()
    before = list(held)
    module, _, name = target.partition(":")
    try:
        result = getattr(importlib.import_module(module), name)()
        known = {str(getattr(d, "unique_identifier", "")) for d in held}
        assert result["datasets"] and set(map(str, result["datasets"])) <= known
        assert result["note"].startswith("Example")
    finally:
        held[:] = before
