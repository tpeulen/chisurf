# Pong

```sh
python -m chisurf.emtk --plugin pong
```

Up and Down move the left paddle. M switches between one player (the program plays the right paddle) and two players;
W and S move the right paddle then. P pauses, R resets, N switches the sound, Enter or Space starts a new game after a
win. A paddle also follows the mouse, and the captions below the field are buttons. The first to seven points wins.

`export_settings()` and `restore_settings()` keep the round: scores, paddles, ball, serve countdown, mode and pause.

The rules are in `model.py`, the window in `app.py`.

```sh
python -m pytest chisurf/plugins/misc/games/pong/test -q
```
