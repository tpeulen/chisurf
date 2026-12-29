# Number Quest

```sh
python -m chisurf.emtk --plugin number_quest
```

Find a lifetime between 1 and 100 in seven guesses; after each guess the program says "longer" or "shorter". Left and
Right change the estimate by one, Q and E by ten. Enter or Space submits, and starts the next round after the last
guess. R restarts. A click into the decay plot sets the estimate.

The saved settings keep the round: target, guesses, estimate and the sound switch.

The rules are in `core/game.py`, the window in `gui/app.py`.

```sh
python -m pytest chisurf/plugins/misc/games/number_quest/test -q
```
