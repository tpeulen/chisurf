---
type: Subsystem
title: Games
description: How the five small games are built - one shared base for the window, the keys and the sound, the rules and the drawing in each game.
resource: chisurf/plugins/misc/games/
tags: [gui, game, emtk, audio, input]
timestamp: '2026-12-29T00:00:00Z'
---

# What it is

Breakout, Pong, Tetris, Minesweeper and Number Quest are plugins under `chisurf/plugins/misc/games/`, drawn with
emtk like every other window. The top-down game Lumis Quest ([PRD-91](../prds/prd-91.md)) has its own repository
and its own [engine](chigame.md).

| File | Holds |
|---|---|
| `_base.py` | `GameApp`: when a frame is needed, focus and closing, the row with Help, Restart and Guide, the tour |
| `_keys.py` | which keys belong to the program (Ctrl, Alt, Meta) and never to a game |
| `_audio.py` | `GameAudio`: effects and music through `emtk.audio` |
| `_translations.py`, `_pixel_font.py`, `glyphs.json` | texts and the pixel letters |
| `<game>/` | the rules, the state and the drawing of one game |

The samples and the music are made in `chisurf/core/audio/` (`synth.py`, `tracks.py`); the sources of the
recorded clips are in `chisurf/core/audio/audio_assets/CREDITS.md`.

# Rules

- **Silent at first.** Sound begins with the shared *Sound* button and stops when the window loses focus.
- **The rules know no drawing.** A game's state is stepped and tested without a window.
- **A saved round is restored whole or not at all**: the state is checked completely before it replaces the
  present one.
- **Restart releases held keys.** The tour waits for a real press of Restart and Help.

# Related

* [emtk UI action vocabulary](ui-vocabulary.md): the shared buttons.
* [Help buttons and guided tours](gui-help-and-guides.md).
