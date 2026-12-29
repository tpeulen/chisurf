"""The console's start-up lines."""

from __future__ import annotations

import pathlib

import yaml


def test_the_shipped_start_up_lines_ask_for_no_matplotlib():
    """ChiSurf does not install matplotlib: a line that needs it would print an error."""
    root = pathlib.Path(__file__).resolve().parents[2]
    settings = yaml.safe_load((root / "chisurf/core/settings/settings_chisurf.yaml").read_text())

    def find(d):
        if isinstance(d, dict):
            for k, v in d.items():
                if k == "console_init":
                    return v
                r = find(v)
                if r is not None:
                    return r
        return None

    value = find(settings)
    assert value
    assert "matplotlib" not in value and "pylab" not in value
