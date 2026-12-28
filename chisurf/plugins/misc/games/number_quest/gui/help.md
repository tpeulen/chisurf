# Number Quest

Find a hidden number from 1 to 100 in at most seven guesses. The number is shown as a lifetime in steps of 0.1 ns, with the decay that belongs to it. The game is a pastime: its colours and lifetimes are rules of the game, not measurements.

## Steps

- The arrow keys change your guess by one, Q and E by ten. A click on the decay sets it as well.
- Enter or Space submits the guess.
- [Restart](chisurf:tool/number_quest#restart_game), or the key R, starts a new round. A running round is lost.

## Results

After each guess the game says whether the hidden lifetime is longer or shorter. The curves of your earlier guesses stay visible: halve the remaining range each time and seven guesses are always enough. The round waits while you look at another game.

## Problems

- The keys do nothing: click into the game first.
- There is no sound: the games in ChiSurf have no sound output.

## Learn more

- Theory: [Games and generated round data](docs/concepts/games.md)
- Guide: [Games: a break between fits](docs/guides/95_games.md)
