"""A curve or a note in a fixed colour can be seen in the dark theme and in the light one.

The measured decay of the FCS filter calculator was drawn in white: on the light theme the plot
showed the fit and no data. :mod:`chisurf.emtk.plot_ink` gives the neutral colour of the theme and
moves a hue that would be lost; the scan below finds the calls that do without it.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest
from emtk import style, theme

from chisurf.emtk.plot_ink import LEAST_CONTRAST, LEAST_FOR_TEXT, ink, readable, rgba

ROOT = Path(__file__).resolve().parents[1]
#: The plots of the two themes.
GROUNDS = {"light": (255, 255, 255), "dark": tuple(theme.DARK["PLOT_BG"])[:3]}
#: The windows of the two themes, where a text stands.
WINDOWS = {
    "light": tuple(theme.LIGHT["WINDOW_BG"])[:3],
    "dark": tuple(theme.DARK["WINDOW_BG"])[:3],
}
#: Calls that take a colour, and which positional argument it is.
CALLS = {
    "set_next_line_style": 0,
    "set_next_marker_style": 2,
    "set_next_error_bar_style": 0,
    "drag_line_x": 2,
    "drag_line_y": 2,
}
#: Calls that write a text or a formula: a colour in any argument is the ink.
TEXT_CALLS = ("text_colored", "math", "_short_line", "_text_wrapped_coloured", "_draw_rich")
#: Not judged: games have a world of their own; the live windows of the laser box, and lines on images.
SKIPPED = (
    "/test",
    "/games/",
    "/acq/live/",
    "chigame",
    "image_canvas.py",
    "imaging_emtk/",
    "psf_determination",
)


@pytest.fixture(params=["light", "dark"])
def themed(request):
    before = theme.current() if hasattr(theme, "current") else "dark"
    theme.apply_theme(request.param)
    yield request.param
    theme.apply_theme(before if isinstance(before, str) else "dark")


@pytest.mark.parametrize(
    "colour",
    [(255, 255, 255, 255), (0, 0, 0), (1.0, 1.0, 0.0, 1.0), (0, 255, 255, 160), (0, 0, 90)],
)
def test_a_colour_that_would_be_lost_is_moved(themed, colour):
    r, g, b, a = readable(colour)
    assert style.contrast_ratio((r, g, b), GROUNDS[themed]) >= LEAST_CONTRAST
    assert a == rgba(colour)[3], "its transparency stays"


def test_a_colour_that_can_be_seen_stays(themed):
    assert readable((230, 40, 40, 255)) == (230, 40, 40, 255)
    assert readable((0.84, 0.15, 0.16, 1.0)) == rgba((0.84, 0.15, 0.16, 1.0))
    assert style.contrast_ratio(ink()[:3], GROUNDS[themed]) > 7.0


def _colour(node: ast.AST, constants: dict) -> tuple | None:
    if isinstance(node, ast.Name):
        node = constants.get(node.id)
    if not isinstance(node, ast.Tuple) or len(node.elts) not in (3, 4):
        return None
    try:
        return rgba(ast.literal_eval(node))
    except (ValueError, TypeError):
        return None


def _constants(tree: ast.Module) -> dict:
    found: dict = {}
    for node in tree.body:
        targets = node.targets if isinstance(node, ast.Assign) else [getattr(node, "target", None)]
        value = getattr(node, "value", None)
        for target in targets:
            if isinstance(target, ast.Name):
                found[target.id] = value
            elif isinstance(target, ast.Tuple) and isinstance(value, ast.Tuple):
                found.update(
                    (t.id, v) for t, v in zip(target.elts, value.elts) if isinstance(t, ast.Name)
                )
    return found


def test_no_fixed_colour_is_lost_in_one_of_the_themes():
    lost, seen = [], 0
    for path in sorted((ROOT / "chisurf").rglob("*.py")):
        name = path.relative_to(ROOT).as_posix()
        if any(part in name for part in SKIPPED):
            continue
        source = path.read_text(encoding="utf-8")
        if not any(call in source for call in (*CALLS, *TEXT_CALLS)):
            continue
        tree = ast.parse(source)
        constants = _constants(tree)
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            call = getattr(node.func, "attr", "") or getattr(node.func, "id", "")
            if call in TEXT_CALLS:
                given = [*node.args, *(keyword.value for keyword in node.keywords)]
            elif call in CALLS and len(node.args) > CALLS[call]:
                given = [node.args[CALLS[call]]]
            else:
                continue
            colour = next((c for a in given if (c := _colour(a, constants)) is not None), None)
            if colour is None or colour[3] == 0:
                continue
            seen += 1
            least = LEAST_FOR_TEXT if call in TEXT_CALLS else LEAST_CONTRAST
            for which, ground in (WINDOWS if call in TEXT_CALLS else GROUNDS).items():
                ratio = style.contrast_ratio(colour[:3], ground)
                if ratio < least:
                    lost.append(
                        f"{name}:{node.lineno}: {call} {colour} on {which}: contrast {ratio:.2f}"
                    )
    assert seen > 40, "the scan finds the calls"
    assert not lost, (
        "use ink(), readable() or readable_text() of chisurf.emtk.plot_ink:\n" + "\n".join(lost)
    )
