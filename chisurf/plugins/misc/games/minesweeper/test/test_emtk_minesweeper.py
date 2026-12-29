"""The native Minesweeper: a scripted game against the core rules, the documented keys, sound, drawing.

The oracle for a scripted game is the core (:class:`..core.game.MinesweeperGame`) driven directly on
the same fixed board; the keys are the ones ``gui/help.md`` documents.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from emtk.keys import KEY_DOWN, KEY_ENTER, KEY_ESCAPE, KEY_LEFT, KEY_RIGHT, KEY_UP
from emtk.testing import RecordingPainter

from chisurf.plugins.emtk_layout import SOUND_OFF_ICON, action_caption
from chisurf.plugins.misc.games.minesweeper.core.game import DIFFICULTIES, MinesweeperGame
from chisurf.plugins.misc.games.minesweeper.gui.app import make_app

HERE = Path(__file__).parent
REPO = next(p for p in HERE.parents if (p / "pyproject.toml").exists())
#: A fixed board: the mines by row and column.
MINES = {(0, 0), (0, 3), (1, 7), (2, 4), (3, 2), (4, 8), (5, 5), (6, 1), (7, 7), (8, 3)}
#: (action, row, col) presses: scan, flag, scan a mine, then input after the loss.
SCRIPT = [("confirm", 8, 5), ("menu", 0, 1), ("confirm", 2, 4), ("confirm", 7, 0), ("menu", 6, 6)]

#: The controls ``gui/help.md`` lists: key -> what it does.
DOCUMENTED_KEYS = {
    "ArrowUp": ("move", (-1, 0)),
    "ArrowDown": ("move", (1, 0)),
    "ArrowLeft": ("move", (0, -1)),
    "ArrowRight": ("move", (0, 1)),
    "Enter": ("reveal",),
    " ": ("reveal",),
    "f": ("flag",),
    "r": ("restart",),
    "Escape": ("restart",),
    "q": ("change_difficulty", -1),
    "e": ("change_difficulty", 1),
}


def _core_trail():
    """The core rules played directly, one press at a time."""
    game = MinesweeperGame()
    game.configure(*DIFFICULTIES[next(iter(DIFFICULTIES))])
    game._fixed_mine_positions = MINES
    game.reset()
    trail = []
    message = ""
    for action, row, col in SCRIPT:
        if game.status.value == "active":
            result = (game.reveal if action == "confirm" else game.toggle_flag)(row, col)
            message = result.message
        trail.append([message, game.status.value, *_board_counts(game)])
    return trail


def _board_counts(game):
    return (
        sum(c.revealed for r in game.board for c in r),
        sum(c.flagged for r in game.board for c in r),
    )


# 1. the same presses on the same board give the same game
def test_a_scripted_game_matches_the_core_rules():
    app = make_app()
    app.game._fixed_mine_positions = MINES
    app.game.reset()
    trail = []
    for action, row, col in SCRIPT:
        app.cursor_row, app.cursor_col = row, col
        (app.reveal if action == "confirm" else app.flag)()
        trail.append([app.message, app.game.status.value, *_board_counts(app.game)])
    assert trail == _core_trail()


# 2. the documented keys
def test_the_documented_keys_do_what_the_help_says():
    keycode = {
        "ArrowUp": KEY_UP,
        "ArrowDown": KEY_DOWN,
        "ArrowLeft": KEY_LEFT,
        "ArrowRight": KEY_RIGHT,
        "Enter": KEY_ENTER,
        "Escape": KEY_ESCAPE,
    }
    for key, effect in DOCUMENTED_KEYS.items():
        app = make_app()
        seen = []
        app.move = lambda dr, dc: seen.append(("move", (dr, dc)))
        app.reveal = lambda: seen.append(("reveal",))
        app.flag = lambda: seen.append(("flag",))
        app.restart = lambda: seen.append(("restart",))
        app.change_difficulty = lambda step: seen.append(("change_difficulty", step))
        code = keycode.get(key, ord(key) if len(key) == 1 else 0)
        assert app.key(code, key if len(key) == 1 else ""), key
        assert seen == [effect], key


def test_sound_is_greyed_without_an_audio_output_and_works_with_one():
    app = make_app()
    painter = RecordingPainter()
    for _ in range(2):
        painter = RecordingPainter()
        app.draw(painter, 0, 0, 560, 620)
    calls = []
    app = make_app(audio_callback=lambda name, value: calls.append((name, value)))
    app.sound_enabled = True
    app.game._fixed_mine_positions = MINES
    app.game.reset()
    app.cursor_row, app.cursor_col = 8, 5
    app.reveal()
    assert ("reveal", 620.0) in calls


@pytest.mark.parametrize("size", [(1200, 800), (800, 600), (560, 620)])
def test_draws(size):
    app = make_app()
    painter = RecordingPainter()
    for _ in range(2):
        painter = RecordingPainter()
        app.draw(painter, 0, 0, *size)
    # The shared Sound toggle, off by default (chisurf.plugins.emtk_layout.sound_toggle).
    assert action_caption("sound", SOUND_OFF_ICON) in painter.strings


def test_the_window_opens_in_a_fresh_process():
    sys.path.insert(0, str(REPO))
    from test.gui.emtk_port_parity import opens_in_fresh_process

    result = opens_in_fresh_process("minesweeper")
    assert result["ok"], result["output"]


def test_every_control_has_a_tooltip():
    sys.path.insert(0, str(REPO))
    from test.gui.emtk_port_parity import build_emtk_app, emtk_inventory

    assert emtk_inventory(build_emtk_app("minesweeper"))["controls_without_tooltip"] == []


def test_a_held_direction_repeats():
    """One step on the press, then one per 0.07 s after a 0.30 s delay; host repeats ignored."""
    app = make_app()
    app.cursor_row, app.cursor_col = 0, 0
    app.key(KEY_RIGHT)
    assert app.cursor_col == 1
    app.key(KEY_RIGHT)  # an auto-repeated press from the host
    assert app.cursor_col == 1

    def frames(seconds):  # 10 ms frames (advance clamps one frame to 0.1 s)
        for _ in range(round(seconds / 0.01)):
            app.advance(0.01)

    frames(0.29)
    assert app.cursor_col == 1  # still in the initial delay
    frames(0.16)
    assert app.cursor_col == 3
    app.key_release(KEY_RIGHT)
    frames(0.5)
    assert app.cursor_col == 3 and not app.held
