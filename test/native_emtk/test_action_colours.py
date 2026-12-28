"""Every ChiSurf button is coloured by what it does: green runs, amber pauses, red ends or
deletes -- declared in a view.json or drawn by code, through emtk's role policy."""

from __future__ import annotations

import pytest

import chisurf.emtk  # noqa: F401 - installs the policy
from chisurf.emtk.action_colours import policy


@pytest.mark.parametrize(
    "label, declared, drawn",
    [
        ("▶ Start", "primary", "success"),
        ("Run batch", None, "success"),
        ("▶  Fit", "primary", "success"),
        ("Compute PCH", "primary", "success"),
        ("Pause analysis", None, "warning"),
        ("⏹ Stop", None, "danger"),
        ("Delete object", None, "danger"),
        ("🗑 Clear", None, "danger"),
        ("Fit view", None, None),
        ("Save as…", "primary", "primary"),
        ("Load", None, None),
        ("Remove fit", "danger", "danger"),
        ("Run", "default", "default"),
        ("🔮  Estimate IRF", None, "success"),
        ("Track", None, "success"),
        ("▶ Convert", None, "success"),
        ("🧹 Clean up", "primary", "success"),
        ("🎯 Calibrate", None, "success"),
        ("Generate…", None, None),
        ("Start##bar_x", None, "success"),
    ],
)
def test_the_rule(label, declared, drawn):
    assert policy(label, declared) == drawn


def test_it_is_emtk_s_policy():
    from emtk import style

    if not hasattr(style, "role_for"):
        pytest.skip("emtk without role policies")
    assert style.role_for("Run", "primary") == "success"


def test_a_row_keeps_a_button_neutral_that_was_declared_so(monkeypatch):
    """ "Fit group" beside Generate: the declared "default" was dropped and the verb made it green."""
    from chisurf.plugins import emtk_layout

    drawn = {}
    monkeypatch.setattr(
        emtk_layout.im, "button", lambda label, role=None: drawn.update({label: role})
    )
    monkeypatch.setattr(
        emtk_layout.im, "get_style", lambda: type("S", (), {"item_spacing": (8, 4)})
    )
    monkeypatch.setattr(emtk_layout.im, "same_line", lambda: None)
    monkeypatch.setattr(emtk_layout, "button_width", lambda label: 10.0)
    emtk_layout.button_row(
        [{"label": "Compute"}, {"label": "Fit group", "role": "default"}], width=500.0
    )
    assert list(drawn.values()) == ["primary", "default"]
