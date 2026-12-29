# Minesweeper

```sh
python -m chisurf.emtk --plugin minesweeper
```

Arrow keys move the cursor. Enter or Space reveals, F sets or removes a flag, R restarts, Q and E change the board
preset. A left click reveals a cell, a right click flags it. A click on the preset label changes the board.

`export_settings()` and `restore_settings()` keep the whole round: mines, revealed cells, flags, cursor and preset.
Sound starts off; the Sound button switches it.

The rules are in `core/game.py`, the window in `gui/app.py`.

```sh
python -m pytest chisurf/plugins/misc/games/minesweeper/test -q
```
