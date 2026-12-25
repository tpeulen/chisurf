"""The pipeline's shape: the step order, and what a drop must not do.

Both are decisions rather than details. The order is the owner's
(2026-09-08: *"0. Must the Setup selection. 1. File drop."*), and the drop
behaviour is a bug that presented as the application crashing.
"""

from __future__ import annotations

from chisurf.emtk.tool_hub import number_steps
from chisurf.plugins.burst.alex_suite.gui.native import STEPS

#: The hub's rail (Advanced, numbered as the hub numbers it) without its separators.
ALEX_PANELS = [
    panel for panel in number_steps([dict(p) for p in STEPS]) if not panel.get("separator")
]
#: The main steps (``4.1 ...`` sub-steps -- Fusion, BVA, 2CDE, SVA -- left out).
MAIN = [
    p
    for p in ALEX_PANELS
    if p["name"][:1].isdigit() and ". " in p["name"] and "." not in p["name"].split(". ", 1)[0]
]


def _numbered() -> list[str]:
    """Return the numbered main steps, in order, without their numbers."""
    return [panel["name"].split(". ", 1)[1] for panel in MAIN]


def test_the_setup_is_the_first_step():
    """Setup, then files — the setup is what every later step reads.

    It is also the one thing that cannot be worked out from the data: on PIE /
    ns-ALEX there is no alternation to measure, so a user who never touches the
    alternation step still has to choose one.
    """
    assert _numbered()[0] == "Setup"
    assert _numbered()[1] == "Files"


def test_the_numbered_steps_are_numbered_from_one_without_gaps():
    """A pipeline with a 3 and a 5 and no 4 is a renumbering someone missed."""
    numbers = [int(panel["name"].split(".", 1)[0]) for panel in MAIN]
    assert numbers == list(range(1, len(numbers) + 1))


def test_the_conversion_step_is_optional():
    """Walking the pipeline must not rewrite the measurements.

    Step 3 replaces every file with a converted one. *Next* and the
    fast-forward pass over an ``optional`` step without running it, which is the
    only thing stopping a Next-walk from folding a meaningless micro-time into
    data that is already PIE.
    """
    alternation = next(p for p in ALEX_PANELS if p["role"] == "alternation")
    assert alternation.get("optional") is True
