# Tetris

```sh
python -m chisurf.emtk --plugin tetris
```

- Left and Right, or A and D: move
- Up or W: rotate; after the end of a game: restart
- Down or S: one row down
- Space: drop
- P: pause
- R: restart

The well has 10 columns and 22 rows. The pieces fall faster after every ten cleared lines.

The saved settings keep the round: well, falling piece, score, lines, level and pause.

The rules are in `model.py`, the window in `app.py`.

```sh
python -m pytest chisurf/plugins/misc/games/tetris/test -q
```
