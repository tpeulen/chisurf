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
